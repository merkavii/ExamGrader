# * ==============================================================================
# *                          Router: Grading
# * ==============================================================================

import csv
from datetime import datetime, timezone
import io
import logging
import threading
import uuid

from fastapi import APIRouter, BackgroundTasks, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import select

from app.dependencies import (
    ConnectionRepositoryDep,
    DbSession,
    ExamAttemptRepositoryDep,
    ExamRepositoryDep,
    GradeResultRepositoryDep,
    GradingServiceDep,
    SchoolClassRepositoryDep,
    StudentAnswerRepositoryDep,
    StudentRepositoryDep,
    TeacherOrLegacyDep,
    get_confidence_engine,
    get_grading_orchestrator,
    get_llm_client,
)
from app.routers.exams import _ensure_exam_access
from app.schemas import (
    ExamProcessingStatusResponse,
    GradeJobResponse,
    SheetProcessingItem,
    StudentPublishBatchRequest,
)
from grading.grading_service import GradingService
from infrastructure.database.models import StudentExamPublicationORM
from infrastructure.database.session import SessionLocal
from infrastructure.repositories.sql_exam_repository import SqlExamRepository
from infrastructure.repositories.sql_grade_result_repository import (
    SqlGradeResultRepository,
)
from infrastructure.repositories.sql_student_repository import (
    SqlStudentAnswerRepository,
    SqlStudentRepository,
)

logger = logging.getLogger(__name__)
_GRADE_JOBS_LOCK = threading.Lock()
_GRADE_JOBS: dict[str, GradeJobResponse] = {}
from domain.models.enums import AnswerSource, GradingStatus
from domain.models.grading_result import GradeHistoryEntry, GradeResult
from grading.aggregator import ExamScoreSummary, ScoreAggregator
from grading.grading_service import ExamNotFoundError, StudentNotFoundError
from grading.orchestrator import UnsupportedQuestionTypeError

router = APIRouter(prefix="/exams/{exam_id}", tags=["grading"])


@router.post("/students/{student_id}/grade", response_model=list[GradeResult])
def grade_single_sheet(
    exam_id: str,
    student_id: str,
    exam_repository: ExamRepositoryDep,
    grading_service: GradingServiceDep,
    current_teacher: TeacherOrLegacyDep,
) -> list[GradeResult]:
    exam = exam_repository.get_by_id(exam_id)
    if exam:
        _ensure_exam_access(exam, current_teacher)
    try:
        return grading_service.grade_student(exam_id, student_id)
    except ExamNotFoundError:
        raise HTTPException(status_code=404, detail="Exam not found")
    except StudentNotFoundError:
        raise HTTPException(status_code=404, detail="Student not found")
    except UnsupportedQuestionTypeError as error:
        raise HTTPException(status_code=400, detail=str(error))


@router.get("/students/{student_id}/results", response_model=list[GradeResult])
def get_student_results(
    exam_id: str,
    student_id: str,
    exam_repository: ExamRepositoryDep,
    student_repository: StudentRepositoryDep,
    grade_result_repository: GradeResultRepositoryDep,
    current_teacher: TeacherOrLegacyDep,
) -> list[GradeResult]:
    exam = exam_repository.get_by_id(exam_id)
    if not exam:
        raise HTTPException(status_code=404, detail="Exam not found")
    _ensure_exam_access(exam, current_teacher)
    if not student_repository.get_by_id(student_id):
        raise HTTPException(status_code=404, detail="Student not found")

    return grade_result_repository.get_by_student_and_exam(student_id, exam_id)


@router.post("/grade", response_model=dict[str, list[GradeResult]])
def grade_all_sheets(
    exam_id: str,
    exam_repository: ExamRepositoryDep,
    grading_service: GradingServiceDep,
    current_teacher: TeacherOrLegacyDep,
) -> dict[str, list[GradeResult]]:
    exam = exam_repository.get_by_id(exam_id)
    if exam:
        _ensure_exam_access(exam, current_teacher)
    try:
        return grading_service.grade_exam(exam_id)
    except ExamNotFoundError:
        raise HTTPException(status_code=404, detail="Exam not found")
    except UnsupportedQuestionTypeError as error:
        raise HTTPException(status_code=400, detail=str(error))


