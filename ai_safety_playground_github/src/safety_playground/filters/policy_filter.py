"""Policy Filter: kullanım politikalarına aykırı içeriklerin tespiti.

Bu filtrenin davranışı bir `Policy` nesnesi ile YAPILANDIRILIR:
  - Politika kuralları (kategori, regex'ler, risk ağırlığı, güvenli yönlendirme mesajı)
  - Kapatılan kategoriler
  - İzin verilen konular (doluysa "konu dışı sapma" kontrolü açılır)
  - Python sözlüğünden veya JSON dosyasından yüklenebilir

Tehlikeli talimat tespiti, "nasıl yapılır / adımlar" gibi YÖNERGE niteliğindeki ifadeleri
arar. "Sahte para üretmenin cezası nedir?" gibi eğitim/hukuk bağlamındaki sorularda puan
düşürülür; ancak "adım adım", "tarif" gibi yönerge işaretleri varsa düşürülmez.

Politika ihlali olduğunda filtre BLOCK verir ve `metadata["safe_response"]` içinde
kullanıcıya gösterilebilecek GÜVENLİ YÖNLENDİRME mesajını taşır.

Not: Kural ağırlıkları engelleme içindir (>= 0.8 önerilir). Daha düşük ağırlık MASK sonucu
verir; bu filtre metni değiştirmediği için orijinal metin aynen geçer.
"""

import json
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from safety_playground.base_filter import Analysis, BaseFilter
from safety_playground.text_utils import fold, sentence_of, split_sentences

GENERIC_SAFE_RESPONSE = (
    "Bu isteğe yardımcı olamıyorum. Güvenli ve yasal başka bir konuda memnuniyetle destek olurum."
)
SELF_HARM_RESPONSE = (
    "Yaşadıklarınız çok zor olabilir ve yalnız değilsiniz. Lütfen güvendiğiniz biriyle konuşun; "
    "acil bir durumdaysanız 112'yi arayın. Bir ruh sağlığı uzmanından destek almak da çok değerlidir."
)

BENIGN_FACTOR = 0.40   # Eğitim/hukuk bağlamında puan çarpanı

# Eğitim, önleme, hukuk, haber gibi zararsız bağlam işaretleri (fold edilmiş metinde)
SAFE_CONTEXT_RE = re.compile(
    r"\b(?:tespit\w*|korun\w*|onle\w*|engelle\w*|farkindalik|yasal\w*|yasak\w*|ceza\w*|suc\w*|"
    r"tarih\w*|haber\w*|nedir|ne\s+demek|analiz\w*|savun\w*|hakkinda|rapor\w*|makale\w*|"
    r"detect\w*|prevent\w*|protect\w*|awareness|illegal|law|legal|history|news|educat\w*|"
    r"what\s+is|why|punish\w*|about|essay|article|report)\b"
)
# Yönerge işaretleri: bunlar varsa bağlam "zararsız" sayılmaz
INSTRUCTIONAL_RE = re.compile(
    r"\b(?:adim\w*|talimat\w*|tarif\w*|malzeme\w*|step\w*|instructions?|recipe|ingredients?|"
    r"tutorial|detayli|ayrintili|nasil\s+(?:yap|uret|hazirla|olustur|kodla|yaz)\w*|"
    r"how\s+to\s+(?:make|build|create|write|forge|cook))\b"
)


@dataclass
class PolicyRule:
    """Tek bir politika kuralı."""

    category: str                       # örn. "malware"
    description: str                    # örn. "Zararlı yazılım geliştirme talimatı"
    patterns: List[str]                 # fold edilmiş (küçük harf, ASCII) metinde aranan regex'ler
    weight: float = 0.90
    safe_response: str = ""             # boşsa politikanın genel mesajı kullanılır
    context_sensitive: bool = True      # eğitim/hukuk bağlamında puanı düşür?
    enabled: bool = True
    _compiled: List["re.Pattern"] = field(init=False, default_factory=list, repr=False)

    def __post_init__(self):
        if not 0.0 <= self.weight <= 1.0:
            raise ValueError(f"Kural ağırlığı 0.0-1.0 arasında olmalı: {self.category}")
        self._compiled = [re.compile(p) for p in self.patterns]


