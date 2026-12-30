# * ==============================================================================
# *                          Router: Exams / Questions
# * ==============================================================================

import base64
import io
from typing import Literal

from fastapi import APIRouter, File, HTTPException, Query, UploadFile
from fastapi.responses import Response, StreamingResponse
from PIL import Image, UnidentifiedImageError
from starlette.concurrency import run_in_threadpool

Image.MAX_IMAGE_PIXELS = 25_000_000

from app.dependencies import (
    DbSession,
    ExamRepositoryDep,
    ExamSheetRendererDep,
    SchoolClassRepositoryDep,
    StudentRepositoryDep,
    TeacherOrLegacyDep,
)
from app.routers.subscription import ensure_active_exam_limit
from app.schemas import (
    ExamCreateRequest,
    ExamPublishRequest,
    ExamUpdateRequest,
    QuestionCreateRequest,
    QuestionImageUpdateRequest,
    QuestionUpdateRequest,
    UploadedQuestionImageResponse,
)
from domain.models.exam import Exam, Question
from export.exam_sheet_renderer import (
    ExamSheetRenderOptions,
    PrintableExamPreviewResponse,
)
from input.manual.manual_input_handler import build_question_from_manual_input
from input.validation import InputValidationError, validate_image_upload
from normalization.number_normalizer import normalize_unit
from normalization.text_normalizer import normalize_text

router = APIRouter(prefix="/exams", tags=["exams"])


def _ensure_exam_access(exam: Exam, current_teacher) -> None:
    if (
        current_teacher is not None
        and exam.owner_teacher_id is not None
        and exam.owner_teacher_id != current_teacher.id
    ):
        raise HTTPException(status_code=403, detail="شما به این آزمون دسترسی ندارید.")


def _ensure_class_ownership(school_class, current_teacher) -> None:
    if (
        current_teacher is not None
        and school_class.owner_teacher_id is not None
        and school_class.owner_teacher_id != current_teacher.id
    ):
        raise HTTPException(status_code=403, detail="شما به این کلاس دسترسی ندارید.")


@router.post("", response_model=Exam, status_code=201)
def create_exam(
    request: ExamCreateRequest,
    session: DbSession,
    exam_repository: ExamRepositoryDep,
    class_repository: SchoolClassRepositoryDep,
    current_teacher: TeacherOrLegacyDep,
) -> Exam:
    if request.target_class_id:
        target_class = class_repository.get_by_id(request.target_class_id)
        if not target_class:
            raise HTTPException(status_code=404, detail="کلاس انتخاب‌شده یافت نشد.")
        _ensure_class_ownership(target_class, current_teacher)
    if request.starts_at and request.ends_at and request.ends_at <= request.starts_at:
        raise HTTPException(status_code=400, detail="تاریخ پایان آزمون باید بعد از تاریخ شروع باشد.")
    if current_teacher is not None:
        existing_exams = exam_repository.list_all(teacher_id=current_teacher.id)
        ensure_active_exam_limit(current_teacher, len(existing_exams), session=session)

    exam = Exam(
        title=request.title.strip(),
        owner_teacher_id=current_teacher.id if current_teacher else None,
        target_class_id=request.target_class_id,
        duration_minutes=request.duration_minutes,
        starts_at=request.starts_at,
        ends_at=request.ends_at,
        has_password=bool(request.access_password and request.access_password.strip()),
        auto_grade_and_publish=request.auto_grade_and_publish,
        results_published=False,
        allow_student_photo_upload=request.allow_student_photo_upload,
        shuffle_questions=request.shuffle_questions,
        shuffle_options=request.shuffle_options,
        track_tab_switches=request.track_tab_switches,
    )
    exam_repository.save(exam, access_password=request.access_password)
    return exam_repository.get_by_id(exam.id) or exam


@router.get("", response_model=list[Exam])
def list_exams(
    exam_repository: ExamRepositoryDep,
    current_teacher: TeacherOrLegacyDep,
    q: str = Query(default=""),
) -> list[Exam]:
    return exam_repository.list_all(
        teacher_id=current_teacher.id if current_teacher else None,
        query=q,
    )


