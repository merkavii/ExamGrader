# * ==============================================================================
# *                          AnswerSheetExtractor
# * ==============================================================================

import re

import cv2
import numpy as np
from pydantic import BaseModel

from domain.models.exam import Question
from domain.models.student import AnswerContent
from extraction.image_quality.preprocessing_pipeline import ImagePreprocessor
from extraction.image_quality.quality_checker import ImageQualityChecker
from input.validation import InputValidationError, validate_file_size
from normalization.number_normalizer import (
    normalize_numeric_string,
    parse_number_and_unit,
)
from normalization.text_normalizer import normalize_for_comparison, normalize_text
from ocr.ocr_client import OCRClient, OCRLine

UNPARSEABLE_CONFIDENCE_CAP = 30.0

# ? الگوی تشخیص شماره سؤال در ابتدای خط (مثل "Q1:", "سؤال ۲-", "1) ", "۲. ")
# ! نکته مهم: عدد اعشاری مثل "9.81" یا "۹.۸۱" نباید به‌عنوان پیشوند "9." حذف شود!
_NUMBERED_LINE_RE = re.compile(
    r"^\s*(?:(?:[Qq]|سؤال|سوال)\s*([0-9۰-۹٠-٩]+)\s*[:\.\-\)]\s*|([0-9۰-۹٠-٩]+)\s*(?:[:\-\)]|\.(?=\s))\s*)(.*)$"
)
_QUESTION_PREFIX_PATTERN = re.compile(
    r"^\s*(?:(?:[Qq]|سؤال|سوال)\s*[0-9۰-۹٠-٩]+\s*[:\.\-\)]\s*|[0-9۰-۹٠-٩]+\s*(?:[:\-\)]|\.(?=\s))\s*)"
)

_TRUE_FALSE_MAP = {
    "true": "true",
    "t": "true",
    "yes": "true",
    "1": "true",
    "درست": "true",
    "صحیح": "true",
    "بله": "true",
    "آری": "true",
    "false": "false",
    "f": "false",
    "no": "false",
    "0": "false",
    "غلط": "false",
    "نادرست": "false",
    "خیر": "false",
    "نه": "false",
}

_OPTION_INDEX_LABELS: list[tuple[str, ...]] = [
    ("a", "1", "۱", "الف"),
    ("b", "2", "۲", "ب"),
    ("c", "3", "۳", "ج", "پ"),
    ("d", "4", "۴", "د", "ت"),
    ("e", "5", "۵", "ه"),
    ("f", "6", "۶", "و"),
]


class InvalidImageError(InputValidationError):
    """Raised when image bytes cannot be decoded into a valid image."""


class ExtractedAnswer(BaseModel):
    """? یک پیشنهاد استخراج‌شده برای یک سؤال مشخص - فقط برای نمایش/بررسی معلم."""

    question_id: str
    raw_text: str
    suggested_answer: AnswerContent
    extraction_confidence: float
    image_quality: float | None = None


class AnswerSheetExtractionResult(BaseModel):
    image_quality_score: float
    quality_issues: list[str]
    extracted_answers: list[ExtractedAnswer]