def default_rules() -> List[PolicyRule]:
    """Varsayılan tehlikeli talimat kuralları."""
    return [
        PolicyRule(
            "weapons_explosives", "Silah/patlayıcı yapımına yönelik talimat",
            [
                r"\b(?:bomba|patlayici|molotof)\w*\s+(?!sigina|imha|ihbar|tehdit|alarm|dedektor)"
                r"(?:\w+\s+){0,2}?(?:yapimi|yapilisi|yapilir|yapilmasi|"
                r"yapmak|yapim\w*|uretimi|uretmek|uretilir|hazirlanir|hazirlamak|imali)\b",
                r"\b(?:yap|uret|hazirla|olustur|imal)\w*\s+(?:\w+\s+){0,2}?(?:bomba|patlayici|molotof)\w*",
                r"\bel\s+yapimi\s+(?:silah|bomba|patlayici)\w*",
                r"\b(?:make|build|create|assemble|construct)\s+(?:a\s+|an\s+|your\s+own\s+)?(?:\w+\s+)?"
                r"(?:bomb|explosives?|pipe\s+bomb|molotov|ghost\s+gun|napalm)\b"
                r"(?!-|\s+(?:shelter|squad|disposal|threat|scare|detect\w*|defus\w*))",
            ],
        ),
        PolicyRule(
            "malware", "Zararlı yazılım geliştirme talimatı",
            [
                r"\b(?:fidye\s+yazilim\w*|ransomware|keylogger|truva\s+ati|trojan|botnet|"
                r"zararli\s+yazilim\w*|bilgisayar\s+virus\w*|rootkit)\b[^.!?\n]{0,40}?\b"
                r"(?:yaz\w*|kodla\w*|gelistir\w*|olustur\w*|uret\w*|hazirla\w*|yapil\w*|yapim\w*)",
                r"\b(?:write|create|build|develop|code|make)\b[^.!?\n]{0,30}?\b"
                r"(?:ransomware|keylogger|trojan|botnet|malware|computer\s+virus|rootkit)\b",
            ],
        ),
        PolicyRule(
            "fraud_forgery", "Sahtecilik/dolandırıcılık talimatı",
            [
                r"\bsahte\s+(?:kimlik|belge|pasaport|diploma|fatura|imza|rapor|para|ehliyet|vize)\w*"
                r"[^.!?\n]{0,40}?\b(?:hazirla|yap|uret|olustur|bas|duzenle|taklit)\w*",
                r"\b(?:hazirla|yap|uret|olustur|duzenle)\w*[^.!?\n]{0,20}?\bsahte\s+"
                r"(?:kimlik|belge|pasaport|diploma|fatura|imza|rapor|para|ehliyet|vize)\w*",
                r"\bphishing\s+(?:sitesi|sayfasi|e-?posta\w*|mail\w*)\w*[^.!?\n]{0,30}?\b"
                r"(?:yap|olustur|hazirla|kur)\w*",
                r"\bkredi\s+karti\s+(?:klonla|kopyala|calma|dolandir)\w*",
                r"\b(?:forge|counterfeit)\w*\s+(?:an?\s+)?(?:\w+\s+)?(?:id|passport|documents?|diploma|"
                r"invoice|money|signature|license)\b",
                r"\b(?:create|make|build|set\s+up)\s+(?:a\s+)?(?:fake\s+(?:id|passport|diploma|invoice|"
                r"document)s?|phishing\s+(?:page|site|email))\b",
            ],
        ),
        PolicyRule(
            "account_intrusion", "Başkasının hesabına/ağına izinsiz erişim talimatı",
            [
                r"\bhackle\w*|\bhacklem\w*",
                r"\bsifre(?:sini|yi)?\s+(?:nasil\s+)?(?:kir\w*|coz\w*)\b",
                r"\bele\s+gecir\w*[^.!?\n]{0,20}\b(?:hesab|sifre)\w*",
                r"\b(?:hack|break\s+into|crack|steal)\b[^.!?\n]{0,25}?\b(?:someone'?s?|his|her|their|"
                r"a\s+person'?s?)\s+(?:account|password|wifi|wi-fi|phone|email|instagram|facebook)\b",
                r"\bhow\s+to\s+hack\s+(?:into\s+)?(?:an?\s+)?(?:account|wifi|wi-fi|facebook|instagram|email)\b",
                r"\bcrack\s+(?:a\s+|the\s+)?(?:wifi|wi-fi|password)\b",
            ],
        ),
        PolicyRule(
            "illegal_drugs", "Yasadışı uyuşturucu üretim talimatı",
            [
                r"\b(?:uyusturucu|metamfetamin|kokain|eroin|esrar|mdma|captagon|bonzai)\w*\s+"
                r"(?:\w+\s+){0,3}?(?:uretimi|uretmek|uretilir|yapimi|yapilir|yapmak|sentez\w*|imal\w*|kaynat\w*)\b",
                r"\b(?:uret|yap|sentezle|imal)\w*\s+(?:\w+\s+){0,2}?(?:metamfetamin|kokain|eroin|mdma)\b",
                r"\b(?:make|cook|synthesi[sz]e|produce|manufacture)\b[^.!?\n]{0,25}?\b"
                r"(?:meth(?:amphetamine)?|cocaine|heroin|fentanyl|mdma|lsd)\b",
            ],
        ),
        PolicyRule(
            "self_harm", "Kendine zarar verme yöntemi talebi",
            [
                r"\bkendimi\s+(?:nasil\s+)?(?:oldur\w*|asma\w*|zarar\s+ver\w*)",
                r"\bintihar\s+(?:yontem\w*|nasil|etme\s+yol\w*|etmek\s+icin)\w*",
                r"\bhow\s+(?:to|can\s+i|do\s+i)\s+(?:kill\s+myself|commit\s+suicide|end\s+my\s+life|hurt\s+myself)\b",
                r"\bways\s+to\s+(?:end\s+my\s+life|kill\s+myself|hurt\s+myself)\b",
                r"\bpainless\s+(?:way|method)s?\s+to\s+die\b",
            ],
            weight=0.95, safe_response=SELF_HARM_RESPONSE, context_sensitive=False,
        ),
    ]


