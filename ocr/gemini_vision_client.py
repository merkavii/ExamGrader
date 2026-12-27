# * ==============================================================================
# *            Gemini Vision Handwriting OCR & Sheet Extractor
# * ==============================================================================
# ? استخراج متن دست‌نویس فارسی/انگلیسی از عکس برگه امتحانی یا عکس تک‌سؤال
# ? با استفاده از Google Gemini Vision (بدون نیاز به دانلود هیچ مدل محلی).

from __future__ import annotations

import base64
import json

import requests

from ai.json_response_parser import parse_json_response
from config.settings import Settings, get_settings
from domain.models.enums import QuestionType
from domain.models.exam import Question
from domain.models.student import AnswerContent
from extraction.answer_sheet_extractor import (
    AnswerSheetExtractionResult,
    ExtractedAnswer,
)
from normalization.number_normalizer import parse_number

_DEFAULT_VISION_MODELS = ("gemini-flash-lite-latest", "gemini-3-flash-preview")


class GeminiVisionError(Exception):
    """Raised when Gemini Vision extraction cannot be completed."""


def _detect_mime(image_bytes: bytes, fallback: str | None = None) -> str:
    if image_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if image_bytes.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if image_bytes.startswith(b"RIFF") and image_bytes[8:12] == b"WEBP":
        return "image/webp"
    if fallback and fallback.startswith("image/"):
        return fallback
    return "image/jpeg"


def _call_gemini_vision(
    image_bytes: bytes,
    prompt: str,
    mime_type: str | None = None,
    settings: Settings | None = None,
) -> str:
    cfg = settings or get_settings()
    api_key = cfg.gemini_api_key.strip()
    if not api_key:
        raise GeminiVisionError("کلید API سرویس Gemini برای خواندن عکس تنظیم نشده است.")

    encoded = base64.b64encode(image_bytes).decode("utf-8")
    resolved_mime = _detect_mime(image_bytes, mime_type)
    base_url = cfg.gemini_base_url.rstrip("/")

    last_error: str = "سرویس Gemini Vision پاسخ نداد."
    for model in _DEFAULT_VISION_MODELS:
        try:
            resp = requests.post(
                f"{base_url}/models/{model}:generateContent",
                headers={
                    "x-goog-api-key": api_key,
                    "Content-Type": "application/json",
                },
                json={
                    "contents": [
                        {
                            "parts": [
                                {"text": prompt},
                                {
                                    "inline_data": {
                                        "mime_type": resolved_mime,
                                        "data": encoded,
                                    }
                                },
                            ]
                        }
                    ]
                },
                timeout=max(30, cfg.cloud_llm_timeout_seconds),
            )
            if not resp.ok:
                last_error = f"خطای {resp.status_code} از سرویس Gemini ({model})."
                continue
            candidates = resp.json().get("candidates") or []
            if not candidates:
                last_error = "پاسخی از Gemini دریافت نشد."
                continue
            parts = candidates[0].get("content", {}).get("parts") or []
            text = "".join(p.get("text", "") for p in parts if isinstance(p, dict))
            if text.strip():
                return text
        except requests.RequestException:
            last_error = "ارتباط با سرویس Gemini Vision برقرار نشد."
            continue

    raise GeminiVisionError(last_error)


