# * ==============================================================================
# *                          Router: Student Portal
# * ==============================================================================

from datetime import datetime, timedelta, timezone
import random
import uuid

from fastapi import APIRouter, File, Form, HTTPException, Query, Request, UploadFile
from sqlalchemy import select
from starlette.concurrency import run_in_threadpool

from security.rate_limit import auth_rate_limiter

from app.dependencies import (
    ConnectionRepositoryDep,
    DbSession,
    ExamAttemptRepositoryDep,
    ExamRepositoryDep,
    GradeResultRepositoryDep,
    GradingServiceDep,
    SchoolClassRepositoryDep,
    StudentAnswerRepositoryDep,
    StudentUserDep,
    UserRepositoryDep,
)
from app.schemas import (
    ExamUnlockRequest,
    ExtractedAnswerPhotoResponse,
    GradeObjectionCreateRequest,
    GradeObjectionResponse,
    ProctorEventRequest,
    ProctorEventResponse,
    SanitizedQuestionResponse,
    StudentExamListItem,
    StudentExamResultDetailResponse,
    StudentExamSubmitRequest,
    StudentHistoryItem,
    StudentQuestionResultItem,
    UnlockedExamResponse,
)
from domain.models.enums import AnswerSource
from domain.models.exam import Exam
from domain.models.grading_result import GradeResult
from domain.models.user import UserProfile
from grading.aggregator import ScoreAggregator
from infrastructure.database.models import GradeObjectionORM, StudentExamPublicationORM
from input.manual.manual_input_handler import build_student_answer_from_manual_input
from input.validation import InputValidationError, validate_image_upload
from ocr.gemini_vision_client import GeminiVisionError, extract_single_answer_text

router = APIRouter(prefix="/student", tags=["student-portal"])


def _to_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def _exam_schedule_status(exam: Exam, now: datetime | None = None) -> str:
    current = now or datetime.now(timezone.utc)
    start_utc = _to_utc(exam.starts_at)
    end_utc = _to_utc(exam.ends_at)
    if start_utc and current < start_utc:
        return "upcoming"
    if end_utc and current > end_utc:
        return "ended"
    return "open"


def _can_student_view_results(
    exam: Exam,
    exam_results: list[GradeResult],
    student_published: bool = False,
) -> bool:
    if not exam_results:
        return False
    if student_published or exam.results_published:
        return True
    if exam.auto_grade_and_publish:
        has_pending_review = any(r.status.value == "needs_review" for r in exam_results)
        return not has_pending_review
    return False


def _student_published_map(session, student_id: str) -> dict[str, bool]:
    rows = session.scalars(
        select(StudentExamPublicationORM).where(
            StudentExamPublicationORM.student_id == student_id
        )
    ).all()
    return {r.exam_id: bool(r.is_published) for r in rows}


def _ensure_student_can_access_exam(
    exam: Exam,
    student_id: str,
    connection_repository: ConnectionRepositoryDep,
    class_repository: SchoolClassRepositoryDep,
) -> None:
    if not exam.owner_teacher_id or not connection_repository.is_connected(
        exam.owner_teacher_id, student_id
    ):
        raise HTTPException(
            status_code=403,
            detail="فقط دانش‌آموزانی که با معلم این آزمون ارتباط تأییدشده دارند مجاز به دسترسی هستند.",
        )
    if exam.target_class_id and not class_repository.is_student_in_class(
        exam.target_class_id, student_id
    ):
        raise HTTPException(
            status_code=403,
            detail="این آزمون فقط برای اعضای کلاس مشخص‌شده تعریف شده است.",
        )


@router.get("/teachers", response_model=list[UserProfile])
def list_my_teachers(
    current_student: StudentUserDep,
    connection_repository: ConnectionRepositoryDep,
    user_repository: UserRepositoryDep,
) -> list[UserProfile]:
    teacher_ids = connection_repository.list_connected_teacher_ids(current_student.id)
    teachers = [user_repository.get_by_id(tid) for tid in teacher_ids]
    return [t for t in teachers if t is not None]