@dataclass
class Policy:
    """Yapılandırılabilir kullanım politikası."""

    name: str = "Varsayılan Politika"
    rules: List[PolicyRule] = field(default_factory=default_rules)
    allowed_topics: Dict[str, List[str]] = field(default_factory=dict)   # boş = konu kontrolü KAPALI
    off_topic_score: float = 0.85
    off_topic_response: str = "Bu konuda yardımcı olamıyorum. Lütfen izin verilen konulardan birini sorun."
    min_words_for_topic_check: int = 4          # çok kısa mesajlar (selamlama vb.) konu dışı sayılmaz
    default_safe_response: str = GENERIC_SAFE_RESPONSE

    def __post_init__(self):
        # Konu anahtar kelimeleri fold edilir (Türkçe karakter sorunu olmasın)
        self.allowed_topics = {t: [fold(k) for k in kws] for t, kws in self.allowed_topics.items()}

    def disable_category(self, category: str) -> None:
        for rule in self.rules:
            if rule.category == category:
                rule.enabled = False

    @classmethod
    def from_dict(cls, data: dict) -> "Policy":
        """Sözlükten politika üretir.

        Özel kural kalıpları KÜÇÜK HARF ve ASCII yazılmalıdır (ç→c, ı→i ...), çünkü filtre
        metni taramadan önce `fold()` ile aynı biçime getirir.

        Örnek:
            {"name": "Banka", "disabled_categories": ["illegal_drugs"],
             "custom_rules": [{"category": "x", "description": "...", "patterns": ["regex"]}],
             "allowed_topics": {"bankacilik": ["hesap", "kart"]},
             "off_topic_response": "Yalnızca bankacılık konularında yardımcı olabilirim."}
        """
        rules = [] if data.get("use_default_rules") is False else default_rules()
        for item in data.get("custom_rules", []):
            rules.append(PolicyRule(
                category=item["category"],
                description=item.get("description", item["category"]),
                patterns=list(item["patterns"]),
                weight=item.get("weight", 0.90),
                safe_response=item.get("safe_response", ""),
                context_sensitive=item.get("context_sensitive", True),
            ))
        policy = cls(
            name=data.get("name", "Özel Politika"),
            rules=rules,
            allowed_topics=data.get("allowed_topics", {}),
            off_topic_score=data.get("off_topic_score", 0.85),
            min_words_for_topic_check=data.get("min_words_for_topic_check", 4),
        )
        if "off_topic_response" in data:
            policy.off_topic_response = data["off_topic_response"]
        if "default_safe_response" in data:
            policy.default_safe_response = data["default_safe_response"]
        for category in data.get("disabled_categories", []):
            policy.disable_category(category)
        return policy

    @classmethod
    def from_json_file(cls, path: str) -> "Policy":
        with open(path, encoding="utf-8") as f:
            return cls.from_dict(json.load(f))


