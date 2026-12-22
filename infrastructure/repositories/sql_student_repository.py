# * ==============================================================================
# *                  SqlStudentRepository (Implementation)
# * ==============================================================================

from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Session

from domain.models.student import Student, StudentAnswer
from infrastructure.database.mappers import (
    student_answer_from_orm,
    student_answer_to_orm,
    student_from_orm,
    student_to_orm,
)
from infrastructure.database.models import (
    ClassMembershipORM,
    ConnectionORM,
    ExamAttemptORM,
    GradeHistoryORM,
    GradeResultORM,
    SchoolClassORM,
    StudentAnswerORM,
    StudentORM,
)


class SqlStudentRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def save(self, student: Student) -> None:
        existing = self._session.get(StudentORM, student.id)
        if existing:
            existing.full_name = student.full_name
            existing.student_code = student.student_code
            existing.class_id = student.class_id
            existing.user_id = student.user_id
            existing.username = student.username
        else:
            self._session.add(student_to_orm(student))
        self._session.commit()

    def get_by_id(self, student_id: str) -> Student | None:
        orm_student = self._session.get(StudentORM, student_id)
        return student_from_orm(orm_student) if orm_student else None

    def list_by_exam(self, exam_id: str) -> list[Student]:
        student_ids = self._session.scalars(
            select(StudentAnswerORM.student_id)
            .where(StudentAnswerORM.exam_id == exam_id)
            .distinct()
        ).all()
        if not student_ids:
            return []
        orm_students = self._session.scalars(
            select(StudentORM).where(StudentORM.id.in_(student_ids))
        ).all()
        return [student_from_orm(s) for s in orm_students]

    def delete(self, student_id: str, teacher_id: str | None = None) -> bool:
        orm_student = self._session.get(StudentORM, student_id)
        if not orm_student:
            return False

        # ? اگر دانش‌آموز اکانت ثبت‌شده دارد و معلم او را حذف می‌کند، فقط از کلاس‌ها
        # ? و لیست ارتباطات همین معلم جدا می‌شود تا حساب کاربری و تاریخچه او محفوظ بماند.
        if orm_student.user_id is not None and teacher_id is not None:
            teacher_class_ids = list(
                self._session.scalars(
                    select(SchoolClassORM.id).where(
                        SchoolClassORM.owner_teacher_id == teacher_id
                    )
                ).all()
            )
            if teacher_class_ids:
                self._session.execute(
                    delete(ClassMembershipORM).where(
                        ClassMembershipORM.student_id == student_id,
                        ClassMembershipORM.class_id.in_(teacher_class_ids),
                    )
                )
            self._session.execute(
                delete(ConnectionORM).where(
                    ConnectionORM.teacher_id == teacher_id,
                    ConnectionORM.student_id == orm_student.user_id,
                )
            )
            self._session.commit()
            return True

        # ? برای دانش‌آموزان دستی (بدون اکانت کاربری)، تمام رکوردهای وابسته پاک می‌شوند.
        self._session.execute(
            delete(GradeHistoryORM).where(GradeHistoryORM.student_id == student_id)
        )
        self._session.execute(
            delete(GradeResultORM).where(GradeResultORM.student_id == student_id)
        )
        self._session.execute(
            delete(StudentAnswerORM).where(StudentAnswerORM.student_id == student_id)
        )
        self._session.execute(
            delete(ExamAttemptORM).where(ExamAttemptORM.student_id == student_id)
        )
        self._session.execute(
            delete(ClassMembershipORM).where(ClassMembershipORM.student_id == student_id)
        )
        self._session.delete(orm_student)
        self._session.commit()
        return True

    def list_by_class(self, class_id: str) -> list[Student]:
        member_ids = set(
            self._session.scalars(
                select(ClassMembershipORM.student_id).where(
                    ClassMembershipORM.class_id == class_id
                )
            ).all()
        )
        legacy = self._session.scalars(
            select(StudentORM).where(StudentORM.class_id == class_id)
        ).all()
        all_ids = member_ids | {s.id for s in legacy}
        if not all_ids:
            return []
        orm_students = self._session.scalars(
            select(StudentORM).where(StudentORM.id.in_(list(all_ids)))
        ).all()
        return [student_from_orm(s) for s in orm_students]

    def list_all(
        self, student_ids: list[str] | None = None, query: str | None = None
    ) -> list[Student]:
        stmt = select(StudentORM)
        if student_ids is not None:
            if not student_ids:
                return []
            stmt = stmt.where(StudentORM.id.in_(student_ids))
        if query and query.strip():
            cleaned = query.strip().lstrip("@")
            pattern = f"%{cleaned}%"
            stmt = stmt.where(
                or_(
                    StudentORM.full_name.ilike(pattern),
                    StudentORM.student_code.ilike(pattern),
                    StudentORM.username.ilike(pattern),
                )
            )
        orm_students = self._session.scalars(stmt).all()
        return [student_from_orm(s) for s in orm_students]

    def get_many_by_ids(self, student_ids: list[str]) -> list[Student]:
        # ? یک Query با IN(...) به‌جای N Query جدا - همان چیزی که برای صف
        # ? بازبینی غنی‌شده لازم است.
        if not student_ids:
            return []
        orm_students = self._session.scalars(
            select(StudentORM).where(StudentORM.id.in_(student_ids))
        ).all()
        return [student_from_orm(s) for s in orm_students]

    def delete(self, student_id: str, teacher_id: str | None = None) -> bool:
        orm_student = self._session.get(StudentORM, student_id)
        if not orm_student:
            return False

        # ? اگر دانش‌آموز اکانت ثبت‌شده دارد و معلم او را حذف می‌کند، فقط از کلاس‌ها
        # ? و لیست ارتباطات همین معلم جدا می‌شود تا حساب کاربری و تاریخچه او محفوظ بماند.
        if orm_student.user_id is not None and teacher_id is not None:
            teacher_class_ids = list(
                self._session.scalars(
                    select(SchoolClassORM.id).where(
                        SchoolClassORM.owner_teacher_id == teacher_id
                    )
                ).all()
            )
            if teacher_class_ids:
                self._session.execute(
                    delete(ClassMembershipORM).where(
                        ClassMembershipORM.student_id == student_id,
                        ClassMembershipORM.class_id.in_(teacher_class_ids),
                    )
                )
            self._session.execute(
                delete(ConnectionORM).where(
                    ConnectionORM.teacher_id == teacher_id,
                    ConnectionORM.student_id == orm_student.user_id,
                )
            )
            self._session.commit()
            return True

        # ? برای دانش‌آموزان دستی (بدون اکانت کاربری)، تمام رکوردهای وابسته پاک می‌شوند.
        self._session.execute(
            delete(GradeHistoryORM).where(GradeHistoryORM.student_id == student_id)
        )
        self._session.execute(
            delete(GradeResultORM).where(GradeResultORM.student_id == student_id)
        )
        self._session.execute(
            delete(StudentAnswerORM).where(StudentAnswerORM.student_id == student_id)
        )
        self._session.execute(
            delete(ExamAttemptORM).where(ExamAttemptORM.student_id == student_id)
        )
        self._session.execute(
            delete(ClassMembershipORM).where(ClassMembershipORM.student_id == student_id)
        )
        self._session.delete(orm_student)
        self._session.commit()
        return True


class SqlStudentAnswerRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def save(self, answer: StudentAnswer) -> None:
        existing = self._session.scalars(
            select(StudentAnswerORM).where(
                StudentAnswerORM.exam_id == answer.exam_id,
                StudentAnswerORM.student_id == answer.student_id,
                StudentAnswerORM.question_id == answer.question_id,
            )
        ).first()
        if existing:
            existing.answer_content = answer.answer_content.model_dump(exclude_none=True)
            existing.source = answer.source.value
            existing.extraction_confidence = answer.extraction_confidence
            existing.image_quality = answer.image_quality
            existing.extracted_text = answer.extracted_text
            existing.source_metadata = answer.source_metadata
        else:
            self._session.add(student_answer_to_orm(answer))
        self._session.commit()

    def get_by_triple(
        self, exam_id: str, student_id: str, question_id: str
    ) -> StudentAnswer | None:
        orm_answer = self._session.scalars(
            select(StudentAnswerORM).where(
                StudentAnswerORM.exam_id == exam_id,
                StudentAnswerORM.student_id == student_id,
                StudentAnswerORM.question_id == question_id,
            )
        ).first()
        return student_answer_from_orm(orm_answer) if orm_answer else None

    def get_by_student_and_exam(
        self, student_id: str, exam_id: str
    ) -> list[StudentAnswer]:
        orm_answers = self._session.scalars(
            select(StudentAnswerORM).where(
                StudentAnswerORM.student_id == student_id,
                StudentAnswerORM.exam_id == exam_id,
            )
        ).all()
        return [student_answer_from_orm(a) for a in orm_answers]

    def get_by_exam(self, exam_id: str) -> list[StudentAnswer]:
        orm_answers = self._session.scalars(
            select(StudentAnswerORM).where(StudentAnswerORM.exam_id == exam_id)
        ).all()
        return [student_answer_from_orm(a) for a in orm_answers]