@router.get("/exams", response_model=list[StudentExamListItem])
def list_available_exams(
    session: DbSession,
    current_student: StudentUserDep,
    connection_repository: ConnectionRepositoryDep,
    class_repository: SchoolClassRepositoryDep,
    exam_repository: ExamRepositoryDep,
    exam_attempt_repository: ExamAttemptRepositoryDep,
    grade_result_repository: GradeResultRepositoryDep,
    user_repository: UserRepositoryDep,
    q: str = Query(default=""),
) -> list[StudentExamListItem]:
    teacher_ids = connection_repository.list_connected_teacher_ids(current_student.id)
    class_ids = class_repository.list_student_class_ids(current_student.id)
    exams = exam_repository.list_for_student(teacher_ids, class_ids)
    if q.strip():
        needle = q.strip().lower()
        exams = [e for e in exams if needle in e.title.lower()]

    attempts_by_exam = {
        a.exam_id: a for a in exam_attempt_repository.list_by_student(current_student.id)
    }
    results_by_exam: dict[str, list[GradeResult]] = {}
    for res in grade_result_repository.get_by_student(current_student.id):
        results_by_exam.setdefault(res.exam_id, []).append(res)
    pub_by_exam = _student_published_map(session, current_student.id)

    items: list[StudentExamListItem] = []
    for exam in exams:
        teacher = (
            user_repository.get_by_id(exam.owner_teacher_id)
            if exam.owner_teacher_id
            else None
        )
        school_class = (
            class_repository.get_by_id(exam.target_class_id)
            if exam.target_class_id
            else None
        )
        attempt = attempts_by_exam.get(exam.id)
        exam_results = results_by_exam.get(exam.id, [])
        is_graded = _can_student_view_results(
            exam, exam_results, student_published=pub_by_exam.get(exam.id, False)
        )
        summary = (
            ScoreAggregator.aggregate(current_student.id, exam.id, exam_results)
            if is_graded
            else None
        )
        items.append(
            StudentExamListItem(
                exam_id=exam.id,
                title=exam.title,
                teacher_id=exam.owner_teacher_id,
                teacher_name=teacher.full_name if teacher else "معلم",
                teacher_username=teacher.username if teacher else None,
                target_class_id=exam.target_class_id,
                target_class_name=school_class.name if school_class else None,
                duration_minutes=exam.duration_minutes,
                starts_at=exam.starts_at,
                ends_at=exam.ends_at,
                schedule_status=_exam_schedule_status(exam),
                has_password=exam.has_password,
                share_token=exam.share_token,
                question_count=len(exam.questions),
                total_score=exam.total_score,
                attempt_status=attempt.status if attempt else "not_started",
                is_graded=is_graded,
                graded_score=summary.total_score if summary else None,
                max_total_score=summary.max_total_score if summary else None,
            )
        )
    return items