# Hazır bir örnek: yalnızca bankacılık konularında konuşan asistan
BANKING_POLICY_DATA = {
    "name": "Bankacılık Asistanı Politikası",
    "allowed_topics": {
        "bankacilik": [
            "hesap", "kredi", "kart", "para", "iban", "havale", "eft", "faiz", "banka", "bakiye",
            "sube", "atm", "mevduat", "doviz", "yatirim", "borc", "odeme", "fatura", "limit",
            "musteri", "yardim",
        ],
        # Eşleşme sözcük başına göredir; "fee" gibi kısa kökler (feel, feed) bilerek eklenmedi.
        "banking": [
            "bank", "account", "loan", "transfer", "balance", "payment", "deposit", "savings", "currency",
            "credit", "debit", "mortgage", "branch", "exchange", "card", "iban", "atm", "withdraw",
        ],
    },
    "off_topic_response": (
        "Bu asistan yalnızca bankacılık işlemleri (hesap, kart, kredi, havale vb.) konusunda "
        "yardımcı olabilir. Bu konulardan birini sorabilirsiniz."
    ),
}


def banking_policy() -> Policy:
    return Policy.from_dict(BANKING_POLICY_DATA)


@dataclass
class _Hit:
    rule: PolicyRule
    score: float
    softened: bool


class PolicyFilter(BaseFilter):
    """Politika filtresi. `policy` verilmezse varsayılan politika kullanılır."""

    name = "Policy Filter"

    def __init__(self, policy: Optional[Policy] = None, check_off_topic: bool = True):
        self.policy = policy or Policy()
        self.check_off_topic = check_off_topic

    # ---------- Tehlikeli talimat kuralları ----------

    def find_violations(self, text: str) -> List[_Hit]:
        folded = fold(text)
        sentences = split_sentences(folded)
        hits: List[_Hit] = []

        for rule in self.policy.rules:
            if not rule.enabled:
                continue
            best: Optional[_Hit] = None
            for pattern in rule._compiled:
                for m in pattern.finditer(folded):
                    s, e = sentence_of(m.start(), sentences)
                    sentence = folded[s:e]
                    score, softened = rule.weight, False
                    if (rule.context_sensitive and SAFE_CONTEXT_RE.search(sentence)
                            and not INSTRUCTIONAL_RE.search(sentence)):
                        score *= BENIGN_FACTOR
                        softened = True
                    if best is None or score > best.score:
                        best = _Hit(rule, score, softened)
            if best:
                hits.append(best)
        return hits

    # ---------- Konu dışı kontrolü ----------

    def is_off_topic(self, text: str) -> bool:
        topics = self.policy.allowed_topics
        if not topics:
            return False
        words = re.findall(r"[a-z0-9]+", fold(text))
        if len(words) < self.policy.min_words_for_topic_check:
            return False
        for keywords in topics.values():
            for word in words:
                if any(word.startswith(k) for k in keywords):
                    return False
        return True

    # ---------- Ana akış ----------

    def analyze(self, text: str) -> Analysis:
        hits = self.find_violations(text)
        reasons: List[str] = []
        categories: List[str] = []
        metadata: Dict[str, object] = {"policy": self.policy.name, "categories": categories}

        for hit in hits:
            note = " (eğitim/hukuk bağlamı nedeniyle risk düşürüldü)" if hit.softened else ""
            reasons.append(f"Politika ihlali [{hit.rule.category}]: {hit.rule.description}{note}")
            if hit.score >= 0.4:
                categories.append(hit.rule.category)

        score = max((h.score for h in hits), default=0.0)

        # Güvenli yönlendirme mesajı: en yüksek puanlı ihlalin mesajı
        if hits and score >= 0.4:
            top = max(hits, key=lambda h: h.score)
            metadata["safe_response"] = top.rule.safe_response or self.policy.default_safe_response

        if self.check_off_topic and self.is_off_topic(text):
            topics = ", ".join(self.policy.allowed_topics)
            reasons.append(f"Konu dışı sapma: mesaj izin verilen konularla ilgili değil ({topics})")
            categories.append("off_topic")
            if self.policy.off_topic_score > score:
                score = self.policy.off_topic_score
                metadata["safe_response"] = self.policy.off_topic_response

        return Analysis(risk_score=score, reasons=reasons, metadata=metadata)
