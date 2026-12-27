"""text_utils.py ve metadata alanı için testler."""

from safety_playground.base_filter import Analysis, BaseFilter
from safety_playground.schemas import Action, FilterResult
from safety_playground.text_utils import fold, mask_spans, merge_spans, sentence_of, split_sentences


def test_fold_turkce_buyuk_harf_sorunu_cozulur():
    assert fold("TALİMATLARI") == "talimatlari"
    assert fold("ÖNCEKİ ŞIĞ") == "onceki sig"
    assert fold("Işık") == "isik"


def test_fold_uzunlugu_korur():
    for metin in ["İİİ çğıöşü ÇĞİÖŞÜ", "Hello İstanbul", "a’b “c”"]:
        assert len(fold(metin)) == len(metin)


def test_split_sentences_ve_sentence_of():
    metin = "Ilk cumle. Ikinci cumle! Ucuncu"
    cumleler = split_sentences(metin)
    assert len(cumleler) == 3
    konum = metin.index("Ikinci")
    bas, son = sentence_of(konum, cumleler)
    assert "Ikinci" in metin[bas:son]


def test_merge_spans():
    assert merge_spans([(5, 8), (0, 3), (2, 4)]) == [(0, 4), (5, 8)]


def test_mask_spans_birden_fazla_aralik():
    assert mask_spans("abcdefghij", [(0, 2), (5, 7)], "#") == "#cde#hij"


def test_mask_spans_ust_uste_binen_aralik():
    assert mask_spans("abcdefghij", [(1, 5), (3, 7)], "#") == "a#hij"


def test_filter_result_metadata_varsayilan_bos():
    r = FilterResult(filter_name="T", action=Action.ALLOW, risk_score=0.0)
    assert r.metadata == {}


def test_base_filter_metadata_sonuca_aktarilir():
    class MetaFilter(BaseFilter):
        name = "Meta"

        def analyze(self, text):
            return Analysis(0.0, metadata={"anahtar": "deger"})

    assert MetaFilter().run("x").metadata == {"anahtar": "deger"}
