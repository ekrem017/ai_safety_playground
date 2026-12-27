"""Testler gerçek API anahtarlarını okumaz ve internete çıkmaz."""

import pytest

from safety_playground.llm import base, settings


@pytest.fixture(autouse=True)
def yalitilmis_llm_ortami(monkeypatch, tmp_path):
    for ad in (*settings.KEY_NAMES.values(), *settings.MODEL_NAMES.values()):
        monkeypatch.delenv(ad, raising=False)
    monkeypatch.setenv(settings.ENV_FILE_VARIABLE, str(tmp_path / "yok.env"))

    def ag_yok(*args, **kwargs):
        raise AssertionError("Test internete çıkmaya çalıştı")

    monkeypatch.setattr(base.urllib.request, "build_opener", ag_yok)
