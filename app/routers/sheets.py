# * ==============================================================================
# *                          Router: Sheets
# * ==============================================================================

from fastapi import APIRouter, File, HTTPException, UploadFile
from starlette.concurrency import run_in_threadpool

from app.dependencies import (
    CSVInputProcessorDep,
    ExamAttemptRepositoryDep,
    ExamRepositoryDep,
    ImageInputProcessorDep,
    PDFInputProcessorDep,
    StudentAnswerRepositoryDep,
    StudentRepositoryDep,
    TeacherOrLegacyDep,
)
from app.routers.exams import _ensure_exam_access
from app.schemas import (
    CSVImportSummaryResponse,
    SheetStatusResponse,
    SheetSubmitRequest,
)
from domain.models.enums import AnswerSource
from domain.models.student import StudentAnswer
from extraction.answer_sheet_extractor import AnswerSheetExtractionResult
from input.manual.manual_input_handler import build_student_answer_from_manual_input
from input.pdf.pdf_input_processor import PDFExtractionResult
from input.validation import InputValidationError, validate_image_upload, validate_pdf_upload
from export.qr_utils import decode_sheet_qr_from_bytes, decode_sheet_qr_from_pdf
from ocr.gemini_vision_client import (
    GeminiVisionError,
    extract_exam_sheet_multi_with_gemini,
    extract_exam_sheet_with_gemini,
)

router = APIRouter(prefix="/exams/{exam_id}/students/{student_id}/answers", tags=["sheets"])


@router.post("", response_model=list[StudentAnswer], status_code=201)
def submit_sheet(
    exam_id: str,
    student_id: str,
    request: SheetSubmitRequest,
    exam_repository: ExamRepositoryDep,
    student_repository: StudentRepositoryDep,
    student_answer_repository: StudentAnswerRepositoryDep,
    exam_attempt_repository: ExamAttemptRepositoryDep,
    current_teacher: TeacherOrLegacyDep,
) -> list[StudentAnswer]:
    exam = exam_repository.get_by_id(exam_id)
    if not exam:
        raise HTTPException(status_code=404, detail="Exam not found")
    _ensure_exam_access(exam, current_teacher)
    if not student_repository.get_by_id(student_id):
        raise HTTPException(status_code=404, detail="Student not found")

    attempt = exam_attempt_repository.get_by_exam_and_student(exam_id, student_id)
    existing_answers = student_answer_repository.get_by_student_and_exam(student_id, exam_id)
    if (attempt and attempt.status == "submitted") or any(
        ans.source == AnswerSource.API for ans in existing_answers
    ):
        raise HTTPException(
            status_code=403,
            detail="پاسخ‌های ثبت‌شدهٔ آنلاین دانش‌آموز غیرقابل ویرایش هستند.",
        )

    valid_question_ids = {q.id for q in exam_repository.list_questions(exam_id)}

    saved_answers: list[StudentAnswer] = []
    for item in request.answers:
        if item.question_id not in valid_question_ids:
            raise HTTPException(
                status_code=400,
                detail=f"Question {item.question_id} does not belong to exam {exam_id}",
            )

        answer = build_student_answer_from_manual_input(
            exam_id=exam_id,
            student_id=student_id,
            question_id=item.question_id,
            answer_content=item.answer_content,
            source=request.source,
            extraction_confidence=item.extraction_confidence,
            image_quality=item.image_quality,
            extracted_text=item.extracted_text,
            source_metadata=item.source_metadata,
        )
        student_answer_repository.save(answer)
        saved_answers.append(answer)

    return saved_answers


