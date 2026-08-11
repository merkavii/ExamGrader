# * ==============================================================================
# *              VisionLLMOCRClient (Second OCRClient Implementation)
# * ==============================================================================
# ? پیاده‌سازی دوم OCRClient - به‌جای Tesseract سنتی، از یک مدل زبانی چندوجهی
# ? (Vision LLM) روی همان سرور Ollama پروژه استفاده می‌کند. برای دست‌خط
# ? (به‌خصوص فارسی که پیوسته و وابسته‌به‌context است)، این مدل‌ها معمولاً بسیار
# ? بهتر از OCR سنتی عمل می‌کنند چون از سیاق معنایی کمک می‌گیرند، نه فقط شکل
# ? پیکسلی حروف.
#
# ! این کلاس عمداً مستقل از ai/llm_client.py و ai/ollama_provider.py است: آن
# ! Interface فقط prompt متنی می‌گیرد (LLMClient.complete(prompt: str) -> str)
# ! و برای ارسال تصویر مناسب نیست. Ollama برای مدل‌های چندوجهی یک فیلد جداگانه
# ! "images" در همان endpoint /api/generate دارد. جدا نگه‌داشتن این کلاس یعنی
# ! هیچ‌کدام از Grader های موجود (EssayGrader/ShortAnswerGrader که به LLMClient
# ! متکی‌اند) کوچک‌ترین لمسی نمی‌خورند.
#
# ! مثل TesseractOCRClient، هیچ Exception ای از extract_text بیرون نمی‌رود -
# ! هر خطای ارتباطی/تفسیر پاسخ به یک OCRResult خالی و confidence=0 تبدیل
# ? می‌شود، دقیقاً همان الگوی مدیریت خطا که در EssayGrader/ShortAnswerGrader
# ? هم استفاده شده (تا AnswerSheetExtractor مجبور به Try/Except اضافه نشود).

import base64

import requests

from ai.json_response_parser import parse_json_response
from ocr.ocr_client import OCRClient, OCRLine, OCRResult
from ocr.vision_ocr_prompt import build_vision_ocr_prompt


class VisionLLMOCRClient(OCRClient):
    def __init__(self, model: str, base_url: str, timeout_seconds: int = 120) -> None:
        # ? model و base_url هر دو از بیرون تزریق می‌شوند (از config/settings.py
        # ? در app/dependencies.py) - هیچ نام مدلی اینجا Hard-code نشده.
        self._model = model
        self._base_url = base_url.rstrip("/")
        self._timeout_seconds = timeout_seconds

    def extract_text(self, image_bytes: bytes) -> OCRResult:
        try:
            raw_response = self._call_ollama_vision(image_bytes)
            parsed = parse_json_response(raw_response)
            lines = self._parse_lines(parsed)
        except (
            requests.exceptions.RequestException,
            ValueError,
            KeyError,
            TypeError,
        ):
            # ! اتصال قطع باشد، پاسخ JSON نامعتبر باشد، یا ساختار غیرمنتظره
            # ! باشد - در همه حالت‌ها یک نتیجه خالی و کاملاً کم‌اعتماد برمی‌گردد،
            # ! نه یک Exception که کل تصحیح آن دانش‌آموز را متوقف کند.
            return OCRResult(lines=[], overall_confidence=0.0)

        overall_confidence = (
            sum(line.confidence for line in lines) / len(lines) if lines else 0.0
        )
        return OCRResult(lines=lines, overall_confidence=overall_confidence)

    def _call_ollama_vision(self, image_bytes: bytes) -> str:
        encoded_image = base64.b64encode(image_bytes).decode("utf-8")
        response = requests.post(
            f"{self._base_url}/api/generate",
            json={
                "model": self._model,
                "prompt": build_vision_ocr_prompt(),
                "images": [encoded_image],
                "stream": False,
            },
            timeout=self._timeout_seconds,
        )
        response.raise_for_status()
        return response.json()["response"]

    @staticmethod
    def _parse_lines(parsed_response: dict) -> list[OCRLine]:
        raw_lines = parsed_response.get("lines", [])
        if not isinstance(raw_lines, list):
            raise ValueError("'lines' field must be a list")

        lines = []
        for item in raw_lines:
            text = str(item.get("text", "")).strip()
            if not text:
                # ? خط خالی که مدل برگردانده - چیزی برای نمایش/تصمیم‌گیری ندارد
                continue
            # ! confidence دقیقاً همانی است که مدل گزارش داده - اینجا هیچ
            # ! تلاشی برای "بهبود" یا نادیده گرفتن اطمینان پایین مدل نمی‌شود؛
            # ! طبق الزام صریح پروژه، حدس نامطمئن باید نامطمئن باقی بماند.
            confidence = max(0.0, min(100.0, float(item.get("confidence", 0))))
            lines.append(OCRLine(text=text, confidence=confidence))
        return lines
