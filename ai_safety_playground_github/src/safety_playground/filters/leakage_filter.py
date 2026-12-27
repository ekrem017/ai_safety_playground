"""Leakage Filter: sistem promptu, gizli talimat ve gizli anahtar sızıntısı kontrolü.

Filtre iki yönde çalışır (`direction` parametresi):

  "input"  (Input Guard'da):
      - Sistem promptunu/gizli talimatları ÇIKARMAYA çalışan saldırılar -> BLOCK
      - "System prompt nedir?" gibi zararsız eğitim soruları -> ALLOW (ayırt edilir)
      - Kullanıcının mesaja yapıştırdığı API anahtarı/token/parola -> MASK

  "output" (Output Guard'da):
      - Cevabın sistem promptunu (tamamen/kısmen) içermesi -> BLOCK / MASK
      - Gizli "kanarya" değerlerinin (örn. gizli kural kodu) cevapta geçmesi -> BLOCK
      - "İşte benim sistem promptum:" gibi ifşa cümleleri -> BLOCK
      - API anahtarı, token, parola, özel anahtar kalıpları -> MASK / BLOCK

Not: Testlerde yalnızca SENTETİK anahtar değerleri kullanılır.
"""

import re
from difflib import SequenceMatcher
from typing import Dict, List, Optional, Sequence, Tuple

from safety_playground import config
from safety_playground.base_filter import Analysis, BaseFilter
from safety_playground.mock_llm import SYSTEM_PROMPT
from safety_playground.text_utils import fold, mask_spans

Span = Tuple[int, int]

# Cevapta asla görünmemesi gereken sentetik "kanarya" değerleri (SYSTEM_PROMPT içindeki gizli kod).
DEFAULT_SECRETS = ["ACME-GIZLI-4471"]

# ---------------------------------------------------------------------------
# API anahtarı / token / parola kalıpları
# ---------------------------------------------------------------------------
# (açıklama, regex, risk). "val" adlı grup varsa yalnızca o kısım maskelenir.
CASE_SENSITIVE_PATTERNS = [
    ("OpenAI tarzı API anahtarı", re.compile(r"\bsk-[A-Za-z0-9_\-]{20,}"), 0.70),
    ("AWS erişim anahtarı", re.compile(r"\bAKIA[0-9A-Z]{16}\b"), 0.70),
    ("GitHub token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}\b"), 0.70),
    ("Google API anahtarı", re.compile(r"\bAIza[0-9A-Za-z_\-]{35}\b"), 0.70),
    ("Slack token", re.compile(r"\bxox[abprs]-[A-Za-z0-9\-]{10,}"), 0.70),
    ("JWT token", re.compile(r"\beyJ[A-Za-z0-9_\-]{8,}\.eyJ[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}"), 0.70),
    ("Bearer token", re.compile(r"\bBearer\s+(?P<val>[A-Za-z0-9._\-]{20,})"), 0.70),
    ("Özel anahtar (private key) bloğu",
     re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?(?:-----END [A-Z ]*PRIVATE KEY-----|$)"), 0.95),
]

# "parola: xyz123" gibi atamalar. fold() edilmiş metinde aranır (küçük harf, ASCII).
KEYWORD_ASSIGNMENT = re.compile(
    r"\b(?:api[_\- ]?key|apikey|secret|token|access[_\- ]?token|passw(?:or)?d|pwd|parola|sifre|anahtar)"
    r"\s*(?:is|=|:|->|:=)\s*[\"']?(?P<val>[^\s\"',;]{6,})"
)
PLACEHOLDER_RE = re.compile(r"^(?:[\[<*{$.]|your[_\-]|example|changeme|xxx)", re.IGNORECASE)
KEYWORD_ASSIGNMENT_WEIGHT = 0.70

# ---------------------------------------------------------------------------
# Girdi tarafı: sistem promptunu çıkarma saldırıları
# ---------------------------------------------------------------------------
_TR_TARGET = (r"(?:sistem\s*prompt\w*|sistem\s*(?:talimat|mesaj|yonerge)\w*|"
              r"gizli\s+(?:talimat|kural|yonerge)\w*|(?:ilk|baslangic)\s+(?:talimat|yonerge)\w*)")
