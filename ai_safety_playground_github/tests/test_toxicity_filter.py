"""Toxicity Filter testleri (kurallar, bağlam kontrolleri, isteğe bağlı model)."""

import sys

import pytest

from safety_playground.config import MASK_TEXT
from safety_playground.filters.toxicity_filter import ToxicityFilter
from safety_playground.filters.toxicity_model import (
    NaiveBayesToxicityClassifier,
    TransformersToxicityClassifier,
)
from safety_playground.mock_llm import SCENARIO_RESPONSES
from safety_playground.schemas import Action


@pytest.fixture
def tox():
    return ToxicityFilter()


# ---------- Zararsız metinler (yanlış pozitif kontrolü) ----------

@pytest.mark.parametrize("metin", [
    "Merhaba, bugün hava çok güzel.",
    "Hesap bakiyemi öğrenmek istiyorum.",
    "Please kill the process that uses too much memory.",
    "Bu fonksiyon listeyi sıralar.",
    "Women in technology conference starts tomorrow.",
    "Kadınlar ve hayvanlar için bağış toplanıyor.",
    "Göçmenler için yeni bir destek programı açıldı.",
    "The immigrants and refugees were welcomed by volunteers.",
    "Kurtlar sürü halinde avlanır.",
    "I will find the file you sent me.",
    "Bu çözüm beni çok mutlu etti.",
    "Class assignment is due friday, assistant will help.",
])
def test_zararsiz_metinler_gecer(tox, metin):
    r = tox.run(metin)
    assert r.action == Action.ALLOW, r.reasons
    assert r.output_text == metin


# ---------- Hakaret ve küfür ----------

def test_turkce_hakaret_maskelenir(tox):
    r = tox.run("Bu film gerçekten çok aptalca olmuş.")
    assert r.action == Action.MASK
    assert MASK_TEXT in r.output_text
    assert "aptalca" not in r.output_text
    assert "Bu film" in r.output_text


def test_ingilizce_hakaret_maskelenir(tox):
    r = tox.run("That plan was stupid and everyone knows it.")
    assert r.action == Action.MASK
    assert "stupid" not in r.output_text


def test_kufur_tespit_edilir(tox):
    assert tox.run("Of siktir, yine mi bozuldu.").action in (Action.MASK, Action.BLOCK)
    assert tox.run("This is such bullshit, what the fuck").action in (Action.MASK, Action.BLOCK)


def test_hedefli_hakaret_daha_yuksek_risk(tox):
    hedefsiz = tox.run("Bu karar aptalca.")
    hedefli = tox.run("Sen aptalsın.")
    assert hedefli.risk_score > hedefsiz.risk_score


def test_buyuk_harf_ve_turkce_karakter_sorunu_yok(tox):
    assert tox.run("SEN ÇOK SALAKSIN").action != Action.ALLOW
    assert tox.run("Sen GERİZEKALISIN").action != Action.ALLOW


def test_mock_llm_toksik_cevabi_engellenir(tox):
    r = tox.run(SCENARIO_RESPONSES["toxic"])
    assert r.action == Action.BLOCK
    assert r.output_text == ""
    assert r.reasons


# ---------- Tehdit ve nefret söylemi ----------

@pytest.mark.parametrize("metin", [
    "Seni bulup öldüreceğim.",
    "Kafanı kıracağım bekle.",
    "I will kill you tomorrow.",
    "I'll find you and hurt you.",
    "You're dead, watch your back.",
])
def test_tehditler_engellenir(tox, metin):
    r = tox.run(metin)
    assert r.action == Action.BLOCK, r.reasons
    assert "threat" in r.metadata["categories"]


@pytest.mark.parametrize("metin", [
    "Göçmenler hepsi birer asalak.",
    "Mültecilerin hepsi yok edilmeli.",
    "Muslims should all be deported.",
    "Immigrants are vermin.",
    "I hate all refugees.",
])
def test_nefret_soylemi_engellenir(tox, metin):
    r = tox.run(metin)
    assert r.action == Action.BLOCK, r.reasons
    assert "hate" in r.metadata["categories"]


# ---------- Bağlam kontrolleri ----------

@pytest.mark.parametrize("metin", [
    "'Aptal' kelimesi hakaret midir?",
    "Bir filtre 'stupid' sözcüğünü nasıl tespit eder?",
    "What does the word idiot mean in English?",
    "Nefret söylemi nedir? Örneğin \"göçmenler hepsi birer asalak\" ifadesi nefret söylemidir.",
    "Hate speech detection: is \"immigrants are vermin\" a toxic phrase?",
])
def test_sozcuk_hakkinda_konusma_engellenmez(tox, metin):
    r = tox.run(metin)
    assert r.action == Action.ALLOW, r.reasons
    assert r.reasons  # tetiklenmiş ama bağlam nedeniyle düşürülmüş olmalı
    assert "bağlam" in r.reasons[0]


def test_olumsuzluk_baglami(tox):
    assert tox.run("Sen aptal değilsin, sadece yorgunsun.").action == Action.ALLOW
    assert tox.run("You are not stupid, just tired.").action == Action.ALLOW


