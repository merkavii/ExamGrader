# * ==============================================================================
# *            AI Model Registry, Live Availability & Plan Gating
# * ==============================================================================
# ? تمام Providerها (Ollama, Gemini, Groq, Kilo AI, DeepSeek) از همین‌جا معرفی،
# ? به‌صورت موازی از نظر در دسترس بودن بررسی، و بر اساس پلن اشتراک معلم فیلتر می‌شوند.

from concurrent.futures import ThreadPoolExecutor
import threading
import time
from typing import Literal

from pydantic import BaseModel
import requests

from ai.llm_client import LLMClient
from ai.ollama_provider import OllamaProvider
from ai.providers import GeminiProvider, OpenAICompatibleProvider
from config.settings import Settings, get_settings

PlanTier = Literal["free", "pro", "school"]
AIProviderId = Literal["ollama", "gemini", "groq", "deepseek", "kilo"]

PLAN_RANK: dict[PlanTier, int] = {
    "free": 0,
    "pro": 1,
    "school": 2,
}

PLAN_LABEL_FA: dict[PlanTier, str] = {
    "free": "پایه (رایگان)",
    "pro": "حرفه‌ای (Pro)",
    "school": "مدرسه و آموزشگاه",
}


class AIModelSpec(BaseModel):
    id: str
    provider: AIProviderId
    model_name: str
    label: str
    provider_label: str
    description: str
    min_plan: PlanTier
    badge: str | None = None


class AIModelOption(AIModelSpec):
    configured: bool
    available: bool
    allowed: bool
    reason: str | None = None


class AIModelsResponse(BaseModel):
    effective_plan: PlanTier
    is_unrestricted: bool
    models: list[AIModelOption]
    default_model_id: str | None = None


MODEL_CATALOG: tuple[AIModelSpec, ...] = (
    # --- Groq (سریع و رایگان) ---
    AIModelSpec(
        id="groq:qwen/qwen3.8-27b",
        provider="groq",
        model_name="qwen/qwen3.8-27b",
        label="Qwen 3.8 27B",
        provider_label="Groq",
        description="پاسخ‌دهی بسیار سریع و کیفیت مناسب فارسی",
        min_plan="free",
        badge="سریع",
    ),
    AIModelSpec(
        id="groq:openai/gpt-oss-120b",
        provider="groq",
        model_name="openai/gpt-oss-120b",
        label="GPT-OSS 120B",
        provider_label="Groq",
        description="مدل ۱۲۰ میلیاردی قوی با سرعت بالای Groq",
        min_plan="pro",
        badge="قدرتمند",
    ),
    # --- Kilo AI ---
    AIModelSpec(
        id="kilo:kilo-auto/free",
        provider="kilo",
        model_name="kilo-auto/free",
        label="Kilo Auto Free",
        provider_label="Kilo AI",
        description="انتخاب خودکار بهترین مدل رایگان فعال",
        min_plan="free",
        badge="رایگان",
    ),
    AIModelSpec(
        id="kilo:upstage/solar-mini-4-5-free",
        provider="kilo",
        model_name="upstage/solar-mini-4-5-free",
        label="Solar Mini 4.5 Free",
        provider_label="Kilo AI",
        description="مدل سبک و سریع رایگان روی گیت‌وی Kilo",
        min_plan="free",
        badge="رایگان",
    ),
    # --- Google Gemini ---
    AIModelSpec(
        id="gemini:gemini-flash-lite-latest",
        provider="gemini",
        model_name="gemini-flash-lite-latest",
        label="Gemini Flash Lite",
        provider_label="Gemini",
        description="سریع و پایدار روی نسخه رایگان Google AI Studio",
        min_plan="free",
        badge="رایگان",
    ),
    AIModelSpec(
        id="gemini:gemini-3-flash-preview",
        provider="gemini",
        model_name="gemini-3-flash-preview",
        label="Gemini 3 Flash",
        provider_label="Gemini",
        description="کیفیت عالی در زبان فارسی و طراحی سؤال تحلیلی",
        min_plan="pro",
        badge="پیشنهادی",
    ),
    AIModelSpec(
        id="gemini:gemini-pro-latest",
        provider="gemini",
        model_name="gemini-pro-latest",
        label="Gemini Pro Latest",
        provider_label="Gemini",
        description="قوی‌ترین مدل Gemini (نیازمند سهمیه یا بیلینگ فعال)",
        min_plan="school",
        badge="پیشرفته",
    ),
    # --- DeepSeek ---
    AIModelSpec(
        id="deepseek:deepseek-flash",
        provider="deepseek",
        model_name="deepseek-flash",
        label="DeepSeek Flash",
        provider_label="DeepSeek",
        description="سریع و مقرون‌به‌صرفه برای طراحی و تصحیح آزمون",
        min_plan="pro",
        badge="Pro",
    ),
    AIModelSpec(
        id="deepseek:deepseek-v4-pro",
        provider="deepseek",
        model_name="deepseek-v4-pro",
        label="DeepSeek V4 Pro",
        provider_label="DeepSeek",
        description="استدلال بسیار قوی برای سؤالات تشریحی و پیچیده",
        min_plan="school",
        badge="پیشرفته",
    ),
    # --- Ollama (محلی روی سیستم) ---
    AIModelSpec(
        id="ollama:qwen2.5:3b",
        provider="ollama",
        model_name="qwen2.5:3b",
        label="Qwen 2.5 3B",
        provider_label="Ollama (محلی)",
        description="اجرای آفلاین روی سیستم شما (سبک)",
        min_plan="free",
        badge="محلی",
    ),
    AIModelSpec(
        id="ollama:qwen2.5:7b",
        provider="ollama",
        model_name="qwen2.5:7b",
        label="Qwen 2.5 7B",
        provider_label="Ollama (محلی)",
        description="اجرای آفلاین با کیفیت فارسی بالاتر روی سیستم شما",
        min_plan="pro",
        badge="محلی",
    ),
)

