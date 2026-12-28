# * ==============================================================================
# *                              Dependencies
# * ==============================================================================

from typing import Annotated

from fastapi import Depends, Header, HTTPException
from sqlalchemy.orm import Session

from ai.exam_assistant import AIExamAssistant
from ai.fallback_provider import build_default_llm_client
from ai.llm_client import LLMClient
from analytics.class_analytics import ClassAnalyticsService
from analytics.student_analytics import StudentAnalyticsService
from confidence.confidence_engine import ConfidenceEngine
from config.settings import Settings, get_settings
from domain.models.user import UserProfile, UserRole
from export.exam_sheet_renderer import ExamSheetRenderer
from extraction.answer_sheet_extractor import AnswerSheetExtractor
from grading.grading_service import GradingService
from grading.orchestrator import GradingOrchestrator
from infrastructure.database.session import get_db_session
from infrastructure.repositories.sql_exam_repository import SqlExamRepository
from infrastructure.repositories.sql_grade_result_repository import (
    SqlGradeResultRepository,
)
from infrastructure.repositories.sql_question_bank_repository import (
    SqlQuestionBankRepository,
)
from infrastructure.repositories.sql_school_class_repository import (
    SqlSchoolClassRepository,
)
from infrastructure.repositories.sql_student_repository import (
    SqlStudentAnswerRepository,
    SqlStudentRepository,
)
from infrastructure.repositories.sql_user_repository import (
    SqlConnectionRepository,
    SqlExamAttemptRepository,
    SqlUserRepository,
)
from input.csv.csv_input_processor import CSVInputProcessor
from input.image.image_input_processor import ImageInputProcessor
from input.pdf.pdf_input_processor import PDFInputProcessor
from ocr.ocr_client import OCRClient
from ocr.tesseract_ocr_client import TesseractOCRClient
from ocr.vision_llm_ocr_client import VisionLLMOCRClient
from security.auth import decode_access_token

DbSession = Annotated[Session, Depends(get_db_session)]


def get_exam_repository(session: DbSession) -> SqlExamRepository:
    return SqlExamRepository(session)


def get_student_repository(session: DbSession) -> SqlStudentRepository:
    return SqlStudentRepository(session)


def get_student_answer_repository(session: DbSession) -> SqlStudentAnswerRepository:
    return SqlStudentAnswerRepository(session)


def get_grade_result_repository(session: DbSession) -> SqlGradeResultRepository:
    return SqlGradeResultRepository(session)


def get_school_class_repository(session: DbSession) -> SqlSchoolClassRepository:
    return SqlSchoolClassRepository(session)


def get_user_repository(session: DbSession) -> SqlUserRepository:
    return SqlUserRepository(session)


def get_connection_repository(session: DbSession) -> SqlConnectionRepository:
    return SqlConnectionRepository(session)


def get_exam_attempt_repository(session: DbSession) -> SqlExamAttemptRepository:
    return SqlExamAttemptRepository(session)


def get_question_bank_repository(session: DbSession) -> SqlQuestionBankRepository:
    return SqlQuestionBankRepository(session)


ExamRepositoryDep = Annotated[SqlExamRepository, Depends(get_exam_repository)]
StudentRepositoryDep = Annotated[SqlStudentRepository, Depends(get_student_repository)]
StudentAnswerRepositoryDep = Annotated[
    SqlStudentAnswerRepository, Depends(get_student_answer_repository)
]
GradeResultRepositoryDep = Annotated[
    SqlGradeResultRepository, Depends(get_grade_result_repository)
]
SchoolClassRepositoryDep = Annotated[
    SqlSchoolClassRepository, Depends(get_school_class_repository)
]
UserRepositoryDep = Annotated[SqlUserRepository, Depends(get_user_repository)]
ConnectionRepositoryDep = Annotated[
    SqlConnectionRepository, Depends(get_connection_repository)
]
ExamAttemptRepositoryDep = Annotated[
    SqlExamAttemptRepository, Depends(get_exam_attempt_repository)
]
QuestionBankRepositoryDep = Annotated[
    SqlQuestionBankRepository, Depends(get_question_bank_repository)
]


