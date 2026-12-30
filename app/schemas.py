# * ==============================================================================
# *                       API Request/Response Schemas
# * ==============================================================================

from datetime import datetime

from pydantic import BaseModel, Field

from domain.models.enums import AnswerSource, GradingStatus, QuestionType
from domain.models.exam import CorrectAnswer, QuestionImage
from domain.models.grading_result import GradeResult
from domain.models.rubric import Rubric
from domain.models.student import AnswerContent
from domain.models.user import UserProfile, UserRole


class RegisterRequest(BaseModel):
    username: str = Field(min_length=3)
    full_name: str = Field(min_length=1)
    password: str = Field(min_length=4)
    role: UserRole
    bio: str | None = None


class LoginRequest(BaseModel):
    identifier: str = Field(min_length=1)  # @username or 6-8 digit code
    password: str = Field(min_length=1)


class AuthTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserProfile


class ProfileUpdateRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=1)
    bio: str | None = None


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1)
    new_password: str = Field(min_length=6)


class GradeJobResponse(BaseModel):
    job_id: str
    exam_id: str
    status: str  # "queued" | "running" | "completed" | "failed"
    total_students: int = 0
    completed_students: int = 0
    failed_students: int = 0
    error: str | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None


class ConnectionRequestBody(BaseModel):
    identifier: str = Field(min_length=1)  # @username or 6-8 digit code


class ExamCreateRequest(BaseModel):
    title: str = Field(min_length=1)
    duration_minutes: int | None = Field(default=None, ge=1, le=600)
    starts_at: datetime | None = None
    ends_at: datetime | None = None
    target_class_id: str | None = None
    access_password: str | None = None
    auto_grade_and_publish: bool = False
    allow_student_photo_upload: bool = False
    shuffle_questions: bool = False
    shuffle_options: bool = False
    track_tab_switches: bool = True


class ExamUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1)
    duration_minutes: int | None = Field(default=None, ge=1, le=600)
    clear_duration: bool = False
    starts_at: datetime | None = None
    clear_starts_at: bool = False
    ends_at: datetime | None = None
    clear_ends_at: bool = False
    target_class_id: str | None = None
    clear_target_class: bool = False
    access_password: str | None = None
    clear_password: bool = False
    auto_grade_and_publish: bool | None = None
    results_published: bool | None = None
    allow_student_photo_upload: bool | None = None
    shuffle_questions: bool | None = None
    shuffle_options: bool | None = None
    track_tab_switches: bool | None = None


class ExamPublishRequest(BaseModel):
    publish: bool = True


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


class QuestionUpdateRequest(BaseModel):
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


class SchoolClassUpdateRequest(BaseModel):
    name: str = Field(min_length=1)
    academic_year: str | None = None


class ClassStudentAssignRequest(BaseModel):
    student_id: str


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
    is_online_submission: bool = False
    results_published: bool = False
    tab_switch_count: int = 0
    blur_count: int = 0
    is_flagged: bool = False
    question_timings: dict[str, int] | None = None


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


# * ----------------------- Student Portal Schemas -----------------------


class SanitizedQuestionResponse(BaseModel):
    id: str
    exam_id: str
    question_text: str
    question_type: QuestionType
    max_score: float
    options: list[str] | None = None
    unit: str | None = None
    matching_left_items: list[str] | None = None
    matching_right_items: list[str] | None = None
    image: QuestionImage | None = None
    topic: str | None = None


class StudentExamListItem(BaseModel):
    exam_id: str
    title: str
    teacher_id: str | None = None
    teacher_name: str
    teacher_username: str | None = None
    target_class_id: str | None = None
    target_class_name: str | None = None
    duration_minutes: int | None = None
    starts_at: datetime | None = None
    ends_at: datetime | None = None
    schedule_status: str = "open"  # open | upcoming | ended
    has_password: bool = False
    share_token: str
    question_count: int
    total_score: float
    attempt_status: str = "not_started"  # not_started | in_progress | submitted
    is_graded: bool = False
    graded_score: float | None = None
    max_total_score: float | None = None


class ExamUnlockRequest(BaseModel):
    password: str | None = None


class UnlockedExamResponse(BaseModel):
    exam_id: str
    title: str
    teacher_name: str
    duration_minutes: int | None = None
    started_at: datetime
    expires_at: datetime | None = None
    already_submitted: bool = False
    allow_student_photo_upload: bool = False
    track_tab_switches: bool = True
    shuffle_questions: bool = False
    shuffle_options: bool = False
    tab_switch_count: int = 0
    blur_count: int = 0
    questions: list[SanitizedQuestionResponse]
    existing_answers: dict[str, AnswerContent] = Field(default_factory=dict)


