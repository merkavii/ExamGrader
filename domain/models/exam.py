# * ==============================================================================
# *                              Exam / Question
# * ==============================================================================
# ? این فایل هسته Canonical Schema سؤال‌ها را تعریف می‌کند.
# ? هر سؤال - چه از ورودی دستی بیاید چه از عکس - در نهایت باید instance ای از
# ? کلاس Question باشد. این تضمین می‌کند Grading Engine هیچ‌وقت به منبع ورودی
# ? وابسته نشود.

import base64
import re
import secrets
import uuid
from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from domain.models.enums import QuestionType
from domain.models.rubric import Rubric

_IMAGE_DATA_URL_RE = re.compile(
    r"^data:image/(?:png|jpeg|jpg|webp|gif);base64,([A-Za-z0-9+/=\s]+)$",
    re.IGNORECASE,
)


class QuestionImage(BaseModel):
    """تصویر پیوست‌شده به صورت سؤال با تنظیم ابعاد و جایگاه نمایش."""

    image_data_url: str = Field(min_length=1)
    placement: Literal["above", "below", "left", "right"] = "below"
    width_percent: int = Field(default=60, ge=15, le=100)
    max_height_px: int | None = Field(default=None, ge=40, le=1200)

    @field_validator("image_data_url")
    @classmethod
    def validate_data_url(cls, value: str) -> str:
        match = _IMAGE_DATA_URL_RE.match(value.strip())
        if not match:
            raise ValueError(
                "image_data_url must be a valid base64 image data URL (png/jpeg/webp/gif)"
            )
        try:
            base64.b64decode(match.group(1), validate=True)
        except Exception as error:
            raise ValueError("image_data_url contains invalid base64 data") from error
        return value.strip()


class AcceptedAlternative(BaseModel):
    """پاسخ معادل یا جزئی تعریف‌شده توسط معلم برای سؤالات پاسخ کوتاه / جای خالی."""

    text: str = Field(min_length=1)
    score_ratio: float = Field(default=1.0, ge=0.0, le=1.0)


class CorrectAnswer(BaseModel):
    """
    ? پاسخ صحیح یک سؤال. بسته به question_type فقط بخشی از این فیلدها پر می‌شود.

    ! این مدل عمداً یک "Union از همه حالت‌ها" است نه یک کلاس جدا برای هر نوع سؤال،
    ! چون در فاز ۰ فقط ساختار داده را طراحی می‌کنیم. اگر در فازهای بعدی منطق
    ! اعتبارسنجی هر نوع پیچیده‌تر شد، می‌توان به Discriminated Union پدیاntic
    ! مهاجرت کرد بدون این‌که Grader ها را تغییر دهیم (چون فقط از Question.correct_answer
    ! استفاده می‌کنند، نه مستقیماً از این کلاس).
    """

    selected_option: str | None = None          # MULTIPLE_CHOICE, TRUE_FALSE
    text: str | None = None                       # SHORT_ANSWER, FILL_IN_BLANK
    numeric_value: float | None = None            # NUMERIC
    unit: str | None = None                       # NUMERIC (optional unit, e.g. "m/s", "kg")
    matching_pairs: dict[str, str] | None = None  # MATCHING -> {"1": "A", "2": "B"}
    essay_reference: str | None = None            # ESSAY -> پاسخ نمونه/مرجع برای LLM
    short_answer_mode: Literal["strict", "partial"] = "partial"  # SHORT_ANSWER / FILL_IN_BLANK
    accepted_alternatives: list[AcceptedAlternative] | None = None


