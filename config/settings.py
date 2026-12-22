# * ==============================================================================
# *                              Settings
# * ==============================================================================

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str = "sqlite:///./exam_grader.db"
    ollama_model: str = "qwen2.5:3b"
    ollama_base_url: str = "http://localhost:11434"
    ollama_timeout_seconds: int = 60

    # ? لیست origin های مجاز برای CORS - در محیط واقعی به دامنه Frontend محدود شود.
    cors_allowed_origins: list[str] = ["*"]

    # ? مسیر باینری Tesseract OCR و زبان‌های پشتیبانی‌شده
    tesseract_cmd: str | None = r"D:\Tesseract-OCR\tesseract.exe"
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


@lru_cache
def get_settings() -> Settings:
    return Settings()