class ProctorEventRequest(BaseModel):
    event_type: str = Field(pattern="^(tab_switch|blur)$")
    question_id: str | None = None


class ProctorEventResponse(BaseModel):
    tab_switch_count: int
    blur_count: int
    is_flagged: bool


class AntiCheatSubmitPayload(BaseModel):
    tab_switch_count: int = Field(default=0, ge=0, le=1000)
    blur_count: int = Field(default=0, ge=0, le=1000)
    question_timings: dict[str, int] | None = None
    events: list[dict] | None = None


class StudentExamSubmitRequest(BaseModel):
    answers: list[StudentAnswerSubmitItem]
    anti_cheat: AntiCheatSubmitPayload | None = None


class StudentHistoryItem(BaseModel):
    exam_id: str
    exam_title: str
    teacher_name: str
    started_at: datetime
    submitted_at: datetime | None = None
    attempt_status: str
    is_graded: bool
    total_score: float | None = None
    max_total_score: float | None = None
    percentage: float | None = None
    needs_review_count: int = 0
    results_published: bool = False


class ExtractedAnswerPhotoResponse(BaseModel):
    text: str
    confidence: float
    question_id: str | None = None


class StudentPublishBatchRequest(BaseModel):
    student_ids: list[str] = Field(min_length=1)
    publish: bool = True


class GradeObjectionCreateRequest(BaseModel):
    question_id: str | None = None
    reason: str | None = None


class GradeObjectionRespondRequest(BaseModel):
    status: str = Field(pattern="^(resolved|rejected)$")
    teacher_note: str | None = None


class GradeObjectionResponse(BaseModel):
    id: str
    exam_id: str
    exam_title: str = ""
    student_id: str
    student_name: str = ""
    question_id: str | None = None
    question_text: str | None = None
    reason: str | None = None
    status: str
    teacher_note: str | None = None
    created_at: datetime
    updated_at: datetime | None = None


class StudentQuestionResultItem(BaseModel):
    question_id: str
    question_text: str
    question_type: QuestionType
    image: QuestionImage | None = None
    student_answer: AnswerContent | None = None
    score: float
    max_score: float
    status: GradingStatus
    reasoning: str


class StudentExamResultDetailResponse(BaseModel):
    exam_id: str
    exam_title: str
    teacher_name: str
    total_score: float
    max_total_score: float
    percentage: float
    items: list[StudentQuestionResultItem]


# * ----------------------- AI Assistant Schemas -----------------------


class AIGenerateQuestionRequest(BaseModel):
    question_type: QuestionType = QuestionType.MULTIPLE_CHOICE
    topic: str | None = None
    source_text: str | None = None
    grade_level: str | None = None
    difficulty: str = "medium"  # easy | medium | hard
    max_score: float | None = Field(default=None, gt=0)
    model_id: str | None = None
    plan: str | None = None


class AIImproveQuestionRequest(BaseModel):
    question_text: str = Field(min_length=1)
    question_type: QuestionType
    correct_answer: CorrectAnswer
    max_score: float = Field(gt=0)
    options: list[str] | None = None
    numeric_tolerance: float | None = Field(default=None, ge=0)
    rubric: Rubric | None = None
    topic: str | None = None
    instructions: str | None = None
    model_id: str | None = None
    plan: str | None = None


class AIGenerateExamRequest(BaseModel):
    title: str | None = None
    topic: str | None = None
    source_text: str | None = None
    grade_level: str | None = None
    difficulty: str = "medium"  # easy | medium | hard
    question_counts: dict[QuestionType, int]
    model_id: str | None = None
    plan: str | None = None


# * ----------------------- Subscription Schemas -----------------------


class SubscriptionSelectRequest(BaseModel):
    plan: str = Field(pattern="^(free|pro|school)$")
    billing_cycle: str = Field(default="monthly", pattern="^(monthly|yearly)$")


class SubscriptionLimits(BaseModel):
    max_classes: int | None = None  # None = unlimited
    max_students: int | None = None
    max_active_exams: int | None = None
    monthly_ai_questions: int | None = None


class SubscriptionStatusResponse(BaseModel):
    plan: str
    plan_label: str
    is_unrestricted: bool
    expires_at: datetime | None = None
    usage_month: str
    ai_questions_used: int
    limits: SubscriptionLimits


# * ----------------------- Question Bank Schemas -----------------------


class QuestionBankCreateRequest(BaseModel):
    question_text: str = Field(min_length=1)
    question_type: QuestionType
    correct_answer: CorrectAnswer
    max_score: float = Field(gt=0)
    numeric_tolerance: float | None = Field(default=None, ge=0)
    rubric: Rubric | None = None
    options: list[str] | None = None
    image: QuestionImage | None = None
    topic: str | None = None