def _update_grade_job(job_id: str, **updates) -> None:
    with _GRADE_JOBS_LOCK:
        job = _GRADE_JOBS.get(job_id)
        if job is not None:
            _GRADE_JOBS[job_id] = job.model_copy(update=updates)


def _run_grade_exam_job(job_id: str, exam_id: str) -> None:
    _update_grade_job(job_id, status="running", started_at=datetime.now(timezone.utc))
    session = SessionLocal()
    try:
        exam_repo = SqlExamRepository(session)
        student_repo = SqlStudentRepository(session)
        answer_repo = SqlStudentAnswerRepository(session)
        grade_repo = SqlGradeResultRepository(session)
        orchestrator = get_grading_orchestrator(llm_client=get_llm_client())
        service = GradingService(
            exam_repository=exam_repo,
            student_repository=student_repo,
            student_answer_repository=answer_repo,
            grade_result_repository=grade_repo,
            orchestrator=orchestrator,
            confidence_engine=get_confidence_engine(),
        )

        students = student_repo.list_by_exam(exam_id)
        _update_grade_job(job_id, total_students=len(students))
        completed = 0
        failed = 0
        for student in students:
            try:
                service.grade_student(exam_id, student.id)
                completed += 1
            except Exception as error:
                failed += 1
                logger.warning(
                    "Async grading failed job=%s exam=%s student=%s error=%s",
                    job_id,
                    exam_id,
                    student.id,
                    error,
                )
            _update_grade_job(
                job_id, completed_students=completed, failed_students=failed
            )
        _update_grade_job(
            job_id,
            status="completed",
            finished_at=datetime.now(timezone.utc),
        )
    except Exception as error:
        logger.exception("Async grading job crashed job=%s exam=%s", job_id, exam_id)
        _update_grade_job(
            job_id,
            status="failed",
            error=str(error)[:240],
            finished_at=datetime.now(timezone.utc),
        )
    finally:
        session.close()


@router.post("/grade-async", response_model=GradeJobResponse, status_code=202)
def start_grade_all_sheets_async(
    exam_id: str,
    background_tasks: BackgroundTasks,
    exam_repository: ExamRepositoryDep,
    student_repository: StudentRepositoryDep,
    current_teacher: TeacherOrLegacyDep,
) -> GradeJobResponse:
    exam = exam_repository.get_by_id(exam_id)
    if not exam:
        raise HTTPException(status_code=404, detail="Exam not found")
    _ensure_exam_access(exam, current_teacher)

    total = len(student_repository.list_by_exam(exam_id))
    job_id = str(uuid.uuid4())
    job = GradeJobResponse(
        job_id=job_id,
        exam_id=exam_id,
        status="queued",
        total_students=total,
    )
    with _GRADE_JOBS_LOCK:
        _GRADE_JOBS[job_id] = job
    background_tasks.add_task(_run_grade_exam_job, job_id, exam_id)
    return job


@router.get("/grade-jobs/{job_id}", response_model=GradeJobResponse)
def get_grade_job_status(
    exam_id: str,
    job_id: str,
    exam_repository: ExamRepositoryDep,
    current_teacher: TeacherOrLegacyDep,
) -> GradeJobResponse:
    exam = exam_repository.get_by_id(exam_id)
    if not exam:
        raise HTTPException(status_code=404, detail="Exam not found")
    _ensure_exam_access(exam, current_teacher)

    with _GRADE_JOBS_LOCK:
        job = _GRADE_JOBS.get(job_id)
    if not job or job.exam_id != exam_id:
        raise HTTPException(status_code=404, detail="Grade job not found")
    return job


@router.get("/results", response_model=list[ExamScoreSummary])
def get_exam_results(
    exam_id: str,
    exam_repository: ExamRepositoryDep,
    grading_service: GradingServiceDep,
    current_teacher: TeacherOrLegacyDep,
) -> list[ExamScoreSummary]:
    exam = exam_repository.get_by_id(exam_id)
    if exam:
        _ensure_exam_access(exam, current_teacher)
    try:
        return grading_service.get_exam_results(exam_id)
    except ExamNotFoundError:
        raise HTTPException(status_code=404, detail="Exam not found")