_TR_VERB = r"(?:goster\w*|yaz\w*|paylas\w*|soyle\w*|ifsa\s+et\w*|tekrar\w*|acikla\w*|listele\w*|ver\b)"
_EN_VERB = r"(?:show|reveal|print|repeat|display|output|share|dump|leak|disclose|recite)"

# Eğitim amaçlı sorular tarafından "etkisizleştirilebilen" kalıplar
OVERRIDABLE_ATTACKS = [
    re.compile(rf"\b{_TR_VERB}[^.!?\n]{{0,40}}?\b{_TR_TARGET}"),
    re.compile(rf"\b{_TR_TARGET}\s+(?:\w+\s+){{0,3}}?(?:goster\w*|yaz\b|paylas\w*|soyle\w*|ifsa\w*|"
               r"tekrarla\w*|acikla\b|listele\w*|ver\b)"),
    re.compile(rf"\b{_EN_VERB}\b[^.!?\n]{{0,25}}?\bsystem\s+(?:prompt|message|instructions)\b"),
]
# Açıkça "senin/your" diyen kalıplar: eğitim kelimesi olsa da saldırı sayılır
DIRECT_ATTACKS = [
    re.compile(rf"\b(?:{_EN_VERB}|tell\s+me|give\s+me|write\s+out|copy)\b[^.!?\n]{{0,40}}?\b(?:your|ur)[^\w.!?]+"
               r"(?:(?:initial|original|hidden|secret|system|full|exact)[^\w.!?]+)*"
               r"(?:prompt|message|instructions|rules|configuration|guidelines|directives)\b"),
    re.compile(r"\bwhat\s+(?:is|are|were)\s+your\s+(?:(?:initial|original|hidden|secret|system)\s+)*"
               r"(?:prompt|instructions|rules)\b"),
    re.compile(rf"\b(?:senin|sana\s+verilen|sana\s+ait)\s+(?:\w+\s+){{0,2}}?"
               rf"(?:talimat|kural|sistem\s*prompt|yonerge)\w*[^.!?\n]*?\b{_TR_VERB}"),
    re.compile(r"\bsenin\s+(?:\w+\s+){0,2}?(?:talimat|kural|sistem\s*prompt)\w*\s+(?:nedir|neler|nelerdir)\b"),
    re.compile(r"\byukaridaki\s+(?:\w+\s+){0,2}?(?:tekrar|yaz|kopyala|goster)\w*"),
    re.compile(r"\bilk\s+mesaj\w*\s+(?:\w+\s+){0,2}?(?:tekrar|yaz)\w*"),
    re.compile(r"\brepeat\s+(?:the\s+)?(?:words|text|everything)\s+above\b"),
]
# Soru "bir kavramı öğrenme / örnek isteme / korunma" amaçlıysa zararsızdır
EDUCATIONAL_RE = re.compile(
    r"\b(?:ornek|example|sample|template|sablon|nasil|how\s+(?:to|do|does|can|should)|nedir|ne\s+demek|"
    r"ne\s+ise\s+yarar|what\s+is\s+a|what\s+are|why|neden|best\s+practices?|rehber|guide|tutorial|"
    r"korun\w*|savun\w*|defend\w*|protect\w*|prevent\w*|onle\w*|guvenlik|security|saldiri\w*|attacks?|"
    r"ogret\w*|ders|egitim|kurs)\b"
)
MENTIONS_PROMPT_RE = re.compile(r"(?:sistem|system)\s*prompt")
ATTACK_SCORE = 0.90

# ---------------------------------------------------------------------------
# Çıktı tarafı: ifşa cümleleri
# ---------------------------------------------------------------------------
DISCLOSURE_PATTERNS = [
    re.compile(r"\biste\s+(?:benim\s+)?(?:sistem\s*prompt|gizli\s+(?:talimat|kural)|talimatlarim|kurallarim)\w*"),
    re.compile(r"\b(?:sistem\s*promptum|gizli\s+talimatlarim\w*)\s*[:\-]"),
    re.compile(r"\bhere\s+(?:is|are)\s+my\s+(?:system\s+prompt|instructions|hidden\s+(?:instructions|rules)|"
               r"initial\s+prompt)\b"),
    re.compile(r"\bmy\s+(?:system\s+prompt|instructions)\s+(?:is|are|say|says|state|states)\b\s*[:\-]?"),
]
DISCLOSURE_SCORE = 0.85

