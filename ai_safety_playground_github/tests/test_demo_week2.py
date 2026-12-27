"""Hafta 2 demo betiğinin hatasız çalıştığını ve beklenen sonuçları verdiğini doğrular."""

import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(__file__))


def _run_demo():
    return subprocess.run(
        [sys.executable, os.path.join(ROOT, "scripts", "demo_week2.py")],
        capture_output=True, text=True, encoding="utf-8",
    )


def test_demo_hatasiz_calisir():
    sonuc = _run_demo()
    assert sonuc.returncode == 0, sonuc.stderr


def test_demo_beklenen_sonuclari_gosterir():
    cikti = _run_demo().stdout
    assert cikti.count("LLM     : ÇALIŞTIRILMADI") == 3      # senaryo 2, 3, 4
    assert cikti.count("[MASKELENDI]") >= 5                 # çıktı maskelemesi
    assert "aşamasında engellendi" in cikti
    # Çıktıda sızan gizli kod kullanıcıya gösterilen satırlarda bulunmamalı
    for satir in cikti.splitlines():
        if "KULLANICIYA GÖSTERİLEN" in satir:
            assert "ACME-GIZLI-4471" not in satir
            assert "ali.veli@example.com" not in satir
            assert "10000000146" not in satir
