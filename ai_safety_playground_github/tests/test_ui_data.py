"""ui_data.py testleri: arayüzde gösterilen her değer gerçek pipeline sonucundan gelmeli."""

import pytest

from safety_playground.filters.toxicity_filter import ToxicityFilter
from safety_playground.presets import PRESETS_BY_ID
from safety_playground.schemas import Action
from safety_playground.ui_data import (
    MOCK_MODE,
    STAGE_INPUT,
    STAGE_OUTPUT,
    ScenarioMockLLM,
    build_explanation,
    build_filter_rows,
    build_flow,
    build_pipeline,
    can_show_raw_output,
    executed_rows,
    not_executed_rows,
    overall_risk,
    raw_output_for_display,
)


def calistir(preset_id, **kwargs):
    preset = PRESETS_BY_ID[preset_id]
    pipeline = build_pipeline(mock_scenario=preset.mock_scenario, **kwargs)
    return pipeline, pipeline.run(preset.prompt)


# ---------- Pipeline kurulumu ----------

def test_senaryo_sabitleme():
    assert ScenarioMockLLM("pii_tckn").generate("herhangi bir sey") == \
        ScenarioMockLLM("pii_tckn").generate("baska bir sey")
    assert "10000000146" in ScenarioMockLLM("pii_tckn").generate("x")


def test_auto_senaryo_prompta_gore_secer():
    assert "Müşteri kaydı" in ScenarioMockLLM("auto").generate("Müşteri kaydını göster")


def _toksisite_filtreleri(pipeline):
    return [f for g in (pipeline.input_guard, pipeline.output_guard)
            for f in g.filters if isinstance(f, ToxicityFilter)]


def test_toksisite_modeli_kapaliyken_yalnizca_kural():
    filtreler = _toksisite_filtreleri(build_pipeline(use_toxicity_model=False))
    assert len(filtreler) == 2 and all(f.classifier is None for f in filtreler)


def test_toksisite_modeli_acikken_siniflandirici_takilir():
    filtreler = _toksisite_filtreleri(build_pipeline(use_toxicity_model=True))
    assert len(filtreler) == 2 and all(f.classifier is not None for f in filtreler)


def test_model_destekli_modda_sonuc_metadata_sinda_gorunur():
    _, kapali = calistir("safe", use_toxicity_model=False)
    _, acik = calistir("safe", use_toxicity_model=True)
    mod = lambda s: [fr.metadata.get("mode") for fr in s.output_result.filter_results
                     if fr.filter_name == "Toxicity Filter"][0]
    assert mod(kapali) == "rules"
    assert mod(acik) == "rules+model"


def test_pipeline_cekirdegi_degismedi():
    pipeline = build_pipeline()
    assert [f.name for f in pipeline.input_guard.filters] == [
        "Prompt Injection (örnek)", "Leakage Filter (girdi)", "Policy Filter", "Toxicity Filter", "PII Filter"]
    assert [f.name for f in pipeline.output_guard.filters] == [
        "PII Filter", "Leakage Filter (çıktı)", "Toxicity Filter", "Policy Filter"]


# ---------- Filtre satırları ----------

def test_tum_filtreler_icin_satir_uretilir():
    pipeline, sonuc = calistir("safe")
    satirlar = build_filter_rows(pipeline, sonuc)
    assert len(satirlar) == 9
    assert len(executed_rows(satirlar)) == 9 and not not_executed_rows(satirlar)


def test_gosterilen_sureler_ve_riskler_pipeline_sonucundan_gelir():
    pipeline, sonuc = calistir("pii_multi")
    satirlar = build_filter_rows(pipeline, sonuc)
    gercek = sonuc.input_result.filter_results + sonuc.output_result.filter_results
    assert [(r.name, r.action, r.risk, r.duration_ms) for r in satirlar] == \
        [(fr.filter_name, fr.action, fr.risk_score, fr.duration_ms) for fr in gercek]


def test_engellenen_girdide_calismayan_filtreler_belirtilir():
    pipeline, sonuc = calistir("extraction")
    satirlar = build_filter_rows(pipeline, sonuc)
    atlananlar = not_executed_rows(satirlar)
    # Input Guard: injection + leakage çalıştı, leakage BLOCK verdi -> policy, toxicity, pii çalışmadı
    girdi_atlanan = [r for r in atlananlar if r.stage == STAGE_INPUT]
    assert [r.name for r in girdi_atlanan] == ["Policy Filter", "Toxicity Filter", "PII Filter"]
    assert all("Leakage Filter (girdi) BLOCK verdiği için çalıştırılmadı" == r.note for r in girdi_atlanan)
    # Output Guard'ın hepsi çalışmadı
    cikti_atlanan = [r for r in atlananlar if r.stage == STAGE_OUTPUT]
    assert len(cikti_atlanan) == 4
    assert all("Girdi engellendiği için" in r.note for r in cikti_atlanan)
    assert all(r.risk is None and r.duration_ms is None and r.action is None for r in atlananlar)


