# * ==============================================================================
# *                          Router: Grade Objections
# * ==============================================================================

from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import select

from app.dependencies import (
    DbSession,
    ExamRepositoryDep,
    StudentRepositoryDep,
    TeacherOrLegacyDep,
)
from app.schemas import GradeObjectionRespondRequest, GradeObjectionResponse
from infrastructure.database.models import GradeObjectionORM

router = APIRouter(prefix="/objections", tags=["objections"])


@router.get("", response_model=list[GradeObjectionResponse])
def list_teacher_objections(
    session: DbSession,
    exam_repository: ExamRepositoryDep,
    student_repository: StudentRepositoryDep,
    current_teacher: TeacherOrLegacyDep,
    exam_id: str | None = Query(default=None),
) -> list[GradeObjectionResponse]:
    teacher_exams = exam_repository.list_all(
        teacher_id=current_teacher.id if current_teacher else None,
        include_deleted=True,
    )
    exams_by_id = {e.id: e for e in teacher_exams}
    if exam_id:
        if exam_id not in exams_by_id:
            return []
        target_ids = [exam_id]
    else:
        target_ids = list(exams_by_id.keys())
    if not target_ids:
        return []

    rows = session.scalars(
        select(GradeObjectionORM)
        .where(GradeObjectionORM.exam_id.in_(target_ids))
        .order_by(GradeObjectionORM.created_at.desc())
    ).all()

    student_ids = list({r.student_id for r in rows})
    students_by_id = {
        s.id: s for s in student_repository.get_many_by_ids(student_ids)
    }

    items: list[GradeObjectionResponse] = []
    for row in rows:
        exam = exams_by_id.get(row.exam_id)
        if not exam:
            continue
        student = students_by_id.get(row.student_id)
        q_text = None
        if row.question_id:
            q_obj = next((q for q in exam.questions if q.id == row.question_id), None)
            q_text = q_obj.question_text if q_obj else None
        items.append(
            GradeObjectionResponse(
                id=row.id,
                exam_id=row.exam_id,
                exam_title=exam.title,
                student_id=row.student_id,
                student_name=student.full_name if student else "دانش‌آموز",
                question_id=row.question_id,
                question_text=q_text,
                reason=row.reason,
                status=row.status,
                teacher_note=row.teacher_note,
                created_at=row.created_at,
                updated_at=row.updated_at,
            )
        )
    return items


@router.post("/{objection_id}/respond", response_model=GradeObjectionResponse)
def respond_to_objection(
    objection_id: str,
    request: GradeObjectionRespondRequest,
    session: DbSession,
    exam_repository: ExamRepositoryDep,
    student_repository: StudentRepositoryDep,
    current_teacher: TeacherOrLegacyDep,
) -> GradeObjectionResponse:
    row = session.get(GradeObjectionORM, objection_id)
    if not row:
        raise HTTPException(status_code=404, detail="اعتراض یافت نشد.")
    exam = exam_repository.get_by_id(row.exam_id, include_deleted=True)
    if not exam:
        raise HTTPException(status_code=404, detail="آزمون یافت نشد.")
    if (
        current_teacher is not None
        and exam.owner_teacher_id is not None
        and exam.owner_teacher_id != current_teacher.id
    ):
        raise HTTPException(status_code=403, detail="شما به این اعتراض دسترسی ندارید.")

    row.status = request.status
    row.teacher_note = request.teacher_note.strip() if request.teacher_note else None
    row.updated_at = datetime.now(timezone.utc)
    session.commit()

    student = student_repository.get_by_id(row.student_id)
    q_text = None
    if row.question_id:
        q_obj = next((q for q in exam.questions if q.id == row.question_id), None)
        q_text = q_obj.question_text if q_obj else None

    return GradeObjectionResponse(
        id=row.id,
        exam_id=row.exam_id,
        exam_title=exam.title,
        student_id=row.student_id,
        student_name=student.full_name if student else "دانش‌آموز",
        question_id=row.question_id,
        question_text=q_text,
        reason=row.reason,
        status=row.status,
        teacher_note=row.teacher_note,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )
