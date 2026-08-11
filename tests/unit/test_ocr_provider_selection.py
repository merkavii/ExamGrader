# * ==============================================================================
# *              Tests: OCR Provider Selection (select_ocr_client)
# * ==============================================================================
# ? تأیید الزام ۷: انتخاب Provider واقعاً از configuration خوانده می‌شود -
# ? بدون بالا آوردن FastAPI یا هیچ Depends ای.

from app.dependencies import select_ocr_client
from config.settings import Settings
from ocr.tesseract_ocr_client import TesseractOCRClient
from ocr.vision_llm_ocr_client import VisionLLMOCRClient


def test_default_provider_is_tesseract():
    settings = Settings()
    client = select_ocr_client(settings)
    assert isinstance(client, TesseractOCRClient)


def test_ocr_provider_tesseract_selects_tesseract_client():
    settings = Settings(ocr_provider="tesseract", ocr_language="eng")
    client = select_ocr_client(settings)
    assert isinstance(client, TesseractOCRClient)


def test_ocr_provider_vision_llm_selects_vision_client():
    settings = Settings(ocr_provider="vision_llm", vision_ocr_model="llava")
    client = select_ocr_client(settings)
    assert isinstance(client, VisionLLMOCRClient)


def test_unknown_provider_falls_back_to_tesseract_instead_of_crashing():
    # ! یک typo در تنظیمات (مثلاً "vison_llm") نباید کل سرویس را از کار بیندازد
    settings = Settings(ocr_provider="something_unexpected")
    client = select_ocr_client(settings)
    assert isinstance(client, TesseractOCRClient)


def test_vision_llm_uses_configured_model_not_hardcoded():
    settings = Settings(ocr_provider="vision_llm", vision_ocr_model="my-custom-vision-model")
    client = select_ocr_client(settings)
    assert isinstance(client, VisionLLMOCRClient)
    assert client._model == "my-custom-vision-model"  # noqa: SLF001 - تست داخلی عمدی