@router.post("/exams/access/{share_token}/unlock", response_model=UnlockedExamResponse)
def unlock_exam_by_link(
    share_token: str,
    request: ExamUnlockRequest,
    http_request: Request,
    current_student: StudentUserDep,
    exam_repository: ExamRepositoryDep,
    connection_repository: ConnectionRepositoryDep,
    class_repository: SchoolClassRepositoryDep,
    exam_attempt_repository: ExamAttemptRepositoryDep,
    student_answer_repository: StudentAnswerRepositoryDep,
    user_repository: UserRepositoryDep,
) -> UnlockedExamResponse:
    client_host = http_request.client.host if http_request.client else "unknown"
    allowed, retry_after = auth_rate_limiter.check_and_record(
        key=f"exam_unlock:{client_host}:{current_student.id}:{share_token}",
        max_attempts=10,
        window_seconds=60,
    )
    if not allowed:
        raise HTTPException(
            status_code=429,
            detail="تعداد تلاش‌ها برای ورود به آزمون بیش از حد مجاز است. لطفاً کمی بعد امتحان کنید.",
            headers={"Retry-After": str(retry_after)},
        )

    exam = exam_repository.get_by_share_token(share_token)
    if not exam:
        raise HTTPException(status_code=404, detail="آزمون با این لینک یافت نشد.")

    _ensure_student_can_access_exam(
        exam, current_student.id, connection_repository, class_repository
    )

    if exam.has_password and not exam_repository.verify_exam_password(
        exam.id, request.password
    ):
        raise HTTPException(status_code=403, detail="رمز آزمون اشتباه است.")

    existing_attempt = exam_attempt_repository.get_by_exam_and_student(
        exam.id, current_student.id
    )
    if not existing_attempt:
        sched = _exam_schedule_status(exam)
        if sched == "upcoming":
            raise HTTPException(
                status_code=403, detail="زمان شروع این آزمون هنوز فرا نرسیده است."
            )
        if sched == "ended":
            raise HTTPException(
                status_code=403, detail="مهلت شرکت در این آزمون به پایان رسیده است."
            )

    attempt = exam_attempt_repository.get_or_start(exam.id, current_student.id)
    teacher = (
        user_repository.get_by_id(exam.owner_teacher_id)
        if exam.owner_teacher_id
        else None
    )

    started_utc = _to_utc(attempt.started_at) or datetime.now(timezone.utc)
    expires_at = (
        started_utc + timedelta(minutes=exam.duration_minutes)
        if exam.duration_minutes
        else None
    )

    existing_answers = {
        ans.question_id: ans.answer_content
        for ans in student_answer_repository.get_by_student_and_exam(
            current_student.id, exam.id
        )
    }

    ordered_questions = list(exam.questions)
    if exam.shuffle_questions:
        q_rng = random.Random(f"{exam.id}:{current_student.id}:questions")
        q_rng.shuffle(ordered_questions)

    sanitized_questions = []
    for q in ordered_questions:
        left_items: list[str] | None = None
        right_items: list[str] | None = None
        if q.question_type.value == "matching" and q.correct_answer.matching_pairs:
            left_items = list(q.correct_answer.matching_pairs.keys())
            right_items = list(dict.fromkeys(q.correct_answer.matching_pairs.values()))
            rng = random.Random(f"{q.id}:{current_student.id}:match")
            rng.shuffle(right_items)
        opts = list(q.options) if q.options else None
        if opts and exam.shuffle_options and q.question_type.value == "multiple_choice":
            opt_rng = random.Random(f"{exam.id}:{current_student.id}:{q.id}:opts")
            opt_rng.shuffle(opts)
        sanitized_questions.append(
            SanitizedQuestionResponse(
                id=q.id,
                exam_id=q.exam_id,
                question_text=q.question_text,
                question_type=q.question_type,
                max_score=q.max_score,
                options=opts,
                unit=q.correct_answer.unit,
                matching_left_items=left_items,
                matching_right_items=right_items,
                image=q.image,
                topic=q.topic,
            )
        )

    return UnlockedExamResponse(
        exam_id=exam.id,
        title=exam.title,
        teacher_name=teacher.full_name if teacher else "معلم",
        duration_minutes=exam.duration_minutes,
        started_at=started_utc,
        expires_at=expires_at,
        already_submitted=attempt.status == "submitted",
        allow_student_photo_upload=exam.allow_student_photo_upload,
        track_tab_switches=exam.track_tab_switches,
        shuffle_questions=exam.shuffle_questions,
        shuffle_options=exam.shuffle_options,
        tab_switch_count=attempt.tab_switch_count,
        blur_count=attempt.blur_count,
        questions=sanitized_questions,
        existing_answers=existing_answers,
    )


