# * ==============================================================================
# *                          Router: Classes
# * ==============================================================================

from fastapi import APIRouter, HTTPException, Query

from app.dependencies import (
    ConnectionRepositoryDep,
    DbSession,
    SchoolClassRepositoryDep,
    StudentRepositoryDep,
    TeacherOrLegacyDep,
)
from app.routers.subscription import ensure_class_limit
from app.schemas import (
    ClassStudentAssignRequest,
    SchoolClassCreateRequest,
    SchoolClassUpdateRequest,
)
from domain.models.school_class import SchoolClass
from domain.models.student import Student

router = APIRouter(prefix="/classes", tags=["classes"])


def _ensure_class_access(school_class: SchoolClass, current_teacher) -> None:
    if (
        current_teacher is not None
        and school_class.owner_teacher_id is not None
        and school_class.owner_teacher_id != current_teacher.id
    ):
        raise HTTPException(status_code=403, detail="شما به این کلاس دسترسی ندارید.")


@router.post("", response_model=SchoolClass, status_code=201)
def create_class(
    request: SchoolClassCreateRequest,
    session: DbSession,
    class_repository: SchoolClassRepositoryDep,
    current_teacher: TeacherOrLegacyDep,
) -> SchoolClass:
    if current_teacher is not None:
        existing_classes = class_repository.list_all(teacher_id=current_teacher.id)
        ensure_class_limit(current_teacher, len(existing_classes), session=session)
    school_class = SchoolClass(
        name=request.name,
        academic_year=request.academic_year,
        owner_teacher_id=current_teacher.id if current_teacher else None,
    )
    class_repository.save(school_class)
    return school_class


@router.get("", response_model=list[SchoolClass])
def list_classes(
    class_repository: SchoolClassRepositoryDep,
    current_teacher: TeacherOrLegacyDep,
    q: str = Query(default=""),
) -> list[SchoolClass]:
    return class_repository.list_all(
        teacher_id=current_teacher.id if current_teacher else None,
        query=q,
    )


@router.get("/{class_id}", response_model=SchoolClass)
def get_class(
    class_id: str,
    class_repository: SchoolClassRepositoryDep,
    current_teacher: TeacherOrLegacyDep,
) -> SchoolClass:
    school_class = class_repository.get_by_id(class_id)
    if not school_class:
        raise HTTPException(status_code=404, detail="Class not found")
    _ensure_class_access(school_class, current_teacher)
    return school_class


@router.patch("/{class_id}", response_model=SchoolClass)
def update_class(
    class_id: str,
    request: SchoolClassUpdateRequest,
    class_repository: SchoolClassRepositoryDep,
    current_teacher: TeacherOrLegacyDep,
) -> SchoolClass:
    school_class = class_repository.get_by_id(class_id)
    if not school_class:
        raise HTTPException(status_code=404, detail="Class not found")
    _ensure_class_access(school_class, current_teacher)
    updated = class_repository.update(
        class_id, name=request.name, academic_year=request.academic_year
    )
    assert updated is not None
    return updated


@router.delete("/{class_id}", status_code=204)
def delete_class(
    class_id: str,
    class_repository: SchoolClassRepositoryDep,
    current_teacher: TeacherOrLegacyDep,
) -> None:
    school_class = class_repository.get_by_id(class_id)
    if not school_class:
        raise HTTPException(status_code=404, detail="Class not found")
    _ensure_class_access(school_class, current_teacher)
    class_repository.delete(class_id)


@router.get("/{class_id}/students", response_model=list[Student])
def list_students_in_class(
    class_id: str,
    class_repository: SchoolClassRepositoryDep,
    current_teacher: TeacherOrLegacyDep,
) -> list[Student]:
    school_class = class_repository.get_by_id(class_id)
    if not school_class:
        raise HTTPException(status_code=404, detail="Class not found")
    _ensure_class_access(school_class, current_teacher)
    return class_repository.list_students(class_id)


@router.post("/{class_id}/students", response_model=list[Student])
def add_student_to_class(
    class_id: str,
    request: ClassStudentAssignRequest,
    class_repository: SchoolClassRepositoryDep,
    student_repository: StudentRepositoryDep,
    connection_repository: ConnectionRepositoryDep,
    current_teacher: TeacherOrLegacyDep,
) -> list[Student]:
    school_class = class_repository.get_by_id(class_id)
    if not school_class:
        raise HTTPException(status_code=404, detail="Class not found")
    _ensure_class_access(school_class, current_teacher)

    student = student_repository.get_by_id(request.student_id)
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")

    if (
        current_teacher is not None
        and student.user_id is not None
        and not connection_repository.is_connected(current_teacher.id, student.user_id)
    ):
        raise HTTPException(
            status_code=403,
            detail="ابتدا باید با این دانش‌آموز ارتباط (Connection) تأییدشده داشته باشید.",
        )

    class_repository.add_student(
        class_id,
        student.id,
        teacher_id=current_teacher.id if current_teacher else None,
    )
    return class_repository.list_students(class_id)


@router.delete("/{class_id}/students/{student_id}", status_code=204)
def remove_student_from_class(
    class_id: str,
    student_id: str,
    class_repository: SchoolClassRepositoryDep,
    current_teacher: TeacherOrLegacyDep,
) -> None:
    school_class = class_repository.get_by_id(class_id)
    if not school_class:
        raise HTTPException(status_code=404, detail="Class not found")
    _ensure_class_access(school_class, current_teacher)
    class_repository.remove_student(class_id, student_id)