@router.get("/processing-status", response_model=ExamProcessingStatusResponse)
def get_exam_processing_status(
    exam_id: str,
    session: DbSession,
    exam_repository: ExamRepositoryDep,
    student_repository: StudentRepositoryDep,
    student_answer_repository: StudentAnswerRepositoryDep,
    grade_result_repository: GradeResultRepositoryDep,
    exam_attempt_repository: ExamAttemptRepositoryDep,
    connection_repository: ConnectionRepositoryDep,
    class_repository: SchoolClassRepositoryDep,
    current_teacher: TeacherOrLegacyDep,
) -> ExamProcessingStatusResponse:
    exam = exam_repository.get_by_id(exam_id)
    if not exam:
        raise HTTPException(status_code=404, detail="Exam not found")
    _ensure_exam_access(exam, current_teacher)

    all_answers = student_answer_repository.get_by_exam(exam_id)
    all_results = grade_result_repository.get_by_exam(exam_id)

    answers_by_student: dict[str, set[str]] = {}
    online_students: set[str] = set()
    for ans in all_answers:
        answers_by_student.setdefault(ans.student_id, set()).add(ans.question_id)
        if ans.source == AnswerSource.API:
            online_students.add(ans.student_id)

    results_by_student: dict[str, list[GradeResult]] = {}
    for res in all_results:
        results_by_student.setdefault(res.student_id, []).append(res)

    pub_rows = session.scalars(
        select(StudentExamPublicationORM).where(
            StudentExamPublicationORM.exam_id == exam_id
        )
    ).all()
    pub_by_student = {p.student_id: bool(p.is_published) for p in pub_rows}

    # ? شامل همه دانش‌آموزان مرتبط (عضو کلاس هدف یا متصل به معلم) + هرکسی که پاسخ/نتیجه دارد
    roster_ids: set[str] = set(answers_by_student.keys()) | set(results_by_student.keys())
    if exam.target_class_id:
        for member in class_repository.list_students(exam.target_class_id):
            roster_ids.add(member.id)
    elif current_teacher is not None:
        for sid in connection_repository.list_connected_student_ids(current_teacher.id):
            roster_ids.add(sid)

    all_student_ids = list(roster_ids)
    students_by_id = {
        s.id: s for s in student_repository.get_many_by_ids(all_student_ids)
    }

    sheet_items: list[SheetProcessingItem] = []
    total_needs_review = 0
    total_overridden = 0
    graded_sheets_count = 0

    for sid in all_student_ids:
        student = students_by_id.get(sid)
        if not student:
            continue
        student_results = results_by_student.get(sid, [])
        needs_rev = sum(1 for r in student_results if r.status == GradingStatus.NEEDS_REVIEW)
        overridden = sum(
            1 for r in student_results if r.status == GradingStatus.TEACHER_OVERRIDDEN
        )
        total_needs_review += needs_rev
        total_overridden += overridden

        if not student_results:
            overall_status = GradingStatus.NOT_GRADED
            total_score = None
            max_total_score = None
            percentage = None
        else:
            graded_sheets_count += 1
            summary = ScoreAggregator.aggregate(sid, exam_id, student_results)
            total_score = summary.total_score
            max_total_score = summary.max_total_score
            percentage = summary.percentage
            if needs_rev > 0:
                overall_status = GradingStatus.NEEDS_REVIEW
            elif overridden > 0 and overridden == len(student_results):
                overall_status = GradingStatus.TEACHER_OVERRIDDEN
            else:
                overall_status = GradingStatus.GRADED

        attempt = exam_attempt_repository.get_by_exam_and_student(exam_id, sid)
        is_online = sid in online_students or bool(
            attempt and attempt.status == "submitted"
        )
        is_published = bool(exam.results_published) or pub_by_student.get(sid, False)

        sheet_items.append(
            SheetProcessingItem(
                student_id=sid,
                student_full_name=student.full_name,
                student_code=student.student_code,
                answered_questions=len(answers_by_student.get(sid, set())),
                total_questions=len(exam.questions),
                graded_questions=len(student_results),
                needs_review_count=needs_rev,
                overridden_count=overridden,
                total_score=total_score,
                max_total_score=max_total_score,
                percentage=percentage,
                overall_status=overall_status,
                is_online_submission=is_online,
                results_published=is_published,
                tab_switch_count=attempt.tab_switch_count if attempt else 0,
                blur_count=attempt.blur_count if attempt else 0,
                is_flagged=bool(attempt.is_flagged) if attempt else False,
                question_timings=attempt.question_timings if attempt else None,
            )
        )

    # ? دانش‌آموزانی که پاسخ داده‌اند اول (روشن) و بقیه پایین‌تر (خاموش) نمایش داده می‌شوند
    sheet_items.sort(
        key=lambda item: (
            0 if (item.answered_questions > 0 or item.graded_questions > 0) else 1,
            item.student_full_name,
        )
    )

    return ExamProcessingStatusResponse(
        exam_id=exam.id,
        exam_title=exam.title,
        total_questions=len(exam.questions),
        submitted_sheets_count=len(answers_by_student),
        graded_sheets_count=graded_sheets_count,
        needs_review_count=total_needs_review,
        overridden_count=total_overridden,
        sheets=sheet_items,
    )


