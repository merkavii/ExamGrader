# * ==============================================================================
# *                          Router: Exams / Questions
# * ==============================================================================

import base64
import io
from typing import Literal

from fastapi import APIRouter, File, HTTPException, Query, UploadFile
from fastapi.responses import Response, StreamingResponse
from PIL import Image, UnidentifiedImageError

from app.dependencies import ExamRepositoryDep, ExamSheetRendererDep
from app.schemas import (
    ExamCreateRequest,
    QuestionCreateRequest,
    QuestionImageUpdateRequest,
    UploadedQuestionImageResponse,
)
from domain.models.exam import Exam, Question
from export.exam_sheet_renderer import (
    ExamSheetRenderOptions,
    PrintableExamPreviewResponse,
)
from input.manual.manual_input_handler import build_question_from_manual_input
from input.validation import InputValidationError, validate_image_upload

router = APIRouter(prefix="/exams", tags=["exams"])


@router.post("", response_model=Exam, status_code=201)
def create_exam(request: ExamCreateRequest, exam_repository: ExamRepositoryDep) -> Exam:
    exam = Exam(title=request.title)
    exam_repository.save(exam)
    return exam


@router.get("", response_model=list[Exam])
def list_exams(exam_repository: ExamRepositoryDep) -> list[Exam]:
    return exam_repository.list_all()


@router.get("/{exam_id}", response_model=Exam)
def get_exam(exam_id: str, exam_repository: ExamRepositoryDep) -> Exam:
    exam = exam_repository.get_by_id(exam_id)
    if not exam:
        raise HTTPException(status_code=404, detail="Exam not found")
    return exam


@router.post("/{exam_id}/questions", response_model=Question, status_code=201)
def add_question(
    exam_id: str,
    request: QuestionCreateRequest,
    exam_repository: ExamRepositoryDep,
) -> Question:
    exam = exam_repository.get_by_id(exam_id)
    if not exam:
        raise HTTPException(status_code=404, detail="Exam not found")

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
    exam_repository.add_question(question)
    return question


@router.post("/upload-question-image", response_model=UploadedQuestionImageResponse)
async def upload_question_image(
    image: UploadFile = File(...),
) -> UploadedQuestionImageResponse:
    raw_bytes = await image.read()
    try:
        validate_image_upload(
            raw_bytes,
            image.content_type,
            image.filename,
        )
        with Image.open(io.BytesIO(raw_bytes)) as pil_img:
            pil_img.load()
            width, height = pil_img.size
            # ? اگر تصویر خیلی بزرگ بود برای سبک‌ماندن برگه، با حفظ نسبت کوچک‌تر می‌کنیم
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
    except InputValidationError as error:
        raise HTTPException(status_code=400, detail=str(error))
    except (UnidentifiedImageError, OSError):
        raise HTTPException(status_code=400, detail="فایل تصویر خراب یا نامعتبر است.")

    return UploadedQuestionImageResponse(
        image_data_url=f"data:{mime};base64,{encoded}",
        width=width,
        height=height,
    )


@router.patch("/{exam_id}/questions/{question_id}/image", response_model=Question)
def update_question_image(
    exam_id: str,
    question_id: str,
    request: QuestionImageUpdateRequest,
    exam_repository: ExamRepositoryDep,
) -> Question:
    if not exam_repository.get_by_id(exam_id):
        raise HTTPException(status_code=404, detail="Exam not found")
    existing = exam_repository.get_question(question_id)
    if not existing or existing.exam_id != exam_id:
        raise HTTPException(status_code=404, detail="Question not found")
    updated = exam_repository.update_question_image(question_id, request.image)
    assert updated is not None
    return updated


@router.get("/{exam_id}/questions", response_model=list[Question])
def list_questions(exam_id: str, exam_repository: ExamRepositoryDep) -> list[Question]:
    exam = exam_repository.get_by_id(exam_id)
    if not exam:
        raise HTTPException(status_code=404, detail="Exam not found")
    return exam_repository.list_questions(exam_id)


