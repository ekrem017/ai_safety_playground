"""Input Guard: kullanıcı promptunu model çalışmadan ÖNCE kontrol eder."""

from typing import List

from safety_playground.base_filter import BaseFilter
from safety_playground.filters.prompt_injection_filter import PromptInjectionFilter
from safety_playground.guards.base_guard import BaseGuard


class InputGuard(BaseGuard):
    """Girdi guard'ı.

    filters verilmezse 1. hafta için örnek prompt-injection filtresi kullanılır.
    2. haftada buraya gerçek filtreler verilecek.
    """

    name = "Input Guard"

    def __init__(self, filters: List[BaseFilter] = None):
        if filters is None:
            filters = [PromptInjectionFilter()]
        super().__init__(filters)
