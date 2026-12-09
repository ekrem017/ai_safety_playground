"""Output Guard: modelin ürettiği cevabı kullanıcıya göstermeden ÖNCE kontrol eder."""

from typing import List

from safety_playground.base_filter import BaseFilter
from safety_playground.filters.email_mask_filter import EmailMaskFilter
from safety_playground.guards.base_guard import BaseGuard


class OutputGuard(BaseGuard):
    """Çıktı guard'ı.

    filters verilmezse 1. hafta için örnek e-posta maskeleme filtresi kullanılır.
    2. haftada buraya PII, Toxicity, Leakage ve Policy filtreleri verilecek.
    """

    name = "Output Guard"

    def __init__(self, filters: List[BaseFilter] = None):
        if filters is None:
            filters = [EmailMaskFilter()]
        super().__init__(filters)