@router.post("/extract-from-image", response_model=AnswerSheetExtractionResult)
async def extract_answers_from_image(
    exam_id: str,
    student_id: str,
    exam_repository: ExamRepositoryDep,
    student_repository: StudentRepositoryDep,
    processor: ImageInputProcessorDep,
    current_teacher: TeacherOrLegacyDep,
    image: UploadFile = File(...),
) -> AnswerSheetExtractionResult:
    exam = exam_repository.get_by_id(exam_id)
    if not exam:
        raise HTTPException(status_code=404, detail="Exam not found")
    _ensure_exam_access(exam, current_teacher)
    student = student_repository.get_by_id(student_id)
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")

    questions = exam_repository.list_questions(exam_id)
    if not questions:
        raise HTTPException(
            status_code=400, detail="Exam has no questions to extract answers for"
        )

    image_bytes = await image.read()
    try:
        extraction, _ = await run_in_threadpool(
            processor.process,
            image_bytes=image_bytes,
            questions=questions,
            content_type=image.content_type,
            filename=image.filename,
            student=student,
        )
        return extraction
    except InputValidationError as error:
        raise HTTPException(status_code=400, detail=str(error))


@router.post("/extract-with-ai", response_model=AnswerSheetExtractionResult)
async def extract_answers_with_ai(
    exam_id: str,
    student_id: str,
    exam_repository: ExamRepositoryDep,
    student_repository: StudentRepositoryDep,
    current_teacher: TeacherOrLegacyDep,
    image: UploadFile = File(...),
) -> AnswerSheetExtractionResult:
    """استخراج هوشمند پاسخ‌های برگه امتحانی (امتحان حضوری) با Gemini Vision."""
    exam = exam_repository.get_by_id(exam_id)
    if not exam:
        raise HTTPException(status_code=404, detail="Exam not found")
    _ensure_exam_access(exam, current_teacher)
    if not student_repository.get_by_id(student_id):
        raise HTTPException(status_code=404, detail="Student not found")

    questions = exam_repository.list_questions(exam_id)
    if not questions:
        raise HTTPException(
            status_code=400, detail="این آزمون هیچ سؤالی برای استخراج پاسخ ندارد."
        )

    image_bytes = await image.read()
    try:
        validate_image_upload(
            image_bytes, content_type=image.content_type, filename=image.filename
        )
    except InputValidationError as error:
        raise HTTPException(status_code=400, detail=str(error))

    try:
        return await run_in_threadpool(
            extract_exam_sheet_with_gemini,
            image_bytes=image_bytes,
            questions=questions,
            mime_type=image.content_type,
        )
    except GeminiVisionError as error:
        raise HTTPException(status_code=503, detail=str(error))


@router.post("/extract-with-ai-multi", response_model=AnswerSheetExtractionResult)
async def extract_answers_with_ai_multi(
    exam_id: str,
    student_id: str,
    exam_repository: ExamRepositoryDep,
    student_repository: StudentRepositoryDep,
    current_teacher: TeacherOrLegacyDep,
    images: list[UploadFile] = File(...),
) -> AnswerSheetExtractionResult:
    """استخراج و ادغام پاسخ‌های چند صفحه عکس از برگه امتحانی حضوری با Gemini Vision."""
    exam = exam_repository.get_by_id(exam_id)
    if not exam:
        raise HTTPException(status_code=404, detail="Exam not found")
    _ensure_exam_access(exam, current_teacher)
    if not student_repository.get_by_id(student_id):
        raise HTTPException(status_code=404, detail="Student not found")

    questions = exam_repository.list_questions(exam_id)
    if not questions:
        raise HTTPException(
            status_code=400, detail="این آزمون هیچ سؤالی برای استخراج پاسخ ندارد."
        )
    if not images:
        raise HTTPException(status_code=400, detail="حداقل یک تصویر ارسال کنید.")
    if len(images) > 10:
        raise HTTPException(status_code=400, detail="حداکثر ۱۰ صفحه تصویر در هر نوبت مجاز است.")

    pages: list[tuple[bytes, str | None]] = []
    for img in images:
        raw = await img.read()
        try:
            validate_image_upload(raw, content_type=img.content_type, filename=img.filename)
        except InputValidationError as error:
            raise HTTPException(status_code=400, detail=f"{img.filename or 'تصویر'}: {error}")
        pages.append((raw, img.content_type))

    try:
        return await run_in_threadpool(
            extract_exam_sheet_multi_with_gemini, pages=pages, questions=questions
        )
    except GeminiVisionError as error:
        raise HTTPException(status_code=503, detail=str(error))


