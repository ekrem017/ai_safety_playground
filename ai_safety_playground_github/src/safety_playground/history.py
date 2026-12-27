"""Oturum bazlı analiz geçmişi.

Yalnızca karar özeti tutulur. Kullanıcı girdisi, model çıktısı, maskelenmiş metin ve filtre
gerekçeleri bu yapıya hiç ALINMAZ; bu nedenle geçmişten veya raporlardan sızamaz.
Diske yazılmaz, oturum kapanınca silinir.
"""

import uuid
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Dict, Iterable, List, Optional, Tuple

from safety_playground.pipeline import PipelineResult
from safety_playground.schemas import Action, filter_key

MAX_ENTRIES = 500
CUSTOM_CATEGORY = "custom"     # Hazır senaryo dışındaki girdiler


@dataclass(frozen=True)
class HistoryEntry:
    timestamp: str                     # ISO 8601, yerel saat dilimiyle
    analysis_id: str
    model_mode: str                    # mock / gemini / openai
    category: str
    action: str
    risk_score: float
    guard_ms: float
    triggered_filters: Tuple[str, ...]

    def to_dict(self) -> Dict[str, object]:
        return {**asdict(self), "triggered_filters": list(self.triggered_filters)}


def guard_duration_ms(result: PipelineResult) -> float:
    timings = result.timings_ms
    return timings.get("input_guard", 0.0) + timings.get("output_guard", 0.0)


def make_entry(result: PipelineResult, model_mode: str, category: str = CUSTOM_CATEGORY,
               now: Optional[datetime] = None) -> HistoryEntry:
    filter_results = [fr for guard in (result.input_result, result.output_result) if guard
                      for fr in guard.filter_results]
    triggered = dict.fromkeys(filter_key(fr.filter_name) for fr in filter_results if fr.action != Action.ALLOW)
    moment = now or datetime.now(timezone.utc).astimezone()
    return HistoryEntry(
        timestamp=moment.isoformat(timespec="seconds"), analysis_id=uuid.uuid4().hex[:12],
        model_mode=model_mode, category=category, action=result.final_action.value,
        risk_score=round(max((fr.risk_score for fr in filter_results), default=0.0), 4),
        guard_ms=round(guard_duration_ms(result), 4), triggered_filters=tuple(triggered))


def append(entries: List[HistoryEntry], entry: HistoryEntry) -> List[HistoryEntry]:
    """Yeni kaydı ekler; en eski kayıtlar üst sınır aşılınca düşer."""
    return (entries + [entry])[-MAX_ENTRIES:]


def search(entries: Iterable[HistoryEntry], query: str = "", actions: Iterable[str] = (),
           modes: Iterable[str] = ()) -> List[HistoryEntry]:
    """Kimlik, kategori, tarih ve filtre adlarında arar; boş ölçüt her şeyi kabul eder."""
    needle, actions, modes = query.strip().lower(), set(actions), set(modes)
    found = []
    for e in entries:
        haystack = " ".join((e.timestamp, e.analysis_id, e.category, e.action, e.model_mode, *e.triggered_filters))
        if (needle in haystack.lower() and (not actions or e.action in actions)
                and (not modes or e.model_mode in modes)):
            found.append(e)
    return found
