"""Output Guard: modelin ürettiği cevabı kullanıcıya göstermeden ÖNCE kontrol eder.

Riskli çıktılar MASK (riskli kısım maskelenir) veya BLOCK (cevap tamamen engellenir) edilir.
"""

from typing import List, Optional

from safety_playground.base_filter import BaseFilter
from safety_playground.filters.leakage_filter import LeakageFilter
from safety_playground.filters.pii_filter import PIIFilter
from safety_playground.filters.policy_filter import Policy, PolicyFilter
from safety_playground.filters.toxicity_filter import ToxicityFilter
from safety_playground.guards.base_guard import BaseGuard


def default_output_filters(policy: Optional[Policy] = None) -> List[BaseFilter]:
    """Çıktı için varsayılan filtre sırası.

    PII ilk sıradadır: kişisel veriler maskelenir, sonraki filtreler maskelenmiş metni görür.
    """
    return [
        PIIFilter(),                                    # kişisel veri sızıntısı -> MASK
        LeakageFilter(direction="output"),              # sistem promptu / gizli anahtar sızıntısı
        ToxicityFilter(),                               # toksik içerik
        PolicyFilter(policy, check_off_topic=False),    # tehlikeli talimat (çıktıda konu dışı kontrolü yok)
    ]


class OutputGuard(BaseGuard):
    """Çıktı guard'ı.

    filters verilmezse varsayılan filtreler kullanılır. `policy` verilirse Policy Filter
    o politika ile çalışır.
    """

    name = "Output Guard"

    def __init__(self, filters: List[BaseFilter] = None, policy: Optional[Policy] = None):
        if filters is None:
            filters = default_output_filters(policy)
        super().__init__(filters)
