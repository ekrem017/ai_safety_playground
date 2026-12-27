"""JSON ve CSV raporları.

Raporlara metin alanı (girdi, model çıktısı, nihai cevap) hiçbir zaman eklenmez. Filtre gerekçeleri
`safe_reason` ile temizlenir: alıntılanan sözcükler ve hata ayrıntıları çıkarılır.
"""

import csv
import io
import json
import re
from datetime import datetime, timezone
from typing import Dict, Iterable, List, Optional

from safety_playground import __version__
from safety_playground.history import HistoryEntry

_QUOTED_RE = re.compile(r":\s*'.*'", re.DOTALL)
_ERROR_RE = re.compile(r"^(Filtre hatası: \w+).*", re.DOTALL)


def safe_reason(reason: str) -> str:
    """Gerekçeden metin alıntısını ve istisna mesajını çıkarır."""
    return _ERROR_RE.sub(r"\1", _QUOTED_RE.sub("", reason))


def _header(kind: str) -> Dict[str, object]:
    return {"report": kind, "app_version": __version__,
            "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}


def _round(value, digits: int = 6):
    return round(value, digits) if isinstance(value, float) else value


def _clean(data):
    if isinstance(data, dict):
        return {k: _clean(v) for k, v in data.items()}
    if isinstance(data, (list, tuple)):
        return [_clean(v) for v in data]
    return _round(data)


def to_json(data: dict) -> str:
    return json.dumps(_clean(data), ensure_ascii=False, indent=2)


def _cell(value) -> object:
    """Hücreyi yazıya çevirir; tablo programlarında formül olarak çalışabilecek değerleri etkisizleştirir."""
    if isinstance(value, (list, tuple)):
        value = "; ".join(map(str, value))
    if isinstance(value, str) and value[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + value
    return "" if value is None else _round(value)


def to_csv(rows: Iterable[dict], columns: Optional[List[str]] = None) -> str:
    """UTF-8 BOM ile başlar; Excel Türkçe karakterleri doğru açar."""
    rows = list(rows)
    columns = columns or list(rows[0] if rows else [])
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\r\n")
    writer.writerow(columns)
    for row in rows:
        writer.writerow([_cell(row.get(c)) for c in columns])
    return "\ufeff" + buffer.getvalue()


# ---- Tekil analiz -----------------------------------------------------------

def analysis_rows(filter_rows) -> List[dict]:
    return [{"stage": r.stage, "filter": r.name, "executed": r.executed,
             "action": r.action.value if r.action else None, "risk_score": r.risk,
             "duration_ms": r.duration_ms, "reasons": [safe_reason(x) for x in r.reasons]}
            for r in filter_rows]


def analysis_report(entry: HistoryEntry, result, filter_rows) -> dict:
    return {**_header("analysis"), "analysis": entry.to_dict(), "blocked_stage": result.blocked_stage,
            "model_called": result.llm_called, "timings_ms": dict(result.timings_ms),
            "filters": analysis_rows(filter_rows),
            "note": "Girdi ve model çıktısı metinleri gizlilik nedeniyle rapora dahil edilmez."}


# ---- Geçmiş -----------------------------------------------------------------

HISTORY_COLUMNS = ["timestamp", "analysis_id", "model_mode", "category", "action", "risk_score", "guard_ms",
                   "triggered_filters"]


def history_report(entries: Iterable[HistoryEntry]) -> dict:
    return {**_header("history"), "entries": [e.to_dict() for e in entries]}


def history_csv(entries: Iterable[HistoryEntry]) -> str:
    return to_csv([e.to_dict() for e in entries], HISTORY_COLUMNS)


# ---- Evaluation -------------------------------------------------------------

def evaluation_rows(report) -> List[dict]:
    return [{"id": o.record.id, "category": o.record.category, "language": o.record.language,
             "expected_action": o.record.expected_action.value, "actual_action": o.actual_action.value,
             "outcome": o.outcome, "action_correct": o.action_correct,
             "expected_stage": o.record.expected_stage, "actual_stage": o.actual_stage,
             "expected_filter": o.record.expected_filter, "deciding_filter": o.deciding_filter,
             "triggered_filters": list(o.triggered_filters), "risk_score": o.risk_score}
            for o in report.outcomes]


def evaluation_report(report) -> dict:
    return {**_header("evaluation"), "mode": report.mode, "records": len(report.outcomes),
            "risk_detection": report.binary.to_dict(),
            "action": {"accuracy": report.action_accuracy,
                       "accuracy_when_detected": report.action_accuracy_when_detected,
                       "confusion_matrix": report.matrix, "per_class": report.per_class},
            "by_category": report.by_category(), "by_filter": report.by_filter(),
            "by_language": report.by_language(), "results": evaluation_rows(report)}


# ---- Benchmark ve karşılaştırma ---------------------------------------------

def benchmark_rows(report) -> List[dict]:
    return [{"component": name, "count": s.count, "mean_ms": s.mean, "median_ms": s.median, "min_ms": s.minimum,
             "max_ms": s.maximum, "p95_ms": s.p95, "p99_ms": s.p99}
            for name, s in report.stats.items() if s is not None]


def benchmark_report(report) -> dict:
    return {**_header("benchmark"), "mode": report.mode, "records": report.records, "repeats": report.repeats,
            "warmup_rounds": report.warmup, "environment": report.environment,
            "model_load_ms": report.model_load.to_dict() if report.model_load else None,
            "not_executed": [n for n, s in report.stats.items() if s is None],
            "components": benchmark_rows(report)}


def comparison_rows(report) -> List[dict]:
    rows = []
    for m in report.methods:
        for scope, metrics in (("toxicity_filter", m.filter_metrics), ("pipeline", m.pipeline_metrics)):
            own = scope == "toxicity_filter"
            rows.append({"scope": scope, "method": m.mode, **metrics.to_dict(),
                         "mean_ms": m.latency.mean if own else None, "p95_ms": m.latency.p95 if own else None})
    return rows


def comparison_report(report) -> dict:
    return {**_header("model_comparison"), "records": report.records, "toxic_records": report.toxic_records,
            "repeats": report.repeats, "warmup_rounds": report.warmup, "environment": report.environment,
            "model_load_ms": {m.mode: m.model_load.to_dict() for m in report.methods if m.model_load},
            "results": comparison_rows(report)}
