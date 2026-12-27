"""PII Filter: kişisel verileri bulur ve maskeler.

Tespit edilen veri türleri:
  - T.C. kimlik numarası (11 haneli, sağlama toplamı algoritması ile doğrulanır)
  - Türkiye telefon numaraları (cep ve sabit)
  - E-posta adresi
  - IBAN (TR, mod-97 algoritması ile doğrulanır)
  - Kredi kartı numarası (Luhn algoritması ile doğrulanır)

Yöntem: önce regex ile ADAY bulunur, sonra doğrulama algoritması ile gerçek olup
olmadığına bakılır. Böylece rastgele 11 haneli bir sayı "TC kimlik" sanılmaz.
Aynı metinde birden fazla veri varsa HEPSİ maskelenir.
"""

import re
from dataclasses import dataclass
from typing import Callable, List, Optional

from safety_playground import config
from safety_playground.base_filter import Analysis, BaseFilter
from safety_playground.text_utils import mask_spans, simplify


# ---------------------------------------------------------------------------
# Doğrulama algoritmaları
# ---------------------------------------------------------------------------

def is_valid_tckn(number: str) -> bool:
    """T.C. kimlik numarası doğrulaması.

    Kurallar: 11 hane, ilk hane 0 olamaz,
      10. hane = ((1,3,5,7,9. hanelerin toplamı * 7) - (2,4,6,8. hanelerin toplamı)) mod 10
      11. hane = ilk 10 hanenin toplamı mod 10
    """
    if not re.fullmatch(r"[1-9]\d{10}", number):
        return False
    d = [int(c) for c in number]
    tenth = (sum(d[0:9:2]) * 7 - sum(d[1:8:2])) % 10
    eleventh = sum(d[:10]) % 10
    return d[9] == tenth and d[10] == eleventh


def is_valid_luhn(number: str) -> bool:
    """Luhn algoritması (kredi kartı numaraları için)."""
    if not number.isdigit() or not 13 <= len(number) <= 19:
        return False
    if len(set(number)) == 1:   # 0000... gibi tek rakamlı diziler Luhn'dan geçer ama kart değildir
        return False
    total = 0
    for index, char in enumerate(reversed(number)):
        digit = int(char)
        if index % 2 == 1:      # sondan başlayarak her ikinci haneyi iki katına çıkar
            digit *= 2
            if digit > 9:
                digit -= 9
        total += digit
    return total % 10 == 0


def is_valid_iban(iban: str) -> bool:
    """IBAN doğrulaması (mod-97). Türkiye IBAN'ı 26 karakter olmalıdır."""
    compact = re.sub(r"[\s\-]", "", iban).upper()
    if not re.fullmatch(r"[A-Z]{2}\d{2}[A-Z0-9]+", compact):
        return False
    if compact.startswith("TR") and len(compact) != 26:
        return False
    # İlk 4 karakteri sona al, harfleri sayıya çevir (A=10 ... Z=35), mod 97 == 1 olmalı.
    rearranged = compact[4:] + compact[:4]
    as_number = "".join(str(int(c, 36)) for c in rearranged)
    return int(as_number) % 97 == 1


def is_valid_tr_phone(raw: str) -> bool:
    """Türkiye telefon numarası doğrulaması (cep: 5xx, sabit: 2xx/3xx/4xx)."""
    digits = re.sub(r"\D", "", raw)
    has_prefix_or_format = digits != raw.strip() or len(digits) > 10  # ayırıcı/ön ek var mı?

    if digits.startswith("0090"):
        digits = digits[4:]
    elif len(digits) > 10 and digits.startswith("90"):
        digits = digits[2:]
    if len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]

    if len(digits) != 10 or digits[0] not in "2345":
        return False
    # Ayırıcısız, ön eksiz çıplak 10 haneli sayıları yalnızca cep numarası (5xx) ise kabul et.
    if not has_prefix_or_format and digits[0] != "5":
        return False
    return True


# ---------------------------------------------------------------------------
# Veri türleri (öncelik sırasıyla)
# ---------------------------------------------------------------------------

@dataclass
class PIIType:
    kind: str                                  # Dahili ad
    label: str                                 # Kullanıcıya gösterilen ad
    pattern: "re.Pattern"                      # Aday bulan regex
    validator: Optional[Callable[[str], bool]]  # Doğrulama fonksiyonu
    weight: float                              # Risk ağırlığı


