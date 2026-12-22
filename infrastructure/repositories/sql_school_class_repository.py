# * ==============================================================================
# *                  SqlSchoolClassRepository (Implementation)
# * ==============================================================================

from datetime import datetime, timezone
import uuid

from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Session

from domain.models.school_class import SchoolClass
from domain.models.student import Student
from infrastructure.database.mappers import (
    school_class_from_orm,
    school_class_to_orm,
    student_from_orm,
)
from infrastructure.database.models import (
    ClassMembershipORM,
    ExamORM,
    SchoolClassORM,
    StudentORM,
)


class SqlSchoolClassRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def save(self, school_class: SchoolClass) -> None:
        existing = self._session.get(SchoolClassORM, school_class.id)
        if existing:
            existing.name = school_class.name
            existing.academic_year = school_class.academic_year
            if school_class.owner_teacher_id is not None:
                existing.owner_teacher_id = school_class.owner_teacher_id
        else:
            self._session.add(school_class_to_orm(school_class))
        self._session.commit()

    def get_by_id(self, class_id: str) -> SchoolClass | None:
        orm_class = self._session.get(SchoolClassORM, class_id)
        return school_class_from_orm(orm_class) if orm_class else None

    def list_all(
        self, teacher_id: str | None = None, query: str | None = None
    ) -> list[SchoolClass]:
        stmt = select(SchoolClassORM)
        if teacher_id is not None:
            stmt = stmt.where(
                or_(
                    SchoolClassORM.owner_teacher_id == teacher_id,
                    SchoolClassORM.owner_teacher_id.is_(None),
                )
            )
        if query and query.strip():
            pattern = f"%{query.strip()}%"
            stmt = stmt.where(
                or_(
                    SchoolClassORM.name.ilike(pattern),
                    SchoolClassORM.academic_year.ilike(pattern),
                )
            )
        orm_classes = self._session.scalars(stmt).all()
        return [school_class_from_orm(c) for c in orm_classes]

    def update(
        self, class_id: str, name: str, academic_year: str | None = None
    ) -> SchoolClass | None:
        orm_class = self._session.get(SchoolClassORM, class_id)
        if not orm_class:
            return None
        orm_class.name = name.strip()
        orm_class.academic_year = academic_year.strip() if academic_year else None
        self._session.commit()
        return school_class_from_orm(orm_class)

    def delete(self, class_id: str) -> None:
        orm_class = self._session.get(SchoolClassORM, class_id)
        if not orm_class:
            return
        self._session.execute(
            delete(ClassMembershipORM).where(ClassMembershipORM.class_id == class_id)
        )
        # پاک‌کردن ارجاع‌های کلاس در دانش‌آموزان و آزمون‌ها
        for stu in self._session.scalars(
            select(StudentORM).where(StudentORM.class_id == class_id)
        ).all():
            stu.class_id = None
        for ex in self._session.scalars(
            select(ExamORM).where(ExamORM.target_class_id == class_id)
        ).all():
            ex.target_class_id = None
        self._session.delete(orm_class)
        self._session.commit()

    def add_student(
        self, class_id: str, student_id: str, teacher_id: str | None = None
    ) -> None:
        existing = self._session.scalars(
            select(ClassMembershipORM).where(
                ClassMembershipORM.class_id == class_id,
                ClassMembershipORM.student_id == student_id,
            )
        ).first()
        if not existing:
            self._session.add(
                ClassMembershipORM(
                    id=str(uuid.uuid4()),
                    class_id=class_id,
                    student_id=student_id,
                    added_by_teacher_id=teacher_id,
                    created_at=datetime.now(timezone.utc),
                )
            )
        orm_student = self._session.get(StudentORM, student_id)
        if orm_student and not orm_student.class_id:
            orm_student.class_id = class_id
        self._session.commit()

    def remove_student(self, class_id: str, student_id: str) -> None:
        self._session.execute(
            delete(ClassMembershipORM).where(
                ClassMembershipORM.class_id == class_id,
                ClassMembershipORM.student_id == student_id,
            )
        )
        orm_student = self._session.get(StudentORM, student_id)
        if orm_student and orm_student.class_id == class_id:
            orm_student.class_id = None
        self._session.commit()

    def list_students(self, class_id: str) -> list[Student]:
        member_ids = set(
            self._session.scalars(
                select(ClassMembershipORM.student_id).where(
                    ClassMembershipORM.class_id == class_id
                )
            ).all()
        )
        legacy_students = self._session.scalars(
            select(StudentORM).where(StudentORM.class_id == class_id)
        ).all()
        all_ids = member_ids | {s.id for s in legacy_students}
        if not all_ids:
            return []
        orm_students = self._session.scalars(
            select(StudentORM).where(StudentORM.id.in_(list(all_ids)))
        ).all()
        return [student_from_orm(s) for s in orm_students]

    def list_student_class_ids(self, student_id: str) -> list[str]:
        ids = set(
            self._session.scalars(
                select(ClassMembershipORM.class_id).where(
                    ClassMembershipORM.student_id == student_id
                )
            ).all()
        )
        stu = self._session.get(StudentORM, student_id)
        if stu and stu.class_id:
            ids.add(stu.class_id)
        return list(ids)

    def is_student_in_class(self, class_id: str, student_id: str) -> bool:
        return class_id in self.list_student_class_ids(student_id)
