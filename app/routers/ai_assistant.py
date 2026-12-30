# * ==============================================================================
# *                    Router: AI Exam & Question Assistant
# * ==============================================================================

from typing import Literal

from fastapi import APIRouter, File, HTTPException, Query, UploadFile
from starlette.concurrency import run_in_threadpool

from ai.exam_assistant import (
    AIAssistantError,
    AIExamAssistant,
    AIExamDraft,
    AIQuestionDraft,
    AIQuestionImprovement,
)
from ai.model_registry import (
    AIModelsResponse,
    ModelAccessError,
    list_available_models,
    resolve_model_client,
)
from ai.source_text_extractor import (
    ExtractedSourceTextResponse,
    extract_text_from_image_source,
    extract_text_from_pdf_source,
)
from app.dependencies import (
    AIExamAssistantDep,
    DbSession,
    OCRClientDep,
    TeacherOrLegacyDep,
    UserRepositoryDep,
)
from app.routers.subscription import (
    current_usage_month,
    get_effective_plan_for_user,
    get_plan_limits,
)
from app.schemas import (
    AIGenerateExamRequest,
    AIGenerateQuestionRequest,
    AIImproveQuestionRequest,
)
from config.settings import get_settings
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


def _select_assistant(
    default_assistant: AIExamAssistant,
    model_id: str | None,
    plan: str | None,
    username: str | None,
) -> AIExamAssistant:
    if not model_id:
        return default_assistant
    try:
        client, _ = resolve_model_client(
            model_id=model_id,
            settings=get_settings(),
            username=username,
            requested_plan=plan,
        )
    except ModelAccessError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error))
    return AIExamAssistant(llm_client=client)


def _resolve_plan_and_check_quota(
    current_teacher,
    user_repository: UserRepositoryDep,
    requested_plan: str | None,
    question_count: int = 1,
    session=None,
) -> tuple[str, bool, str | None]:
    if current_teacher is None:
        return requested_plan or "free", False, None
    fresh = user_repository.get_by_id(current_teacher.id) or current_teacher
    plan, unrestricted = get_effective_plan_for_user(fresh)
    if not unrestricted:
        limit = get_plan_limits(plan, session).monthly_ai_questions
        if limit is not None:
            month_key = current_usage_month()
            used = user_repository.get_ai_usage_for_month(fresh.id, month_key)
            if used + question_count > limit:
                raise HTTPException(
                    status_code=429,
                    detail=f"سهمیه ماهانه هوش مصنوعی پلن شما ({limit} سؤال) به پایان رسیده است. لطفاً اشتراک خود را ارتقا دهید.",
                )
    return plan, unrestricted, fresh.id


@router.get("/models", response_model=AIModelsResponse)
def list_ai_models(
    current_teacher: TeacherOrLegacyDep,
    user_repository: UserRepositoryDep,
    plan: str | None = Query(default=None),
    refresh: bool = Query(default=False),
) -> AIModelsResponse:
    if current_teacher is not None:
        fresh = user_repository.get_by_id(current_teacher.id) or current_teacher
        effective_plan, _ = get_effective_plan_for_user(fresh)
        username = fresh.username
    else:
        effective_plan = plan
        username = None
    return list_available_models(
        settings=get_settings(),
        username=username,
        requested_plan=effective_plan,
        refresh=refresh,
    )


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
            return await run_in_threadpool(
                extract_text_from_pdf_source,
                pdf_bytes=data,
                ocr_client=ocr_client,
                content_type=file.content_type,
                filename=file.filename,
            )
        return await run_in_threadpool(
            extract_text_from_image_source,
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
    session: DbSession,
    assistant: AIExamAssistantDep,
    current_teacher: TeacherOrLegacyDep,
    user_repository: UserRepositoryDep,
) -> AIQuestionDraft:
    username = current_teacher.username if current_teacher is not None else None
    plan, _, user_id = _resolve_plan_and_check_quota(
        current_teacher, user_repository, request.plan, question_count=1, session=session
    )
    selected = _select_assistant(assistant, request.model_id, plan, username)
    try:
        draft = selected.generate_question(
            question_type=request.question_type,
            topic=request.topic,
            source_text=request.source_text,
            grade_level=request.grade_level,
            difficulty=_normalize_difficulty(request.difficulty),
            max_score=request.max_score,
        )
    except AIAssistantError as error:
        raise _handle_ai_error(error)
    if user_id:
        user_repository.increment_ai_usage(user_id, current_usage_month(), count=1)
    return draft


@router.post("/improve-question", response_model=AIQuestionImprovement)
def improve_question(
    request: AIImproveQuestionRequest,
    session: DbSession,
    assistant: AIExamAssistantDep,
    current_teacher: TeacherOrLegacyDep,
    user_repository: UserRepositoryDep,
) -> AIQuestionImprovement:
    username = current_teacher.username if current_teacher is not None else None
    plan, _, user_id = _resolve_plan_and_check_quota(
        current_teacher, user_repository, request.plan, question_count=1, session=session
    )
    selected = _select_assistant(assistant, request.model_id, plan, username)
    try:
        res = selected.improve_question(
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
    if user_id:
        user_repository.increment_ai_usage(user_id, current_usage_month(), count=1)
    return res


@router.post("/generate-exam", response_model=AIExamDraft)
def generate_exam(
    request: AIGenerateExamRequest,
    session: DbSession,
    assistant: AIExamAssistantDep,
    current_teacher: TeacherOrLegacyDep,
    user_repository: UserRepositoryDep,
) -> AIExamDraft:
    username = current_teacher.username if current_teacher is not None else None
    requested_count = max(1, sum(max(0, c) for c in request.question_counts.values()))
    plan, _, user_id = _resolve_plan_and_check_quota(
        current_teacher,
        user_repository,
        request.plan,
        question_count=requested_count,
        session=session,
    )
    selected = _select_assistant(assistant, request.model_id, plan, username)
    try:
        draft = selected.generate_exam(
            question_counts=request.question_counts,
            title=request.title,
            topic=request.topic,
            source_text=request.source_text,
            grade_level=request.grade_level,
            difficulty=_normalize_difficulty(request.difficulty),
        )
    except AIAssistantError as error:
        raise _handle_ai_error(error)
    if user_id:
        user_repository.increment_ai_usage(
            user_id, current_usage_month(), count=max(1, len(draft.questions))
        )
    return draft
