"""Google Gemini ve OpenAI istemcileri.

Yeni sağlayıcı eklemek için RemoteLLM'den türetip PROVIDERS sözlüğüne kaydedin.
"""

import re
from typing import Dict, Optional, Type

from safety_playground.llm.base import (
    MAX_OUTPUT_TOKENS,
    REMOTE_SYSTEM_PROMPT,
    LLMError,
    RemoteLLM,
    Transport,
    urllib_transport,
)


class GeminiClient(RemoteLLM):
    """Gemini API, generateContent uç noktası."""

    provider = "gemini"
    BASE_URL = "https://generativelanguage.googleapis.com/v1beta/models"

    def _request(self, prompt):
        if not re.fullmatch(r"[A-Za-z0-9._\-]+", self.model):
            raise LLMError("bad_request")
        payload = {
            "systemInstruction": {"parts": [{"text": REMOTE_SYSTEM_PROMPT}]},
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"maxOutputTokens": MAX_OUTPUT_TOKENS},
            "store": False,      # istek sağlayıcının proje loglarına kaydedilmesin
        }
        return f"{self.BASE_URL}/{self.model}:generateContent", {"x-goog-api-key": self._api_key}, payload

    def _extract(self, data):
        parts = data["candidates"][0]["content"]["parts"]
        return "".join(p.get("text", "") for p in parts if not p.get("thought"))


class OpenAIClient(RemoteLLM):
    """OpenAI Responses API."""

    provider = "openai"
    URL = "https://api.openai.com/v1/responses"

    def _request(self, prompt):
        payload = {
            "model": self.model, "instructions": REMOTE_SYSTEM_PROMPT, "input": prompt,
            "max_output_tokens": MAX_OUTPUT_TOKENS,
            "store": False,      # cevap sağlayıcıda saklanmasın
        }
        return self.URL, {"Authorization": f"Bearer {self._api_key}"}, payload

    def _extract(self, data):
        return "".join(c.get("text", "") for item in data["output"] if item.get("type") == "message"
                       for c in item["content"] if c.get("type") == "output_text")


PROVIDERS: Dict[str, Type[RemoteLLM]] = {"gemini": GeminiClient, "openai": OpenAIClient}


def create_client(provider: str, settings, transport: Optional[Transport] = None) -> RemoteLLM:
    """Ayarlardan istemci üretir; anahtar yoksa LLMError("auth") fırlatır."""
    if provider not in PROVIDERS:
        raise ValueError(f"Bilinmeyen sağlayıcı: {provider}")
    return PROVIDERS[provider](settings.api_key(provider) or "", settings.model(provider),
                               transport=transport or urllib_transport)
