# * ==============================================================================
# *                          Student / StudentAnswer
# * ==============================================================================

import uuid

from pydantic import BaseModel, Field

from domain.models.enums import AnswerSource


class Student(BaseModel):
    """? دانش‌آموزی که می‌تواند در چند آزمون مختلف شرکت کند."""

    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    full_name: str = Field(min_length=1)

    # ? کد دانش‌آموزی که معلم/مدرسه تعیین می‌کند یا همان کد یکتای ۶-۸ رقمی حساب کاربری
    student_code: str | None = Field(default=None, min_length=1)
    class_id: str | None = Field(default=None)
    user_id: str | None = Field(default=None)
    username: str | None = Field(default=None)


class AnswerContent(BaseModel):
    """
    ? پاسخ خام دانش‌آموز - ساختار آن دقیقاً موازی با CorrectAnswer در exam.py است
    ? تا Grader ها بتوانند این دو را مستقیم با هم مقایسه کنند.
    """

    selected_option: str | None = None
    text: str | None = None
    numeric_value: float | None = None
    unit: str | None = None
    matching_pairs: dict[str, str] | None = None


class StudentAnswer(BaseModel):
    """
    ? پاسخ یک دانش‌آموز به یک سؤال مشخص از یک آزمون مشخص.

    ! این کلاس عمداً چیزی درباره "چطور تصحیح شود" نمی‌داند - فقط داده را حمل می‌کند.
    ! source فقط برای audit/confidence استفاده می‌شود، نه برای تغییر منطق تصحیح.
    """

    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    exam_id: str
    student_id: str
    question_id: str
    answer_content: AnswerContent
    source: AnswerSource

    # ? فقط وقتی source != MANUAL معنا دارد - میزان اطمینان لایه Extraction
    # ? به این‌که این answer_content درست از روی تصویر/سند خوانده شده است.
    extraction_confidence: float | None = Field(default=None, ge=0, le=100)
    image_quality: float | None = Field(default=None, ge=0, le=100)
    extracted_text: str | None = None
    source_metadata: dict[str, str] | None = None