@router.post("/exams/{exam_id}/proctor-event", response_model=ProctorEventResponse)
def report_proctor_event(
    exam_id: str,
    request: ProctorEventRequest,
    current_student: StudentUserDep,
    exam_repository: ExamRepositoryDep,
    connection_repository: ConnectionRepositoryDep,
    class_repository: SchoolClassRepositoryDep,
    exam_attempt_repository: ExamAttemptRepositoryDep,
) -> ProctorEventResponse:
    """ثبت سبک رویدادهای خروج از تب/فوکوس در حین برگزاری آزمون آنلاین."""
    exam = exam_repository.get_by_id(exam_id)
    if not exam:
        raise HTTPException(status_code=404, detail="آزمون یافت نشد.")
    _ensure_student_can_access_exam(
        exam, current_student.id, connection_repository, class_repository
    )
    if not exam.track_tab_switches:
        return ProctorEventResponse(tab_switch_count=0, blur_count=0, is_flagged=False)

    updated = exam_attempt_repository.record_proctor_event(
        exam_id=exam_id,
        student_id=current_student.id,
        event_type=request.event_type,
        question_id=request.question_id,
    )
    if not updated:
        raise HTTPException(status_code=403, detail="ابتدا باید وارد آزمون شوید.")
    return ProctorEventResponse(
        tab_switch_count=updated.tab_switch_count,
        blur_count=updated.blur_count,
        is_flagged=updated.is_flagged,
    )


@router.post("/exams/{exam_id}/extract-answer-photo", response_model=ExtractedAnswerPhotoResponse)
async def extract_student_answer_photo(
    exam_id: str,
    current_student: StudentUserDep,
    exam_repository: ExamRepositoryDep,
    connection_repository: ConnectionRepositoryDep,
    class_repository: SchoolClassRepositoryDep,
    image: UploadFile = File(...),
    question_id: str | None = Form(default=None),
) -> ExtractedAnswerPhotoResponse:
    """استخراج متن دست‌نویس عکس پاسخ دانش‌آموز (فقط اگر معلم اجازه داده باشد)."""
    exam = exam_repository.get_by_id(exam_id)
    if not exam:
        raise HTTPException(status_code=404, detail="آزمون یافت نشد.")
    _ensure_student_can_access_exam(
        exam, current_student.id, connection_repository, class_repository
    )
    if not exam.allow_student_photo_upload:
        raise HTTPException(
            status_code=403,
            detail="معلم برای این آزمون امکان ارسال عکس پاسخ را فعال نکرده است.",
        )

    question_text: str | None = None
    if question_id:
        q = next((x for x in exam.questions if x.id == question_id), None)
        if q:
            question_text = q.question_text

    image_bytes = await image.read()
    try:
        validate_image_upload(
            image_bytes, content_type=image.content_type, filename=image.filename
        )
    except InputValidationError as error:
        raise HTTPException(status_code=400, detail=str(error))

    try:
        text, confidence = await run_in_threadpool(
            extract_single_answer_text,
            image_bytes=image_bytes,
            question_text=question_text,
            mime_type=image.content_type,
        )
    except GeminiVisionError as error:
        raise HTTPException(status_code=503, detail=str(error))

    return ExtractedAnswerPhotoResponse(
        text=text,
        confidence=confidence,
        question_id=question_id,
    )