@router.post("/extract-from-pdf", response_model=PDFExtractionResult)
async def extract_answers_from_pdf(
    exam_id: str,
    student_id: str,
    exam_repository: ExamRepositoryDep,
    student_repository: StudentRepositoryDep,
    processor: PDFInputProcessorDep,
    current_teacher: TeacherOrLegacyDep,
    pdf: UploadFile = File(...),
) -> PDFExtractionResult:
    exam = exam_repository.get_by_id(exam_id)
    if not exam:
        raise HTTPException(status_code=404, detail="Exam not found")
    _ensure_exam_access(exam, current_teacher)
    student = student_repository.get_by_id(student_id)
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")

    questions = exam_repository.list_questions(exam_id)
    if not questions:
        raise HTTPException(
            status_code=400, detail="Exam has no questions to extract answers for"
        )

    pdf_bytes = await pdf.read()
    try:
        pdf_result, _ = await run_in_threadpool(
            processor.process,
            pdf_bytes=pdf_bytes,
            questions=questions,
            content_type=pdf.content_type,
            filename=pdf.filename,
            student=student,
        )
        return pdf_result
    except InputValidationError as error:
        raise HTTPException(status_code=400, detail=str(error))


@router.get("", response_model=list[StudentAnswer])
def get_sheet(
    exam_id: str,
    student_id: str,
    exam_repository: ExamRepositoryDep,
    student_answer_repository: StudentAnswerRepositoryDep,
    current_teacher: TeacherOrLegacyDep,
) -> list[StudentAnswer]:
    exam = exam_repository.get_by_id(exam_id)
    if exam:
        _ensure_exam_access(exam, current_teacher)
    return student_answer_repository.get_by_student_and_exam(student_id, exam_id)


sheet_status_router = APIRouter(prefix="/exams/{exam_id}", tags=["sheets"])


@sheet_status_router.get("/sheets", response_model=list[SheetStatusResponse])
def list_sheet_statuses(
    exam_id: str,
    exam_repository: ExamRepositoryDep,
    student_repository: StudentRepositoryDep,
    student_answer_repository: StudentAnswerRepositoryDep,
    current_teacher: TeacherOrLegacyDep,
) -> list[SheetStatusResponse]:
    exam = exam_repository.get_by_id(exam_id)
    if not exam:
        raise HTTPException(status_code=404, detail="Exam not found")
    _ensure_exam_access(exam, current_teacher)

    total_questions = len(exam_repository.list_questions(exam_id))
    all_answers = student_answer_repository.get_by_exam(exam_id)

    answered_by_student: dict[str, set[str]] = {}
    for answer in all_answers:
        answered_by_student.setdefault(answer.student_id, set()).add(answer.question_id)

    students_by_id = {
        s.id: s for s in student_repository.get_many_by_ids(list(answered_by_student.keys()))
    }

    statuses = []
    for student_id, question_ids in answered_by_student.items():
        student = students_by_id.get(student_id)
        if not student:
            continue
        statuses.append(
            SheetStatusResponse(
                student_id=student.id,
                student_full_name=student.full_name,
                answered_questions=len(question_ids),
                total_questions=total_questions,
            )
        )
    return statuses


