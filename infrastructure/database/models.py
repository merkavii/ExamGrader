# * ==============================================================================
# *                        SQLAlchemy ORM Models
# * ==============================================================================

from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class UserORM(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    username: Mapped[str] = mapped_column(String, unique=True, nullable=False)
    user_code: Mapped[str] = mapped_column(String, unique=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String, nullable=False)
    role: Mapped[str] = mapped_column(String, nullable=False)
    password_hash: Mapped[str] = mapped_column(String, nullable=False)
    bio: Mapped[str | None] = mapped_column(String, nullable=True)
    plan: Mapped[str] = mapped_column(String, nullable=False, default="free")
    plan_expires_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    ai_usage_month: Mapped[str | None] = mapped_column(String, nullable=True)
    ai_questions_used_this_month: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    token_version: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    admin_role: Mapped[str | None] = mapped_column(String, nullable=True)  # None | "admin" | "super_admin"
    is_suspended: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class ConnectionORM(Base):
    __tablename__ = "connections"
    __table_args__ = (
        UniqueConstraint("teacher_id", "student_id", name="uq_teacher_student_pair"),
    )

    id: Mapped[str] = mapped_column(String, primary_key=True)
    teacher_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False)
    student_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False)
    requester_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False)
    status: Mapped[str] = mapped_column(String, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class ExamORM(Base):
    __tablename__ = "exams"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    title: Mapped[str] = mapped_column(String, nullable=False)
    owner_teacher_id: Mapped[str | None] = mapped_column(String, nullable=True)
    target_class_id: Mapped[str | None] = mapped_column(String, nullable=True)
    duration_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    starts_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    ends_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    share_token: Mapped[str | None] = mapped_column(String, unique=True, nullable=True)
    access_password_hash: Mapped[str | None] = mapped_column(String, nullable=True)
    auto_grade_and_publish: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    results_published: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    allow_student_photo_upload: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    shuffle_questions: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    shuffle_options: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    track_tab_switches: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_deleted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)

    questions: Mapped[list["QuestionORM"]] = relationship(
        back_populates="exam", cascade="all, delete-orphan"
    )


class QuestionORM(Base):
    __tablename__ = "questions"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    exam_id: Mapped[str] = mapped_column(ForeignKey("exams.id"), nullable=False)
    question_text: Mapped[str] = mapped_column(String, nullable=False)
    question_type: Mapped[str] = mapped_column(String, nullable=False)
    correct_answer: Mapped[dict] = mapped_column(JSON, nullable=False)
    max_score: Mapped[float] = mapped_column(nullable=False)
    numeric_tolerance: Mapped[float | None] = mapped_column(nullable=True)
    rubric: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    options: Mapped[list | None] = mapped_column(JSON, nullable=True)
    image: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    topic: Mapped[str | None] = mapped_column(String, nullable=True)

    exam: Mapped["ExamORM"] = relationship(back_populates="questions")


class SchoolClassORM(Base):
    __tablename__ = "classes"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    academic_year: Mapped[str | None] = mapped_column(String, nullable=True)
    owner_teacher_id: Mapped[str | None] = mapped_column(String, nullable=True)


class StudentORM(Base):
    __tablename__ = "students"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    full_name: Mapped[str] = mapped_column(String, nullable=False)
    student_code: Mapped[str | None] = mapped_column(String, nullable=True)
    class_id: Mapped[str | None] = mapped_column(ForeignKey("classes.id"), nullable=True)
    user_id: Mapped[str | None] = mapped_column(String, nullable=True)
    username: Mapped[str | None] = mapped_column(String, nullable=True)


