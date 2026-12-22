# * ==============================================================================
# *                          Router: Review Queue
# * ==============================================================================

from fastapi import APIRouter, HTTPException

from app.dependencies import (
    ExamAttemptRepositoryDep,
    ExamRepositoryDep,
    GradeResultRepositoryDep,
    StudentAnswerRepositoryDep,
    StudentRepositoryDep,
    TeacherOrLegacyDep,
)
from app.routers.exams import _ensure_exam_access
from app.schemas import ReviewQueueItemResponse, TeacherOverrideRequest
from confidence.review_queue import InvalidOverrideScoreError, ReviewQueue
from domain.models.enums import AnswerSource
from domain.models.grading_result import GradeHistoryEntry, GradeResult
from domain.models.student import StudentAnswer

router = APIRouter(prefix="/review-queue", tags=["review"])


@router.get("", response_model=list[ReviewQueueItemResponse])
def list_review_queue(
    grade_result_repository: GradeResultRepositoryDep,
    exam_repository: ExamRepositoryDep,
    student_repository: StudentRepositoryDep,
    student_answer_repository: StudentAnswerRepositoryDep,
    current_teacher: TeacherOrLegacyDep,
    exam_id: str | None = None,
) -> list[ReviewQueueItemResponse]:
    if exam_id and current_teacher is not None:
        target_exam = exam_repository.get_by_id(exam_id)
        if target_exam:
            _ensure_exam_access(target_exam, current_teacher)

    all_results = (
        grade_result_repository.get_by_exam(exam_id)
        if exam_id
        else grade_result_repository.list_all()
    )
    needing_review = ReviewQueue.filter_needing_review(all_results)
    if current_teacher is not None and needing_review:
        allowed_exam_ids = {
            e.id for e in exam_repository.list_all(teacher_id=current_teacher.id, include_deleted=True)
        }
        needing_review = [r for r in needing_review if r.exam_id in allowed_exam_ids]

    if not needing_review:
        return []

    student_ids = list({result.student_id for result in needing_review})
    exam_ids = list({result.exam_id for result in needing_review})
    question_ids = list({result.question_id for result in needing_review})

    students_by_id = {s.id: s for s in student_repository.get_many_by_ids(student_ids)}
    exams_by_id = {e.id: e for e in exam_repository.get_many_by_ids(exam_ids)}
    questions_by_id = {
        q.id: q for q in exam_repository.get_questions_by_ids(question_ids)
    }

    answers_by_triple: dict[tuple[str, str, str], StudentAnswer] = {}
    for eid in exam_ids:
        for ans in student_answer_repository.get_by_exam(eid):
            answers_by_triple[(ans.exam_id, ans.student_id, ans.question_id)] = ans

    items = []
    for result in needing_review:
        student = students_by_id.get(result.student_id)
        exam = exams_by_id.get(result.exam_id)
        question = questions_by_id.get(result.question_id)
        student_answer = answers_by_triple.get(
            (result.exam_id, result.student_id, result.question_id)
        )
        items.append(
            ReviewQueueItemResponse(
                grade_result=result,
                student_full_name=student.full_name if student else "نامشخص",
                student_code=student.student_code if student else None,
                exam_title=exam.title if exam else "نامشخص",
                question_text=question.question_text if question else "نامشخص",
                question_topic=question.topic if question else None,
                question_type=question.question_type if question else None,
                student_answer=student_answer.answer_content if student_answer else None,
                extracted_text=student_answer.extracted_text if student_answer else None,
                correct_answer=question.correct_answer if question else None,
            )
        )
    return items


@router.get("/history", response_model=list[GradeHistoryEntry])
def list_review_history(
    grade_result_repository: GradeResultRepositoryDep,
    exam_repository: ExamRepositoryDep,
    current_teacher: TeacherOrLegacyDep,
    exam_id: str | None = None,
    student_id: str | None = None,
) -> list[GradeHistoryEntry]:
    if exam_id and current_teacher is not None:
        target_exam = exam_repository.get_by_id(exam_id)
        if target_exam:
            _ensure_exam_access(target_exam, current_teacher)

    entries = grade_result_repository.list_history(exam_id=exam_id, student_id=student_id)
    if current_teacher is not None and not exam_id:
        allowed_exam_ids = {
            e.id for e in exam_repository.list_all(teacher_id=current_teacher.id, include_deleted=True)
        }
        entries = [entry for entry in entries if entry.exam_id in allowed_exam_ids]
    return entries


@router.post("/{grade_result_id}/override", response_model=GradeResult)
def override_grade_result(
    grade_result_id: str,
    request: TeacherOverrideRequest,
    grade_result_repository: GradeResultRepositoryDep,
    student_answer_repository: StudentAnswerRepositoryDep,
    exam_repository: ExamRepositoryDep,
    exam_attempt_repository: ExamAttemptRepositoryDep,
    current_teacher: TeacherOrLegacyDep,
) -> GradeResult:
    existing = grade_result_repository.get_by_id(grade_result_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Grade result not found")
    exam = exam_repository.get_by_id(existing.exam_id, include_deleted=True)
    if exam:
        _ensure_exam_access(exam, current_teacher)

    if request.corrected_answer is not None:
        attempt = exam_attempt_repository.get_by_exam_and_student(
            existing.exam_id, existing.student_id
        )
        existing_answer = student_answer_repository.get_by_triple(
            existing.exam_id, existing.student_id, existing.question_id
        )
        if (attempt and attempt.status == "submitted") or (
            existing_answer and existing_answer.source == AnswerSource.API
        ):
            raise HTTPException(
                status_code=403,
                detail="پاسخ ثبت‌شدهٔ آنلاین دانش‌آموز قابل ویرایش نیست؛ فقط می‌توانید نمره و دلیل تصحیح را اصلاح کنید.",
            )
        if existing_answer:
            updated_answer = existing_answer.model_copy(
                update={"answer_content": request.corrected_answer}
            )
            student_answer_repository.save(updated_answer)

    try:
        overridden = ReviewQueue.apply_teacher_override(
            existing,
            final_score=request.final_score,
            teacher_reasoning=request.teacher_reasoning,
        )
    except InvalidOverrideScoreError as error:
        raise HTTPException(status_code=422, detail=str(error))

    changed_by = f"teacher:{current_teacher.username}" if current_teacher else "teacher"
    grade_result_repository.save(overridden, changed_by=changed_by)
    return overridden
