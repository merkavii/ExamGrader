# * ==============================================================================
# *                              Settings
# * ==============================================================================

from functools import lru_cache
from pathlib import Path
import shutil
from typing import Literal

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


def _default_tesseract_cmd() -> str | None:
    found = shutil.which("tesseract")
    if found:
        return found
    win_default = Path(r"D:\Tesseract-OCR\tesseract.exe")
    if win_default.exists():
        return str(win_default)
    return None


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    environment: Literal["development", "production"] = "development"
    require_teacher_auth: bool = False
    allow_demo_plan_switching: bool = True

    database_url: str = "sqlite:///./exam_grader.db"
    ollama_model: str = "qwen2.5:7b"
    ollama_base_url: str = "http://localhost:11434"
    ollama_timeout_seconds: int = 60

    # ? کلیدها و آدرس‌های Providerهای ابری هوش مصنوعی (فقط از env خوانده می‌شوند، هرگز در کد ذخیره نمی‌شوند)
    gemini_api_key: str = Field(
        default="",
        validation_alias=AliasChoices("EXAM_GRADER_GEMINI_API_KEY", "GEMINI_API_KEY"),
    )
    gemini_base_url: str = "https://generativelanguage.googleapis.com/v1beta"

    deepseek_api_key: str = Field(
        default="",
        validation_alias=AliasChoices("EXAM_GRADER_DEEPSEEK_API_KEY", "DEEPSEEK_API_KEY"),
    )
    deepseek_base_url: str = "https://api.deepseek.com/v1"

    groq_api_key: str = Field(
        default="",
        validation_alias=AliasChoices("EXAM_GRADER_GROQ_API_KEY", "GROQ_API_KEY"),
    )
    groq_base_url: str = "https://api.groq.com/openai/v1"

    kilo_api_key: str = Field(
        default="",
        validation_alias=AliasChoices("EXAM_GRADER_KILO_API_KEY", "KILO_API_KEY"),
    )
    kilo_base_url: str = "https://api.kilo.ai/api/gateway"

    cloud_llm_timeout_seconds: int = 60
    ai_health_cache_ttl_seconds: int = 60

    # ? کاربرانی که فعلاً به تمام مدل‌ها و امکانات AI دسترسی کامل دارند
    ai_admin_usernames: list[str] = ["alireza"]

    # ? لیست origin های مجاز برای CORS - در محیط واقعی از env به دامنه Frontend محدود شود.
    cors_allowed_origins: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]

    # ? مسیر باینری Tesseract OCR و زبان‌های پشتیبانی‌شده (تشخیص خودکار روی لینوکس/ویندوز)
    tesseract_cmd: str | None = Field(default_factory=_default_tesseract_cmd)
    ocr_language: str = "fas+eng"

    # ? کدام پیاده‌سازی OCRClient استفاده شود: "tesseract" یا "vision_llm"
    ocr_provider: str = "tesseract"
    vision_ocr_model: str = "llava"
    vision_ocr_timeout_seconds: int = 120

    # ? محدودیت حجم فایل آپلودی (پیش‌فرض ۱۵ مگابایت) و آستانه‌های تصمیم‌گیری
    max_upload_size_bytes: int = 15 * 1024 * 1024
    confidence_auto_accept_threshold: float = 90.0
    confidence_review_threshold: float = 70.0
    short_answer_similarity_threshold: float = 0.85

    # ? احراز هویت و توکن‌ها (در محیط واقعی از متغیر محیطی AUTH_SECRET_KEY خوانده شود)
    auth_secret_key: str = ""
    auth_token_expire_hours: int = 168
    auth_rate_limit_max_attempts: int = 15
    auth_rate_limit_window_seconds: int = 60


@lru_cache
def get_settings() -> Settings:
    return Settings()