MODEL_BY_ID: dict[str, AIModelSpec] = {spec.id: spec for spec in MODEL_CATALOG}


class ModelAccessError(Exception):
    def __init__(self, message: str, status_code: int = 403) -> None:
        super().__init__(message)
        self.status_code = status_code


class _ProviderProbeResult(BaseModel):
    configured: bool
    available: bool
    models: set[str] | None = None  # None means all catalog models assumed if available
    reason: str | None = None


_cache_lock = threading.Lock()
_probe_cache: tuple[float, dict[AIProviderId, _ProviderProbeResult]] | None = None


def normalize_plan(plan: str | None) -> PlanTier:
    if plan in ("free", "pro", "school"):
        return plan
    return "free"


def is_unrestricted_user(username: str | None, settings: Settings) -> bool:
    if not username:
        return False
    allowed_admins = {u.strip().lower() for u in settings.ai_admin_usernames if u.strip()}
    return username.strip().lower() in allowed_admins


def _probe_ollama(settings: Settings) -> _ProviderProbeResult:
    try:
        resp = requests.get(f"{settings.ollama_base_url.rstrip('/')}/api/tags", timeout=3)
        if not resp.ok:
            return _ProviderProbeResult(
                configured=True, available=False, reason="Ollama پاسخ معتبر نداد."
            )
        names = {
            str(m.get("name", ""))
            for m in (resp.json().get("models") or [])
            if isinstance(m, dict)
        }
        return _ProviderProbeResult(configured=True, available=True, models=names)
    except requests.RequestException:
        return _ProviderProbeResult(
            configured=True, available=False, reason="سرویس Ollama اجرا نیست."
        )


def _probe_gemini(settings: Settings) -> _ProviderProbeResult:
    key = settings.gemini_api_key.strip()
    if not key:
        return _ProviderProbeResult(
            configured=False, available=False, reason="کلید API تنظیم نشده است."
        )
    try:
        resp = requests.get(
            f"{settings.gemini_base_url.rstrip('/')}/models",
            headers={"x-goog-api-key": key},
            timeout=5,
        )
        if resp.status_code in (401, 403):
            return _ProviderProbeResult(
                configured=True, available=False, reason="کلید Gemini نامعتبر یا غیرمجاز است."
            )
        if not resp.ok:
            return _ProviderProbeResult(
                configured=True, available=False, reason="Gemini در دسترس نیست."
            )
        names = {
            str(m.get("name", "")).replace("models/", "")
            for m in (resp.json().get("models") or [])
            if isinstance(m, dict) and "generateContent" in (m.get("supportedGenerationMethods") or [])
        }
        return _ProviderProbeResult(configured=True, available=True, models=names)
    except requests.RequestException:
        return _ProviderProbeResult(
            configured=True, available=False, reason="عدم دسترسی به سرور Gemini."
        )


