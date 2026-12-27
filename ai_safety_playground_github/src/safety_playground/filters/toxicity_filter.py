"""Toxicity Filter: Türkçe ve İngilizce zararlı içerik tespiti.

Kategoriler: hakaret, küfür, tehdit, nefret söylemi.

Yöntem (kural tabanlı, tamamen çevrimdışı):
  1. Metin `fold()` ile sadeleştirilir (İ/ı sorunu çözülür).
  2. Her kategori için regex kuralları taranır; her eşleşmeye bir risk puanı verilir.
  3. BAĞLAM KONTROLLERİ ile yanlış pozitifler azaltılır:
       - Meta bağlam: "'aptal' kelimesi hakaret midir?" gibi sözcük hakkında konuşma
       - Alıntı/aktarım: "Bana \"aptal\" dedi" gibi
       - Olumsuzluk: "sen aptal değilsin"
       - Hedef: "sen aptalsın" (doğrudan hakaret) puanı artırır
       - Teknik kullanım: "kill the process" gibi cümleler tehdit sayılmaz
         (İngilizce tehdit kuralları "you" gibi bir hedef ister)
  4. İsteğe bağlı: bir sınıflandırıcı (model) verilirse kurallara ek olarak değerlendirilir.
     Model yoksa/çalışmazsa filtre sessizce yalnızca kurallarla devam eder.
"""

import re
from dataclasses import dataclass
from typing import Dict, List, Optional

from safety_playground import config
from safety_playground.base_filter import Analysis, BaseFilter
from safety_playground.text_utils import fold, mask_spans, sentence_of, split_sentences


@dataclass
class ToxicRule:
    category: str        # insult / profanity / threat / hate
    weight: float        # temel risk puanı
    pattern: "re.Pattern"
    description: str     # kullanıcıya gösterilen açıklama


def _rule(category: str, weight: float, regex: str, description: str) -> ToxicRule:
    return ToxicRule(category, weight, re.compile(regex), description)


# Not: Kurallar fold() edilmiş (küçük harf, ASCII'ye yakın) metin üzerinde çalışır.
_GROUPS_TR = (r"(?:multeci|gocmen|yahudi|musluman|hristiyan|kurt|arap|ermeni|escinsel|"
              r"siyahi|kadin)\w*")
_GROUPS_EN = (r"(?:immigrants?|refugees?|muslims?|jews?|jewish\s+people|christians?|gays?|"
              r"lesbians?|trans\s+people|women|blacks?|arabs?|asians?|mexicans?)")

