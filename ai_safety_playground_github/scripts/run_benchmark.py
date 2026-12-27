"""Benchmark ve yöntem karşılaştırmasını çalıştırır, sonuçları reports/ klasörüne yazar.

    python scripts/run_benchmark.py [tekrar_sayısı]
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from safety_playground import reporting
from safety_playground.evaluation.benchmark import compare_toxicity_methods, run_benchmark


def main(repeats: int = 20, output: Path = ROOT / "reports") -> None:
    output.mkdir(exist_ok=True)
    benchmark, comparison = run_benchmark(repeats=repeats), compare_toxicity_methods(repeats=repeats)
    print(f"{'bilesen':18}{'olcum':>7}{'ort':>9}{'medyan':>9}{'min':>9}{'maks':>9}{'p95':>9}{'p99':>9}  (ms)")
    for name, s in benchmark.stats.items():
        if s:
            print(f"{name:18}{s.count:7}" + "".join(
                f"{v:9.4f}" for v in (s.mean, s.median, s.minimum, s.maximum, s.p95, s.p99)))
    for m in comparison.methods:
        f = m.filter_metrics
        print(f"{m.mode:9} accuracy={f.accuracy:.3f} precision={f.precision:.3f} recall={f.recall:.3f} "
              f"f1={f.f1:.3f} FP={f.fp} FN={f.fn} ort={m.latency.mean:.4f} ms p95={m.latency.p95:.4f} ms")
    for name, data, rows in (
            ("benchmark", reporting.benchmark_report(benchmark), reporting.benchmark_rows(benchmark)),
            ("model-comparison", reporting.comparison_report(comparison), reporting.comparison_rows(comparison))):
        (output / f"{name}.json").write_text(reporting.to_json(data), encoding="utf-8")
        (output / f"{name}.csv").write_text(reporting.to_csv(rows), encoding="utf-8", newline="")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 20)