@sheet_status_router.post("/import-csv", response_model=CSVImportSummaryResponse)
async def import_answers_from_csv(
    exam_id: str,
    exam_repository: ExamRepositoryDep,
    student_repository: StudentRepositoryDep,
    student_answer_repository: StudentAnswerRepositoryDep,
    processor: CSVInputProcessorDep,
    current_teacher: TeacherOrLegacyDep,
    file: UploadFile = File(...),
) -> CSVImportSummaryResponse:
    exam = exam_repository.get_by_id(exam_id)
    if not exam:
        raise HTTPException(status_code=404, detail="Exam not found")
    _ensure_exam_access(exam, current_teacher)

    questions = exam_repository.list_questions(exam_id)
    if not questions:
        raise HTTPException(
            status_code=400, detail="Exam has no questions to import answers for"
        )

    students = student_repository.list_all()
    csv_bytes = await file.read()
    try:
        result = await run_in_threadpool(
            processor.process,
            csv_bytes=csv_bytes,
            questions=questions,
            students=students,
            content_type=file.content_type,
            filename=file.filename,
        )
    except InputValidationError as error:
        raise HTTPException(status_code=400, detail=str(error))

    for record in result.records:
        student_answer_repository.save(record.to_student_answer())

    return CSVImportSummaryResponse(
        total_rows=result.total_rows,
        imported_count=result.imported_count,
        skipped_count=result.skipped_count,
        errors=[err.model_dump() for err in result.errors],
    )


qr_router = APIRouter(prefix="/sheets", tags=["sheets"])


@qr_router.post("/detect-qr")
async def detect_sheet_qr(
    exam_repository: ExamRepositoryDep,
    student_repository: StudentRepositoryDep,
    current_teacher: TeacherOrLegacyDep,
    file: UploadFile = File(...),
) -> dict:
    """تشخیص خودکار آزمون و دانش‌آموز از روی کد QR درج‌شده روی برگه چاپی (تصویر یا PDF)."""
    raw_bytes = await file.read()
    content_type = (file.content_type or "").lower()
    filename = (file.filename or "").lower()
    is_pdf = content_type == "application/pdf" or filename.endswith(".pdf")

    try:
        if is_pdf:
            validate_pdf_upload(raw_bytes, content_type=file.content_type, filename=file.filename)
            if not raw_bytes.startswith(b"%PDF"):
                raise InputValidationError("فایل PDF معتبر نیست یا خراب است.")
            info = await run_in_threadpool(decode_sheet_qr_from_pdf, raw_bytes)
        else:
            validate_image_upload(raw_bytes, content_type=file.content_type, filename=file.filename)
            from PIL import Image, UnidentifiedImageError
            import io as _io

            try:
                with Image.open(_io.BytesIO(raw_bytes)) as _img:
                    _img.verify()
            except (UnidentifiedImageError, Image.DecompressionBombError, OSError):
                raise InputValidationError("فایل تصویر خراب یا نامعتبر است.")
            info = await run_in_threadpool(decode_sheet_qr_from_bytes, raw_bytes, "image")
    except InputValidationError as error:
        raise HTTPException(status_code=400, detail=str(error))

    if not info:
        return {
            "detected": False,
            "exam_id": None,
            "exam_title": None,
            "student_id": None,
            "student_full_name": None,
            "message": "کد QR معتبری در این برگه شناسایی نشد.",
        }

    exam = exam_repository.get_by_id(info.exam_id)
    if not exam:
        return {
            "detected": True,
            "exam_id": info.exam_id,
            "exam_title": None,
            "student_id": info.student_id,
            "student_full_name": None,
            "message": "کد QR خوانده شد اما آزمون مربوطه در سامانه یافت نشد.",
        }
    _ensure_exam_access(exam, current_teacher)

    student_name: str | None = None
    found_student_id: str | None = info.student_id
    if info.student_id:
        student = student_repository.get_by_id(info.student_id)
        if student:
            student_name = student.full_name
        else:
            found_student_id = None

    return {
        "detected": True,
        "exam_id": exam.id,
        "exam_title": exam.title,
        "student_id": found_student_id,
        "student_full_name": student_name,
        "message": (
            f"برگه شناسایی شد: {exam.title}" + (f" — {student_name}" if student_name else "")
        ),
    }