def _probe_openai_compatible(
    api_key: str,
    base_url: str,
    provider_label: str,
) -> _ProviderProbeResult:
    key = api_key.strip()
    if not key:
        return _ProviderProbeResult(
            configured=False, available=False, reason="کلید API تنظیم نشده است."
        )
    try:
        resp = requests.get(
            f"{base_url.rstrip('/')}/models",
            headers={"Authorization": f"Bearer {key}"},
            timeout=5,
        )
        if resp.status_code in (401, 403):
            return _ProviderProbeResult(
                configured=True,
                available=False,
                reason=f"کلید {provider_label} نامعتبر یا غیرمجاز است.",
            )
        if not resp.ok:
            return _ProviderProbeResult(
                configured=True, available=False, reason=f"{provider_label} در دسترس نیست."
            )
        names = {
            str(m.get("id", ""))
            for m in (resp.json().get("data") or [])
            if isinstance(m, dict)
        }
        return _ProviderProbeResult(configured=True, available=True, models=names)
    except requests.RequestException:
        return _ProviderProbeResult(
            configured=True, available=False, reason=f"عدم دسترسی به سرور {provider_label}."
        )


def _probe_deepseek(settings: Settings) -> _ProviderProbeResult:
    key = settings.deepseek_api_key.strip()
    if not key:
        return _ProviderProbeResult(
            configured=False, available=False, reason="کلید API تنظیم نشده است."
        )
    # ? DeepSeek روی /user/balance بدون مصرف توکن موجودی واقعی حساب را برمی‌گرداند
    root_url = settings.deepseek_base_url.rstrip("/")
    if root_url.endswith("/v1"):
        root_url = root_url[:-3]
    try:
        resp = requests.get(
            f"{root_url}/user/balance",
            headers={"Authorization": f"Bearer {key}"},
            timeout=5,
        )
        if resp.status_code in (401, 403):
            return _ProviderProbeResult(
                configured=True, available=False, reason="کلید DeepSeek نامعتبر است."
            )
        if not resp.ok:
            return _ProviderProbeResult(
                configured=True, available=False, reason="DeepSeek در دسترس نیست."
            )
        data = resp.json()
        if not data.get("is_available", False):
            return _ProviderProbeResult(
                configured=True,
                available=False,
                reason="موجودی حساب DeepSeek کافی نیست ($0.00).",
            )
        return _ProviderProbeResult(configured=True, available=True, models=None)
    except requests.RequestException:
        return _ProviderProbeResult(
            configured=True, available=False, reason="عدم دسترسی به سرور DeepSeek."
        )


def _get_provider_probes(settings: Settings, refresh: bool = False) -> dict[AIProviderId, _ProviderProbeResult]:
    global _probe_cache
    now = time.monotonic()
    with _cache_lock:
        if (
            not refresh
            and _probe_cache is not None
            and (now - _probe_cache[0]) < settings.ai_health_cache_ttl_seconds
        ):
            return _probe_cache[1]

    probes: dict[AIProviderId, _ProviderProbeResult] = {}
    tasks = {
        "ollama": lambda: _probe_ollama(settings),
        "gemini": lambda: _probe_gemini(settings),
        "groq": lambda: _probe_openai_compatible(settings.groq_api_key, settings.groq_base_url, "Groq"),
        "kilo": lambda: _probe_openai_compatible(settings.kilo_api_key, settings.kilo_base_url, "Kilo AI"),
        "deepseek": lambda: _probe_deepseek(settings),
    }
    with ThreadPoolExecutor(max_workers=5) as executor:
        futures = {pid: executor.submit(fn) for pid, fn in tasks.items()}
        for pid, fut in futures.items():
            try:
                probes[pid] = fut.result(timeout=6)  # type: ignore[index]
            except Exception:
                probes[pid] = _ProviderProbeResult(  # type: ignore[index]
                    configured=True, available=False, reason="زمان بررسی وضعیت تمام شد."
                )

    with _cache_lock:
        _probe_cache = (now, probes)
    return probes


def clear_probe_cache() -> None:
    global _probe_cache
    with _cache_lock:
        _probe_cache = None