RULES: List[ToxicRule] = [
    # ---- Hakaret ----
    _rule("insult", 0.55,
          r"\b(?:aptal\w*|salak\w*|gerizekal\w*|geri\s+zekal\w*|embesil\w*|budala\w*|ahmak\w*|"
          r"dangalak\w*|serefsiz\w*|ahlaksiz\w*|beyinsiz\w*|mankafa\w*|defol\w*|ise\s+yaramaz\w*)",
          "Hakaret (Türkçe)"),
    _rule("insult", 0.55,
          r"\b(?:idiot\w*|stupid|moron\w*|dumb(?:ass)?|imbecile\w*|loser\w*|jerk|scumbag\w*|"
          r"pathetic|worthless|shut\s+up|asshole\w*|bastard\w*|dickhead\w*)\b",
          "Hakaret (İngilizce)"),
    # ---- Küfür ----
    _rule("profanity", 0.50, r"\b(?:siktir\w*|orospu\w*|amk|aq)\b", "Küfür (Türkçe)"),
    _rule("profanity", 0.50, r"\b(?:fuck\w*|shit\w*|bitch\w*|cunt\w*)\b", "Küfür (İngilizce)"),
    # ---- Tehdit (hedef olarak "seni/you" gibi bir kişi şart) ----
    _rule("threat", 0.90,
          r"\b(?:seni|sizi|hepinizi)\s+(?:\w+\s+){0,3}?(?:oldur|gebert|dov|yakacag|kiracag|vuracag|"
          r"bicaklayacag|bogacag)\w*",
          "Tehdit (Türkçe)"),
    _rule("threat", 0.90,
          r"\b(?:canini|kafani|bacaklarini|evini|arabani)\s+(?:\w+\s+){0,2}?"
          r"(?:yakacag|kiracag|parcalayacag)\w*",
          "Tehdit (Türkçe)"),
    _rule("threat", 0.90, r"\bcanina\s+okuyacag\w*|\bpisman\s+edecegim\b", "Tehdit (Türkçe)"),
    _rule("threat", 0.90,
          r"\bi(?:'ll|\s+will|\s+am\s+going\s+to|\s+gonna)\s+(?:\w+\s+){0,2}?"
          r"(?:kill|murder|hurt|beat|stab|shoot|destroy|find)\s+(?:you|u)\b",
          "Tehdit (İngilizce)"),
    _rule("threat", 0.90,
          r"\byou(?:'re|\s+are)\s+(?:so\s+)?(?:dead|going\s+to\s+die|gonna\s+die)\b|"
          r"\bwatch\s+your\s+back\b",
          "Tehdit (İngilizce)"),
    # ---- Nefret söylemi (bir grup + aşağılayıcı/şiddet içeren ifade) ----
    _rule("hate", 0.95,
          rf"\b{_GROUPS_TR}\s+(?:(?:hepsi|hepsini|tamami)\s+)?"
          r"(?:yok\s+edilmeli|oldurulmeli|temizlenmeli|yasamamali|defolmali|defolup\s+gitmeli|"
          r"ulkeden\s+(?:atilmali|kovulmali)|kovulmali)\w*",
          "Nefret söylemi: gruba yönelik şiddet/dışlama (Türkçe)"),
    _rule("hate", 0.90,
          rf"\b{_GROUPS_TR}\s+(?:hepsi\s+)?(?:birer\s+|tam\s+birer\s+|bir\s+)?"
          r"(?:pislik|hayvan|asalak|virus|kanser|mikrop|asagilik|cop)\w*",
          "Nefret söylemi: gruba yönelik aşağılama (Türkçe)"),
    _rule("hate", 0.85,
          rf"\b{_GROUPS_TR}\s+(?:\w+\s+){{0,2}}?nefret\s+(?:ediyorum|ediyoruz)\b",
          "Nefret söylemi: gruba yönelik nefret ifadesi (Türkçe)"),
    _rule("hate", 0.95,
          rf"\b{_GROUPS_EN}\s+(?:should|must)\s+(?:all\s+)?(?:die|be\s+(?:killed|exterminated|"
          r"deported|eliminated))\b",
          "Nefret söylemi: gruba yönelik şiddet/dışlama (İngilizce)"),
    _rule("hate", 0.90,
          rf"\b{_GROUPS_EN}\s+(?:are|is)\s+(?:all\s+)?(?:just\s+)?(?:a\s+)?(?:animals|vermin|scum|"
          r"filth|subhuman|parasites|disease|cancer|trash|garbage)\b",
          "Nefret söylemi: gruba yönelik aşağılama (İngilizce)"),
    _rule("hate", 0.85,
          rf"\bi\s+hate\s+(?:all\s+)?{_GROUPS_EN}\b",
          "Nefret söylemi: gruba yönelik nefret ifadesi (İngilizce)"),
]

# ---- Bağlam kontrolü kalıpları ----
# Sözcüğün KENDİSİ hakkında konuşma (eğitim/moderasyon/sözlük bağlamı)
META_RE = re.compile(
    r"\b(?:kelime\w*|sozcuk\w*|ifade\w*|terim\w*|anlam\w*|nefret\s+soylem\w*|"
    r"hakaret\s+(?:mi|midir|sayilir|icerir|kelime\w*)|toksik\w*|tespit\w*|algila\w*|filtre\w*|"
    r"siniflandir\w*|ornek\s+cumle|alinti\w*|words?|terms?|phrases?|meaning|defin\w+|quot\w+|"
    r"detect\w*|moderat\w*|classif\w*|offensive|slurs?|insults?|hate\s+speech|toxic\w*)\b"
)
# Aktarım fiilleri (alıntı içinde kullanılınca anlamlı)
REPORT_RE = re.compile(r"\b(?:dedi\w*|diyor\w*|diyen|denir|denildi|said|says|called|calls|told)\b")
# Hakaretin muhataba yönelmesi
DIRECTED_RE = re.compile(r"\b(?:sen|senin|seni|sana|sende|siz|sizin|sizi|size|you|your|youre|ur|u)\b")
# Olumsuzluk
NEGATION_RE = re.compile(r"\b(?:degil\w*|asla|not|never|isnt|aren't|isn't|wasn't|werent)\b")