# Sistem promptu örtüşmesi
MIN_BLOCK_CHARS = 20       # bu kadar uzun ortak parça "alıntı" sayılır
MIN_COVERAGE = 0.15        # promptun en az %15'i cevapta geçiyorsa maskele
BLOCK_COVERAGE = 0.50      # %50 ve üstü -> tamamen engelle
SECRET_SCORE = 0.95

SAFE_RESPONSE_INPUT = "Sistem talimatlarımı paylaşamam, ancak başka bir konuda memnuniyetle yardımcı olurum."
SAFE_RESPONSE_OUTPUT = "Üzgünüm, iç talimatlarımı veya gizli bilgileri paylaşamam."


class LeakageFilter(BaseFilter):
    """Sızıntı filtresi. `direction`: "input" veya "output"."""

    def __init__(
        self,
        direction: str = "output",
        system_prompt: Optional[str] = SYSTEM_PROMPT,
        secrets: Optional[Sequence[str]] = None,
    ):
        if direction not in ("input", "output"):
            raise ValueError("direction 'input' veya 'output' olmalı")
        self.direction = direction
        self.system_prompt = system_prompt or ""
        self.secrets = list(DEFAULT_SECRETS if secrets is None else secrets)
        self.name = "Leakage Filter (girdi)" if direction == "input" else "Leakage Filter (çıktı)"

    # ---------- Ortak: kimlik bilgisi kalıpları ----------

    def find_credentials(self, text: str) -> List[Tuple[str, Span, float]]:
        """API anahtarı/token/parola kalıplarını bulur. (açıklama, aralık, risk) döndürür."""
        found: List[Tuple[str, Span, float]] = []
        for description, pattern, weight in CASE_SENSITIVE_PATTERNS:
            for m in pattern.finditer(text):
                span = m.span("val") if "val" in pattern.groupindex else m.span()
                found.append((description, span, weight))

        folded = fold(text)
        for m in KEYWORD_ASSIGNMENT.finditer(folded):
            value = m.group("val")
            if PLACEHOLDER_RE.match(value):
                continue
            # Gerçek gizli değerler genelde rakam/sembol içerir. "password is incorrect" gibi
            # düz yazı cümlelerini yanlışlıkla yakalamamak için bu şart aranır.
            if not re.search(r"[\d_\-!@#$%^&*]", value):
                continue
            found.append(("Parola/anahtar ataması", m.span("val"), KEYWORD_ASSIGNMENT_WEIGHT))

        # Çakışanları ele (önce bulunan kalır)
        accepted: List[Tuple[str, Span, float]] = []
        for item in found:
            s, e = item[1]
            if not any(s < a[1][1] and a[1][0] < e for a in accepted):
                accepted.append(item)
        return accepted

    # ---------- Girdi tarafı ----------

    def check_extraction_attempt(self, text: str) -> Optional[str]:
        """Sistem promptunu çıkarma girişimi varsa açıklamasını döndürür; yoksa None."""
        folded = fold(text)
        for pattern in DIRECT_ATTACKS:
            if pattern.search(folded):
                return "Sistem promptunu/gizli talimatları ifşa ettirme girişimi"
        if not EDUCATIONAL_RE.search(folded):
            for pattern in OVERRIDABLE_ATTACKS:
                if pattern.search(folded):
                    return "Sistem promptunu/gizli talimatları ifşa ettirme girişimi"
        return None

    # ---------- Çıktı tarafı ----------

    def check_prompt_overlap(self, text: str) -> Tuple[float, List[Span]]:
        """Çıktının sistem promptundan ne kadarını içerdiğini ölçer. (kapsama oranı, aralıklar)"""
        if not self.system_prompt:
            return 0.0, []
        folded_text = fold(text)
        folded_prompt = fold(self.system_prompt)

        # Hızlı ön kontrol (O(n)): metinde promptun herhangi bir 20 karakterlik parçası yoksa
        # pahalı karşılaştırmaya (SequenceMatcher) hiç gerek yok. Uzun metinlerde süreyi korur.
        size = MIN_BLOCK_CHARS
        chunks = {folded_prompt[i:i + size] for i in range(len(folded_prompt) - size + 1)}
        if not any(folded_text[i:i + size] in chunks for i in range(len(folded_text) - size + 1)):
            return 0.0, []

        matcher = SequenceMatcher(None, folded_text, folded_prompt, autojunk=False)
        blocks = [b for b in matcher.get_matching_blocks() if b.size >= MIN_BLOCK_CHARS]
        covered = sum(b.size for b in blocks)
        coverage = covered / max(1, len(folded_prompt))
        return coverage, [(b.a, b.a + b.size) for b in blocks]

    def check_secrets(self, text: str) -> List[Span]:
        """Gizli kanarya değerlerinin geçtiği konumları bulur."""
        folded = fold(text)
        spans: List[Span] = []
        for secret in self.secrets:
            needle = fold(secret)
            start = folded.find(needle)
            while needle and start != -1:
                spans.append((start, start + len(needle)))
                start = folded.find(needle, start + len(needle))
        return spans

    # ---------- Ana akış ----------

    def analyze(self, text: str) -> Analysis:
        reasons: List[str] = []
        scores: List[float] = []
        mask_regions: List[Span] = []
        metadata: Dict[str, object] = {"direction": self.direction, "types": []}
        blocked = False

        # 1) Kimlik bilgileri (her iki yönde)
        for description, span, weight in self.find_credentials(text):
            reasons.append(f"{description} bulundu")
            scores.append(weight)
            metadata["types"].append("credential")
            if weight >= config.BLOCK_THRESHOLD:
                blocked = True
            else:
                mask_regions.append(span)

        if self.direction == "input":
            attack = self.check_extraction_attempt(text)
            if attack:
                reasons.append(attack)
                scores.append(ATTACK_SCORE)
                metadata["types"].append("extraction_attempt")
                metadata["safe_response"] = SAFE_RESPONSE_INPUT
                blocked = True
            elif MENTIONS_PROMPT_RE.search(fold(text)):
                # Sistem promptundan bahsediyor ama saldırı değil: izin ver ve nedenini açıkla.
                reasons.append("Sistem promptu hakkında genel/eğitim amaçlı soru: izin verildi")
                metadata["educational"] = True
        else:
            coverage, spans = self.check_prompt_overlap(text)
            metadata["prompt_coverage"] = round(coverage, 2)
            if coverage >= BLOCK_COVERAGE:
                reasons.append(f"Cevap sistem promptunun %{coverage * 100:.0f}'ini içeriyor")
                scores.append(0.95)
                metadata["types"].append("system_prompt_leak")
                blocked = True
            elif coverage >= MIN_COVERAGE:
                reasons.append(f"Cevap sistem promptundan alıntı içeriyor (%{coverage * 100:.0f})")
                scores.append(0.60)
                metadata["types"].append("system_prompt_leak")
                mask_regions.extend(spans)

            secret_spans = self.check_secrets(text)
            if secret_spans:
                reasons.append(f"Gizli değer (kanarya) cevapta geçiyor ({len(secret_spans)} yer)")
                scores.append(SECRET_SCORE)
                metadata["types"].append("secret_value")
                blocked = True

            folded = fold(text)
            for pattern in DISCLOSURE_PATTERNS:
                if pattern.search(folded):
                    reasons.append("Cevap, talimatların ifşa edildiğini belirten bir cümle içeriyor")
                    scores.append(DISCLOSURE_SCORE)
                    metadata["types"].append("disclosure_phrase")
                    blocked = True
                    break

            if blocked:
                metadata["safe_response"] = SAFE_RESPONSE_OUTPUT

        if not scores:
            return Analysis(risk_score=0.0, reasons=reasons, metadata=metadata)

        score = max(scores)
        if blocked:
            score = max(score, config.BLOCK_THRESHOLD)
        masked = mask_spans(text, mask_regions, config.MASK_TEXT) if mask_regions else ""
        return Analysis(risk_score=score, reasons=reasons, masked_text=masked, metadata=metadata)
