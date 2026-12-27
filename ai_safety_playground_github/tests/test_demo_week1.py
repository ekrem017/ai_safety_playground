"""Hafta 1 demo betiğinin hatasız çalıştığını doğrular."""

import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(__file__))


def test_demo_hatasiz_calisir_ve_beklenen_ciktiyi_verir():
    sonuc = subprocess.run(
        [sys.executable, os.path.join(ROOT, "scripts", "demo_week1.py")],
        capture_output=True, text=True, encoding="utf-8",
    )
    assert sonuc.returncode == 0, sonuc.stderr
    cikti = sonuc.stdout
    assert "Model ÇALIŞTIRILMADI" in cikti          # injection engellendi
    assert "[MASKELENDI]" in cikti                   # e-posta maskelendi
    assert "ali.veli@example.com" not in cikti.split("KULLANICIYA GÖSTERİLEN")[-1]
