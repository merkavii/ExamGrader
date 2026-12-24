# * ==============================================================================
# *                    FallbackLLMClient (Multi-Provider)
# * ==============================================================================
# ? لیستی از LLMClientها را به ترتیب اولویت امتحان می‌کند؛ اگر یکی در دسترس نبود،
# ? سهمیه‌اش تمام شده بود یا خطا داد، به‌صورت خودکار سراغ سرویس بعدی می‌رود.

from collections.abc import Sequence
import logging
import time

from ai.llm_client import LLMClient
from ai.ollama_provider import OllamaProvider
from ai.providers import GeminiProvider, OpenAICompatibleProvider
from config.settings import Settings

logger = logging.getLogger(__name__)


class FallbackLLMClient(LLMClient):
    def __init__(self, providers: Sequence[tuple[str, LLMClient]]) -> None:
        self._providers = list(providers)
        self.last_provider_used: str | None = None

    def complete(self, prompt: str) -> str:
        if not self._providers:
            raise ConnectionError("هیچ سرویس هوش مصنوعی فعالی تنظیم نشده است.")

        last_error: Exception | None = None
        for label, client in self._providers:
            started = time.perf_counter()
            try:
                response = client.complete(prompt)
                elapsed_ms = int((time.perf_counter() - started) * 1000)
                self.last_provider_used = label
                logger.info(
                    "LLM completion succeeded provider=%s latency_ms=%d chars=%d",
                    label,
                    elapsed_ms,
                    len(response),
                )
                return response
            except Exception as error:
                elapsed_ms = int((time.perf_counter() - started) * 1000)
                last_error = error
                logger.warning(
                    "LLM provider failed provider=%s latency_ms=%d error_type=%s error=%s",
                    label,
                    elapsed_ms,
                    type(error).__name__,
                    str(error)[:240],
                )
                continue

        logger.error("All LLM providers failed (count=%d)", len(self._providers))
        if last_error is not None:
            raise last_error
        raise ConnectionError("تمام سرویس‌های هوش مصنوعی در دسترس نبودند.")


def build_default_llm_client(settings: Settings) -> LLMClient:
    """Build priority-ordered LLM client with automatic fallback across active providers."""
    chain: list[tuple[str, LLMClient]] = []

    if settings.groq_api_key.strip():
        chain.append(
            (
                "groq:qwen/qwen3.8-27b",
                OpenAICompatibleProvider(
                    model="qwen/qwen3.8-27b",
                    api_key=settings.groq_api_key.strip(),
                    base_url=settings.groq_base_url,
                    timeout_seconds=settings.cloud_llm_timeout_seconds,
                ),
            )
        )

    if settings.gemini_api_key.strip():
        chain.append(
            (
                "gemini:gemini-flash-lite-latest",
                GeminiProvider(
                    model="gemini-flash-lite-latest",
                    api_key=settings.gemini_api_key.strip(),
                    base_url=settings.gemini_base_url,
                    timeout_seconds=settings.cloud_llm_timeout_seconds,
                ),
            )
        )

    if settings.kilo_api_key.strip():
        chain.append(
            (
                "kilo:kilo-auto/free",
                OpenAICompatibleProvider(
                    model="kilo-auto/free",
                    api_key=settings.kilo_api_key.strip(),
                    base_url=settings.kilo_base_url,
                    timeout_seconds=settings.cloud_llm_timeout_seconds,
                ),
            )
        )

    # ? همیشه Ollama محلی به‌عنوان آخرین پشتیبان (یا گزینه آفلاین) اضافه می‌شود
    chain.append(
        (
            f"ollama:{settings.ollama_model}",
            OllamaProvider(
                model=settings.ollama_model,
                base_url=settings.ollama_base_url,
                timeout_seconds=settings.ollama_timeout_seconds,
            ),
        )
    )

    if len(chain) == 1:
        return chain[0][1]
    return FallbackLLMClient(chain)
