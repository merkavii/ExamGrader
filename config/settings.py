# * ==============================================================================
# *                              Settings
# * ==============================================================================

from functools import lru_cache

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = "sqlite:///./exam_grader.db"
    ollama_model: str = "llama3"
    ollama_base_url: str = "http://localhost:11434"

    # ? لیست origin های مجاز برای CORS - پیش‌فرض "*" (همه) چون این پروژه
    # ! فعلاً هیچ احراز هویتی ندارد و صرفاً برای دمو/مسابقه استفاده می‌شود.
    # ! قبل از استقرار واقعی (production)، این باید به دامنه دقیق Frontend
    # ! محدود شود، نه "*".
    cors_allowed_origins: list[str] = ["*"]

    # ? زبان(های) Tesseract - "fas+eng" نیاز به نصب بسته tesseract-ocr-fas دارد
    # ! (از طریق apt). بدون آن، تشخیص متن فارسی نادرست خواهد بود؛ این تنظیم
    # ! باعث می‌شود بدون تغییر کد بشود بین حالت‌ها سوییچ کرد.
    ocr_language: str = "fas+eng"

    # ? کدام پیاده‌سازی OCRClient استفاده شود - "tesseract" (سریع، محلی، برای
    # ? متن چاپی) یا "vision_llm" (کندتر، برای دست‌خط - به‌خصوص فارسی - بهتر).
    # ! این دو گزینه امکان مقایسه کیفیت را روی برگه‌های واقعی می‌دهند بدون
    # ! تغییر کد؛ فقط همین مقدار عوض شود.
    ocr_provider: str = "tesseract"

    # ? نام مدل چندوجهی روی همان سرور Ollama - عمداً از ollama_model (مدل
    # ! متنی برای تصحیح) جدا نگه داشته شده، چون معمولاً مدل تصحیح و مدل
    # ! خواندن تصویر یکی نیستند. Hard-code نشده - از همین تنظیم می‌آید.
    vision_ocr_model: str = "llava"


@lru_cache
def get_settings() -> Settings:
    # ? lru_cache یعنی Settings فقط یک‌بار خوانده می‌شود، نه در هر request
    return Settings()