@router.get("/{exam_id}", response_model=Exam)
def get_exam(
    exam_id: str,
    exam_repository: ExamRepositoryDep,
    current_teacher: TeacherOrLegacyDep,
) -> Exam:
    exam = exam_repository.get_by_id(exam_id)
    if not exam:
        raise HTTPException(status_code=404, detail="Exam not found")
    _ensure_exam_access(exam, current_teacher)
    return exam


@router.patch("/{exam_id}", response_model=Exam)
def update_exam(
    exam_id: str,
    request: ExamUpdateRequest,
    exam_repository: ExamRepositoryDep,
    class_repository: SchoolClassRepositoryDep,
    current_teacher: TeacherOrLegacyDep,
) -> Exam:
    exam = exam_repository.get_by_id(exam_id)
    if not exam:
        raise HTTPException(status_code=404, detail="Exam not found")
    _ensure_exam_access(exam, current_teacher)

    if request.target_class_id:
        target_class = class_repository.get_by_id(request.target_class_id)
        if not target_class:
            raise HTTPException(status_code=404, detail="کلاس انتخاب‌شده یافت نشد.")
        _ensure_class_ownership(target_class, current_teacher)

    eff_start = None if request.clear_starts_at else (request.starts_at if request.starts_at is not None else exam.starts_at)
    eff_end = None if request.clear_ends_at else (request.ends_at if request.ends_at is not None else exam.ends_at)
    if eff_start and eff_end and eff_end <= eff_start:
        raise HTTPException(status_code=400, detail="تاریخ پایان آزمون باید بعد از تاریخ شروع باشد.")

    updated = exam_repository.update_exam(
        exam_id=exam_id,
        title=request.title,
        duration_minutes=request.duration_minutes,
        clear_duration=request.clear_duration,
        starts_at=request.starts_at,
        clear_starts_at=request.clear_starts_at,
        ends_at=request.ends_at,
        clear_ends_at=request.clear_ends_at,
        target_class_id=request.target_class_id,
        clear_target_class=request.clear_target_class,
        access_password=request.access_password,
        clear_password=request.clear_password,
        auto_grade_and_publish=request.auto_grade_and_publish,
        results_published=request.results_published,
        allow_student_photo_upload=request.allow_student_photo_upload,
        shuffle_questions=request.shuffle_questions,
        shuffle_options=request.shuffle_options,
        track_tab_switches=request.track_tab_switches,
    )
    assert updated is not None
    return updated


@router.post("/{exam_id}/publish", response_model=Exam)
def publish_exam_results(
    exam_id: str,
    request: ExamPublishRequest,
    exam_repository: ExamRepositoryDep,
    current_teacher: TeacherOrLegacyDep,
) -> Exam:
    exam = exam_repository.get_by_id(exam_id)
    if not exam:
        raise HTTPException(status_code=404, detail="Exam not found")
    _ensure_exam_access(exam, current_teacher)
    updated = exam_repository.update_exam(exam_id=exam_id, results_published=request.publish)
    assert updated is not None
    return updated


@router.post("/{exam_id}/questions", response_model=Question, status_code=201)
def add_question(
    exam_id: str,
    request: QuestionCreateRequest,
    exam_repository: ExamRepositoryDep,
    current_teacher: TeacherOrLegacyDep,
) -> Question:
    exam = exam_repository.get_by_id(exam_id)
    if not exam:
        raise HTTPException(status_code=404, detail="Exam not found")
    _ensure_exam_access(exam, current_teacher)

    try:
        question = build_question_from_manual_input(
            exam_id=exam_id,
            question_text=request.question_text,
            question_type=request.question_type,
            correct_answer=request.correct_answer,
            max_score=request.max_score,
            numeric_tolerance=request.numeric_tolerance,
            rubric=request.rubric,
            options=request.options,
            image=request.image,
            topic=request.topic,
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))
    exam_repository.add_question(question)
    return question


