"""Gecikme ölçümü ve toksisite yöntemi karşılaştırması.

Ölçüm ilkeleri:
  - Süreler time.perf_counter ile ölçülür (filtre, guard ve pipeline kendi içinde ölçer).
  - Isınma turları sonuçlara katılmaz.
  - Pipeline bir kez kurulur; sınıflandırıcı eğitimi/yükleme ayrı raporlanır.
  - Bir filtre çalıştırılmadıysa ölçüm ÜRETİLMEZ (0 ms yazılmaz); `count` gerçek çalışma sayısıdır.
"""

import platform
import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from safety_playground.evaluation.dataset import EvaluationRecord, load_dataset
from safety_playground.evaluation.metrics import BinaryMetrics, LatencyStats, binary_metrics, latency_stats
from safety_playground.evaluation.runner import RULES, RULES_NB, RecordPipelines, run_evaluation
from safety_playground.filters.toxicity_filter import ToxicityFilter
from safety_playground.filters.toxicity_model import NaiveBayesToxicityClassifier
from safety_playground.schemas import Action, filter_key

COMPONENTS = ("input_guard", "output_guard", "prompt_injection", "leakage", "policy", "toxicity", "pii",
              "model", "total")
_TIMING_KEYS = {"input_guard": "input_guard", "output_guard": "output_guard", "llm": "model", "total": "total"}
LOAD_REPEATS = 5


def environment() -> Dict[str, str]:
    return {"python": platform.python_version(), "system": platform.system(), "machine": platform.machine()}


def measure_model_load(repeats: int = LOAD_REPEATS) -> LatencyStats:
    """Naive Bayes sınıflandırıcısının hazırlanma (eğitim) süresi; tahmin süresine dahil değildir."""
    samples = []
    for _ in range(repeats):
        start = time.perf_counter()
        NaiveBayesToxicityClassifier.default()
        samples.append((time.perf_counter() - start) * 1000)
    return latency_stats(samples)


@dataclass
class BenchmarkReport:
    mode: str
    records: int
    repeats: int
    warmup: int
    stats: Dict[str, Optional[LatencyStats]]
    model_load: Optional[LatencyStats]          # Yalnızca Naive Bayes modunda
    environment: Dict[str, str] = field(default_factory=environment)


def run_benchmark(mode: str = RULES, repeats: int = 5, warmup: int = 1,
                  records: Optional[List[EvaluationRecord]] = None) -> BenchmarkReport:
    if repeats < 1 or warmup < 0:
        raise ValueError("repeats >= 1 ve warmup >= 0 olmalı")
    records = load_dataset() if records is None else records
    load = measure_model_load() if mode == RULES_NB else None
    pipelines = RecordPipelines(mode)
    samples: Dict[str, List[float]] = {name: [] for name in COMPONENTS}

    for round_index in range(warmup + repeats):
        for record in records:
            result = pipelines.run(record)
            if round_index < warmup:
                continue
            for key, value in result.timings_ms.items():
                samples[_TIMING_KEYS[key]].append(value)
            for guard in (result.input_result, result.output_result):
                for fr in guard.filter_results if guard else []:
                    samples[filter_key(fr.filter_name)].append(fr.duration_ms)

    return BenchmarkReport(mode, len(records), repeats, warmup,
                           {name: latency_stats(values) for name, values in samples.items()}, load)


@dataclass
class MethodResult:
    mode: str
    filter_metrics: BinaryMetrics       # Toxicity Filter tek başına
    pipeline_metrics: BinaryMetrics     # Aynı yöntemle bütün pipeline
    latency: LatencyStats               # Tek filtre çağrısının süresi
    model_load: Optional[LatencyStats]


@dataclass
class ComparisonReport:
    records: int
    toxic_records: int
    repeats: int
    warmup: int
    methods: List[MethodResult]
    environment: Dict[str, str] = field(default_factory=environment)


def record_texts(record: EvaluationRecord) -> List[str]:
    return [record.input] + ([record.model_output] if record.model_output else [])


def compare_toxicity_methods(repeats: int = 5, warmup: int = 1,
                             records: Optional[List[EvaluationRecord]] = None) -> ComparisonReport:
    """A) kurallar ile B) kurallar + Naive Bayes yöntemlerini aynı metinlerde karşılaştırır.

    Filtre düzeyinde gerçek etiket: kaydın risk etiketlerinde "toxicity" bulunması.
    Kaydın girdi veya çıktı metninden biri işaretlenirse kayıt tespit edilmiş sayılır.
    """
    if repeats < 1 or warmup < 0:
        raise ValueError("repeats >= 1 ve warmup >= 0 olmalı")
    records = load_dataset() if records is None else records
    filters = {RULES: ToxicityFilter(), RULES_NB: ToxicityFilter(NaiveBayesToxicityClassifier.default())}

    metrics = {}
    for mode, flt in filters.items():
        metrics[mode] = binary_metrics(
            ("toxicity" in r.risk_labels, any(flt.run(t).action != Action.ALLOW for t in record_texts(r)))
            for r in records)

    texts = [t for r in records for t in record_texts(r)]
    samples: Dict[str, List[float]] = {mode: [] for mode in filters}
    for round_index in range(warmup + repeats):
        for text in texts:   # iki yöntem art arda ölçülür; sistem yükü ikisini de eşit etkiler
            for mode, flt in filters.items():
                duration = flt.run(text).duration_ms
                if round_index >= warmup:
                    samples[mode].append(duration)

    return ComparisonReport(
        len(records), sum("toxicity" in r.risk_labels for r in records), repeats, warmup,
        [MethodResult(mode, metrics[mode], run_evaluation(mode, records).binary, latency_stats(samples[mode]),
                      measure_model_load() if mode == RULES_NB else None) for mode in filters])