def get_optional_current_user(
    user_repository: UserRepositoryDep,
    authorization: Annotated[str | None, Header()] = None,
) -> UserProfile | None:
    if not authorization:
        return None
    if not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Invalid authorization header")
    token = authorization.split(" ", 1)[1].strip()
    payload = decode_access_token(token)
    if not payload or "sub" not in payload:
        raise HTTPException(status_code=401, detail="توکن نامعتبر یا منقضی شده است.")
    if payload.get("scope") == "admin_console":
        raise HTTPException(status_code=403, detail="توکن پنل مدیریت برای این بخش مجاز نیست.")
    user = user_repository.get_by_id(payload["sub"])
    if not user:
        raise HTTPException(status_code=401, detail="کاربر یافت نشد.")
    if int(payload.get("tv", 0)) != int(getattr(user, "token_version", 0)):
        raise HTTPException(status_code=401, detail="نشست شما منقضی یا خارج شده است.")
    if getattr(user, "is_suspended", False):
        raise HTTPException(status_code=403, detail="این حساب کاربری مسدود شده است.")
    imp_by = payload.get("imp_by")
    if isinstance(imp_by, str) and imp_by:
        user = user.model_copy(update={"impersonated_by": imp_by})
    return user


def get_current_user(
    user: Annotated[UserProfile | None, Depends(get_optional_current_user)],
) -> UserProfile:
    if user is None:
        raise HTTPException(status_code=401, detail="احراز هویت الزامی است.")
    return user


def require_teacher(
    user: Annotated[UserProfile, Depends(get_current_user)],
) -> UserProfile:
    if user.role != UserRole.TEACHER:
        raise HTTPException(status_code=403, detail="این بخش فقط برای معلم مجاز است.")
    return user


def require_student(
    user: Annotated[UserProfile, Depends(get_current_user)],
) -> UserProfile:
    if user.role != UserRole.STUDENT:
        raise HTTPException(status_code=403, detail="این بخش فقط برای دانش‌آموز مجاز است.")
    return user


def require_teacher_if_authenticated(
    user: Annotated[UserProfile | None, Depends(get_optional_current_user)],
) -> UserProfile | None:
    settings = get_settings()
    if user is None:
        if settings.environment == "production" or settings.require_teacher_auth:
            raise HTTPException(status_code=401, detail="احراز هویت معلم الزامی است.")
        return None
    if user.role != UserRole.TEACHER:
        raise HTTPException(status_code=403, detail="دانش‌آموز به پنل معلم دسترسی ندارد.")
    return user


OptionalCurrentUserDep = Annotated[
    UserProfile | None, Depends(get_optional_current_user)
]
CurrentUserDep = Annotated[UserProfile, Depends(get_current_user)]
TeacherUserDep = Annotated[UserProfile, Depends(require_teacher)]
StudentUserDep = Annotated[UserProfile, Depends(require_student)]
def _verify_admin_console_token(
    user_repository: UserRepositoryDep,
    authorization: Annotated[str | None, Header()] = None,
) -> UserProfile:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="ورود مستقل به پنل مدیریت الزامی است.")
    token = authorization.split(" ", 1)[1].strip()
    payload = decode_access_token(token)
    if not payload or "sub" not in payload:
        raise HTTPException(status_code=401, detail="توکن پنل مدیریت نامعتبر یا منقضی شده است.")
    if payload.get("scope") != "admin_console":
        raise HTTPException(status_code=403, detail="برای این بخش باید از صفحه ورود پنل مدیریت وارد شوید.")
    user = user_repository.get_by_id(payload["sub"])
    if not user:
        raise HTTPException(status_code=401, detail="کاربر یافت نشد.")
    if int(payload.get("tv", 0)) != int(getattr(user, "token_version", 0)):
        raise HTTPException(status_code=401, detail="نشست مدیریت منقضی شده است.")
    if getattr(user, "is_suspended", False):
        raise HTTPException(status_code=403, detail="حساب مدیریت مسدود شده است.")
    if getattr(user, "admin_role", None) not in ("admin", "super_admin"):
        raise HTTPException(status_code=403, detail="مجوز دسترسی به پنل مدیریت لغو شده است.")
    return user


def _require_super_admin(
    admin_user: Annotated[UserProfile, Depends(_verify_admin_console_token)],
) -> UserProfile:
    if admin_user.admin_role != "super_admin":
        raise HTTPException(
            status_code=403, detail="این عملیات فقط در اختیار سوپرادمین است."
        )
    return admin_user


TeacherOrLegacyDep = Annotated[
    UserProfile | None, Depends(require_teacher_if_authenticated)
]
AdminConsoleDep = Annotated[UserProfile, Depends(_verify_admin_console_token)]
SuperAdminDep = Annotated[UserProfile, Depends(_require_super_admin)]


def get_llm_client() -> LLMClient:
    return build_default_llm_client(get_settings())