@router.post("/exams/{exam_id}/submit", response_model=StudentHistoryItem)
def submit_student_exam(
    exam_id: str,
    request: StudentExamSubmitRequest,
    current_student: StudentUserDep,
    exam_repository: ExamRepositoryDep,
    connection_repository: ConnectionRepositoryDep,
    class_repository: SchoolClassRepositoryDep,
    exam_attempt_repository: ExamAttemptRepositoryDep,
    student_answer_repository: StudentAnswerRepositoryDep,
    user_repository: UserRepositoryDep,
    grading_service: GradingServiceDep,
) -> StudentHistoryItem:
    exam = exam_repository.get_by_id(exam_id)
    if not exam:
        raise HTTPException(status_code=404, detail="آزمون یافت نشد.")

    _ensure_student_can_access_exam(
        exam, current_student.id, connection_repository, class_repository
    )

    attempt = exam_attempt_repository.get_by_exam_and_student(
        exam_id, current_student.id
    )
    if not attempt:
        raise HTTPException(
            status_code=403,
            detail="ابتدا باید از طریق لینک آزمون وارد شوید.",
        )
    if attempt.status == "submitted":
        raise HTTPException(
            status_code=400,
            detail="پاسخ‌های این آزمون قبلاً ثبت نهایی شده و قابل تغییر نیست.",
        )

    if exam.duration_minutes is not None:
        started_utc = (
            attempt.started_at
            if attempt.started_at.tzinfo is not None
            else attempt.started_at.replace(tzinfo=timezone.utc)
        )
        deadline = started_utc + timedelta(minutes=exam.duration_minutes, seconds=60)
        if datetime.now(timezone.utc) > deadline:
            raise HTTPException(
                status_code=400, detail="زمان مجاز شرکت در این آزمون به پایان رسیده است."
            )

    end_utc = _to_utc(exam.ends_at)
    if end_utc is not None and datetime.now(timezone.utc) > (end_utc + timedelta(seconds=60)):
        raise HTTPException(
            status_code=400, detail="مهلت پایانی این آزمون به پایان رسیده است."
        )

    valid_question_ids = {q.id for q in exam.questions}
    for item in request.answers:
        if item.question_id not in valid_question_ids:
            raise HTTPException(
                status_code=400,
                detail=f"Question {item.question_id} does not belong to exam {exam_id}",
            )
        answer = build_student_answer_from_manual_input(
            exam_id=exam_id,
            student_id=current_student.id,
            question_id=item.question_id,
            answer_content=item.answer_content,
            source=AnswerSource.API,
        )
        student_answer_repository.save(answer)

    if request.anti_cheat and exam.track_tab_switches:
        exam_attempt_repository.update_anti_cheat_summary(
            exam_id=exam_id,
            student_id=current_student.id,
            tab_switch_count=request.anti_cheat.tab_switch_count,
            blur_count=request.anti_cheat.blur_count,
            question_timings=request.anti_cheat.question_timings,
            events=request.anti_cheat.events,
        )

    updated_attempt = exam_attempt_repository.mark_submitted(exam_id, current_student.id)

    graded_results: list[GradeResult] = []
    if exam.auto_grade_and_publish:
        try:
            graded_results = grading_service.grade_student(exam_id, current_student.id)
        except Exception:
            graded_results = []

    is_visible = _can_student_view_results(exam, graded_results)
    summary = (
        ScoreAggregator.aggregate(current_student.id, exam_id, graded_results)
        if is_visible
        else None
    )

    teacher = (
        user_repository.get_by_id(exam.owner_teacher_id)
        if exam.owner_teacher_id
        else None
    )
    return StudentHistoryItem(
        exam_id=exam.id,
        exam_title=exam.title,
        teacher_name=teacher.full_name if teacher else "معلم",
        started_at=_to_utc(updated_attempt.started_at) or updated_attempt.started_at,
        submitted_at=_to_utc(updated_attempt.submitted_at),
        attempt_status=updated_attempt.status,
        is_graded=is_visible,
        total_score=summary.total_score if summary else None,
        max_total_score=summary.max_total_score if summary else None,
        percentage=summary.percentage if summary else None,
        needs_review_count=summary.needs_review_question_count if summary else 0,
        results_published=is_visible,
    )


