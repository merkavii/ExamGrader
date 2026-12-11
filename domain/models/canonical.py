# * ==============================================================================
# *                          Canonical Schema Record
# * ==============================================================================
# ? ساختار استاندارد و یکپارچه برای تبدیل تمام ورودی‌ها (Image, PDF, CSV, API)
# ? قبل از ارسال به Grading Engine.

from pydantic import BaseModel, Field

from domain.models.enums import AnswerSource, QuestionType
from domain.models.exam import CorrectAnswer, Question
from domain.models.student import AnswerContent, Student, StudentAnswer


class SourceInformation(BaseModel):
    source: AnswerSource
    filename: str | None = None
    page_number: int | None = None
    row_number: int | None = None
    extra: dict[str, str] | None = None

    def to_metadata_dict(self) -> dict[str, str]:
        meta: dict[str, str] = {"source": self.source.value}
        if self.filename:
            meta["filename"] = self.filename
        if self.page_number is not None:
            meta["page_number"] = str(self.page_number)
        if self.row_number is not None:
            meta["row_number"] = str(self.row_number)
        if self.extra:
            meta.update({str(k): str(v) for k, v in self.extra.items()})
        return meta


class CanonicalAnswerRecord(BaseModel):
    """ساختار استاندارد یکپارچه برای یک پاسخ دانش‌آموز مستقل از نوع ورودی."""

    student_id: str
    student_name: str
    exam_id: str
    question_id: str
    question_type: QuestionType
    student_answer: AnswerContent
    correct_answer: CorrectAnswer
    max_score: float = Field(gt=0)
    extracted_text: str | None = None
    ocr_confidence: float | None = Field(default=None, ge=0, le=100)
    image_quality: float | None = Field(default=None, ge=0, le=100)
    source_information: SourceInformation

    @classmethod
    def from_domain(
        cls,
        student: Student,
        question: Question,
        student_answer: StudentAnswer,
        source_information: SourceInformation | None = None,
    ) -> "CanonicalAnswerRecord":
        source_info = source_information or SourceInformation(
            source=student_answer.source,
            extra=student_answer.source_metadata,
        )
        return cls(
            student_id=student.id,
            student_name=student.full_name,
            exam_id=question.exam_id,
            question_id=question.id,
            question_type=question.question_type,
            student_answer=student_answer.answer_content,
            correct_answer=question.correct_answer,
            max_score=question.max_score,
            extracted_text=student_answer.extracted_text,
            ocr_confidence=student_answer.extraction_confidence,
            image_quality=student_answer.image_quality,
            source_information=source_info,
        )

    def to_student_answer(self) -> StudentAnswer:
        return StudentAnswer(
            exam_id=self.exam_id,
            student_id=self.student_id,
            question_id=self.question_id,
            answer_content=self.student_answer,
            source=self.source_information.source,
            extraction_confidence=self.ocr_confidence,
            image_quality=self.image_quality,
            extracted_text=self.extracted_text,
            source_metadata=self.source_information.to_metadata_dict(),
        )