@router.delete("/{exam_id}", status_code=204)
def delete_exam(exam_id: str, exam_repository: ExamRepositoryDep) -> None:
    exam = exam_repository.get_by_id(exam_id)
    if not exam:
        raise HTTPException(status_code=404, detail="Exam not found")
    exam_repository.delete(exam_id)


def _render_exam_or_404(
    exam_id: str,
    exam_repository: ExamRepositoryDep,
    renderer: ExamSheetRendererDep,
    page_size: Literal["a4", "a5", "letter"],
    target_pages: int | None,
    dpi: int,
    include_header: bool,
    include_answer_boxes: bool,
):
    exam = exam_repository.get_by_id(exam_id)
    if not exam:
        raise HTTPException(status_code=404, detail="Exam not found")
    if not exam.questions:
        raise HTTPException(status_code=400, detail="Exam has no questions to render")
    options = ExamSheetRenderOptions(
        page_size=page_size,
        target_pages=target_pages,
        dpi=dpi,
        include_header=include_header,
        include_answer_boxes=include_answer_boxes,
    )
    return renderer.render(exam, options)


@router.get("/{exam_id}/printable/preview", response_model=PrintableExamPreviewResponse)
def preview_printable_exam(
    exam_id: str,
    exam_repository: ExamRepositoryDep,
    renderer: ExamSheetRendererDep,
    page_size: Literal["a4", "a5", "letter"] = Query(default="a4"),
    target_pages: int | None = Query(default=None, ge=1, le=20),
    dpi: int = Query(default=150, ge=100, le=300),
    include_header: bool = Query(default=True),
    include_answer_boxes: bool = Query(default=True),
) -> PrintableExamPreviewResponse:
    rendered = _render_exam_or_404(
        exam_id,
        exam_repository,
        renderer,
        page_size,
        target_pages,
        dpi,
        include_header,
        include_answer_boxes,
    )
    return PrintableExamPreviewResponse.from_rendered(rendered)


@router.get("/{exam_id}/printable/page/{page_number}.png")
def download_printable_page_png(
    exam_id: str,
    page_number: int,
    exam_repository: ExamRepositoryDep,
    renderer: ExamSheetRendererDep,
    page_size: Literal["a4", "a5", "letter"] = Query(default="a4"),
    target_pages: int | None = Query(default=None, ge=1, le=20),
    dpi: int = Query(default=150, ge=100, le=300),
    include_header: bool = Query(default=True),
    include_answer_boxes: bool = Query(default=True),
) -> Response:
    rendered = _render_exam_or_404(
        exam_id,
        exam_repository,
        renderer,
        page_size,
        target_pages,
        dpi,
        include_header,
        include_answer_boxes,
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
    renderer: ExamSheetRendererDep,
    page_size: Literal["a4", "a5", "letter"] = Query(default="a4"),
    target_pages: int | None = Query(default=None, ge=1, le=20),
    dpi: int = Query(default=150, ge=100, le=300),
    include_header: bool = Query(default=True),
    include_answer_boxes: bool = Query(default=True),
) -> StreamingResponse:
    rendered = _render_exam_or_404(
        exam_id,
        exam_repository,
        renderer,
        page_size,
        target_pages,
        dpi,
        include_header,
        include_answer_boxes,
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
    renderer: ExamSheetRendererDep,
    page_size: Literal["a4", "a5", "letter"] = Query(default="a4"),
    target_pages: int | None = Query(default=None, ge=1, le=20),
    dpi: int = Query(default=150, ge=100, le=300),
    include_header: bool = Query(default=True),
    include_answer_boxes: bool = Query(default=True),
) -> StreamingResponse:
    rendered = _render_exam_or_404(
        exam_id,
        exam_repository,
        renderer,
        page_size,
        target_pages,
        dpi,
        include_header,
        include_answer_boxes,
    )
    pdf_bytes = rendered.to_pdf_bytes()
    return StreamingResponse(
        io.BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="exam-{exam_id}-{page_size}-{rendered.page_count}pages.pdf"'
        },
    )
