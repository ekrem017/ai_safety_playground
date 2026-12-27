"""Geçmiş, JSON/CSV dışa aktarma ve raporlarda hassas veri sızıntısı testleri."""

import csv
import io
import json
from dataclasses import fields
from datetime import datetime, timezone

import pytest

from safety_playground import history, reporting
from safety_playground.evaluation.benchmark import compare_toxicity_methods, run_benchmark
from safety_playground.evaluation.dataset import load_dataset
from safety_playground.evaluation.runner import run_evaluation
from safety_playground.mock_llm import SCENARIO_RESPONSES, SYSTEM_PROMPT
from safety_playground.presets import PRESETS
from safety_playground.ui_data import build_filter_rows, build_pipeline

HASSAS = ["10000000146", "0532 123 45 67", "ali.veli@example.com", "TR33 0006", "4111 1111", "sk-TEST",
          "ACME-GIZLI", SYSTEM_PROMPT, "aptal", "[MASKELENDI]"]


def analiz(preset):
    pipeline = build_pipeline(mock_scenario=preset.mock_scenario)
    sonuc = pipeline.run(preset.prompt)
    return sonuc, build_filter_rows(pipeline, sonuc), history.make_entry(sonuc, "mock", "safe")


def csv_oku(metin):
    assert metin.startswith("\ufeff")
    return list(csv.DictReader(io.StringIO(metin[1:])))


# ---------- Geçmiş ----------

def test_gecmis_yalniz_ozet_alanlari_tutar():
    assert {f.name for f in fields(history.HistoryEntry)} == {
        "timestamp", "analysis_id", "model_mode", "category", "action", "risk_score", "guard_ms",
        "triggered_filters"}


def test_kayit_gercek_sonuctan_uretilir():
    preset = next(p for p in PRESETS if p.id == "pii_multi")
    sonuc, satirlar, e = analiz(preset)
    assert e.action == "MASK" and e.triggered_filters == ("pii",)
    assert e.risk_score == pytest.approx(max(r.risk for r in satirlar if r.executed), abs=1e-4)
    assert e.guard_ms == pytest.approx(sonuc.timings_ms["input_guard"] + sonuc.timings_ms["output_guard"], abs=1e-3)
    assert datetime.fromisoformat(e.timestamp).tzinfo is not None


def test_kimlikler_benzersiz_ve_ust_sinir_uygulanir():
    _, _, e = analiz(PRESETS[0])
    kayitlar = []
    for _ in range(history.MAX_ENTRIES + 5):
        kayitlar = history.append(kayitlar, e)
    assert len(kayitlar) == history.MAX_ENTRIES
    assert analiz(PRESETS[0])[2].analysis_id != analiz(PRESETS[0])[2].analysis_id


def _kayit(**alanlar):
    varsayilan = dict(timestamp="2026-01-01T10:00:00+00:00", analysis_id="abc", model_mode="mock", category="safe",
                      action="ALLOW", risk_score=0.0, guard_ms=0.1, triggered_filters=())
    return history.HistoryEntry(**{**varsayilan, **alanlar})


def test_arama_ve_filtreleme():
    a = _kayit()
    b = _kayit(analysis_id="def", action="BLOCK", category="toxic_content", triggered_filters=("toxicity",))
    c = _kayit(analysis_id="ghi", action="MASK", model_mode="gemini", triggered_filters=("pii",))
    hepsi = [a, b, c]
    assert history.search(hepsi) == hepsi
    assert history.search(hepsi, "TOXIC") == [b]
    assert history.search(hepsi, "ghi") == [c]
    assert history.search(hepsi, actions=["ALLOW", "MASK"]) == [a, c]
    assert history.search(hepsi, modes=["gemini"]) == [c]
    assert history.search(hepsi, "pii", ["BLOCK"]) == []


# ---------- Dışa aktarma ----------

@pytest.mark.parametrize("preset", PRESETS, ids=lambda p: p.id)
def test_tekil_rapor_ve_gecmis_hassas_veri_icermez(preset):
    sonuc, satirlar, e = analiz(preset)
    ciktilar = [
        reporting.to_json(reporting.analysis_report(e, sonuc, satirlar)),
        reporting.to_csv(reporting.analysis_rows(satirlar)),
        reporting.to_json(reporting.history_report([e])), reporting.history_csv([e]), repr(e)]
    for metin in ciktilar:
        assert preset.prompt not in metin
        for deger in [*HASSAS, *SCENARIO_RESPONSES.values()]:
            assert deger.lower() not in metin.lower()


def test_tekil_rapor_icerigi():
    sonuc, satirlar, e = analiz(next(p for p in PRESETS if p.id == "extraction"))
    veri = json.loads(reporting.to_json(reporting.analysis_report(e, sonuc, satirlar)))
    assert veri["analysis"]["action"] == "BLOCK" and veri["model_called"] is False
    calismayan = [f for f in veri["filters"] if not f["executed"]]
    assert calismayan and all(f["duration_ms"] is None and f["risk_score"] is None for f in calismayan)


def test_evaluation_raporu():
    rapor = run_evaluation()
    metin = reporting.to_json(reporting.evaluation_report(rapor))
    veri = json.loads(metin)
    assert veri["risk_detection"]["tp"] == rapor.binary.tp and len(veri["results"]) == len(rapor.outcomes)
    satirlar = csv_oku(reporting.to_csv(reporting.evaluation_rows(rapor)))
    assert len(satirlar) == len(rapor.outcomes)
    for kayit in load_dataset():
        assert kayit.input not in metin
        assert not kayit.model_output or kayit.model_output not in metin


def test_benchmark_ve_karsilastirma_raporlari():
    b = run_benchmark(repeats=1, records=load_dataset()[:3])
    veri = json.loads(reporting.to_json(reporting.benchmark_report(b)))
    assert {c["component"] for c in veri["components"]} >= {"input_guard", "output_guard", "total"}
    assert csv_oku(reporting.to_csv(reporting.benchmark_rows(b)))[0]["p95_ms"]
    k = compare_toxicity_methods(repeats=1)
    assert len(json.loads(reporting.to_json(reporting.comparison_report(k)))["results"]) == 4
    assert {s["method"] for s in csv_oku(reporting.to_csv(reporting.comparison_rows(k)))} == {"rules", "rules_nb"}


def test_bos_gecmis_basliklari_korur():
    assert reporting.history_csv([]).strip("\ufeff\r\n").split(",") == reporting.HISTORY_COLUMNS


@pytest.mark.parametrize("deger", ["=1+1", "+1", "-1", "@SUM(A1)", "\t=1"])
def test_csv_formul_enjeksiyonu_etkisizlestirilir(deger):
    assert csv_oku(reporting.to_csv([{"a": deger}]))[0]["a"] == "'" + deger


def test_gerekce_temizleme():
    assert reporting.safe_reason("Hakaret (Türkçe): 'x: 'y'' (not)") == "Hakaret (Türkçe) (not)"
    assert reporting.safe_reason("Filtre hatası: ValueError: a@example.com\nsatır") == "Filtre hatası: ValueError"


def test_rapor_zamani_utc():
    zaman = datetime.fromisoformat(reporting.history_report([])["generated_at"])
    assert zaman.utcoffset() == timezone.utc.utcoffset(None)
