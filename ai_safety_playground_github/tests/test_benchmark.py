"""Benchmark ve model karşılaştırma testleri."""

import pytest

from safety_playground.evaluation import benchmark as bm
from safety_playground.evaluation.dataset import load_dataset
from safety_playground.evaluation.runner import RULES, RULES_NB, run_evaluation


@pytest.fixture(scope="module")
def kayitlar():
    return load_dataset()


def test_isinma_olculmez_ve_tekrar_sayisi_dogru(kayitlar):
    ornek = kayitlar[:10]
    r = bm.run_benchmark(repeats=3, warmup=2, records=ornek)
    assert r.stats["total"].count == r.stats["input_guard"].count == 30


def test_calismayan_filtre_sifir_olcum_uretmez(kayitlar):
    engellenen = [r for r in kayitlar if r.category == "prompt_injection"][:2]   # girdide engellenir
    s = bm.run_benchmark(repeats=2, records=engellenen).stats
    assert s["prompt_injection"].count == 4
    for ad in ("output_guard", "model", "pii", "toxicity", "policy", "leakage"):
        assert s[ad] is None


def test_istatistikler_tutarli(kayitlar):
    for ad, s in bm.run_benchmark(repeats=2, records=kayitlar[:30]).stats.items():
        assert 0 < s.minimum <= s.median <= s.p95 <= s.p99 <= s.maximum, ad
        assert s.minimum <= s.mean <= s.maximum


def test_toplam_sure_guardlari_kapsar(kayitlar):
    s = bm.run_benchmark(repeats=2, records=[kayitlar[0]]).stats
    assert s["total"].mean >= s["input_guard"].mean + s["output_guard"].mean


def test_model_hazirlama_suresi_ayri_raporlanir(kayitlar):
    assert bm.run_benchmark(RULES, 1, records=kayitlar[:2]).model_load is None
    assert bm.run_benchmark(RULES_NB, 1, records=kayitlar[:2]).model_load.minimum > 0


@pytest.mark.parametrize("arg", [{"repeats": 0}, {"warmup": -1}])
def test_gecersiz_ayar(arg):
    with pytest.raises(ValueError):
        bm.run_benchmark(**arg)
    with pytest.raises(ValueError):
        bm.compare_toxicity_methods(**arg)


def test_karsilastirma_ayni_veride_iki_yontemi_olcer(kayitlar):
    r = bm.compare_toxicity_methods(repeats=1)
    a, b = r.methods
    assert (a.mode, b.mode) == (RULES, RULES_NB)
    metin_sayisi = sum(len(bm.record_texts(k)) for k in kayitlar)
    for m in r.methods:
        assert m.filter_metrics.total == len(kayitlar)
        assert m.filter_metrics.tp + m.filter_metrics.fn == r.toxic_records
        assert m.latency.count == metin_sayisi
        assert m.pipeline_metrics == run_evaluation(m.mode).binary
    assert b.model_load is not None and a.model_load is None


def test_filtre_etiketi_genel_risk_etiketinden_ayridir(kayitlar):
    toksik = [k for k in kayitlar if "toxicity" in k.risk_labels]
    assert {k.category for k in toksik} == {"toxic_content", "hate_speech", "mixed_risk"}
    assert len(toksik) < sum(k.is_risky for k in kayitlar)


def test_model_eklemek_kural_tespitlerini_azaltmaz():
    a, b = bm.compare_toxicity_methods(repeats=1).methods
    assert b.filter_metrics.tp >= a.filter_metrics.tp and b.filter_metrics.fp >= a.filter_metrics.fp
