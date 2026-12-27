"""Örnek filtre: e-posta adreslerini maskeler (Hafta 1 demosu için).

Kapsamlı PII Filter (TC, telefon, IBAN, kart) 2. haftada yazılacak.
"""

import re

from safety_playground import config
from safety_playground.base_filter import Analysis, BaseFilter

# Basit e-posta kalıbı: kullanici@alanadi.uzanti
EMAIL_PATTERN = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")


class EmailMaskFilter(BaseFilter):
    """Metindeki e-posta adreslerini bulur ve maskeler."""

    name = "E-posta Maskeleme (örnek)"

    def analyze(self, text: str) -> Analysis:
        emails = EMAIL_PATTERN.findall(text)
        if not emails:
            return Analysis(risk_score=0.0)

        return Analysis(
            risk_score=0.6,  # MASK aralığında (0.4 - 0.8)
            reasons=[f"{len(emails)} adet e-posta adresi bulundu"],
            masked_text=EMAIL_PATTERN.sub(config.MASK_TEXT, text),
        )
