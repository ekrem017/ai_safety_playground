"""API ayarları: ortam değişkeni > .env dosyası > Streamlit Secrets.

Anahtarlar yalnızca bellekte tutulur; `repr` çıktısında gizlenir.
"""

import os
from pathlib import Path
from typing import Dict, Mapping, Optional

PROJECT_ROOT = Path(__file__).resolve().parents[3]
ENV_FILE_VARIABLE = "SAFETY_PLAYGROUND_ENV_FILE"    # farklı bir .env konumu için

KEY_NAMES = {"gemini": "GEMINI_API_KEY", "openai": "OPENAI_API_KEY"}
MODEL_NAMES = {"gemini": "GEMINI_MODEL", "openai": "OPENAI_MODEL"}
DEFAULT_MODELS = {"gemini": "gemini-3.8-flash", "openai": "gpt-6.1-terra"}
_ALL_NAMES = (*KEY_NAMES.values(), *MODEL_NAMES.values())


def read_env_file(path: Path) -> Dict[str, str]:
    """Basit KEY=değer dosyası okur; yorumları ve tırnakları temizler."""
    values: Dict[str, str] = {}
    try:
        lines = Path(path).read_text(encoding="utf-8-sig").splitlines()
    except (OSError, UnicodeDecodeError):
        return values
    for line in lines:
        name, separator, value = line.strip().partition("=")
        if separator and not name.startswith("#"):
            values[name.strip()] = value.strip().strip("\"'")
    return values


class LLMSettings:
    def __init__(self, values: Mapping[str, str]):
        self._values = {k: str(v).strip() for k, v in values.items() if k in _ALL_NAMES and str(v).strip()}

    def api_key(self, provider: str) -> Optional[str]:
        return self._values.get(KEY_NAMES[provider])

    def has_key(self, provider: str) -> bool:
        return self.api_key(provider) is not None

    def model(self, provider: str) -> str:
        return self._values.get(MODEL_NAMES[provider], DEFAULT_MODELS[provider])

    def __repr__(self) -> str:
        return f"LLMSettings(gemini={self.has_key('gemini')}, openai={self.has_key('openai')})"


def load_settings(secrets: Optional[Mapping[str, str]] = None,
                  environ: Optional[Mapping[str, str]] = None) -> LLMSettings:
    environ = os.environ if environ is None else environ
    env_file = Path(environ.get(ENV_FILE_VARIABLE) or PROJECT_ROOT / ".env")
    merged: Dict[str, str] = {}
    for source in (secrets or {}, read_env_file(env_file), environ):   # sonraki kaynak öncekini ezer
        merged.update({k: source[k] for k in _ALL_NAMES if source.get(k)})
    return LLMSettings(merged)