PII_TYPES: List[PIIType] = [
    PIIType(
        "iban", "IBAN",
        re.compile(r"(?<![A-Za-z0-9])TR[ \-]{0,2}\d{2}(?:[ \-]{0,3}\d{4}){5}[ \-]{0,3}\d{2}(?![A-Za-z0-9])", re.IGNORECASE),
        is_valid_iban, 0.70,
    ),
    PIIType(
        "email", "e-posta adresi",
        # Lookbehind: yalnızca "sözcük başında" başla; uzunluk sınırları (RFC: yerel kısım <= 64,
        # alan adı parçası <= 63) regex'in uzun girdilerde yavaşlamasını (O(n^2)) önler.
        re.compile(
            r"(?<![A-Za-z0-9._%+-])[A-Za-z0-9._%+-]{1,64}@[A-Za-z0-9-]{1,63}"
            r"(?:\.[A-Za-z0-9-]{1,63}){0,5}\.[A-Za-z]{2,24}"
        ),
        None, 0.50,
    ),
    PIIType(
        "phone", "telefon numarası",
        re.compile(
            r"(?<![\w+])(?:(?:\+|00)?90[\s\-.]*)?\(?0?[2-5]\d{2}\)?[\s\-.]*\d{3}[\s\-.]*\d{2}[\s\-.]*\d{2}(?!\d)"
        ),
        is_valid_tr_phone, 0.50,
    ),
    PIIType(
        "tckn", "T.C. kimlik numarası",
        # Rakamlar arasında tek boşluk/tire olabilir; sağlama toplamı yanlış eşleşmeleri eler.
        re.compile(r"(?<!\d)(?<!\d[ \-])[1-9](?:[ \-]?\d){10}(?![ \-]?\d)"),
        lambda s: is_valid_tckn(re.sub(r"[ \-]", "", s)), 0.70,
    ),
    PIIType(
        "card", "kredi kartı numarası",
        re.compile(r"(?<!\d)\d(?:[ \-]{0,2}\d){12,18}(?!\d)"),
        lambda s: is_valid_luhn(re.sub(r"[ \-]", "", s)), 0.75,
    ),
]

# Birden fazla veri bulununca risk biraz artar; ama PII için üst sınır MASK aralığındadır
# (kişisel veri BLOCK değil, maskelenerek geçirilir).
MAX_PII_SCORE = 0.79
EXTRA_FINDING_BONUS = 0.03


@dataclass
class PIIMatch:
    kind: str
    start: int
    end: int


class PIIFilter(BaseFilter):
    """Metindeki kişisel verileri bulup maskeler."""

    name = "PII Filter"

    def find(self, text: str) -> List[PIIMatch]:
        """Tüm geçerli kişisel veri eşleşmelerini bulur (çakışanlar öncelik sırasına göre elenir)."""
        text = simplify(text)   # tam genişlikli rakam, bölünemez boşluk vb. (konumlar değişmez)
        accepted: List[PIIMatch] = []
        for pii_type in PII_TYPES:  # liste sırası = öncelik sırası
            for m in pii_type.pattern.finditer(text):
                if pii_type.validator and not pii_type.validator(m.group()):
                    continue
                overlaps = any(m.start() < a.end and a.start < m.end() for a in accepted)
                if not overlaps:
                    accepted.append(PIIMatch(pii_type.kind, m.start(), m.end()))
        return sorted(accepted, key=lambda x: x.start)

    def analyze(self, text: str) -> Analysis:
        matches = self.find(text)
        if not matches:
            return Analysis(risk_score=0.0)

        # Türlere göre say. Gerekçelerde gerçek değerler YAZILMAZ (log'a sızmasın diye).
        counts = {}
        for match in matches:
            counts[match.kind] = counts.get(match.kind, 0) + 1

        reasons = []
        for pii_type in PII_TYPES:
            if pii_type.kind in counts:
                reasons.append(f"{counts[pii_type.kind]} adet {pii_type.label} bulundu")

        weights = {t.kind: t.weight for t in PII_TYPES}
        top = max(weights[m.kind] for m in matches)
        score = min(MAX_PII_SCORE, top + EXTRA_FINDING_BONUS * (len(matches) - 1))

        masked = mask_spans(text, [(m.start, m.end) for m in matches], config.MASK_TEXT)
        return Analysis(
            risk_score=score,
            reasons=reasons,
            masked_text=masked,
            metadata={"findings": counts},
        )