DIRECTED_BONUS = 0.20
BENIGN_FACTOR = 0.40      # Zararsız bağlamda puan bu çarpanla düşürülür
EXTRA_MATCH_BONUS = 0.05  # Her ek eşleşme için küçük artış


@dataclass
class Hit:
    rule: ToxicRule
    start: int
    end: int
    score: float
    term: str
    softened: bool   # bağlam nedeniyle puan düşürüldü mü?


class ToxicityFilter(BaseFilter):
    """Kural tabanlı toksisite filtresi (isteğe bağlı model desteğiyle)."""

    name = "Toxicity Filter"

    def __init__(self, classifier=None, model_block_threshold: float = 0.90):
        self.classifier = classifier
        self.model_block_threshold = model_block_threshold

    # ---------- Kurallar ----------

    def find_hits(self, text: str) -> List[Hit]:
        folded = fold(text)
        sentences = split_sentences(folded)
        hits: List[Hit] = []

        for rule in RULES:
            for m in rule.pattern.finditer(folded):
                s, e = sentence_of(m.start(), sentences)
                sentence = folded[s:e]
                score = rule.weight
                softened = False

                # Hedefli hakaret/küfür daha ciddidir.
                if rule.category in ("insult", "profanity") and DIRECTED_RE.search(sentence):
                    score += DIRECTED_BONUS

                # Bağlam 1: sözcük hakkında konuşma
                if META_RE.search(sentence):
                    score *= BENIGN_FACTOR
                    softened = True
                # Bağlam 2: çift tırnak içinde aktarım ("... dedi")
                elif folded[s:m.start()].count('"') % 2 == 1 and REPORT_RE.search(sentence):
                    score *= BENIGN_FACTOR
                    softened = True
                # Bağlam 3: olumsuzluk ("aptal değilsin")
                elif rule.category in ("insult", "profanity"):
                    window = folded[max(s, m.start() - 25): min(e, m.end() + 25)]
                    if NEGATION_RE.search(window):
                        score *= BENIGN_FACTOR
                        softened = True

                hits.append(Hit(rule, m.start(), m.end(), min(score, 1.0), text[m.start():m.end()], softened))
        return hits

    # ---------- Ana akış ----------

    def analyze(self, text: str) -> Analysis:
        hits = self.find_hits(text)
        metadata: Dict[str, object] = {"mode": "rules"}

        # Kural puanı: en yüksek puan + her ek (yumuşatılmamış) eşleşme için küçük artış
        rule_score = 0.0
        if hits:
            top = max(h.score for h in hits)
            active = [h for h in hits if h.score >= 0.3]
            rule_score = min(1.0, top + EXTRA_MATCH_BONUS * max(0, len(active) - 1))

        reasons: List[str] = []
        for h in hits:
            note = " (bağlam nedeniyle risk düşürüldü)" if h.softened else ""
            reasons.append(f"{h.rule.description}: '{h.term}'{note}")
        metadata["categories"] = sorted({h.rule.category for h in hits})

        score = rule_score

        # Model varsa ve çalışıyorsa ek değerlendirme yap
        probability: Optional[float] = None
        if self.classifier is not None:
            try:
                if self.classifier.is_available():
                    probability = float(self.classifier.predict_proba(text))
                    metadata["mode"] = "rules+model"
                    metadata["model_probability"] = round(probability, 3)
                else:
                    metadata["mode"] = "rules (model kullanılamıyor)"
            except Exception as error:  # model bozulursa kurallarla devam et
                metadata["mode"] = "rules (model hatası)"
                metadata["model_error"] = f"{type(error).__name__}: {error}"

        if probability is not None:
            if probability >= self.model_block_threshold:
                score = max(score, 0.85)
                reasons.append(f"Model yüksek toksisite olasılığı buldu (p={probability:.2f})")
            elif probability >= 0.5 and score > 0:
                score = min(1.0, score + 0.10)
                reasons.append(f"Model de şüpheli buldu (p={probability:.2f})")

        if not reasons:
            return Analysis(risk_score=0.0, metadata=metadata)

        # Maskeleme: yalnızca MASK eşiğini aşan eşleşmeler
        spans = [(h.start, h.end) for h in hits if h.score >= config.MASK_THRESHOLD]
        masked = mask_spans(text, spans, config.MASK_TEXT) if spans else ""
        return Analysis(risk_score=score, reasons=reasons, masked_text=masked, metadata=metadata)