@router.patch("/{exam_id}/questions/{question_id}", response_model=Question)
def update_question(
    exam_id: str,
    question_id: str,
    request: QuestionUpdateRequest,
    exam_repository: ExamRepositoryDep,
    current_teacher: TeacherOrLegacyDep,
) -> Question:
    exam = exam_repository.get_by_id(exam_id)
    if not exam:
        raise HTTPException(status_code=404, detail="Exam not found")
    _ensure_exam_access(exam, current_teacher)

    existing = exam_repository.get_question(question_id)
    if not existing or existing.exam_id != exam_id:
        raise HTTPException(status_code=404, detail="Question not found")

    ca = request.correct_answer.model_copy(
        update={
            "selected_option": normalize_text(request.correct_answer.selected_option)
            if request.correct_answer.selected_option
            else None,
            "text": normalize_text(request.correct_answer.text)
            if request.correct_answer.text
            else None,
            "unit": normalize_unit(request.correct_answer.unit)
            if request.correct_answer.unit
            else None,
            "essay_reference": normalize_text(request.correct_answer.essay_reference)
            if request.correct_answer.essay_reference
            else None,
        }
    )
    updated_q = Question(
        id=question_id,
        exam_id=exam_id,
        question_text=normalize_text(request.question_text),
        question_type=request.question_type,
        correct_answer=ca,
        max_score=request.max_score,
        numeric_tolerance=request.numeric_tolerance,
        rubric=request.rubric,
        options=[normalize_text(o) for o in request.options] if request.options else None,
        image=request.image,
        topic=normalize_text(request.topic) if request.topic else None,
    )
    saved = exam_repository.update_question(updated_q)
    assert saved is not None
    return saved


@router.delete("/{exam_id}/questions/{question_id}", status_code=204)
def delete_question(
    exam_id: str,
    question_id: str,
    exam_repository: ExamRepositoryDep,
    current_teacher: TeacherOrLegacyDep,
) -> None:
    exam = exam_repository.get_by_id(exam_id)
    if not exam:
        raise HTTPException(status_code=404, detail="Exam not found")
    _ensure_exam_access(exam, current_teacher)

    existing = exam_repository.get_question(question_id)
    if not existing or existing.exam_id != exam_id:
        raise HTTPException(status_code=404, detail="Question not found")
    exam_repository.delete_question(question_id)


def _process_uploaded_question_image(
    raw_bytes: bytes, content_type: str | None, filename: str | None
) -> UploadedQuestionImageResponse:
    validate_image_upload(raw_bytes, content_type, filename)
    with Image.open(io.BytesIO(raw_bytes)) as pil_img:
        pil_img.load()
        width, height = pil_img.size
        max_side = 1600
        if max(width, height) > max_side:
            pil_img.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
            width, height = pil_img.size
        out = io.BytesIO()
        fmt = "PNG" if pil_img.mode in ("RGBA", "LA", "P") else "JPEG"
        if fmt == "JPEG" and pil_img.mode != "RGB":
            pil_img = pil_img.convert("RGB")
        pil_img.save(out, format=fmt, quality=90 if fmt == "JPEG" else None)
        encoded = base64.b64encode(out.getvalue()).decode("ascii")
        mime = "image/png" if fmt == "PNG" else "image/jpeg"
    return UploadedQuestionImageResponse(
        image_data_url=f"data:{mime};base64,{encoded}",
        width=width,
        height=height,
    )


@router.post("/upload-question-image", response_model=UploadedQuestionImageResponse)
async def upload_question_image(
    current_teacher: TeacherOrLegacyDep,
    image: UploadFile = File(...),
) -> UploadedQuestionImageResponse:
    _ = current_teacher
    raw_bytes = await image.read()
    try:
        return await run_in_threadpool(
            _process_uploaded_question_image,
            raw_bytes,
            image.content_type,
            image.filename,
        )
    except InputValidationError as error:
        raise HTTPException(status_code=400, detail=str(error))
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError):
        raise HTTPException(status_code=400, detail="فایل تصویر خراب، بیش‌ازحد بزرگ یا نامعتبر است.")


