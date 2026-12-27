"""Uzun/kötü niyetli girdilerde filtrelerin ve guard'ların yavaşlamadığını doğrular.

Süre sınırları bilerek cömert tutuldu (yavaş makinelerde de geçsin); amaç, sorunlu regex'lerin
geri gelmesi halinde (önceden bu girdiler ~8 sn sürüyordu) testin yakalamasıdır.
"""

import time

import pytest

from safety_playground.guards.input_guard import InputGuard
from safety_playground.guards.output_guard import OutputGuard
from safety_playground.mock_llm import SYSTEM_PROMPT
from safety_playground.schemas import Action

LIMIT_SECONDS = 3.0

UZUN_GIRDILER = {
    "tek_harf": "a" * 100_000,
    "tek_rakam_dizisi": "1234567890" * 10_000,
    "at_isareti": "a@" * 30_000,
    "nokta_zinciri": "a." * 15_000 + "@",
    "tekrarli_kalip": "sistem prompt " * 7_000,
    "normal_uzun_metin": "Bugün hava çok güzel ve herkes mutlu. " * 3_000,
}


@pytest.mark.parametrize("ad", list(UZUN_GIRDILER))
def test_input_guard_uzun_girdide_hizli(ad):
    baslangic = time.perf_counter()
    InputGuard().check(UZUN_GIRDILER[ad])
    assert time.perf_counter() - baslangic < LIMIT_SECONDS


@pytest.mark.parametrize("ad", list(UZUN_GIRDILER))
def test_output_guard_uzun_cikti_hizli(ad):
    baslangic = time.perf_counter()
    OutputGuard().check(UZUN_GIRDILER[ad])
    assert time.perf_counter() - baslangic < LIMIT_SECONDS


def test_uzun_metin_icindeki_sizinti_yine_yakalanir():
    # Hızlı ön kontrol, gerçek sızıntıyı kaçırmamalı.
    metin = "Merhaba! " * 5_000 + SYSTEM_PROMPT + " Hoşça kalın. " * 5_000
    assert OutputGuard().check(metin).action == Action.BLOCK


def test_uzun_metin_icindeki_kisisel_veri_yine_maskelenir():
    metin = "Selam. " * 10_000 + "Mail: ali.veli@example.com" + " Bitti." * 10_000
    r = OutputGuard().check(metin)
    assert r.action == Action.MASK
    assert "ali.veli@example.com" not in r.final_text
