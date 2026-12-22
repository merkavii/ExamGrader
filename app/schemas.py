# * ==============================================================================
# *                       API Request/Response Schemas
# * ==============================================================================

from pydantic import BaseModel, Field

from domain.models.enums import AnswerSource, GradingStatus, QuestionType
from domain.models.exam import CorrectAnswer, QuestionImage
from domain.models.grading_result import GradeResult
from domain.models.rubric import Rubric
from domain.models.student import AnswerContent


class ExamCreateRequest(BaseModel):
    title: str = Field(min_length=1)


class QuestionCreateRequest(BaseModel):
    question_text: str = Field(min_length=1)
    question_type: QuestionType
    correct_answer: CorrectAnswer
    max_score: float = Field(gt=0)
    numeric_tolerance: float | None = Field(default=None, ge=0)
    rubric: Rubric | None = None
    options: list[str] | None = None
    image: QuestionImage | None = None
    topic: str | None = None


class QuestionImageUpdateRequest(BaseModel):
    image: QuestionImage | None = None


class UploadedQuestionImageResponse(BaseModel):
    image_data_url: str
    width: int
    height: int


class SchoolClassCreateRequest(BaseModel):
    name: str = Field(min_length=1)
    academic_year: str | None = None


class StudentCreateRequest(BaseModel):
    full_name: str = Field(min_length=1)
    student_code: str | None = None
    class_id: str | None = None


class StudentAnswerSubmitItem(BaseModel):
    question_id: str
    answer_content: AnswerContent
    extraction_confidence: float | None = Field(default=None, ge=0, le=100)
    image_quality: float | None = Field(default=None, ge=0, le=100)
    extracted_text: str | None = None
    source_metadata: dict[str, str] | None = None


class SheetSubmitRequest(BaseModel):
    answers: list[StudentAnswerSubmitItem]
    source: AnswerSource = AnswerSource.MANUAL


class SheetStatusResponse(BaseModel):
    student_id: str
    student_full_name: str
    answered_questions: int
    total_questions: int


class SheetProcessingItem(BaseModel):
    student_id: str
    student_full_name: str
    student_code: str | None = None
    answered_questions: int
    total_questions: int
    graded_questions: int
    needs_review_count: int
    overridden_count: int
    total_score: float | None = None
    max_total_score: float | None = None
    percentage: float | None = None
    overall_status: GradingStatus


class ExamProcessingStatusResponse(BaseModel):
    exam_id: str
    exam_title: str
    total_questions: int
    submitted_sheets_count: int
    graded_sheets_count: int
    needs_review_count: int
    overridden_count: int
    sheets: list[SheetProcessingItem]


class TeacherOverrideRequest(BaseModel):
    final_score: float
    teacher_reasoning: str = Field(min_length=1)
    corrected_answer: AnswerContent | None = None


class ReviewQueueItemResponse(BaseModel):
    grade_result: GradeResult
    student_full_name: str
    student_code: str | None
    exam_title: str
    question_text: str
    question_topic: str | None
    question_type: QuestionType | None = None
    student_answer: AnswerContent | None = None
    extracted_text: str | None = None
    correct_answer: CorrectAnswer | None = None


class CSVImportSummaryResponse(BaseModel):
    total_rows: int
    imported_count: int
    skipped_count: int
    errors: list[dict]


class DashboardSummaryResponse(BaseModel):
    class_count: int
    student_count: int
    exam_count: int
    graded_sheet_count: int
    needs_review_count: int