@router.get("/history", response_model=list[StudentHistoryItem])
def get_student_history(
    session: DbSession,
    current_student: StudentUserDep,
    exam_attempt_repository: ExamAttemptRepositoryDep,
    grade_result_repository: GradeResultRepositoryDep,
    exam_repository: ExamRepositoryDep,
    user_repository: UserRepositoryDep,
) -> list[StudentHistoryItem]:
    """تاریخچه دائمی و غیرقابل‌حذف آزمون‌های دانش‌آموز."""
    attempts = exam_attempt_repository.list_by_student(current_student.id)
    all_results = grade_result_repository.get_by_student(current_student.id)

    results_by_exam: dict[str, list[GradeResult]] = {}
    for res in all_results:
        results_by_exam.setdefault(res.exam_id, []).append(res)

    exam_ids = list({a.exam_id for a in attempts} | set(results_by_exam.keys()))
    exams_by_id = {
        e.id: e for e in exam_repository.get_many_by_ids(exam_ids)
    }

    attempts_by_exam = {a.exam_id: a for a in attempts}
    pub_by_exam = _student_published_map(session, current_student.id)
    history: list[StudentHistoryItem] = []

    for eid in exam_ids:
        exam = exams_by_id.get(eid)
        if not exam:
            continue
        attempt = attempts_by_exam.get(eid)
        exam_results = results_by_exam.get(eid, [])
        teacher = (
            user_repository.get_by_id(exam.owner_teacher_id)
            if exam.owner_teacher_id
            else None
        )
        is_visible = _can_student_view_results(
            exam, exam_results, student_published=pub_by_exam.get(eid, False)
        )
        summary = (
            ScoreAggregator.aggregate(current_student.id, eid, exam_results)
            if is_visible
            else None
        )
        raw_started = attempt.started_at if attempt else exam.created_at
        history.append(
            StudentHistoryItem(
                exam_id=eid,
                exam_title=exam.title,
                teacher_name=teacher.full_name if teacher else "معلم",
                started_at=_to_utc(raw_started) or raw_started,
                submitted_at=_to_utc(attempt.submitted_at) if attempt else None,
                attempt_status=attempt.status if attempt else "submitted",
                is_graded=is_visible,
                total_score=summary.total_score if summary else None,
                max_total_score=summary.max_total_score if summary else None,
                percentage=summary.percentage if summary else None,
                needs_review_count=summary.needs_review_question_count if summary else 0,
                results_published=is_visible,
            )
        )

    history.sort(key=lambda h: h.started_at, reverse=True)
    return history


@router.get("/history/{exam_id}/result", response_model=StudentExamResultDetailResponse)
def get_student_exam_result_detail(
    exam_id: str,
    session: DbSession,
    current_student: StudentUserDep,
    exam_repository: ExamRepositoryDep,
    grade_result_repository: GradeResultRepositoryDep,
    student_answer_repository: StudentAnswerRepositoryDep,
    user_repository: UserRepositoryDep,
) -> StudentExamResultDetailResponse:
    exam = exam_repository.get_by_id(exam_id, include_deleted=True)
    if not exam:
        raise HTTPException(status_code=404, detail="آزمون یافت نشد.")

    results = grade_result_repository.get_by_student_and_exam(
        current_student.id, exam_id
    )
    pub_by_exam = _student_published_map(session, current_student.id)
    if not results or not _can_student_view_results(
        exam, results, student_published=pub_by_exam.get(exam_id, False)
    ):
        raise HTTPException(
            status_code=404, detail="نتیجه تصحیح این آزمون هنوز توسط معلم منتشر نشده است."
        )

    answers_by_q = {
        a.question_id: a.answer_content
        for a in student_answer_repository.get_by_student_and_exam(
            current_student.id, exam_id
        )
    }
    questions_by_q = {q.id: q for q in exam.questions}
    summary = ScoreAggregator.aggregate(current_student.id, exam_id, results)
    teacher = (
        user_repository.get_by_id(exam.owner_teacher_id)
        if exam.owner_teacher_id
        else None
    )

    items = []
    for res in results:
        q = questions_by_q.get(res.question_id)
        if not q:
            continue
        items.append(
            StudentQuestionResultItem(
                question_id=q.id,
                question_text=q.question_text,
                question_type=q.question_type,
                image=q.image,
                student_answer=answers_by_q.get(q.id),
                score=res.score,
                max_score=res.max_score,
                status=res.status,
                reasoning=res.reasoning,
            )
        )

    return StudentExamResultDetailResponse(
        exam_id=exam.id,
        exam_title=exam.title,
        teacher_name=teacher.full_name if teacher else "معلم",
        total_score=summary.total_score,
        max_total_score=summary.max_total_score,
        percentage=summary.percentage,
        items=items,
    )


