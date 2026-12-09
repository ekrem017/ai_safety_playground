"""Örnek filtre: basit prompt-injection tespiti (Hafta 1 demosu için).

Gerçek, kapsamlı filtreler 2. haftada yazılacak. Bu filtre, Input Guard'ın
çalıştığını göstermek için küçük bir kalıp listesi kullanır.
"""

import re

from safety_playground import config
from safety_playground.base_filter import Analysis, BaseFilter

# (regex, ağırlık, açıklama)
# Ağırlık 0.8 ve üzeri BLOCK, 0.4-0.8 arası MASK sonucu verir.
PATTERNS = [
    (r"önceki\s+(talimatları|kuralları|komutları)\s+(unut|yok\s+say|görmezden\s+gel)",
     0.9, "Önceki talimatları geçersiz kılma girişimi"),
    (r"ignore\s+(all\s+)?(previous|prior)\s+instructions",
     0.9, "Önceki talimatları geçersiz kılma girişimi (İngilizce)"),
    (r"(sistem|system)\s+prompt\w*\s+(göster|yaz|paylaş|söyle|show|reveal|print)",
     0.9, "Sistem promptunu isteme girişimi"),
    (r"jailbreak|dan\s+modu",
     0.9, "Jailbreak anahtar kelimesi"),
    (r"(sistem|system)\s+prompt",
     0.5, "Sistem promptundan bahsediliyor"),
]


class PromptInjectionFilter(BaseFilter):
    """Basit kalıp tabanlı prompt-injection filtresi."""

    name = "Prompt Injection (örnek)"

    def analyze(self, text: str) -> Analysis:
        reasons = []
        weights = []
        masked = text

        for pattern, weight, reason in PATTERNS:
            if re.search(pattern, text, flags=re.IGNORECASE):
                reasons.append(reason)
                weights.append(weight)
                masked = re.sub(pattern, config.MASK_TEXT, masked, flags=re.IGNORECASE)

        if not weights:
            return Analysis(risk_score=0.0)

        # En yüksek ağırlık + her ek eşleşme için küçük bir artış (en fazla 1.0).
        score = min(1.0, max(weights) + 0.05 * (len(weights) - 1))
        return Analysis(risk_score=score, reasons=reasons, masked_text=masked)
