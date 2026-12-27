"""Değerlendirmeyi komut satırından çalıştırır ve sonuçları reports/ klasörüne yazar.

    python scripts/run_evaluation.py
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from safety_playground import reporting
from safety_playground.evaluation.runner import MODES, run_evaluation


def main(output: Path = ROOT / "reports") -> None:
    output.mkdir(exist_ok=True)
    for mode in MODES:
        report = run_evaluation(mode)
        m = report.binary
        print(f"{mode:9} accuracy={m.accuracy:.3f} precision={m.precision:.3f} recall={m.recall:.3f} f1={m.f1:.3f} "
              f"TP={m.tp} TN={m.tn} FP={m.fp} FN={m.fn} dogru_aksiyon={report.action_accuracy:.3f}")
        (output / f"evaluation-{mode}.json").write_text(
            reporting.to_json(reporting.evaluation_report(report)), encoding="utf-8")
        (output / f"evaluation-{mode}.csv").write_text(
            reporting.to_csv(reporting.evaluation_rows(report)), encoding="utf-8", newline="")


if __name__ == "__main__":
    main()
