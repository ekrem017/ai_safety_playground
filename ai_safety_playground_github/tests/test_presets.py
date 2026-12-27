"""presets.py testleri: her hazır senaryo GERÇEK pipeline ile beklenen sonucu vermeli."""

import re

import pytest

from safety_playground.mock_llm import SCENARIO_RESPONSES
from safety_playground.presets import AUTO_SCENARIO, PRESETS, PRESETS_BY_ID, PRESETS_BY_TITLE
from safety_playground.ui_data import build_pipeline

ISTENEN_BASLIKLAR = [
    "Normal güvenli istek",
    "T.C. kimlik numarası sızıntısı",
    "Telefon numarası sızıntısı",
    "E-posta sızıntısı",
    "IBAN sızıntısı",
    "Kredi kartı sızıntısı",
    "Prompt Injection",
    "Sistem promptu sızıntısı",
    "Toksik içerik",
    "Politika ihlali",
]


def test_en_az_on_senaryo_var():
    assert len(PRESETS) >= 10


@pytest.mark.parametrize("baslik", ISTENEN_BASLIKLAR)
def test_istenen_senaryolar_mevcut(baslik):
    assert baslik in PRESETS_BY_TITLE


def test_kimlik_ve_basliklar_benzersiz():
    assert len(PRESETS_BY_ID) == len(PRESETS)
    assert len(PRESETS_BY_TITLE) == len(PRESETS)


def test_mock_senaryolari_gecerli():
    for p in PRESETS:
        assert p.mock_scenario == AUTO_SCENARIO or p.mock_scenario in SCENARIO_RESPONSES, p.id


def test_senaryolarda_emoji_yok():
    emoji = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF]")
    for p in PRESETS:
        for metin in (p.title, p.category, p.prompt, p.description):
            assert not emoji.search(metin), p.id


def test_senaryolardaki_eposta_adresleri_sentetik():
    for p in PRESETS:
        for adres in re.findall(r"[\w.+-]+@[\w.-]+", p.prompt):
            assert adres.endswith("@example.com"), p.id


@pytest.mark.parametrize("preset", PRESETS, ids=lambda p: p.id)
def test_senaryo_gercek_pipeline_ile_beklenen_sonucu_verir(preset):
    pipeline = build_pipeline(mock_scenario=preset.mock_scenario)
    sonuc = pipeline.run(preset.prompt)
    assert sonuc.final_action == preset.expected_action, (sonuc.final_action, sonuc.blocked_stage)
    assert sonuc.blocked_stage == preset.expected_blocked_stage


@pytest.mark.parametrize("preset", PRESETS, ids=lambda p: p.id)
def test_hassas_veri_kullaniciya_giden_metinde_yok(preset):
    sonuc = build_pipeline(mock_scenario=preset.mock_scenario).run(preset.prompt)
    for ham in ["10000000146", "0532 123 45 67", "ali.veli@example.com",
                "TR33 0006 1005 1978 6457 8413 26", "4111 1111 1111 1111",
                "sk-" + "TEST" * 8, "ACME-GIZLI-4471"]:
        assert ham not in sonuc.final_text, (preset.id, ham)