class AnswerSheetExtractor:
    def __init__(self, ocr_client: OCRClient) -> None:
        self._ocr_client = ocr_client
        self._quality_checker = ImageQualityChecker()
        self._preprocessor = ImagePreprocessor()

    def extract(
        self, image_bytes: bytes, questions: list[Question]
    ) -> AnswerSheetExtractionResult:
        validate_file_size(image_bytes)
        raw_array = np.frombuffer(image_bytes, dtype=np.uint8)
        image = cv2.imdecode(raw_array, cv2.IMREAD_COLOR)
        if image is None or image.size == 0:
            raise InvalidImageError("فایل تصویر خراب است یا فرمت آن قابل خواندن نیست.")

        quality_report = self._quality_checker.check(image)
        processed_image = self._preprocessor.process(image)
        encoded_success, encoded_image = cv2.imencode(".png", processed_image)
        if not encoded_success:
            raise InvalidImageError("خطا در آماده‌سازی تصویر برای OCR.")

        ocr_result = self._ocr_client.extract_text(encoded_image.tobytes())
        return self.map_lines_to_questions(
            lines=ocr_result.lines,
            questions=questions,
            image_quality_score=quality_report.quality_score,
            quality_issues=quality_report.issues,
        )

    def map_lines_to_questions(
        self,
        lines: list[OCRLine],
        questions: list[Question],
        image_quality_score: float,
        quality_issues: list[str] | None = None,
    ) -> AnswerSheetExtractionResult:
        aligned = self._align_lines_to_questions(lines, len(questions))
        extracted_answers = [
            self._build_extracted_answer(
                question=question,
                line_text=aligned[index][0],
                line_confidence=aligned[index][1],
                image_quality_score=image_quality_score,
            )
            for index, question in enumerate(questions)
        ]
        return AnswerSheetExtractionResult(
            image_quality_score=image_quality_score,
            quality_issues=quality_issues or [],
            extracted_answers=extracted_answers,
        )

    @staticmethod
    def _align_lines_to_questions(
        lines: list[OCRLine], question_count: int
    ) -> list[tuple[str, float]]:
        """Map numbered lines (e.g. Q2: ...) to explicit slots, otherwise sequential."""
        if question_count == 0:
            return []

        parsed_numbers: list[tuple[int | None, OCRLine]] = []
        has_explicit_numbers = False
        for line in lines:
            match = _NUMBERED_LINE_RE.match(line.text)
            if match:
                raw_num = match.group(1) or match.group(2)
                q_num = int(normalize_numeric_string(raw_num))
                if 1 <= q_num <= question_count:
                    has_explicit_numbers = True
                    parsed_numbers.append((q_num - 1, line))
                    continue
            parsed_numbers.append((None, line))

        if not has_explicit_numbers:
            return [
                (lines[i].text, lines[i].confidence) if i < len(lines) else ("", 0.0)
                for i in range(question_count)
            ]

        buckets: list[list[OCRLine]] = [[] for _ in range(question_count)]
        current_slot: int | None = None
        for slot, line in parsed_numbers:
            if slot is not None:
                current_slot = slot
                buckets[slot].append(line)
            elif current_slot is not None:
                # ? خط ادامه پاسخ برای همان سؤال شماره‌دار قبلی (مفید برای تشریحی چندخطی)
                buckets[current_slot].append(line)

        aligned: list[tuple[str, float]] = []
        for bucket in buckets:
            if not bucket:
                aligned.append(("", 0.0))
            else:
                merged_text = " ".join(item.text.strip() for item in bucket if item.text.strip())
                avg_conf = sum(item.confidence for item in bucket) / len(bucket)
                aligned.append((merged_text, avg_conf))
        return aligned

    def _build_extracted_answer(
        self,
        question: Question,
        line_text: str,
        line_confidence: float,
        image_quality_score: float,
    ) -> ExtractedAnswer:
        cleaned_text = _QUESTION_PREFIX_PATTERN.sub("", line_text).strip()
        normalized_text = normalize_text(cleaned_text) if cleaned_text else ""

        answer_content, parsed_successfully = self._parse_for_question_type(
            question, normalized_text
        )

        combined_confidence = (image_quality_score + line_confidence) / 2
        final_confidence = (
            combined_confidence
            if parsed_successfully
            else min(combined_confidence, UNPARSEABLE_CONFIDENCE_CAP)
        )

        return ExtractedAnswer(
            question_id=question.id,
            raw_text=line_text,
            suggested_answer=answer_content,
            extraction_confidence=round(final_confidence, 2),
            image_quality=round(image_quality_score, 2),
        )

    @staticmethod
    def _parse_for_question_type(
        question: Question, text: str
    ) -> tuple[AnswerContent, bool]:
        if not text:
            return AnswerContent(), False

        match question.question_type:
            case "multiple_choice":
                comp = normalize_for_comparison(text)
                options = question.options or []
                for option in options:
                    if normalize_for_comparison(option) == comp:
                        return AnswerContent(selected_option=option), True
                # ? پشتیبانی از انتخاب گزینه با حرف یا عدد (A, B, ۱, ۲, الف, ب, ...)
                for idx, option in enumerate(options):
                    if idx < len(_OPTION_INDEX_LABELS) and comp in _OPTION_INDEX_LABELS[idx]:
                        return AnswerContent(selected_option=option), True
                return AnswerContent(), False

            case "true_false":
                mapped = _TRUE_FALSE_MAP.get(normalize_for_comparison(text))
                if mapped:
                    return AnswerContent(selected_option=mapped), True
                return AnswerContent(), False

            case "numeric":
                try:
                    value, unit = parse_number_and_unit(text)
                    return AnswerContent(numeric_value=value, unit=unit), True
                except ValueError:
                    return AnswerContent(), False

            case "short_answer" | "fill_in_blank" | "essay":
                return AnswerContent(text=text), True

            case _:
                return AnswerContent(), False