@router.patch("/{exam_id}/questions/{question_id}/image", response_model=Question)
def update_question_image(
    exam_id: str,
    question_id: str,
    request: QuestionImageUpdateRequest,
    exam_repository: ExamRepositoryDep,
    current_teacher: TeacherOrLegacyDep,
) -> Question:
    exam = exam_repository.get_by_id(exam_id)
    if not exam:
        raise HTTPException(status_code=404, detail="Exam not found")
    _ensure_exam_access(exam, current_teacher)

    existing = exam_repository.get_question(question_id)
    if not existing or existing.exam_id != exam_id:
        raise HTTPException(status_code=404, detail="Question not found")
    updated = exam_repository.update_question_image(question_id, request.image)
    assert updated is not None
    return updated


@router.get("/{exam_id}/questions", response_model=list[Question])
def list_questions(
    exam_id: str,
    exam_repository: ExamRepositoryDep,
    current_teacher: TeacherOrLegacyDep,
) -> list[Question]:
    exam = exam_repository.get_by_id(exam_id)
    if not exam:
        raise HTTPException(status_code=404, detail="Exam not found")
    _ensure_exam_access(exam, current_teacher)
    return exam_repository.list_questions(exam_id)


@router.delete("/{exam_id}", status_code=204)
def delete_exam(
    exam_id: str,
    exam_repository: ExamRepositoryDep,
    current_teacher: TeacherOrLegacyDep,
) -> None:
    exam = exam_repository.get_by_id(exam_id)
    if not exam:
        raise HTTPException(status_code=404, detail="Exam not found")
    _ensure_exam_access(exam, current_teacher)
    exam_repository.delete(exam_id)


def _render_exam_or_404(
    exam_id: str,
    exam_repository: ExamRepositoryDep,
    renderer: ExamSheetRendererDep,
    current_teacher,
    page_size: Literal["a4", "a5", "letter"],
    target_pages: int | None,
    dpi: int,
    include_header: bool,
    include_answer_boxes: bool,
    include_qr: bool = True,
    student_id: str | None = None,
    student_repository=None,
):
    exam = exam_repository.get_by_id(exam_id)
    if not exam:
        raise HTTPException(status_code=404, detail="Exam not found")
    _ensure_exam_access(exam, current_teacher)
    if not exam.questions:
        raise HTTPException(status_code=400, detail="Exam has no questions to render")
    student_name: str | None = None
    if student_id:
        if student_repository is None:
            raise HTTPException(status_code=400, detail="Student lookup unavailable")
        student = student_repository.get_by_id(student_id)
        if not student:
            raise HTTPException(status_code=404, detail="دانش‌آموز انتخاب‌شده یافت نشد.")
        student_name = student.full_name
    options = ExamSheetRenderOptions(
        page_size=page_size,
        target_pages=target_pages,
        dpi=dpi,
        include_header=include_header,
        include_answer_boxes=include_answer_boxes,
        include_qr=include_qr,
        student_id=student_id,
        student_name=student_name,
    )
    return renderer.render(exam, options)


@router.get("/{exam_id}/printable/preview", response_model=PrintableExamPreviewResponse)
def preview_printable_exam(
    exam_id: str,
    exam_repository: ExamRepositoryDep,
    student_repository: StudentRepositoryDep,
    renderer: ExamSheetRendererDep,
    current_teacher: TeacherOrLegacyDep,
    page_size: Literal["a4", "a5", "letter"] = Query(default="a4"),
    target_pages: int | None = Query(default=None, ge=1, le=20),
    dpi: int = Query(default=150, ge=100, le=300),
    include_header: bool = Query(default=True),
    include_answer_boxes: bool = Query(default=True),
    include_qr: bool = Query(default=True),
    student_id: str | None = Query(default=None),
) -> PrintableExamPreviewResponse:
    rendered = _render_exam_or_404(
        exam_id,
        exam_repository,
        renderer,
        current_teacher,
        page_size,
        target_pages,
        dpi,
        include_header,
        include_answer_boxes,
        include_qr=include_qr,
        student_id=student_id,
        student_repository=student_repository,
    )
    return PrintableExamPreviewResponse.from_rendered(rendered)