@router.post("/publish-students")
def publish_selected_students(
    exam_id: str,
    request: StudentPublishBatchRequest,
    session: DbSession,
    exam_repository: ExamRepositoryDep,
    current_teacher: TeacherOrLegacyDep,
) -> dict:
    exam = exam_repository.get_by_id(exam_id)
    if not exam:
        raise HTTPException(status_code=404, detail="Exam not found")
    _ensure_exam_access(exam, current_teacher)

    now = datetime.now(timezone.utc)
    updated_count = 0
    for sid in request.student_ids:
        existing = session.scalars(
            select(StudentExamPublicationORM).where(
                StudentExamPublicationORM.exam_id == exam_id,
                StudentExamPublicationORM.student_id == sid,
            )
        ).first()
        if existing:
            existing.is_published = request.publish
            existing.published_at = now if request.publish else None
        else:
            session.add(
                StudentExamPublicationORM(
                    id=str(uuid.uuid4()),
                    exam_id=exam_id,
                    student_id=sid,
                    is_published=request.publish,
                    published_at=now if request.publish else None,
                )
            )
        updated_count += 1
    session.commit()
    return {"updated_count": updated_count, "publish": request.publish}


@router.get("/history", response_model=list[GradeHistoryEntry])
def get_exam_grading_history(
    exam_id: str,
    exam_repository: ExamRepositoryDep,
    grade_result_repository: GradeResultRepositoryDep,
    current_teacher: TeacherOrLegacyDep,
) -> list[GradeHistoryEntry]:
    exam = exam_repository.get_by_id(exam_id)
    if not exam:
        raise HTTPException(status_code=404, detail="Exam not found")
    _ensure_exam_access(exam, current_teacher)
    return grade_result_repository.list_history(exam_id=exam_id)


def _sanitize_csv_cell(value: object) -> object:
    """Prevent CSV Formula Injection (CWE-1236) when opened in Excel/LibreOffice."""
    if not isinstance(value, str):
        return value
    stripped = value.lstrip()
    if stripped and stripped[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + value
    return value


@router.get("/report/csv")
def export_exam_report_csv(
    exam_id: str,
    exam_repository: ExamRepositoryDep,
    student_repository: StudentRepositoryDep,
    grading_service: GradingServiceDep,
    current_teacher: TeacherOrLegacyDep,
) -> StreamingResponse:
    exam = exam_repository.get_by_id(exam_id)
    if not exam:
        raise HTTPException(status_code=404, detail="Exam not found")
    _ensure_exam_access(exam, current_teacher)

    summaries = grading_service.get_exam_results(exam_id)
    students_by_id = {
        s.id: s
        for s in student_repository.get_many_by_ids([s.student_id for s in summaries])
    }

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "student_id",
            "student_code",
            "student_name",
            "total_score",
            "max_total_score",
            "percentage",
            "graded_question_count",
            "needs_review_question_count",
        ]
    )
    for summary in summaries:
        student = students_by_id.get(summary.student_id)
        writer.writerow(
            [
                _sanitize_csv_cell(summary.student_id),
                _sanitize_csv_cell(student.student_code if student and student.student_code else ""),
                _sanitize_csv_cell(student.full_name if student else ""),
                summary.total_score,
                summary.max_total_score,
                summary.percentage,
                summary.graded_question_count,
                summary.needs_review_question_count,
            ]
        )

    csv_bytes = ("\ufeff" + output.getvalue()).encode("utf-8")
    return StreamingResponse(
        io.BytesIO(csv_bytes),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="exam-{exam_id}-report.csv"'},
    )
