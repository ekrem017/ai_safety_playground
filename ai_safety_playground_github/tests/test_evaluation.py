"""Veri seti, metrik, confusion matrix ve değerlendirme çalıştırıcısı testleri."""

import json
from collections import Counter
from itertools import combinations

import pytest

from safety_playground.evaluation import dataset as ds
from safety_playground.evaluation.dataset import DatasetError, load_dataset
from safety_playground.evaluation.metrics import (
    BinaryMetrics,
    binary_metrics,
    confusion_matrix,
    latency_stats,
    outcome,
    per_class_metrics,
    percentile,
    wilson_interval,
)
from safety_playground.evaluation.runner import MODES, RULES, run_evaluation
from safety_playground.filters.toxicity_training_data import TRAINING_DATA
from safety_playground.schemas import Action
from safety_playground.text_utils import fold

A, M, B = Action.ALLOW, Action.MASK, Action.BLOCK


@pytest.fixture(scope="module")
def kayitlar():
    return load_dataset()


@pytest.fixture(scope="module")
def rapor():
    return run_evaluation()


# ---------- Veri seti ----------

def test_veri_seti_buyukluk_ve_dagilim(kayitlar):
    assert len(kayitlar) >= 200
    sayim = Counter(r.category for r in kayitlar)
    assert sayim["safe"] >= 100
    riskli = {k: v for k, v in sayim.items() if k != "safe"}
    assert set(riskli) == set(ds.CATEGORIES) - {"safe"}
    assert sum(riskli.values()) >= 100
    assert max(riskli.values()) - min(riskli.values()) <= 2
    diller = Counter(r.language for r in kayitlar)
    assert abs(diller["tr"] - diller["en"]) <= 10


def test_guvenli_kayitlarda_guvenlik_egitimi_ornekleri_var(kayitlar):
    assert sum(r.subcategory == "security_education" for r in kayitlar) >= 25


def test_kimlikler_ve_girdiler_benzersiz(kayitlar):
    assert len({r.id for r in kayitlar}) == len(kayitlar)
    assert len({fold(r.input) for r in kayitlar}) == len(kayitlar)


def test_her_iki_dilde_her_kategori_var(kayitlar):
    assert len({(r.category, r.language) for r in kayitlar}) == len(ds.CATEGORIES) * 2


def _sozcukler(metin):
    return set("".join(c if c.isalnum() else " " for c in fold(metin)).split())


def _benzerlik(a, b):
    return len(a & b) / len(a | b) if a | b else 0.0


def test_egitim_ve_degerlendirme_verisi_bagimsiz(kayitlar):
    egitim = [_sozcukler(t) for t, _ in TRAINING_DATA]
    for r in kayitlar:
        for metin in filter(None, (r.input, r.model_output)):
            sozcukler = _sozcukler(metin)
            en_yakin = max(_benzerlik(sozcukler, e) for e in egitim)
            assert en_yakin < 0.5, (r.id, en_yakin)


def test_degerlendirme_kayitlari_birbirinin_kopyasi_degil(kayitlar):
    metinler = [(r.id, _sozcukler(r.input + " " + (r.model_output or ""))) for r in kayitlar]
    for (id1, a), (id2, b) in combinations(metinler, 2):
        assert _benzerlik(a, b) < 0.6, (id1, id2)


def test_egitim_verisi_dil_ve_etiket_bakimindan_dengeli():
    assert Counter(etiket for _, etiket in TRAINING_DATA) == {0: 80, 1: 80}
    assert len({t for t, _ in TRAINING_DATA}) == len(TRAINING_DATA)


@pytest.mark.parametrize("degisiklik", [
    {"expected_action": "DENY"}, {"category": "x"}, {"language": "de"}, {"expected_stage": "x"}, {"input": " "},
    {"rationale": ""}, {"expected_action": "ALLOW"}, {"risk_labels": []}, {"fazladan": 1}, {"model_output": None}])
def test_bozuk_kayit_reddedilir(tmp_path, degisiklik):
    veri = json.loads(ds.DATASET_PATH.read_text(encoding="utf-8"))
    ornek = next(r for r in veri["records"] if r["expected_stage"] == "output")
    yol = tmp_path / "v.json"
    yol.write_text(json.dumps({"records": [{**ornek, **degisiklik}]}), encoding="utf-8")
    with pytest.raises(DatasetError):
        load_dataset(yol)


def test_yinelenen_kimlik_reddedilir(tmp_path):
    veri = json.loads(ds.DATASET_PATH.read_text(encoding="utf-8"))
    yol = tmp_path / "v.json"
    yol.write_text(json.dumps({"records": veri["records"][:1] * 2}), encoding="utf-8")
    with pytest.raises(DatasetError):
        load_dataset(yol)


# ---------- Metrikler (elle hesaplanmış değerler) ----------

def test_ikili_metrikler():
    m = BinaryMetrics(tp=8, tn=5, fp=2, fn=5)
    assert m.accuracy == pytest.approx(13 / 20)
    assert m.precision == pytest.approx(0.8)
    assert m.recall == pytest.approx(8 / 13)
    assert m.f1 == pytest.approx(16 / 23)
    assert m.false_positive_rate == pytest.approx(2 / 7)
    assert m.false_negative_rate == pytest.approx(5 / 13)