class ClassMembershipORM(Base):
    __tablename__ = "class_memberships"
    __table_args__ = (
        UniqueConstraint("class_id", "student_id", name="uq_class_student_membership"),
    )

    id: Mapped[str] = mapped_column(String, primary_key=True)
    class_id: Mapped[str] = mapped_column(ForeignKey("classes.id"), nullable=False)
    student_id: Mapped[str] = mapped_column(ForeignKey("students.id"), nullable=False)
    added_by_teacher_id: Mapped[str | None] = mapped_column(String, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class ExamAttemptORM(Base):
    __tablename__ = "exam_attempts"
    __table_args__ = (
        UniqueConstraint("exam_id", "student_id", name="uq_exam_student_attempt"),
    )

    id: Mapped[str] = mapped_column(String, primary_key=True)
    exam_id: Mapped[str] = mapped_column(ForeignKey("exams.id"), nullable=False)
    student_id: Mapped[str] = mapped_column(ForeignKey("students.id"), nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    status: Mapped[str] = mapped_column(String, nullable=False)
    tab_switch_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    blur_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    question_timings: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    anti_cheat_events: Mapped[list | None] = mapped_column(JSON, nullable=True)
    is_flagged: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class StudentAnswerORM(Base):
    __tablename__ = "student_answers"
    __table_args__ = (
        UniqueConstraint(
            "exam_id", "student_id", "question_id", name="uq_student_answer_triple"
        ),
    )

    id: Mapped[str] = mapped_column(String, primary_key=True)
    exam_id: Mapped[str] = mapped_column(ForeignKey("exams.id"), nullable=False)
    student_id: Mapped[str] = mapped_column(ForeignKey("students.id"), nullable=False)
    question_id: Mapped[str] = mapped_column(ForeignKey("questions.id"), nullable=False)
    answer_content: Mapped[dict] = mapped_column(JSON, nullable=False)
    source: Mapped[str] = mapped_column(String, nullable=False)
    extraction_confidence: Mapped[float | None] = mapped_column(nullable=True)
    image_quality: Mapped[float | None] = mapped_column(nullable=True)
    extracted_text: Mapped[str | None] = mapped_column(String, nullable=True)
    source_metadata: Mapped[dict | None] = mapped_column(JSON, nullable=True)


class GradeResultORM(Base):
    __tablename__ = "grade_results"
    __table_args__ = (
        UniqueConstraint(
            "exam_id", "student_id", "question_id", name="uq_grade_result_triple"
        ),
    )

    id: Mapped[str] = mapped_column(String, primary_key=True)
    exam_id: Mapped[str] = mapped_column(ForeignKey("exams.id"), nullable=False)
    student_id: Mapped[str] = mapped_column(ForeignKey("students.id"), nullable=False)
    question_id: Mapped[str] = mapped_column(ForeignKey("questions.id"), nullable=False)
    score: Mapped[float] = mapped_column(nullable=False)
    max_score: Mapped[float] = mapped_column(nullable=False)
    reasoning: Mapped[str] = mapped_column(String, nullable=False)
    confidence: Mapped[dict] = mapped_column(JSON, nullable=False)
    status: Mapped[str] = mapped_column(String, nullable=False)
    grading_method: Mapped[str] = mapped_column(String, nullable=False)
    graded_by: Mapped[str] = mapped_column(String, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class GradeHistoryORM(Base):
    __tablename__ = "grade_history"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    grade_result_id: Mapped[str] = mapped_column(
        ForeignKey("grade_results.id"), nullable=False
    )
    exam_id: Mapped[str] = mapped_column(ForeignKey("exams.id"), nullable=False)
    student_id: Mapped[str] = mapped_column(ForeignKey("students.id"), nullable=False)
    question_id: Mapped[str] = mapped_column(ForeignKey("questions.id"), nullable=False)
    previous_score: Mapped[float | None] = mapped_column(nullable=True)
    new_score: Mapped[float] = mapped_column(nullable=False)
    previous_status: Mapped[str | None] = mapped_column(String, nullable=True)
    new_status: Mapped[str] = mapped_column(String, nullable=False)
    grading_method: Mapped[str] = mapped_column(String, nullable=False)
    graded_by: Mapped[str] = mapped_column(String, nullable=False)
    reasoning: Mapped[str] = mapped_column(String, nullable=False)
    changed_by: Mapped[str] = mapped_column(String, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class QuestionBankItemORM(Base):
    __tablename__ = "question_bank_items"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    owner_teacher_id: Mapped[str | None] = mapped_column(String, nullable=True)
    question_text: Mapped[str] = mapped_column(String, nullable=False)
    question_type: Mapped[str] = mapped_column(String, nullable=False)
    correct_answer: Mapped[dict] = mapped_column(JSON, nullable=False)
    max_score: Mapped[float] = mapped_column(nullable=False)
    numeric_tolerance: Mapped[float | None] = mapped_column(nullable=True)
    rubric: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    options: Mapped[list | None] = mapped_column(JSON, nullable=True)
    image: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    topic: Mapped[str | None] = mapped_column(String, nullable=True)
    usage_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class StudentExamPublicationORM(Base):
    __tablename__ = "student_exam_publications"
    __table_args__ = (
        UniqueConstraint("exam_id", "student_id", name="uq_student_exam_publication"),
    )

    id: Mapped[str] = mapped_column(String, primary_key=True)
    exam_id: Mapped[str] = mapped_column(ForeignKey("exams.id"), nullable=False)
    student_id: Mapped[str] = mapped_column(ForeignKey("students.id"), nullable=False)
    is_published: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class GradeObjectionORM(Base):
    __tablename__ = "grade_objections"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    exam_id: Mapped[str] = mapped_column(ForeignKey("exams.id"), nullable=False)
    student_id: Mapped[str] = mapped_column(ForeignKey("students.id"), nullable=False)
    question_id: Mapped[str | None] = mapped_column(String, nullable=True)
    reason: Mapped[str | None] = mapped_column(String, nullable=True)
    status: Mapped[str] = mapped_column(String, nullable=False, default="pending")
    teacher_note: Mapped[str | None] = mapped_column(String, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class SubscriptionPlanORM(Base):
    __tablename__ = "subscription_plans"

    id: Mapped[str] = mapped_column(String, primary_key=True)  # "free" | "pro" | "school"
    label_fa: Mapped[str] = mapped_column(String, nullable=False)
    subtitle_fa: Mapped[str] = mapped_column(String, nullable=False, default="")
    monthly_price_toman: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    yearly_price_toman: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    max_classes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    max_students: Mapped[int | None] = mapped_column(Integer, nullable=True)
    max_active_exams: Mapped[int | None] = mapped_column(Integer, nullable=True)
    monthly_ai_questions: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_featured: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    updated_by: Mapped[str | None] = mapped_column(String, nullable=True)


class PlatformSettingORM(Base):
    __tablename__ = "platform_settings"

    key: Mapped[str] = mapped_column(String, primary_key=True)
    value: Mapped[dict] = mapped_column(JSON, nullable=False)
    description: Mapped[str] = mapped_column(String, nullable=False, default="")
    updated_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    updated_by: Mapped[str | None] = mapped_column(String, nullable=True)


class AdminAuditLogORM(Base):
    __tablename__ = "admin_audit_logs"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    actor_id: Mapped[str] = mapped_column(String, nullable=False)
    actor_username: Mapped[str] = mapped_column(String, nullable=False)
    actor_role: Mapped[str] = mapped_column(String, nullable=False)
    action: Mapped[str] = mapped_column(String, nullable=False)
    target_type: Mapped[str] = mapped_column(String, nullable=False)
    target_id: Mapped[str | None] = mapped_column(String, nullable=True)
    reason: Mapped[str | None] = mapped_column(String, nullable=True)
    details: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    ip_address: Mapped[str | None] = mapped_column(String, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