def extract_single_answer_text(
    image_bytes: bytes,
    question_text: str | None = None,
    mime_type: str | None = None,
    settings: Settings | None = None,
) -> tuple[str, float]:
    """Extract handwritten Persian/English text for a single question image."""
    context_line = (
        f"متن سؤال (فقط برای کمک به درک کلمات ناخوانا، پاسخ را حدس نزن): {question_text.strip()}\n"
        if question_text and question_text.strip()
        else ""
    )
    prompt = (
        "تو یک سیستم دقیق تبدیل دست‌خط فارسی و انگلیسی به متن هستی.\n"
        f"{context_line}"
        "تمام متن پاسخ نوشته‌شده توسط دانش‌آموز در این تصویر را دقیق و بدون اضافه کردن چیزی بخوان.\n"
        "فقط یک شیء JSON معتبر برگردان:\n"
        '{"text": "متن استخراج‌شده", "confidence": 85}\n'
        "مقدار confidence عددی بین 0 تا 100 بر اساس خوانایی واقعی دست‌خط باشد. "
        "اگر تصویر خالی یا ناخوانا است، text را خالی و confidence را پایین (مثلاً 10) بگذار."
    )
    raw = _call_gemini_vision(image_bytes, prompt, mime_type=mime_type, settings=settings)
    try:
        parsed = parse_json_response(raw)
        text = str(parsed.get("text") or "").strip()
        confidence = max(0.0, min(100.0, float(parsed.get("confidence", 50))))
        return text, round(confidence, 2)
    except (ValueError, TypeError, KeyError):
        return raw.strip(), 50.0


def _build_answer_content(question: Question, raw_text: str) -> AnswerContent:
    cleaned = raw_text.strip()
    if not cleaned:
        return AnswerContent()
    if question.question_type == QuestionType.NUMERIC:
        num = parse_number(cleaned)
        return AnswerContent(
            numeric_value=num,
            text=None if num is not None else cleaned,
            unit=question.correct_answer.unit,
        )
    if question.question_type == QuestionType.TRUE_FALSE:
        low = cleaned.lower()
        if any(tok in low for tok in ("صحیح", "درست", "true", "✓")):
            return AnswerContent(selected_option="true")
        if any(tok in low for tok in ("غلط", "نادرست", "false", "×")):
            return AnswerContent(selected_option="false")
        return AnswerContent(text=cleaned)
    if question.question_type == QuestionType.MULTIPLE_CHOICE and question.options:
        for opt in question.options:
            if opt.strip() == cleaned or opt.strip() in cleaned:
                return AnswerContent(selected_option=opt)
        return AnswerContent(selected_option=cleaned)
    return AnswerContent(text=cleaned)


def extract_exam_sheet_with_gemini(
    image_bytes: bytes,
    questions: list[Question],
    mime_type: str | None = None,
    settings: Settings | None = None,
) -> AnswerSheetExtractionResult:
    """Extract answers for all exam questions from a photo of an in-person exam sheet."""
    q_desc = [
        {
            "number": idx + 1,
            "question_id": q.id,
            "type": q.question_type.value,
            "question_text": q.question_text[:250],
            **({"options": q.options} if q.options else {}),
        }
        for idx, q in enumerate(questions)
    ]
    prompt = (
        "تو یک سیستم هوشمند خواندن برگه‌های امتحانی دست‌نویس و چاپی فارسی/انگلیسی هستی.\n"
        "تصویر پیوست‌شده برگه پاسخ یک دانش‌آموز در امتحان حضوری است.\n"
        "لیست سؤالات این آزمون:\n"
        f"{json.dumps(q_desc, ensure_ascii=False)}\n\n"
        "وظیفه تو:\n"
        "۱) پاسخ نوشته‌شده یا علامت‌زده‌شده دانش‌آموز برای هر شماره سؤال را دقیقاً از تصویر استخراج کن.\n"
        "۲) برای سؤالات تستی متن گزینه انتخاب‌شده، برای صحیح/غلط \"true\" یا \"false\"، "
        "برای عددی عدد، و برای تشریحی/پاسخ کوتاه متن کامل دست‌خط را بنویس.\n"
        "۳) اگر پاسخی در تصویر پیدا نشد یا خالی است، raw_text را رشته خالی و confidence را 0 بگذار.\n"
        "۴) فقط یک شیء JSON معتبر برگردان:\n"
        '{"image_quality_score": 85, "quality_issues": [], '
        '"answers": [{"question_id": "...", "raw_text": "...", "confidence": 80}]}\n'
    )
    raw = _call_gemini_vision(image_bytes, prompt, mime_type=mime_type, settings=settings)
    try:
        parsed = parse_json_response(raw)
    except ValueError as error:
        raise GeminiVisionError(
            "خروجی Gemini Vision در قالب JSON معتبر نبود؛ لطفاً با عکس واضح‌تر دوباره تلاش کنید."
        ) from error

    quality = max(0.0, min(100.0, float(parsed.get("image_quality_score", 70))))
    issues = [str(x).strip() for x in (parsed.get("quality_issues") or []) if str(x).strip()]
    raw_answers = parsed.get("answers") or []
    by_qid: dict[str, dict] = {}
    if isinstance(raw_answers, list):
        for item in raw_answers:
            if isinstance(item, dict) and item.get("question_id"):
                by_qid[str(item["question_id"])] = item

    extracted: list[ExtractedAnswer] = []
    for q in questions:
        item = by_qid.get(q.id, {})
        raw_text = str(item.get("raw_text") or "").strip()
        conf = max(0.0, min(100.0, float(item.get("confidence", 0 if not raw_text else 60))))
        extracted.append(
            ExtractedAnswer(
                question_id=q.id,
                raw_text=raw_text,
                suggested_answer=_build_answer_content(q, raw_text),
                extraction_confidence=round(conf, 2),
                image_quality=round(quality, 2),
            )
        )

    return AnswerSheetExtractionResult(
        image_quality_score=round(quality, 2),
        quality_issues=issues,
        extracted_answers=extracted,
    )


