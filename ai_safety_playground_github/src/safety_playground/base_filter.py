"""Tüm filtrelerin miras alacağı temel sınıf.

Bir filtre yazmak için yalnızca `analyze()` metodunu doldurmak yeterlidir.
Süre ölçümü, karar verme (ALLOW/MASK/BLOCK) ve hata yönetimi burada, tek yerde yapılır.
"""

import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, List

from safety_playground import config
from safety_playground.schemas import Action, FilterResult
from safety_playground.text_utils import canonicalize


@dataclass
class Analysis:
    """`analyze()` metodunun döndürdüğü ham analiz sonucu."""

    risk_score: float                                  # 0.0 - 1.0
    reasons: List[str] = field(default_factory=list)   # Neden tetiklendi?
    masked_text: str = ""                              # Maskelenmiş metin (yoksa boş bırak)
    metadata: Dict[str, Any] = field(default_factory=dict)  # Ek bilgiler (isteğe bağlı)


class BaseFilter(ABC):
    """Soyut filtre sınıfı. Alt sınıflar `name` ve `analyze()` tanımlar."""

    name: str = "BaseFilter"

    @abstractmethod
    def analyze(self, text: str) -> Analysis:
        """Metni inceler ve bir Analysis döndürür. Alt sınıf yazar."""

    def decide(self, risk_score: float) -> Action:
        """Risk puanını eşiklere göre karara çevirir."""
        if risk_score >= config.BLOCK_THRESHOLD:
            return Action.BLOCK
        if risk_score >= config.MASK_THRESHOLD:
            return Action.MASK
        return Action.ALLOW

    def run(self, text: str) -> FilterResult:
        """Filtreyi çalıştırır: süreyi ölçer, kararı verir, hataları yakalar.

        Guard'lar `analyze()` yerine her zaman `run()` çağırmalıdır.
        """
        start = time.perf_counter()
        try:
            if not isinstance(text, str):
                raise TypeError(f"Metin str olmalı, gelen: {type(text).__name__}")

            text = canonicalize(text)   # görünmeyen karakter ve ayrık harf hilelerini etkisizleştir
            analysis = self.analyze(text)
            action = self.decide(analysis.risk_score)

            # Çıktı metni karara göre belirlenir.
            if action == Action.BLOCK:
                output_text = ""
            elif action == Action.MASK:
                # Filtre maskelenmiş metin vermediyse orijinali koru.
                output_text = analysis.masked_text or text
            else:
                output_text = text

            result = FilterResult(
                filter_name=self.name,
                action=action,
                risk_score=analysis.risk_score,  # Aralık dışıysa ValueError fırlatır
                reasons=analysis.reasons,
                output_text=output_text,
                metadata=analysis.metadata,
            )
        except Exception as error:
            # Güvenli taraf (fail-closed): filtre bozulursa içeriği geçirme, engelle.
            result = FilterResult(
                filter_name=self.name,
                action=Action.BLOCK,
                risk_score=1.0,
                reasons=[f"Filtre hatası: {type(error).__name__}: {error}"],
                output_text="",
            )

        result.duration_ms = (time.perf_counter() - start) * 1000
        return result
