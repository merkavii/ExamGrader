# * ==============================================================================
# *                              Dependencies
# * ==============================================================================

from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from ai.ollama_provider import OllamaProvider
from analytics.class_analytics import ClassAnalyticsService
from analytics.student_analytics import StudentAnalyticsService
from confidence.confidence_engine import ConfidenceEngine
from config.settings import Settings, get_settings
from extraction.answer_sheet_extractor import AnswerSheetExtractor
from export.exam_sheet_renderer import ExamSheetRenderer
from grading.grading_service import GradingService
from grading.orchestrator import GradingOrchestrator
from infrastructure.database.session import get_db_session
from infrastructure.repositories.sql_exam_repository import SqlExamRepository
from infrastructure.repositories.sql_grade_result_repository import (
    SqlGradeResultRepository,
)
from infrastructure.repositories.sql_school_class_repository import (
    SqlSchoolClassRepository,
)
from infrastructure.repositories.sql_student_repository import (
    SqlStudentAnswerRepository,
    SqlStudentRepository,
)
from input.csv.csv_input_processor import CSVInputProcessor
from input.image.image_input_processor import ImageInputProcessor
from input.pdf.pdf_input_processor import PDFInputProcessor
from ocr.ocr_client import OCRClient
from ocr.tesseract_ocr_client import TesseractOCRClient
from ocr.vision_llm_ocr_client import VisionLLMOCRClient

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


def get_llm_client() -> OllamaProvider:
    settings = get_settings()
    return OllamaProvider(
        model=settings.ollama_model,
        base_url=settings.ollama_base_url,
        timeout_seconds=settings.ollama_timeout_seconds,
    )


def get_grading_orchestrator(
    llm_client: Annotated[OllamaProvider, Depends(get_llm_client)],
) -> GradingOrchestrator:
    settings = get_settings()
    return GradingOrchestrator(
        llm_client=llm_client,
        short_answer_similarity_threshold=settings.short_answer_similarity_threshold,
        prefer_deterministic_short_answer=True,
    )


def get_grading_service(
    exam_repository: ExamRepositoryDep,
    student_repository: StudentRepositoryDep,
    student_answer_repository: StudentAnswerRepositoryDep,
    grade_result_repository: GradeResultRepositoryDep,
    orchestrator: Annotated[GradingOrchestrator, Depends(get_grading_orchestrator)],
) -> GradingService:
    settings = get_settings()
    confidence_engine = ConfidenceEngine(
        auto_accept_threshold=settings.confidence_auto_accept_threshold,
        review_threshold=settings.confidence_review_threshold,
    )
    return GradingService(
        exam_repository=exam_repository,
        student_repository=student_repository,
        student_answer_repository=student_answer_repository,
        grade_result_repository=grade_result_repository,
        orchestrator=orchestrator,
        confidence_engine=confidence_engine,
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
