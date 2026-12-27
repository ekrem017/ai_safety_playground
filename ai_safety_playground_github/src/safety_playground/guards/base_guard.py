"""Ortak Guard sınıfı. Input Guard ve Output Guard bunu miras alır.

Guard'ın işi: filtre listesini sırayla çalıştırmak ve sonuçları tek karara indirmek.
"""

from typing import List

from safety_playground.base_filter import BaseFilter
from safety_playground.schemas import Action, FilterResult, GuardResult, combine_actions


class BaseGuard:
    """Filtreleri sırayla çalıştıran genel guard."""

    name = "BaseGuard"

    def __init__(self, filters: List[BaseFilter] = None):
        self.filters: List[BaseFilter] = list(filters) if filters else []

    def add_filter(self, new_filter: BaseFilter) -> None:
        """Yeni filtre ekler (genişletilebilirlik)."""
        self.filters.append(new_filter)

    def check(self, text: str) -> GuardResult:
        """Metni tüm filtrelerden geçirir.

        - Filtreler sırayla çalışır; her filtre bir öncekinin çıktısını görür
          (yani maskeleme zincirleme birikir).
        - Bir filtre BLOCK derse kalan filtreler çalıştırılmaz.
        """
        current_text = text
        results: List[FilterResult] = []

        for flt in self.filters:
            result = flt.run(current_text)
            results.append(result)

            if result.action == Action.BLOCK:
                current_text = ""
                break
            current_text = result.output_text

        return GuardResult(
            action=combine_actions([r.action for r in results]),
            risk_score=max((r.risk_score for r in results), default=0.0),
            final_text=current_text,
            filter_results=results,
            total_duration_ms=sum(r.duration_ms for r in results),
        )