def get_grading_orchestrator(
    llm_client: Annotated[LLMClient, Depends(get_llm_client)],
) -> GradingOrchestrator:
    settings = get_settings()
    return GradingOrchestrator(
        llm_client=llm_client,
        short_answer_similarity_threshold=settings.short_answer_similarity_threshold,
        prefer_deterministic_short_answer=True,
    )


def get_confidence_engine() -> ConfidenceEngine:
    settings = get_settings()
    return ConfidenceEngine(
        auto_accept_threshold=settings.confidence_auto_accept_threshold,
        review_threshold=settings.confidence_review_threshold,
    )


def get_grading_service(
    exam_repository: ExamRepositoryDep,
    student_repository: StudentRepositoryDep,
    student_answer_repository: StudentAnswerRepositoryDep,
    grade_result_repository: GradeResultRepositoryDep,
    orchestrator: Annotated[GradingOrchestrator, Depends(get_grading_orchestrator)],
) -> GradingService:
    return GradingService(
        exam_repository=exam_repository,
        student_repository=student_repository,
        student_answer_repository=student_answer_repository,
        grade_result_repository=grade_result_repository,
        orchestrator=orchestrator,
        confidence_engine=get_confidence_engine(),
    )


GradingServiceDep = Annotated[GradingService, Depends(get_grading_service)]


def get_class_analytics_service(
    exam_repository: ExamRepositoryDep,
    grade_result_repository: GradeResultRepositoryDep,
) -> ClassAnalyticsService:
    return ClassAnalyticsService(
        exam_repository=exam_repository, grade_result_repository=grade_result_repository
    )


def get_student_analytics_service(
    exam_repository: ExamRepositoryDep,
    grade_result_repository: GradeResultRepositoryDep,
) -> StudentAnalyticsService:
    return StudentAnalyticsService(
        exam_repository=exam_repository, grade_result_repository=grade_result_repository
    )


ClassAnalyticsServiceDep = Annotated[
    ClassAnalyticsService, Depends(get_class_analytics_service)
]
StudentAnalyticsServiceDep = Annotated[
    StudentAnalyticsService, Depends(get_student_analytics_service)
]


def select_ocr_client(settings: Settings) -> OCRClient:
    if settings.ocr_provider == "vision_llm":
        return VisionLLMOCRClient(
            model=settings.vision_ocr_model,
            base_url=settings.ollama_base_url,
            timeout_seconds=settings.vision_ocr_timeout_seconds,
        )
    return TesseractOCRClient(
        language=settings.ocr_language,
        tesseract_cmd=settings.tesseract_cmd,
    )


def get_ocr_client() -> OCRClient:
    return select_ocr_client(get_settings())


OCRClientDep = Annotated[OCRClient, Depends(get_ocr_client)]


def get_ai_exam_assistant(
    llm_client: Annotated[LLMClient, Depends(get_llm_client)],
) -> AIExamAssistant:
    return AIExamAssistant(llm_client=llm_client)


AIExamAssistantDep = Annotated[AIExamAssistant, Depends(get_ai_exam_assistant)]


def get_answer_sheet_extractor(
    ocr_client: Annotated[OCRClient, Depends(get_ocr_client)],
) -> AnswerSheetExtractor:
    return AnswerSheetExtractor(ocr_client=ocr_client)


def get_image_input_processor(
    extractor: Annotated[AnswerSheetExtractor, Depends(get_answer_sheet_extractor)],
) -> ImageInputProcessor:
    return ImageInputProcessor(extractor=extractor)


def get_pdf_input_processor(
    extractor: Annotated[AnswerSheetExtractor, Depends(get_answer_sheet_extractor)],
) -> PDFInputProcessor:
    return PDFInputProcessor(extractor=extractor)


def get_csv_input_processor() -> CSVInputProcessor:
    return CSVInputProcessor()


def get_exam_sheet_renderer() -> ExamSheetRenderer:
    return ExamSheetRenderer()


AnswerSheetExtractorDep = Annotated[
    AnswerSheetExtractor, Depends(get_answer_sheet_extractor)
]
ImageInputProcessorDep = Annotated[
    ImageInputProcessor, Depends(get_image_input_processor)
]
PDFInputProcessorDep = Annotated[PDFInputProcessor, Depends(get_pdf_input_processor)]
CSVInputProcessorDep = Annotated[CSVInputProcessor, Depends(get_csv_input_processor)]
ExamSheetRendererDep = Annotated[
    ExamSheetRenderer, Depends(get_exam_sheet_renderer)
]
