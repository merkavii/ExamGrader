# * ==============================================================================
# *                    Router: AI Exam & Question Assistant
# * ==============================================================================

from typing import Literal

from fastapi import APIRouter, File, HTTPException, UploadFile

from ai.exam_assistant import (
    AIAssistantError,
    AIExamDraft,
    AIQuestionDraft,
    AIQuestionImprovement,
)
from ai.source_text_extractor import (
    ExtractedSourceTextResponse,
    extract_text_from_image_source,
    extract_text_from_pdf_source,
)
from app.dependencies import AIExamAssistantDep, OCRClientDep, TeacherOrLegacyDep
from app.schemas import (
    AIGenerateExamRequest,
    AIGenerateQuestionRequest,
    AIImproveQuestionRequest,
)
from input.validation import InputValidationError

router = APIRouter(prefix="/ai", tags=["ai-assistant"])


def _normalize_difficulty(value: str) -> Literal["easy", "medium", "hard"]:
    if value in ("easy", "medium", "hard"):
        return value
    return "medium"


def _handle_ai_error(error: AIAssistantError) -> HTTPException:
    message = str(error)
    if "برقرار نشد" in message:
        return HTTPException(status_code=503, detail=message)
    return HTTPException(status_code=422, detail=message)


@router.post("/extract-source", response_model=ExtractedSourceTextResponse)
async def extract_source_text(
    ocr_client: OCRClientDep,
    current_teacher: TeacherOrLegacyDep,
    file: UploadFile = File(...),
) -> ExtractedSourceTextResponse:
    _ = current_teacher
    data = await file.read()
    content_type = (file.content_type or "").lower()
    filename = (file.filename or "").lower()

    try:
        if content_type == "application/pdf" or filename.endswith(".pdf"):
            return extract_text_from_pdf_source(
                pdf_bytes=data,
                ocr_client=ocr_client,
                content_type=file.content_type,
                filename=file.filename,
            )
        return extract_text_from_image_source(
            image_bytes=data,
            ocr_client=ocr_client,
            content_type=file.content_type,
            filename=file.filename,
        )
    except InputValidationError as error:
        raise HTTPException(status_code=400, detail=str(error))


@router.post("/generate-question", response_model=AIQuestionDraft)
def generate_question(
    request: AIGenerateQuestionRequest,
    assistant: AIExamAssistantDep,
    current_teacher: TeacherOrLegacyDep,
) -> AIQuestionDraft:
    _ = current_teacher
    try:
        return assistant.generate_question(
            question_type=request.question_type,
            topic=request.topic,
            source_text=request.source_text,
            grade_level=request.grade_level,
            difficulty=_normalize_difficulty(request.difficulty),
            max_score=request.max_score,
        )
    except AIAssistantError as error:
        raise _handle_ai_error(error)


@router.post("/improve-question", response_model=AIQuestionImprovement)
def improve_question(
    request: AIImproveQuestionRequest,
    assistant: AIExamAssistantDep,
    current_teacher: TeacherOrLegacyDep,
) -> AIQuestionImprovement:
    _ = current_teacher
    try:
        return assistant.improve_question(
            question_text=request.question_text,
            question_type=request.question_type,
            correct_answer=request.correct_answer,
            max_score=request.max_score,
            options=request.options,
            numeric_tolerance=request.numeric_tolerance,
            rubric=request.rubric,
            topic=request.topic,
            instructions=request.instructions,
        )
    except AIAssistantError as error:
        raise _handle_ai_error(error)


@router.post("/generate-exam", response_model=AIExamDraft)
def generate_exam(
    request: AIGenerateExamRequest,
    assistant: AIExamAssistantDep,
    current_teacher: TeacherOrLegacyDep,
) -> AIExamDraft:
    _ = current_teacher
    try:
        return assistant.generate_exam(
            question_counts=request.question_counts,
            title=request.title,
            topic=request.topic,
            source_text=request.source_text,
            grade_level=request.grade_level,
            difficulty=_normalize_difficulty(request.difficulty),
        )
    except AIAssistantError as error:
        raise _handle_ai_error(error)
