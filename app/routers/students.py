# * ==============================================================================
# *                          Router: Students
# * ==============================================================================

from fastapi import APIRouter, HTTPException, Query

from app.dependencies import (
    ConnectionRepositoryDep,
    DbSession,
    SchoolClassRepositoryDep,
    StudentRepositoryDep,
    TeacherOrLegacyDep,
)
from app.routers.classes import _ensure_class_access
from app.routers.subscription import ensure_student_limit
from app.schemas import StudentCreateRequest
from domain.models.student import Student

router = APIRouter(prefix="/students", tags=["students"])


@router.post("", response_model=Student, status_code=201)
def create_student(
    request: StudentCreateRequest,
    session: DbSession,
    student_repository: StudentRepositoryDep,
    connection_repository: ConnectionRepositoryDep,
    class_repository: SchoolClassRepositoryDep,
    current_teacher: TeacherOrLegacyDep,
) -> Student:
    if request.class_id:
        target_class = class_repository.get_by_id(request.class_id)
        if not target_class:
            raise HTTPException(status_code=404, detail="Class not found")
        _ensure_class_access(target_class, current_teacher)
    if current_teacher is not None:
        connected_ids = set(
            connection_repository.list_connected_student_ids(current_teacher.id)
        )
        visible_count = sum(
            1
            for s in student_repository.list_all()
            if s.user_id is None or s.user_id in connected_ids
        )
        ensure_student_limit(current_teacher, visible_count, session=session)

    student = Student(
        full_name=request.full_name,
        student_code=request.student_code,
        class_id=request.class_id,
    )
    student_repository.save(student)
    if request.class_id:
        class_repository.add_student(
            request.class_id,
            student.id,
            teacher_id=current_teacher.id if current_teacher else None,
        )
    return student


@router.get("", response_model=list[Student])
def list_students(
    student_repository: StudentRepositoryDep,
    connection_repository: ConnectionRepositoryDep,
    current_teacher: TeacherOrLegacyDep,
    q: str = Query(default=""),
) -> list[Student]:
    all_students = student_repository.list_all(query=q)
    if current_teacher is None:
        return all_students

    connected_ids = set(
        connection_repository.list_connected_student_ids(current_teacher.id)
    )
    # ? دانش‌آموزان متصل‌شده به معلم + دانش‌آموزان دستی (بدون اکانت کاربری)
    return [
        s for s in all_students if s.user_id is None or s.user_id in connected_ids
    ]


def _ensure_student_visible(student: Student, current_teacher, connection_repository) -> None:
    if current_teacher is None or student.user_id is None:
        return
    connected_ids = set(connection_repository.list_connected_student_ids(current_teacher.id))
    if student.user_id not in connected_ids:
        raise HTTPException(status_code=403, detail="شما به این دانش‌آموز دسترسی ندارید.")


@router.get("/{student_id}", response_model=Student)
def get_student(
    student_id: str,
    student_repository: StudentRepositoryDep,
    connection_repository: ConnectionRepositoryDep,
    current_teacher: TeacherOrLegacyDep,
) -> Student:
    student = student_repository.get_by_id(student_id)
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")
    _ensure_student_visible(student, current_teacher, connection_repository)
    return student


@router.delete("/{student_id}", status_code=204)
def delete_student(
    student_id: str,
    student_repository: StudentRepositoryDep,
    connection_repository: ConnectionRepositoryDep,
    current_teacher: TeacherOrLegacyDep,
) -> None:
    student = student_repository.get_by_id(student_id)
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")
    _ensure_student_visible(student, current_teacher, connection_repository)
    deleted = student_repository.delete(
        student_id,
        teacher_id=current_teacher.id if current_teacher else None,
    )
    if not deleted:
        raise HTTPException(status_code=404, detail="Student not found")