@router.get("/{exam_id}/printable/page/{page_number}.png")
def download_printable_page_png(
    exam_id: str,
    page_number: int,
    exam_repository: ExamRepositoryDep,
    student_repository: StudentRepositoryDep,
    renderer: ExamSheetRendererDep,
    current_teacher: TeacherOrLegacyDep,
    page_size: Literal["a4", "a5", "letter"] = Query(default="a4"),
    target_pages: int | None = Query(default=None, ge=1, le=20),
    dpi: int = Query(default=150, ge=100, le=300),
    include_header: bool = Query(default=True),
    include_answer_boxes: bool = Query(default=True),
    include_qr: bool = Query(default=True),
    student_id: str | None = Query(default=None),
) -> Response:
    rendered = _render_exam_or_404(
        exam_id,
        exam_repository,
        renderer,
        current_teacher,
        page_size,
        target_pages,
        dpi,
        include_header,
        include_answer_boxes,
        include_qr=include_qr,
        student_id=student_id,
        student_repository=student_repository,
    )
    if page_number < 1 or page_number > rendered.page_count:
        raise HTTPException(status_code=404, detail="Requested page number out of range")
    page = rendered.pages[page_number - 1]
    return Response(
        content=page.png_bytes,
        media_type="image/png",
        headers={
            "Content-Disposition": f'attachment; filename="exam-{exam_id}-page-{page_number}.png"'
        },
    )


@router.get("/{exam_id}/printable/images.zip")
def download_printable_images_zip(
    exam_id: str,
    exam_repository: ExamRepositoryDep,
    student_repository: StudentRepositoryDep,
    renderer: ExamSheetRendererDep,
    current_teacher: TeacherOrLegacyDep,
    page_size: Literal["a4", "a5", "letter"] = Query(default="a4"),
    target_pages: int | None = Query(default=None, ge=1, le=20),
    dpi: int = Query(default=150, ge=100, le=300),
    include_header: bool = Query(default=True),
    include_answer_boxes: bool = Query(default=True),
    include_qr: bool = Query(default=True),
    student_id: str | None = Query(default=None),
) -> StreamingResponse:
    rendered = _render_exam_or_404(
        exam_id,
        exam_repository,
        renderer,
        current_teacher,
        page_size,
        target_pages,
        dpi,
        include_header,
        include_answer_boxes,
        include_qr=include_qr,
        student_id=student_id,
        student_repository=student_repository,
    )
    zip_bytes = rendered.to_zip_bytes()
    return StreamingResponse(
        io.BytesIO(zip_bytes),
        media_type="application/zip",
        headers={
            "Content-Disposition": f'attachment; filename="exam-{exam_id}-{page_size}-{rendered.page_count}pages.zip"'
        },
    )


@router.get("/{exam_id}/printable/pdf")
def download_printable_pdf(
    exam_id: str,
    exam_repository: ExamRepositoryDep,
    student_repository: StudentRepositoryDep,
    renderer: ExamSheetRendererDep,
    current_teacher: TeacherOrLegacyDep,
    page_size: Literal["a4", "a5", "letter"] = Query(default="a4"),
    target_pages: int | None = Query(default=None, ge=1, le=20),
    dpi: int = Query(default=150, ge=100, le=300),
    include_header: bool = Query(default=True),
    include_answer_boxes: bool = Query(default=True),
    include_qr: bool = Query(default=True),
    student_id: str | None = Query(default=None),
) -> StreamingResponse:
    rendered = _render_exam_or_404(
        exam_id,
        exam_repository,
        renderer,
        current_teacher,
        page_size,
        target_pages,
        dpi,
        include_header,
        include_answer_boxes,
        include_qr=include_qr,
        student_id=student_id,
        student_repository=student_repository,
    )
    pdf_bytes = rendered.to_pdf_bytes()
    return StreamingResponse(
        io.BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="exam-{exam_id}-{page_size}-{rendered.page_count}pages.pdf"'
        },
    )