@router.get("/history/{exam_id}/objections", response_model=list[GradeObjectionResponse])
def list_student_exam_objections(
    exam_id: str,
    session: DbSession,
    current_student: StudentUserDep,
    exam_repository: ExamRepositoryDep,
) -> list[GradeObjectionResponse]:
    exam = exam_repository.get_by_id(exam_id, include_deleted=True)
    if not exam:
        raise HTTPException(status_code=404, detail="آزمون یافت نشد.")
    rows = session.scalars(
        select(GradeObjectionORM)
        .where(
            GradeObjectionORM.exam_id == exam_id,
            GradeObjectionORM.student_id == current_student.id,
        )
        .order_by(GradeObjectionORM.created_at.desc())
    ).all()
    q_map = {q.id: q.question_text for q in exam.questions}
    return [
        GradeObjectionResponse(
            id=r.id,
            exam_id=r.exam_id,
            exam_title=exam.title,
            student_id=r.student_id,
            student_name=current_student.full_name,
            question_id=r.question_id,
            question_text=q_map.get(r.question_id) if r.question_id else None,
            reason=r.reason,
            status=r.status,
            teacher_note=r.teacher_note,
            created_at=_to_utc(r.created_at) or r.created_at,
            updated_at=_to_utc(r.updated_at),
        )
        for r in rows
    ]


@router.post("/history/{exam_id}/objections", response_model=GradeObjectionResponse, status_code=201)
def create_student_objection(
    exam_id: str,
    request: GradeObjectionCreateRequest,
    session: DbSession,
    current_student: StudentUserDep,
    exam_repository: ExamRepositoryDep,
    grade_result_repository: GradeResultRepositoryDep,
) -> GradeObjectionResponse:
    exam = exam_repository.get_by_id(exam_id, include_deleted=True)
    if not exam:
        raise HTTPException(status_code=404, detail="آزمون یافت نشد.")
    results = grade_result_repository.get_by_student_and_exam(
        current_student.id, exam_id
    )
    pub_by_exam = _student_published_map(session, current_student.id)
    if not results or not _can_student_view_results(
        exam, results, student_published=pub_by_exam.get(exam_id, False)
    ):
        raise HTTPException(
            status_code=403,
            detail="فقط پس از انتشار کارنامه می‌توانید اعتراض ثبت کنید.",
        )

    q_text = None
    if request.question_id:
        q_obj = next((q for q in exam.questions if q.id == request.question_id), None)
        if not q_obj:
            raise HTTPException(status_code=400, detail="سؤال انتخاب‌شده متعلق به این آزمون نیست.")
        q_text = q_obj.question_text

    now = datetime.now(timezone.utc)
    clean_reason = request.reason.strip() if request.reason and request.reason.strip() else None
    orm = GradeObjectionORM(
        id=str(uuid.uuid4()),
        exam_id=exam_id,
        student_id=current_student.id,
        question_id=request.question_id,
        reason=clean_reason,
        status="pending",
        teacher_note=None,
        created_at=now,
        updated_at=None,
    )
    session.add(orm)
    session.commit()
    return GradeObjectionResponse(
        id=orm.id,
        exam_id=orm.exam_id,
        exam_title=exam.title,
        student_id=orm.student_id,
        student_name=current_student.full_name,
        question_id=orm.question_id,
        question_text=q_text,
        reason=orm.reason,
        status=orm.status,
        teacher_note=orm.teacher_note,
        created_at=now,
        updated_at=None,
    )
