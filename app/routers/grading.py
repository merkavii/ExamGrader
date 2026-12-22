# * ==============================================================================
# *                          Router: Grading
# * ==============================================================================

import csv
import io

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from app.dependencies import (
    ExamAttemptRepositoryDep,
    ExamRepositoryDep,
    GradeResultRepositoryDep,
    GradingServiceDep,
    StudentAnswerRepositoryDep,
    StudentRepositoryDep,
    TeacherOrLegacyDep,
)
from app.routers.exams import _ensure_exam_access
from app.schemas import ExamProcessingStatusResponse, SheetProcessingItem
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
    exam_repository: ExamRepositoryDep,
    student_repository: StudentRepositoryDep,
    student_answer_repository: StudentAnswerRepositoryDep,
    grade_result_repository: GradeResultRepositoryDep,
    exam_attempt_repository: ExamAttemptRepositoryDep,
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

    all_student_ids = list(set(answers_by_student.keys()) | set(results_by_student.keys()))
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
                summary.student_id,
                student.student_code if student and student.student_code else "",
                student.full_name if student else "",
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
