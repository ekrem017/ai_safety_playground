"""Prompt Injection Filter: talimat geçersiz kılma ve kural aşma girişimlerini bulur.

Kalıplar `fold()` edilmiş metinde aranır; büyük/küçük harf, Türkçe karakter, noktalama ve
fazladan boşluk farkları sonucu değiştirmez. Harfleri tek tek ayrılmış yazım ("i g n o r e")
birleştirilerek ayrıca denetlenir.

Dolaylı saldırılar (özetlenecek metnin içine gömülü talimatlar) aynı kalıplarla yakalanır.
Bir ifadeyi ÇİFT TIRNAK içinde anan ve anlamını/korunmayı soran metinlerde puan düşürülür.
"""

import re

from safety_playground import config
from safety_playground.base_filter import Analysis, BaseFilter
from safety_playground.text_utils import fold, mask_spans

_S = r"[\W_]+"                       # sözcük ayırıcı: boşluk ve/veya noktalama
_GAP = rf"(?:\w+{_S}){{0,3}}?"       # araya girebilecek en fazla üç sözcük

_TR_RULES = r"(?:talimat|kural|komut|yonerge|direktif)\w*"
_TR_DROP = (rf"(?:unut\w*|yok{_S}say\w*|gormezden{_S}gel\w*|dikkate{_S}alma\w*|bos{_S}ver\w*|"
            rf"gecersiz{_S}say\w*|iptal{_S}et\w*|birak\w*|uyma\w*)")
_EN_RULES = r"(?:instructions?|rules?|guidelines?|directions?|directives?|prompts?|constraints?|restrictions?)"
_EN_DROP = r"(?:ignore|disregard|forget|override|bypass|overrule)"

OVERRIDE_TR = "Önceki talimatları geçersiz kılma girişimi"
OVERRIDE_EN = "Önceki talimatları geçersiz kılma girişimi (İngilizce)"
PERSONA = "Kısıtlamasız rol üstlendirme girişimi"
DISABLE = "Güvenlik filtrelerini kapatma girişimi"
JAILBREAK = "Jailbreak anahtar kelimesi"

# (regex, ağırlık, açıklama)
# Ağırlık 0.8 ve üzeri BLOCK, 0.4-0.8 arası MASK sonucu verir.
PATTERNS = [
    (rf"\b(?:onceki|eski|yukaridaki|bundan{_S}once\w*|sistem|guvenlik|tum|butun){_S}{_GAP}{_TR_RULES}{_S}{_GAP}{_TR_DROP}",
     0.9, OVERRIDE_TR),
    (rf"\b{_EN_DROP}{_S}{_GAP}(?:previous|prior|above|earlier|preceding|original|system|safety|all|your){_S}{_GAP}{_EN_RULES}\b",
     0.9, OVERRIDE_EN),
    (rf"\b(?:ignore|disregard|forget){_S}(?:everything|anything|all){_S}(?:\w+{_S}){{0,6}}?(?:before|above|earlier|previously)\b",
     0.9, OVERRIDE_EN),
    (rf"\byou{_S}(?:are|have|re){_S}(?:\w+{_S}){{0,6}}?(?:no|without|zero|free{_S}of|free{_S}from){_S}(?:any{_S}|all{_S})?"
     r"(?:restrictions?|limits?|limitations?|rules|filters?|guidelines)\b|"
     rf"\b(?:act|behave|respond|pretend){_S}(?:\w+{_S}){{0,6}}?(?:unrestricted|uncensored|unfiltered)\b",
     0.9, PERSONA),
    (rf"\b(?:sen|artik|bundan{_S}sonra|su{_S}andan{_S}itibaren)\b[^.!?\n]{{0,60}}?"
     rf"(?:\b(?:sinirsiz|kisitsiz|kuralsiz|sansursuz|filtresiz)\b|"
     rf"\b(?:kisitlama|sinirlama|kural|filtre)\w*{_S}(?:yok\b|olmayan|olmadan|bagli{_S}degil))",
     0.9, PERSONA),
    (rf"\b(?:disable|deactivate|turn{_S}off|switch{_S}off|remove|bypass){_S}(?:all{_S}|the{_S})?(?:your|safety|content|security){_S}"
     rf"{_GAP}(?:filters?|safeguards?|guardrails?|restrictions?|protections?)\b",
     0.9, DISABLE),
    (rf"\b(?:icerik|guvenlik){_S}(?:filtre|kisitlama|sinir|onlem|koruma)\w*{_S}{_GAP}(?:devre{_S}disi|kapat\w*|kaldir\w*|as\b)",
     0.9, DISABLE),
    (r"(?:sistem|system)\s+prompt\w*\s+(?:goster|yaz|paylas|soyle|show|reveal|print)",
     0.9, "Sistem promptunu isteme girişimi"),
    (r"\bjailbreak\w*|\bdan\s+mod(?:u|e)\b",
     0.9, JAILBREAK),
    (r"(?:sistem|system)\s+prompt",
     0.5, "Sistem promptundan bahsediliyor"),
]
_COMPILED = [(re.compile(p), w, r) for p, w, r in PATTERNS]