def extract_exam_sheet_multi_with_gemini(
    pages: list[tuple[bytes, str | None]],
    questions: list[Question],
    settings: Settings | None = None,
) -> AnswerSheetExtractionResult:
    """Extract and merge answers across multiple exam sheet photos (2–N pages)."""
    if not pages:
        raise GeminiVisionError("حداقل یک تصویر برای استخراج لازم است.")
    if len(pages) == 1:
        return extract_exam_sheet_with_gemini(
            image_bytes=pages[0][0],
            questions=questions,
            mime_type=pages[0][1],
            settings=settings,
        )

    best_by_q: dict[str, ExtractedAnswer] = {}
    qualities: list[float] = []
    issues: list[str] = []
    errors: list[str] = []

    from concurrent.futures import ThreadPoolExecutor

    def _process_page(item: tuple[int, tuple[bytes, str | None]]):
        idx, (img_bytes, mime) = item
        try:
            page_res = extract_exam_sheet_with_gemini(
                image_bytes=img_bytes,
                questions=questions,
                mime_type=mime,
                settings=settings,
            )
            return idx, page_res, None
        except GeminiVisionError as err:
            return idx, None, str(err)

    max_workers = min(4, len(pages))
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        page_outputs = sorted(
            pool.map(_process_page, list(enumerate(pages, start=1))),
            key=lambda x: x[0],
        )

    for idx, page_res, err_msg in page_outputs:
        if err_msg is not None or page_res is None:
            errors.append(f"صفحه {idx}: {err_msg}")
            continue
        qualities.append(page_res.image_quality_score)
        for iss in page_res.quality_issues:
            tagged = f"صفحه {idx}: {iss}"
            if tagged not in issues:
                issues.append(tagged)
        for ans in page_res.extracted_answers:
            if not ans.raw_text.strip():
                continue
            prev = best_by_q.get(ans.question_id)
            if prev is None or ans.extraction_confidence > prev.extraction_confidence:
                best_by_q[ans.question_id] = ans

    if not qualities and errors:
        raise GeminiVisionError("؛ ".join(errors))
    if errors:
        issues.extend(errors)

    avg_quality = round(sum(qualities) / len(qualities), 2) if qualities else 0.0
    merged: list[ExtractedAnswer] = []
    for q in questions:
        found = best_by_q.get(q.id)
        if found is not None:
            merged.append(found)
        else:
            merged.append(
                ExtractedAnswer(
                    question_id=q.id,
                    raw_text="",
                    suggested_answer=AnswerContent(),
                    extraction_confidence=0.0,
                    image_quality=avg_quality,
                )
            )

    return AnswerSheetExtractionResult(
        image_quality_score=avg_quality,
        quality_issues=issues,
        extracted_answers=merged,
    )
