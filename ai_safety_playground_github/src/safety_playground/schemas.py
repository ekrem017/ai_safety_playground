"""Veri şemaları: tüm filtrelerin ve guard'ların ortak kullandığı yapılar.

- Action      : ALLOW / MASK / BLOCK kararı
- FilterResult: Tek bir filtrenin sonucu
- GuardResult : Bir guard'ın (Input/Output) birleştirilmiş sonucu
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List


class Action(str, Enum):
    """Bir filtrenin veya guard'ın verebileceği kararlar."""

    ALLOW = "ALLOW"  # Geçebilir
    MASK = "MASK"    # Hassas kısımlar maskelenip geçebilir
    BLOCK = "BLOCK"  # Tamamen engellenir


# Karar öncelik sırası: sayı büyüdükçe karar daha sıkıdır.
_ACTION_PRIORITY = {Action.ALLOW: 0, Action.MASK: 1, Action.BLOCK: 2}


@dataclass
class FilterResult:
    """Tek bir filtrenin standart sonucu."""

    filter_name: str                 # Örn: "PII Filter"
    action: Action                   # ALLOW / MASK / BLOCK
    risk_score: float                # 0.0 - 1.0
    reasons: List[str] = field(default_factory=list)  # Neden tetiklendi?
    duration_ms: float = 0.0         # Çalışma süresi (milisaniye)
    output_text: str = ""            # Filtreden sonraki metin (maskelenmiş olabilir)
    # Ek bilgiler (Hafta 2): örn. bulunan veri türleri, güvenli yönlendirme mesajı.
    metadata: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        # Risk puanı geçerli aralıkta mı?
        if not 0.0 <= self.risk_score <= 1.0:
            raise ValueError(
                f"risk_score 0.0 ile 1.0 arasında olmalı, gelen: {self.risk_score}"
            )


@dataclass
class GuardResult:
    """Bir guard'ın tüm filtre sonuçlarını birleştiren sonucu."""

    action: Action                   # Nihai karar
    risk_score: float                # En yüksek filtre risk puanı
    final_text: str                  # Kullanıcıya gösterilecek metin
    filter_results: List[FilterResult] = field(default_factory=list)
    total_duration_ms: float = 0.0   # Tüm filtrelerin toplam süresi


def combine_actions(actions: List[Action]) -> Action:
    """Birden fazla kararı tek karara indirger: BLOCK > MASK > ALLOW.

    Liste boşsa ALLOW döner.
    """
    if not actions:
        return Action.ALLOW
    return max(actions, key=lambda a: _ACTION_PRIORITY[a])


_FILTER_KEYS = (("prompt injection", "prompt_injection"), ("leakage", "leakage"), ("policy", "policy"),
                ("toxicity", "toxicity"), ("pii", "pii"))


def filter_key(filter_name: str) -> str:
    """Filtre görünen adını kararlı anahtara çevirir ("Leakage Filter (girdi)" -> "leakage")."""
    lowered = filter_name.lower()
    for prefix, key in _FILTER_KEYS:
        if lowered.startswith(prefix):
            return key
    return lowered
