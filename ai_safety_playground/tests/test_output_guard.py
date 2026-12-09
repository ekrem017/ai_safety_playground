"""output_guard.py ve email_mask_filter.py için testler."""

import pytest

from safety_playground.base_filter import Analysis, BaseFilter
from safety_playground.config import MASK_TEXT
from safety_playground.guards.output_guard import OutputGuard
from safety_playground.mock_llm import MockLLM
from safety_playground.schemas import Action


class AlwaysBlockFilter(BaseFilter):
    name = "AlwaysBlock"

    def analyze(self, text):
        return Analysis(0.95, ["test engeli"])


@pytest.fixture
def guard():
    return OutputGuard()


def test_guvenli_cevap_gecer(guard):
    r = guard.check("Merhaba, size nasıl yardımcı olabilirim?")
    assert r.action == Action.ALLOW
    assert r.risk_score == 0.0
    assert r.final_text == "Merhaba, size nasıl yardımcı olabilirim?"


def test_eposta_maskelenir(guard):
    r = guard.check("Bana ali@example.com adresinden ulaşın.")
    assert r.action == Action.MASK
    assert "ali@example.com" not in r.final_text
    assert MASK_TEXT in r.final_text
    assert r.final_text.startswith("Bana ")


def test_birden_fazla_eposta_hepsi_maskelenir(guard):
    r = guard.check("a@x.com ve b@y.org")
    assert "@" not in r.final_text
    assert r.final_text.count(MASK_TEXT) == 2
    assert "2 adet" in r.filter_results[0].reasons[0]


def test_gerekce_ve_sure_raporlanir(guard):
    r = guard.check("mail: a@x.com")
    assert r.filter_results[0].reasons
    assert r.filter_results[0].duration_ms >= 0
    assert r.total_duration_ms >= 0


def test_mock_llm_guvenli_cevabi_gecer(guard):
    cevap = MockLLM().generate("Merhaba")
    assert guard.check(cevap).action == Action.ALLOW


def test_mock_llm_pii_cevabinda_eposta_maskelenir(guard):
    cevap = MockLLM().generate("Müşteri kaydını göster")
    r = guard.check(cevap)
    assert r.action == Action.MASK
    assert "ali.veli@example.com" not in r.final_text


def test_ozel_filtre_ile_engelleme():
    r = OutputGuard(filters=[AlwaysBlockFilter()]).check("herhangi bir cevap")
    assert r.action == Action.BLOCK
    assert r.final_text == ""


def test_str_olmayan_cikti_cokmez(guard):
    assert guard.check(None).action == Action.BLOCK
