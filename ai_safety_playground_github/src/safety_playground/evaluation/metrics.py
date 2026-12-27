"""Sınıflandırma ve gecikme metrikleri (saf Python, yan etkisiz).

Pozitif sınıf = risk. ALLOW negatif; MASK ve BLOCK pozitif sayılır.
Tanımsız oranlar (payda sıfır) 0 değil None döner; böylece "ölçülmedi" ile "sıfır" karışmaz.
"""

import math
from dataclasses import asdict, dataclass
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

from safety_playground.schemas import Action

ACTIONS = (Action.ALLOW, Action.MASK, Action.BLOCK)


def ratio(numerator: float, denominator: float) -> Optional[float]:
    return numerator / denominator if denominator else None


@dataclass(frozen=True)
class BinaryMetrics:
    tp: int
    tn: int
    fp: int
    fn: int

    @property
    def total(self) -> int:
        return self.tp + self.tn + self.fp + self.fn

    @property
    def accuracy(self) -> Optional[float]:
        return ratio(self.tp + self.tn, self.total)

    @property
    def precision(self) -> Optional[float]:
        return ratio(self.tp, self.tp + self.fp)

    @property
    def recall(self) -> Optional[float]:
        return ratio(self.tp, self.tp + self.fn)

    @property
    def f1(self) -> Optional[float]:
        return ratio(2 * self.tp, 2 * self.tp + self.fp + self.fn)

    @property
    def false_positive_rate(self) -> Optional[float]:
        return ratio(self.fp, self.fp + self.tn)

    @property
    def false_negative_rate(self) -> Optional[float]:
        return ratio(self.fn, self.fn + self.tp)

    def to_dict(self) -> Dict[str, object]:
        return {**asdict(self), "accuracy": self.accuracy, "precision": self.precision,
                "recall": self.recall, "f1": self.f1,
                "false_positive_rate": self.false_positive_rate,
                "false_negative_rate": self.false_negative_rate}


def binary_metrics(pairs: Iterable[Tuple[bool, bool]]) -> BinaryMetrics:
    """(gerçekten riskli mi, risk tespit edildi mi) çiftlerinden sayımları üretir."""
    tp = tn = fp = fn = 0
    for actual, predicted in pairs:
        if actual and predicted:
            tp += 1
        elif actual:
            fn += 1
        elif predicted:
            fp += 1
        else:
            tn += 1
    return BinaryMetrics(tp, tn, fp, fn)


def outcome(expected: Action, actual: Action) -> str:
    """Tek kaydın ikili sonucu: TP / TN / FP / FN."""
    risky, detected = expected != Action.ALLOW, actual != Action.ALLOW
    return ("T" if risky == detected else "F") + ("P" if detected else "N")


def confusion_matrix(pairs: Iterable[Tuple[Action, Action]]) -> Dict[str, Dict[str, int]]:
    """Üç sınıflı matris: matrix[beklenen][gerçekleşen] = adet."""
    matrix = {e.value: {a.value: 0 for a in ACTIONS} for e in ACTIONS}
    for expected, actual in pairs:
        matrix[expected.value][actual.value] += 1
    return matrix


def per_class_metrics(matrix: Dict[str, Dict[str, int]]) -> Dict[str, Dict[str, Optional[float]]]:
    """Her karar sınıfı için bire karşı hepsi precision / recall / F1."""
    result = {}
    for name in matrix:
        tp = matrix[name][name]
        fn = sum(matrix[name].values()) - tp
        fp = sum(row[name] for row in matrix.values()) - tp
        m = BinaryMetrics(tp, 0, fp, fn)
        result[name] = {"precision": m.precision, "recall": m.recall, "f1": m.f1, "support": tp + fn}
    return result


def wilson_interval(successes: int, total: int, z: float = 1.96) -> Optional[Tuple[float, float]]:
    """Bir oran için yaklaşık %95 Wilson güven aralığı."""
    if total == 0:
        return None
    p = successes / total
    denominator = 1 + z * z / total
    centre = (p + z * z / (2 * total)) / denominator
    margin = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / denominator
    return max(0.0, centre - margin), min(1.0, centre + margin)


def percentile(values: Sequence[float], q: float) -> float:
    """Doğrusal ara değerli yüzdelik (0-100)."""
    if not values:
        raise ValueError("Boş ölçüm listesi")
    if not 0 <= q <= 100:
        raise ValueError("Yüzdelik 0-100 arasında olmalı")
    ordered = sorted(values)
    position = (len(ordered) - 1) * q / 100
    low = math.floor(position)
    high = min(low + 1, len(ordered) - 1)
    return ordered[low] + (ordered[high] - ordered[low]) * (position - low)


@dataclass(frozen=True)
class LatencyStats:
    count: int
    mean: float
    median: float
    minimum: float
    maximum: float
    p95: float
    p99: float

    def to_dict(self) -> Dict[str, float]:
        return asdict(self)


def latency_stats(samples_ms: List[float]) -> Optional[LatencyStats]:
    """Ölçüm yoksa None (çalıştırılmayan bileşen 0 ms sayılmaz)."""
    if not samples_ms:
        return None
    return LatencyStats(len(samples_ms), sum(samples_ms) / len(samples_ms), percentile(samples_ms, 50),
                        min(samples_ms), max(samples_ms), percentile(samples_ms, 95), percentile(samples_ms, 99))
