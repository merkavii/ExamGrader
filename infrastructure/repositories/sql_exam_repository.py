# * ==============================================================================
# *                      SqlExamRepository (Implementation)
# * ==============================================================================

from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Session, selectinload

from domain.models.exam import Exam, Question, QuestionImage
from infrastructure.database.mappers import (
    exam_from_orm,
    exam_to_orm,
    question_from_orm,
    question_to_orm,
)
from infrastructure.database.models import (
    ExamAttemptORM,
    ExamORM,
    GradeHistoryORM,
    GradeResultORM,
    QuestionORM,
    StudentAnswerORM,
)
from security.auth import hash_password, verify_password


class SqlExamRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def save(self, exam: Exam, access_password: str | None = None) -> None:
        existing = self._session.get(ExamORM, exam.id)
        pwd_hash = (
            hash_password(access_password)
            if access_password and access_password.strip()
            else None
        )
        if existing:
            existing.title = exam.title
            existing.target_class_id = exam.target_class_id
            existing.duration_minutes = exam.duration_minutes
            existing.starts_at = exam.starts_at
            existing.ends_at = exam.ends_at
            existing.auto_grade_and_publish = exam.auto_grade_and_publish
            existing.results_published = exam.results_published
            existing.allow_student_photo_upload = exam.allow_student_photo_upload
            if pwd_hash is not None:
                existing.access_password_hash = pwd_hash
        else:
            self._session.add(exam_to_orm(exam, access_password_hash=pwd_hash))
        self._session.commit()

    def update_exam(
        self,
        exam_id: str,
        title: str | None = None,
        duration_minutes: int | None = None,
        clear_duration: bool = False,
        starts_at=None,
        clear_starts_at: bool = False,
        ends_at=None,
        clear_ends_at: bool = False,
        target_class_id: str | None = None,
        clear_target_class: bool = False,
        access_password: str | None = None,
        clear_password: bool = False,
        auto_grade_and_publish: bool | None = None,
        results_published: bool | None = None,
        allow_student_photo_upload: bool | None = None,
        shuffle_questions: bool | None = None,
        shuffle_options: bool | None = None,
        track_tab_switches: bool | None = None,
    ) -> Exam | None:
        orm_exam = self._session.get(ExamORM, exam_id)
        if not orm_exam or orm_exam.is_deleted:
            return None
        if title is not None and title.strip():
            orm_exam.title = title.strip()
        if clear_duration:
            orm_exam.duration_minutes = None
        elif duration_minutes is not None:
            orm_exam.duration_minutes = duration_minutes
        if clear_starts_at:
            orm_exam.starts_at = None
        elif starts_at is not None:
            orm_exam.starts_at = starts_at
        if clear_ends_at:
            orm_exam.ends_at = None
        elif ends_at is not None:
            orm_exam.ends_at = ends_at
        if clear_target_class:
            orm_exam.target_class_id = None
        elif target_class_id is not None:
            orm_exam.target_class_id = target_class_id or None
        if clear_password:
            orm_exam.access_password_hash = None
        elif access_password is not None and access_password.strip():
            orm_exam.access_password_hash = hash_password(access_password.strip())
        if auto_grade_and_publish is not None:
            orm_exam.auto_grade_and_publish = auto_grade_and_publish
        if results_published is not None:
            orm_exam.results_published = results_published
        if allow_student_photo_upload is not None:
            orm_exam.allow_student_photo_upload = allow_student_photo_upload
        if shuffle_questions is not None:
            orm_exam.shuffle_questions = shuffle_questions
        if shuffle_options is not None:
            orm_exam.shuffle_options = shuffle_options
        if track_tab_switches is not None:
            orm_exam.track_tab_switches = track_tab_switches
        self._session.commit()
        return exam_from_orm(orm_exam)

    def verify_exam_password(self, exam_id: str, password: str | None) -> bool:
        orm_exam = self._session.get(ExamORM, exam_id)
        if not orm_exam:
            return False
        if not orm_exam.access_password_hash:
            return True
        if not password:
            return False
        return verify_password(password, orm_exam.access_password_hash)

    def get_by_id(self, exam_id: str, include_deleted: bool = False) -> Exam | None:
        orm_exam = self._session.get(ExamORM, exam_id)
        if not orm_exam:
            return None
        if orm_exam.is_deleted and not include_deleted:
            return None
        return exam_from_orm(orm_exam)

    def get_by_share_token(self, share_token: str) -> Exam | None:
        orm_exam = self._session.scalars(
            select(ExamORM).where(
                ExamORM.share_token == share_token.strip(),
                ExamORM.is_deleted.is_(False),
            )
        ).first()
        return exam_from_orm(orm_exam) if orm_exam else None

    def list_all(
        self,
        teacher_id: str | None = None,
        query: str | None = None,
        include_deleted: bool = False,
    ) -> list[Exam]:
        stmt = select(ExamORM)
        if not include_deleted:
            stmt = stmt.where(ExamORM.is_deleted.is_(False))
        if teacher_id is not None:
            stmt = stmt.where(
                or_(
                    ExamORM.owner_teacher_id == teacher_id,
                    ExamORM.owner_teacher_id.is_(None),
                )
            )
        if query and query.strip():
            stmt = stmt.where(ExamORM.title.ilike(f"%{query.strip()}%"))
        stmt = stmt.options(selectinload(ExamORM.questions)).order_by(ExamORM.created_at.desc())
        orm_exams = self._session.scalars(stmt).all()
        return [exam_from_orm(orm_exam) for orm_exam in orm_exams]

    def list_for_student(
        self, connected_teacher_ids: list[str], student_class_ids: list[str]
    ) -> list[Exam]:
        if not connected_teacher_ids:
            return []
        stmt = (
            select(ExamORM)
            .options(selectinload(ExamORM.questions))
            .where(
                ExamORM.is_deleted.is_(False),
                ExamORM.owner_teacher_id.in_(connected_teacher_ids),
            )
        )
        orm_exams = self._session.scalars(stmt.order_by(ExamORM.created_at.desc())).all()
        class_set = set(student_class_ids)
        result: list[Exam] = []
        for orm_exam in orm_exams:
            if orm_exam.target_class_id and orm_exam.target_class_id not in class_set:
                continue
            result.append(exam_from_orm(orm_exam))
        return result

    def delete(self, exam_id: str) -> None:
        orm_exam = self._session.get(ExamORM, exam_id)
        if not orm_exam:
            return
        # ? اگر دانش‌آموزی در این آزمون شرکت کرده یا نمره دارد، فقط Soft Delete می‌کنیم
        # ? تا تاریخچه آزمون‌های دانش‌آموز هرگز پاک نشود!
        has_attempts = (
            self._session.scalars(
                select(ExamAttemptORM.id).where(ExamAttemptORM.exam_id == exam_id)
            ).first()
            is not None
        )
        has_results = (
            self._session.scalars(
                select(GradeResultORM.id).where(GradeResultORM.exam_id == exam_id)
            ).first()
            is not None
        )
        if has_attempts or has_results:
            orm_exam.is_deleted = True
            self._session.commit()
            return

        self._session.execute(
            delete(GradeHistoryORM).where(GradeHistoryORM.exam_id == exam_id)
        )
        self._session.execute(
            delete(GradeResultORM).where(GradeResultORM.exam_id == exam_id)
        )
        self._session.execute(
            delete(StudentAnswerORM).where(StudentAnswerORM.exam_id == exam_id)
        )
        self._session.delete(orm_exam)
        self._session.commit()

    def add_question(self, question: Question) -> None:
        self._session.add(question_to_orm(question))
        self._session.commit()

    def update_question(self, question: Question) -> Question | None:
        orm_q = self._session.get(QuestionORM, question.id)
        if not orm_q:
            return None
        orm_q.question_text = question.question_text
        orm_q.question_type = question.question_type.value
        orm_q.correct_answer = question.correct_answer.model_dump(exclude_none=True)
        orm_q.max_score = question.max_score
        orm_q.numeric_tolerance = question.numeric_tolerance
        orm_q.rubric = question.rubric.model_dump() if question.rubric else None
        orm_q.options = question.options
        orm_q.image = question.image.model_dump() if question.image else None
        orm_q.topic = question.topic
        self._session.commit()
        return question_from_orm(orm_q)

    def delete_question(self, question_id: str) -> bool:
        orm_q = self._session.get(QuestionORM, question_id)
        if not orm_q:
            return False
        self._session.execute(
            delete(GradeHistoryORM).where(GradeHistoryORM.question_id == question_id)
        )
        self._session.execute(
            delete(GradeResultORM).where(GradeResultORM.question_id == question_id)
        )
        self._session.execute(
            delete(StudentAnswerORM).where(StudentAnswerORM.question_id == question_id)
        )
        self._session.delete(orm_q)
        self._session.commit()
        return True

    def update_question_image(
        self, question_id: str, image: QuestionImage | None
    ) -> Question | None:
        orm_question = self._session.get(QuestionORM, question_id)
        if not orm_question:
            return None
        orm_question.image = image.model_dump() if image else None
        self._session.commit()
        return question_from_orm(orm_question)

    def get_question(self, question_id: str) -> Question | None:
        orm_question = self._session.get(QuestionORM, question_id)
        return question_from_orm(orm_question) if orm_question else None

    def list_questions(self, exam_id: str) -> list[Question]:
        orm_questions = self._session.scalars(
            select(QuestionORM).where(QuestionORM.exam_id == exam_id)
        ).all()
        return [question_from_orm(q) for q in orm_questions]

    def get_many_by_ids(self, exam_ids: list[str]) -> list[Exam]:
        if not exam_ids:
            return []
        orm_exams = self._session.scalars(
            select(ExamORM).where(ExamORM.id.in_(exam_ids))
        ).all()
        return [exam_from_orm(orm_exam) for orm_exam in orm_exams]

    def get_questions_by_ids(self, question_ids: list[str]) -> list[Question]:
        if not question_ids:
            return []
        orm_questions = self._session.scalars(
            select(QuestionORM).where(QuestionORM.id.in_(question_ids))
        ).all()
        return [question_from_orm(q) for q in orm_questions]