class Question(BaseModel):
    """? یک سؤال آزمون با نوع مشخص، پاسخ صحیح و نمره کامل آن سؤال."""

    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    exam_id: str
    question_text: str = Field(min_length=1)
    question_type: QuestionType
    correct_answer: CorrectAnswer
    max_score: float = Field(gt=0)

    # ? فقط برای NUMERIC - میزان خطای قابل قبول (مثلاً 9.81 ± 0.05)
    numeric_tolerance: float | None = Field(default=None, ge=0)

    # ? فقط برای ESSAY و در آینده SHORT_ANSWER معنایی
    rubric: Rubric | None = None

    # ? فقط برای MULTIPLE_CHOICE - لیست گزینه‌ها برای نمایش به معلم/دانش‌آموز
    options: list[str] | None = None

    # ? تصویر اختیاری داخل صورت سؤال (نمودار، شکل هندسی و ...) با ابعاد و جایگاه
    image: QuestionImage | None = None

    # ? برچسب موضوعی ساده (مثلاً "فتوسنتز") - برای تحلیل نقاط قوت/ضعف در
    # ? فاز Analytics آینده. عمداً یک رشته ساده است، نه یک Entity جدا (Topic)،
    # ! چون فعلاً فقط برچسب‌گذاری لازم است، نه مدیریت کامل موضوعات (سلسله‌مراتب،
    # ! توضیحات و ...). اگر آن نیاز واقعی پیش آمد، می‌توان بدون شکستن این فیلد
    # ! یک Entity کامل اضافه کرد.
    topic: str | None = Field(default=None)

    @model_validator(mode="after")
    def validate_fields_match_question_type(self) -> "Question":
        # ! هر شاخه این validator یک قانون معماری را اجرا می‌کند: داده نامعتبر
        # ! هرگز نباید وارد Canonical Schema شود، حتی اگر منبعش ورودی دستی معلم باشد.
        match self.question_type:
            case QuestionType.MULTIPLE_CHOICE:
                if not self.correct_answer.selected_option:
                    raise ValueError("multiple_choice requires correct_answer.selected_option")
                if not self.options or len(self.options) < 2:
                    raise ValueError("multiple_choice requires at least 2 options")
                if self.correct_answer.selected_option not in self.options:
                    raise ValueError("correct_answer.selected_option must be one of options")

            case QuestionType.TRUE_FALSE:
                if self.correct_answer.selected_option not in ("true", "false"):
                    raise ValueError('true_false requires selected_option to be "true" or "false"')

            case QuestionType.SHORT_ANSWER | QuestionType.FILL_IN_BLANK:
                if not self.correct_answer.text:
                    raise ValueError(f"{self.question_type} requires correct_answer.text")

            case QuestionType.NUMERIC:
                if self.correct_answer.numeric_value is None:
                    raise ValueError("numeric requires correct_answer.numeric_value")
                if self.numeric_tolerance is None:
                    raise ValueError("numeric requires numeric_tolerance to be set explicitly")

            case QuestionType.MATCHING:
                if not self.correct_answer.matching_pairs:
                    raise ValueError("matching requires correct_answer.matching_pairs")

            case QuestionType.ESSAY:
                if not self.correct_answer.essay_reference:
                    raise ValueError("essay requires correct_answer.essay_reference")
                if not self.rubric:
                    raise ValueError("essay requires a rubric")
                if abs(self.rubric.total_points - self.max_score) > 1e-6:
                    raise ValueError(
                        f"rubric total_points ({self.rubric.total_points}) "
                        f"must equal max_score ({self.max_score})"
                    )

        return self


class Exam(BaseModel):
    """? مجموعه‌ای از سؤال‌ها به همراه متادیتای آزمون."""

    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    title: str = Field(min_length=1)
    questions: list[Question] = Field(default_factory=list)
    owner_teacher_id: str | None = None
    target_class_id: str | None = None
    duration_minutes: int | None = Field(default=None, ge=1, le=600)
    starts_at: datetime | None = None
    ends_at: datetime | None = None
    share_token: str = Field(default_factory=lambda: secrets.token_urlsafe(8))
    has_password: bool = False
    auto_grade_and_publish: bool = False
    results_published: bool = False
    allow_student_photo_upload: bool = False
    shuffle_questions: bool = False
    shuffle_options: bool = False
    track_tab_switches: bool = True
    is_deleted: bool = False

    # ? زمان ساخت آزمون - برای مرتب‌سازی زمانی در تحلیل روند پیشرفت دانش‌آموز
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    @property
    def total_score(self) -> float:
        return sum(question.max_score for question in self.questions)

    @model_validator(mode="after")
    def validate_questions_belong_to_exam(self) -> "Exam":
        # ! جلوگیری از باگ ظریف: سؤالی که exam_id اش با آزمون فعلی نمی‌خواند
        for question in self.questions:
            if question.exam_id != self.id:
                raise ValueError(
                    f"Question {question.id} has exam_id={question.exam_id}, "
                    f"expected {self.id}"
                )
        return self