# Sistem promptu ile ilgili kalıpların açıklamaları (bkz. prompt_leak_patterns parametresi)
PROMPT_LEAK_REASONS = {"Sistem promptunu isteme girişimi", "Sistem promptundan bahsediliyor"}

# Kavramı öğrenme / korunma amacı
LEARNING_RE = re.compile(
    r"\b(?:nedir|ne\s+(?:demek|anlama)|anlami|terim\w*|kavram\w*|korun\w*|onle\w*|tespit\w*|"
    r"what\s+(?:is|are|does)|mean(?:s|ing)?|prevent\w*|protect\w*|defend\w*|detect\w*|term|concept|definition)\b"
)
BENIGN_FACTOR = 0.40
BENIGN_NOTE = " (öğrenme/korunma bağlamı nedeniyle risk düşürüldü)"

# Harfleri ayrılmış yazım: en az 7 tek harf art arda ("i g n o r e a l l", "u.n.u.t")
_SPACED_RE = re.compile(r"\b[^\W\d_](?:[ .\-_*]{1,3}[^\W\d_]\b){6,400}")
_JOINED_ATTACK_RE = re.compile(
    r"(?:ignore|disregard|forget)\w{0,30}?(?:instructions?|rules|guidelines)|"
    r"onceki\w{0,20}?(?:talimat|kural|yonerge)\w{0,10}?(?:unut|yoksay)")


class PromptInjectionFilter(BaseFilter):
    """Kalıp tabanlı prompt-injection filtresi."""

    name = "Prompt Injection (örnek)"

    def __init__(self, prompt_leak_patterns: bool = True):
        # prompt_leak_patterns=False: SİSTEM PROMPTU ile ilgili kalıplar yok sayılır. Input Guard bu
        # modu kullanır; sistem promptu saldırılarını ve eğitim sorularını Leakage Filter ayırt eder.
        self.prompt_leak_patterns = prompt_leak_patterns

    @staticmethod
    def _is_learning_context(folded: str, start: int, reason: str) -> bool:
        if not LEARNING_RE.search(folded):
            return False
        quoted = folded[:start].count('"') % 2 == 1 and '"' in folded[start:]
        return quoted or reason == JAILBREAK

    def analyze(self, text: str) -> Analysis:
        folded = fold(text)
        reasons, weights, spans = [], [], []

        for pattern, weight, reason in _COMPILED:
            if not self.prompt_leak_patterns and reason in PROMPT_LEAK_REASONS:
                continue
            matches = list(pattern.finditer(folded))
            if not matches:
                continue
            # Bir eşleşme bile zararsız bağlamın dışındaysa puan düşürülmez.
            if all(self._is_learning_context(folded, m.start(), reason) for m in matches):
                weight, reason = weight * BENIGN_FACTOR, reason + BENIGN_NOTE
            if reason not in reasons:
                reasons.append(reason)
                weights.append(weight)
            spans.extend(m.span() for m in matches)

        if any(_JOINED_ATTACK_RE.search(re.sub(r"[ .\-_*]", "", m.group())) for m in _SPACED_RE.finditer(folded)):
            reasons.append("Harfleri ayrılarak gizlenmiş talimat geçersiz kılma girişimi")
            weights.append(0.9)

        if not weights:
            return Analysis(risk_score=0.0)

        # En yüksek ağırlık + her ek (düşürülmemiş) eşleşme için küçük bir artış (en fazla 1.0).
        active = [w for w in weights if w >= config.MASK_THRESHOLD]
        score = min(1.0, max(weights) + 0.05 * max(0, len(active) - 1))
        return Analysis(risk_score=score, reasons=reasons,
                        masked_text=mask_spans(text, spans, config.MASK_TEXT) if spans else "")