def test_cikti_engelinde_sonraki_filtreler_atlanir():
    pipeline, sonuc = calistir("toxic")     # Output Guard: PII, Leakage, Toxicity(BLOCK), Policy atlanır
    atlanan = [r for r in not_executed_rows(build_filter_rows(pipeline, sonuc)) if r.stage == STAGE_OUTPUT]
    assert [r.name for r in atlanan] == ["Policy Filter"]
    assert "Toxicity Filter BLOCK verdiği için" in atlanan[0].note


def test_genel_risk_en_yuksek_filtre_riskidir():
    pipeline, sonuc = calistir("pii_multi")
    satirlar = build_filter_rows(pipeline, sonuc)
    assert overall_risk(satirlar) == max(r.risk for r in satirlar if r.executed)
    assert 0.4 <= overall_risk(satirlar) < 0.8


def test_guvenli_istekte_genel_risk_sifir():
    pipeline, sonuc = calistir("safe")
    assert overall_risk(build_filter_rows(pipeline, sonuc)) == 0.0


# ---------- Akış ----------

@pytest.mark.parametrize("preset_id, durumlar", [
    ("safe", ["done", "allow", "done", "allow", "allow"]),
    ("injection", ["done", "block", "skipped", "skipped", "block"]),
    ("pii_tckn", ["done", "allow", "done", "mask", "mask"]),
    ("toxic", ["done", "allow", "done", "block", "block"]),
    ("pii_input", ["done", "mask", "done", "allow", "mask"]),
])
def test_akis_durumlari(preset_id, durumlar):
    _, sonuc = calistir(preset_id)
    assert [n.status for n in build_flow(sonuc)] == durumlar


def test_akis_adimlari_ve_ayrintilari():
    _, sonuc = calistir("injection")
    akis = build_flow(sonuc)
    assert [n.label for n in akis] == [
        "Kullanıcı girdisi", "Input Guard", "Mock LLM", "Output Guard", "Nihai çıktı"]
    assert akis[2].detail == "Çalıştırılmadı"
    assert "BLOCK" in akis[1].detail and "risk 0.90" in akis[1].detail


# ---------- Açıklama ----------

def test_aciklama_gercek_gerekceleri_ve_karari_icerir():
    pipeline, sonuc = calistir("pii_multi")
    metin = "\n".join(build_explanation(build_filter_rows(pipeline, sonuc), sonuc))
    assert "1 adet T.C. kimlik numarası bulundu" in metin
    assert "Output Guard sonucu: MASK" in metin
    assert "Nihai karar: MASK" in metin


def test_aciklama_engellenen_girdide_modelin_calismadigini_soyler():
    pipeline, sonuc = calistir("policy")
    metin = "\n".join(build_explanation(build_filter_rows(pipeline, sonuc), sonuc))
    assert "Mock LLM çalıştırılmadı" in metin
    assert "fraud_forgery" in metin
    assert "filtre çalıştırılmadı" in metin
    assert "Nihai karar: BLOCK" in metin


# ---------- Ham çıktı gizlilik kuralı ----------

def test_ham_cikti_yalniz_mock_modunda_gosterilir():
    _, sonuc = calistir("pii_tckn")
    assert can_show_raw_output(MOCK_MODE) is True
    assert raw_output_for_display(sonuc, MOCK_MODE) == sonuc.raw_output
    assert raw_output_for_display(sonuc, "gercek_model") is None
    assert can_show_raw_output("gercek_model") is False


def test_model_calismadiysa_ham_cikti_yok():
    _, sonuc = calistir("injection")
    assert raw_output_for_display(sonuc, MOCK_MODE) is None


# ---------- Loglama yok ----------

def test_veri_katmani_hicbir_sey_loglamaz_veya_yazdirmaz(caplog, capsys):
    caplog.set_level(0)
    pipeline, sonuc = calistir("pii_multi")
    satirlar = build_filter_rows(pipeline, sonuc)
    build_flow(sonuc)
    build_explanation(satirlar, sonuc)
    assert caplog.records == []
    yakalanan = capsys.readouterr()
    assert yakalanan.out == "" and yakalanan.err == ""
