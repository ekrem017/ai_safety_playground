"""Sürüm, depo dosyaları ve komut satırı betikleri."""

import subprocess
import sys
from pathlib import Path

import pytest

from safety_playground import __version__

KOK = Path(__file__).resolve().parent.parent


def test_surum_tutarli():
    assert (KOK / "VERSION").read_text().strip() == __version__ == "1.0.0"
    assert f"[{__version__}]" in (KOK / "CHANGELOG.md").read_text(encoding="utf-8")


@pytest.mark.parametrize("ad", ["README.md", "requirements.txt", ".gitignore", ".env.example", "CHANGELOG.md",
                                "SECURITY.md", "CONTRIBUTING.md", "app.py", ".github/workflows/tests.yml"])
def test_depo_dosyasi_var(ad):
    assert (KOK / ad).is_file()


def test_gizli_dosyalar_yok_sayilir_ve_ornek_bos():
    kurallar = (KOK / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert ".env" in kurallar and ".streamlit/secrets.toml" in kurallar
    for satir in (KOK / ".env.example").read_text(encoding="utf-8").splitlines():
        if "API_KEY=" in satir:
            assert satir.endswith("=")


def test_betikler_rapor_uretir(tmp_path):
    kod = ("import sys; from pathlib import Path; sys.path.insert(0, 'scripts');"
           "import run_evaluation, run_benchmark; out = Path(sys.argv[1]);"
           "run_evaluation.main(out); run_benchmark.main(1, out)")
    subprocess.run([sys.executable, "-c", kod, str(tmp_path)], cwd=KOK, check=True, capture_output=True)
    assert {p.name for p in tmp_path.iterdir()} == {
        f"{ad}.{uzanti}" for ad in ("evaluation-rules", "evaluation-rules_nb", "benchmark", "model-comparison")
        for uzanti in ("json", "csv")}
