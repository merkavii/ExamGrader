# * ==============================================================================
# *            Cloud LLM Providers (Gemini & OpenAI-Compatible)
# * ==============================================================================
# ? هر Provider فقط Interface استاندارد LLMClient را پیاده‌سازی می‌کند تا
# ? AIExamAssistant و Graderها بدون هیچ تغییری با همه مدل‌ها کار کنند.
# ! هیچ API Key در لاگ یا پیام خطا نوشته نمی‌شود.

import requests

from ai.llm_client import LLMClient


class GeminiProvider(LLMClient):
    """Calls Google AI Studio Gemini REST API via x-goog-api-key header."""

    def __init__(
        self,
        model: str,
        api_key: str,
        base_url: str = "https://generativelanguage.googleapis.com/v1beta",
        timeout_seconds: int = 60,
    ) -> None:
        self._model = model
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._timeout_seconds = timeout_seconds

    def complete(self, prompt: str) -> str:
        url = f"{self._base_url}/models/{self._model}:generateContent"
        response = requests.post(
            url,
            headers={
                "x-goog-api-key": self._api_key,
                "Content-Type": "application/json",
            },
            json={
                "contents": [{"parts": [{"text": prompt}]}],
            },
            timeout=self._timeout_seconds,
        )
        response.raise_for_status()
        payload = response.json()
        candidates = payload.get("candidates") or []
        if not candidates:
            raise ValueError("پاسخی از Gemini دریافت نشد.")
        parts = candidates[0].get("content", {}).get("parts") or []
        text = "".join(part.get("text", "") for part in parts if isinstance(part, dict))
        if not text.strip():
            raise ValueError("پاسخ Gemini خالی است.")
        return text


class OpenAICompatibleProvider(LLMClient):
    """Calls OpenAI-compatible chat/completions endpoints (DeepSeek, Groq, Kilo AI, ...)."""

    def __init__(
        self,
        model: str,
        api_key: str,
        base_url: str,
        timeout_seconds: int = 60,
    ) -> None:
        self._model = model
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._timeout_seconds = timeout_seconds

    def complete(self, prompt: str) -> str:
        url = f"{self._base_url}/chat/completions"
        response = requests.post(
            url,
            headers={
                "Authorization": f"Bearer {self._api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": self._model,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.4,
            },
            timeout=self._timeout_seconds,
        )
        response.raise_for_status()
        payload = response.json()
        choices = payload.get("choices") or []
        if not choices:
            raise ValueError("پاسخی از سرویس AI دریافت نشد.")
        message = choices[0].get("message") or {}
        content = message.get("content")
        if isinstance(content, list):
            content = "".join(
                chunk.get("text", "") for chunk in content if isinstance(chunk, dict)
            )
        if not isinstance(content, str) or not content.strip():
            raise ValueError("پاسخ دریافت‌شده از مدل خالی است.")
        return content