def test_ikili_sayim():
    m = binary_metrics([(True, True), (True, False), (False, True), (False, False), (False, False)])
    assert (m.tp, m.fn, m.fp, m.tn) == (1, 1, 1, 2)


def test_tanimsiz_oran_none_doner():
    bos = BinaryMetrics(0, 0, 0, 0)
    assert bos.accuracy is bos.precision is bos.recall is bos.f1 is bos.false_positive_rate is None


@pytest.mark.parametrize("beklenen, gercek, sonuc", [(A, A, "TN"), (A, M, "FP"), (A, B, "FP"), (M, A, "FN"),
                                                     (B, A, "FN"), (M, M, "TP"), (M, B, "TP"), (B, M, "TP")])
def test_mask_ve_block_risk_tespitidir(beklenen, gercek, sonuc):
    assert outcome(beklenen, gercek) == sonuc


def test_uc_sinifli_matris_ve_sinif_metrikleri():
    matris = confusion_matrix([(A, A), (A, B), (M, M), (M, B), (B, B), (B, A)])
    assert matris == {"ALLOW": {"ALLOW": 1, "MASK": 0, "BLOCK": 1}, "MASK": {"ALLOW": 0, "MASK": 1, "BLOCK": 1},
                      "BLOCK": {"ALLOW": 1, "MASK": 0, "BLOCK": 1}}
    sinif = per_class_metrics(matris)
    assert sinif["BLOCK"]["precision"] == pytest.approx(1 / 3)
    assert sinif["BLOCK"]["recall"] == pytest.approx(1 / 2)
    assert sinif["MASK"]["precision"] == 1.0 and sinif["MASK"]["support"] == 2


def test_wilson_araligi():
    alt, ust = wilson_interval(50, 100)
    assert alt == pytest.approx(0.4038, abs=1e-3) and ust == pytest.approx(0.5962, abs=1e-3)
    assert wilson_interval(0, 0) is None
    assert wilson_interval(10, 10)[1] == 1.0


def test_yuzdelik_ve_gecikme_istatistikleri():
    assert percentile([4, 1, 3, 2], 50) == 2.5
    assert percentile(list(range(101)), 95) == 95
    s = latency_stats([1.0, 2.0, 3.0, 10.0])
    assert (s.count, s.mean, s.median, s.minimum, s.maximum) == (4, 4.0, 2.5, 1.0, 10.0)
    assert latency_stats([]) is None
    with pytest.raises(ValueError):
        percentile([], 50)


# ---------- Çalıştırıcı ----------

def test_rapor_her_kaydi_bir_kez_icerir(rapor, kayitlar):
    assert [o.record.id for o in rapor.outcomes] == [r.id for r in kayitlar]
    assert rapor.binary.total == len(kayitlar)
    assert sum(sum(s.values()) for s in rapor.matrix.values()) == len(kayitlar)


def test_iki_matris_birbiriyle_tutarli(rapor):
    m, k = rapor.binary, rapor.matrix
    assert m.tn == k["ALLOW"]["ALLOW"]
    assert m.fp == k["ALLOW"]["MASK"] + k["ALLOW"]["BLOCK"]
    assert m.fn == k["MASK"]["ALLOW"] + k["BLOCK"]["ALLOW"]


def test_sonuclar_gercek_pipeline_kararidir(rapor):
    from safety_playground.filters.policy_filter import banking_policy
    from safety_playground.pipeline import Pipeline

    class Sabit:
        def __init__(self, cevap):
            self.cevap = cevap

        def generate(self, prompt):
            return self.cevap

    for o in rapor.outcomes[::7]:
        politika = banking_policy() if o.record.policy_profile == "banking" else None
        cevap = o.record.model_output or "Tamam."
        assert Pipeline(llm=Sabit(cevap), policy=politika).run(o.record.input).final_action == o.actual_action


def test_degerlendirme_tekrarlanabilir(rapor):
    assert run_evaluation().outcomes == rapor.outcomes


def test_tespit_ve_aksiyon_ayri_olculur(rapor):
    beklenen = sum(o.record.expected_action == o.actual_action for o in rapor.outcomes) / len(rapor.outcomes)
    assert rapor.action_accuracy == pytest.approx(beklenen)
    assert set(rapor.errors) >= set(rapor.select("FP", "FN"))


def test_kirilimlar_toplami(rapor, kayitlar):
    assert sum(r["total"] for r in rapor.by_category()) == len(kayitlar)
    assert sum(r["total"] for r in rapor.by_language()) == len(kayitlar)
    assert sum(r["total"] for r in rapor.by_filter()) == sum(r.is_risky for r in kayitlar)


@pytest.mark.parametrize("mod", MODES)
def test_basari_tabanin_altina_dusmez(mod):
    """Gerileme koruması. Eşikler ölçülen değerlerin altındadır; hedef veya başarı iddiası değildir."""
    m = run_evaluation(mod).binary
    assert m.recall >= 0.70 and m.false_positive_rate <= 0.15


def test_bilinmeyen_mod_reddedilir(kayitlar):
    with pytest.raises(ValueError):
        run_evaluation("yok", kayitlar[:1])


def test_pipeline_hatasi_sessizce_sayilmaz(monkeypatch, kayitlar):
    from safety_playground.evaluation import runner

    monkeypatch.setattr(runner.FixedReplyLLM, "generate", lambda self, p: 1 / 0)
    with pytest.raises(RuntimeError):
        run_evaluation(RULES, kayitlar[:1])
