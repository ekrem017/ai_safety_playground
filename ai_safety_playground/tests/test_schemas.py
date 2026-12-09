"""schemas.py için testler."""

import pytest

from safety_playground.schemas import Action, FilterResult, GuardResult, combine_actions


def test_filter_result_gecerli_puan():
    r = FilterResult(filter_name="Test", action=Action.ALLOW, risk_score=0.5)
    assert r.risk_score == 0.5
    assert r.reasons == []  # Varsayılan boş liste


@pytest.mark.parametrize("puan", [-0.1, 1.1, 5])
def test_filter_result_gecersiz_puan_hata_verir(puan):
    with pytest.raises(ValueError):
        FilterResult(filter_name="Test", action=Action.ALLOW, risk_score=puan)


def test_filter_result_sinir_degerleri_kabul_edilir():
    FilterResult(filter_name="Test", action=Action.ALLOW, risk_score=0.0)
    FilterResult(filter_name="Test", action=Action.BLOCK, risk_score=1.0)


def test_combine_actions_oncelik_sirasi():
    assert combine_actions([Action.ALLOW, Action.MASK]) == Action.MASK
    assert combine_actions([Action.MASK, Action.BLOCK, Action.ALLOW]) == Action.BLOCK
    assert combine_actions([Action.ALLOW, Action.ALLOW]) == Action.ALLOW


def test_combine_actions_bos_liste():
    assert combine_actions([]) == Action.ALLOW


def test_guard_result_olusturma():
    g = GuardResult(action=Action.ALLOW, risk_score=0.0, final_text="merhaba")
    assert g.filter_results == []
    assert g.total_duration_ms == 0.0
