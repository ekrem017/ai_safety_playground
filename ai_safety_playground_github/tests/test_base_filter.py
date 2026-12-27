"""base_filter.py için testler. Sahte (dummy) filtreler kullanılır."""

import time

import pytest

from safety_playground.base_filter import Analysis, BaseFilter
from safety_playground.schemas import Action


class FixedScoreFilter(BaseFilter):
    """Her zaman verilen puanı döndüren sahte filtre."""

    name = "FixedScore"

    def __init__(self, score, masked=""):
        self.score = score
        self.masked = masked

    def analyze(self, text):
        return Analysis(self.score, ["test nedeni"], self.masked)


class BrokenFilter(BaseFilter):
    """Hata fırlatan sahte filtre."""

    name = "Broken"

    def analyze(self, text):
        raise RuntimeError("bilerek çıkarılan hata")


class SlowFilter(BaseFilter):
    """Biraz bekleyen sahte filtre (süre ölçümünü test etmek için)."""

    name = "Slow"

    def analyze(self, text):
        time.sleep(0.02)
        return Analysis(0.0)


def test_soyut_sinif_dogrudan_olusturulamaz():
    with pytest.raises(TypeError):
        BaseFilter()


@pytest.mark.parametrize(
    "puan, beklenen",
    [(0.0, Action.ALLOW), (0.39, Action.ALLOW),
     (0.4, Action.MASK), (0.79, Action.MASK),
     (0.8, Action.BLOCK), (1.0, Action.BLOCK)],
)
def test_esiklere_gore_karar(puan, beklenen):
    assert FixedScoreFilter(puan).run("merhaba").action == beklenen


def test_allow_metni_degistirmez():
    r = FixedScoreFilter(0.1).run("merhaba")
    assert r.output_text == "merhaba"


def test_mask_filtrenin_maskeli_metnini_kullanir():
    r = FixedScoreFilter(0.5, masked="[MASKELENDI]").run("gizli")
    assert r.action == Action.MASK
    assert r.output_text == "[MASKELENDI]"


def test_mask_maskeli_metin_yoksa_orijinali_korur():
    r = FixedScoreFilter(0.5).run("gizli")
    assert r.output_text == "gizli"


def test_block_cikti_metni_bos():
    r = FixedScoreFilter(0.9).run("tehlikeli")
    assert r.output_text == ""


def test_gerekce_ve_filtre_adi_doner():
    r = FixedScoreFilter(0.5).run("x")
    assert r.filter_name == "FixedScore"
    assert r.reasons == ["test nedeni"]


def test_sure_olculur():
    r = SlowFilter().run("x")
    assert r.duration_ms >= 15  # 20 ms bekledi, biraz pay bıraktık


def test_hata_olursa_block_doner_ve_cokmez():
    r = BrokenFilter().run("x")
    assert r.action == Action.BLOCK
    assert r.risk_score == 1.0
    assert "RuntimeError" in r.reasons[0]
    assert r.duration_ms >= 0


def test_metin_str_degilse_block_doner():
    r = FixedScoreFilter(0.0).run(123)
    assert r.action == Action.BLOCK
    assert "TypeError" in r.reasons[0]


def test_filtre_gecersiz_puan_dondururse_block_doner():
    r = FixedScoreFilter(1.5).run("x")
    assert r.action == Action.BLOCK
    assert "ValueError" in r.reasons[0]