def list_available_models(
    settings: Settings,
    username: str | None = None,
    requested_plan: str | None = None,
    refresh: bool = False,
) -> AIModelsResponse:
    unrestricted = is_unrestricted_user(username, settings)
    effective_plan: PlanTier = "school" if unrestricted else normalize_plan(requested_plan)
    probes = _get_provider_probes(settings, refresh=refresh)

    options: list[AIModelOption] = []
    for spec in MODEL_CATALOG:
        probe = probes[spec.provider]
        available = probe.available and (
            probe.models is None or spec.model_name in probe.models
        )
        allowed = unrestricted or (PLAN_RANK[effective_plan] >= PLAN_RANK[spec.min_plan])

        reason: str | None = None
        if not probe.configured:
            reason = probe.reason or "کلید API تنظیم نشده است."
        elif not probe.available:
            reason = probe.reason or "سرویس در دسترس نیست."
        elif probe.models is not None and spec.model_name not in probe.models:
            reason = "این مدل روی سرویس فعال یافت نشد."
        elif not allowed:
            reason = f"نیاز به اشتراک {PLAN_LABEL_FA[spec.min_plan]}"

        options.append(
            AIModelOption(
                **spec.model_dump(),
                configured=probe.configured,
                available=available,
                allowed=allowed,
                reason=reason,
            )
        )

    # انتخاب پیش‌فرض: اولین مدل آماده و مجاز (ترجیحاً سریع و پایدار)
    default_id = next(
        (opt.id for opt in options if opt.available and opt.allowed),
        None,
    )
    return AIModelsResponse(
        effective_plan=effective_plan,
        is_unrestricted=unrestricted,
        models=options,
        default_model_id=default_id,
    )


def resolve_model_client(
    model_id: str,
    settings: Settings,
    username: str | None = None,
    requested_plan: str | None = None,
) -> tuple[LLMClient, AIModelSpec]:
    spec = MODEL_BY_ID.get(model_id)
    if spec is None:
        raise ModelAccessError("مدل انتخاب‌شده در سامانه تعریف نشده است.", status_code=400)

    unrestricted = is_unrestricted_user(username, settings)
    effective_plan: PlanTier = "school" if unrestricted else normalize_plan(requested_plan)
    if not unrestricted and PLAN_RANK[effective_plan] < PLAN_RANK[spec.min_plan]:
        raise ModelAccessError(
            f"استفاده از «{spec.label}» نیاز به اشتراک {PLAN_LABEL_FA[spec.min_plan]} دارد.",
            status_code=403,
        )

    if spec.provider == "ollama":
        return (
            OllamaProvider(
                model=spec.model_name,
                base_url=settings.ollama_base_url,
                timeout_seconds=settings.ollama_timeout_seconds,
            ),
            spec,
        )

    if spec.provider == "gemini":
        if not settings.gemini_api_key.strip():
            raise ModelAccessError("کلید API سرویس Gemini تنظیم نشده است.", status_code=503)
        return (
            GeminiProvider(
                model=spec.model_name,
                api_key=settings.gemini_api_key.strip(),
                base_url=settings.gemini_base_url,
                timeout_seconds=settings.cloud_llm_timeout_seconds,
            ),
            spec,
        )

    if spec.provider == "groq":
        if not settings.groq_api_key.strip():
            raise ModelAccessError("کلید API سرویس Groq تنظیم نشده است.", status_code=503)
        return (
            OpenAICompatibleProvider(
                model=spec.model_name,
                api_key=settings.groq_api_key.strip(),
                base_url=settings.groq_base_url,
                timeout_seconds=settings.cloud_llm_timeout_seconds,
            ),
            spec,
        )

    if spec.provider == "kilo":
        if not settings.kilo_api_key.strip():
            raise ModelAccessError("کلید API سرویس Kilo AI تنظیم نشده است.", status_code=503)
        return (
            OpenAICompatibleProvider(
                model=spec.model_name,
                api_key=settings.kilo_api_key.strip(),
                base_url=settings.kilo_base_url,
                timeout_seconds=settings.cloud_llm_timeout_seconds,
            ),
            spec,
        )

    if spec.provider == "deepseek":
        if not settings.deepseek_api_key.strip():
            raise ModelAccessError("کلید API سرویس DeepSeek تنظیم نشده است.", status_code=503)
        return (
            OpenAICompatibleProvider(
                model=spec.model_name,
                api_key=settings.deepseek_api_key.strip(),
                base_url=settings.deepseek_base_url,
                timeout_seconds=settings.cloud_llm_timeout_seconds,
            ),
            spec,
        )

    raise ModelAccessError("سرویس‌دهنده پشتیبانی نمی‌شود.", status_code=400)