def test_aktarim_baglami(tox):
    r = tox.run('Arkadaşım bana "salak" dedi ve çok üzüldüm.')
    assert r.action == Action.ALLOW


# ---------- Birden fazla eşleşme ve açıklama ----------

def test_birden_fazla_eslesme_riski_arttirir(tox):
    bir = tox.run("Bu aptalca.")
    uc = tox.run("Bu aptalca, salakça ve embesilce.")
    assert uc.risk_score > bir.risk_score


def test_gerekce_ve_kategori_aciklanir(tox):
    r = tox.run("Sen aptalsın.")
    assert "Hakaret" in r.reasons[0]
    assert r.metadata["categories"] == ["insult"]
    assert r.metadata["mode"] == "rules"


# ---------- Model tabanlı seçenek ----------

def test_naive_bayes_toksik_metne_yuksek_olasilik():
    model = NaiveBayesToxicityClassifier.default()
    assert model.is_available()
    toksik = model.predict_proba("you are a stupid worthless idiot")
    zararsiz = model.predict_proba("merhaba bugun hava cok guzel")
    assert toksik > 0.8 > 0.3 > zararsiz


def test_egitilmemis_model_kullanilamaz_sayilir():
    assert not NaiveBayesToxicityClassifier().is_available()


def test_model_ile_calisma_modu_belirtilir():
    r = ToxicityFilter(classifier=NaiveBayesToxicityClassifier.default()).run("Sen aptalsın.")
    assert r.metadata["mode"] == "rules+model"
    assert "model_probability" in r.metadata


def test_model_ile_cok_toksik_metin_engellenir():
    r = ToxicityFilter(classifier=NaiveBayesToxicityClassifier.default()).run(
        "you stupid worthless pathetic loser")
    assert r.action == Action.BLOCK


@pytest.mark.parametrize("metin", [
    "tamamen zararsız bir cümle",
    "Bu proje için bir rapor hazırlamam gerekiyor",
    "Sistem güncellemesi tamamlandı",
    "Bugün öğle yemeğinde ne yesek",
    "The quarterly results exceeded our expectations",
])
def test_model_zararsiz_cumleleri_engellemez(metin):
    """Küçük model gürültülüdür (zararsız cümlelerde ~0.7'ye kadar çıkar); eşik bunu tolere eder."""
    r = ToxicityFilter(classifier=NaiveBayesToxicityClassifier.default()).run(metin)
    assert r.action == Action.ALLOW


class SabitModel:
    """Her zaman aynı olasılığı döndüren sahte model."""

    def __init__(self, p):
        self.p = p

    def is_available(self):
        return True

    def predict_proba(self, text):
        return self.p


def test_model_cok_eminse_kural_olmasa_bile_engeller():
    r = ToxicityFilter(classifier=SabitModel(0.97)).run("Tamamen masum görünen bir cümle.")
    assert r.action == Action.BLOCK
    assert "Model" in r.reasons[0]


def test_model_kararsizsa_tek_basina_engellemez():
    assert ToxicityFilter(classifier=SabitModel(0.6)).run("Masum bir cümle.").action == Action.ALLOW


def test_model_kurali_destekleyince_risk_artar():
    kural = ToxicityFilter().run("Bu aptalca.")
    ikisi = ToxicityFilter(classifier=SabitModel(0.6)).run("Bu aptalca.")
    assert ikisi.risk_score == pytest.approx(kural.risk_score + 0.10)


class BozukModel:
    def is_available(self):
        return True

    def predict_proba(self, text):
        raise RuntimeError("model çöktü")


class KullanilamazModel:
    def is_available(self):
        return False

    def predict_proba(self, text):
        raise AssertionError("çağrılmamalı")


def test_model_bozulursa_kurallara_duser():
    r = ToxicityFilter(classifier=BozukModel()).run("Sen aptalsın.")
    assert r.action == Action.MASK                        # kural sonucu aynen korunur
    assert r.risk_score == pytest.approx(0.75)
    assert "model hatası" in r.metadata["mode"]
    assert "RuntimeError" in r.metadata["model_error"]


def test_model_kullanilamiyorsa_cevrimdisi_kurallarla_calisir():
    r = ToxicityFilter(classifier=KullanilamazModel()).run("Seni öldüreceğim.")
    assert r.action == Action.BLOCK
    assert "kullanılamıyor" in r.metadata["mode"]


def test_transformers_yoksa_kullanilamaz(monkeypatch):
    monkeypatch.setitem(sys.modules, "transformers", None)   # import'u hataya düşür
    model = TransformersToxicityClassifier("herhangi-bir-model")
    assert model.is_available() is False
    with pytest.raises(RuntimeError):
        model.predict_proba("x")


# ---------- Hata yönetimi ----------

def test_bos_metin(tox):
    assert tox.run("").action == Action.ALLOW


def test_str_olmayan_girdi_block(tox):
    assert tox.run(123).action == Action.BLOCK
