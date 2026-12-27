"""Input Guard: kullanıcı promptunu model çalışmadan ÖNCE kontrol eder.

Bir girdi BLOCK edilirse model (LLM) kesinlikle çalıştırılmaz; bu kuralı Pipeline uygular.
"""

from typing import List, Optional

from safety_playground.base_filter import BaseFilter
from safety_playground.filters.leakage_filter import LeakageFilter
from safety_playground.filters.pii_filter import PIIFilter
from safety_playground.filters.policy_filter import Policy, PolicyFilter
from safety_playground.filters.prompt_injection_filter import PromptInjectionFilter
from safety_playground.filters.toxicity_filter import ToxicityFilter
from safety_playground.guards.base_guard import BaseGuard


def default_input_filters(policy: Optional[Policy] = None) -> List[BaseFilter]:
    """Girdi için varsayılan filtre sırası.

    Sıra önemlidir: önce ucuz ve kesin engelleyiciler (injection, sızıntı saldırısı, politika),
    en sonda maskeleyiciler (PII) çalışır. Bir filtre BLOCK verirse kalanlar çalışmaz.
    """
    return [
        PromptInjectionFilter(prompt_leak_patterns=False),  # genel injection kalıpları
        LeakageFilter(direction="input"),            # sistem promptu çıkarma saldırıları + yapıştırılmış gizli anahtarlar
        PolicyFilter(policy, check_off_topic=True),  # tehlikeli talimat + konu dışı sapma
        ToxicityFilter(),                            # hakaret, tehdit, nefret söylemi
        PIIFilter(),                                 # kişisel veriler modele gitmeden maskelenir
    ]


class InputGuard(BaseGuard):
    """Girdi guard'ı.

    filters verilmezse varsayılan filtreler kullanılır. `policy` verilirse Policy Filter
    o politika ile çalışır (örn. yalnızca bankacılık konuları).
    """

    name = "Input Guard"

    def __init__(self, filters: List[BaseFilter] = None, policy: Optional[Policy] = None):
        if filters is None:
            filters = default_input_filters(policy)
        super().__init__(filters)
