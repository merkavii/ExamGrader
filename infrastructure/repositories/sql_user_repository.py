# * ==============================================================================
# *            User, Connection & ExamAttempt SQL Repositories
# * ==============================================================================

from datetime import datetime, timezone
import uuid

from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session

from domain.models.user import (
    ConnectionStatus,
    ConnectionSummary,
    ExamAttempt,
    TeacherStudentConnection,
    UserProfile,
    UserRole,
    generate_user_code,
    normalize_username,
)
from infrastructure.database.mappers import (
    attempt_from_orm,
    connection_from_orm,
    user_from_orm,
)
from infrastructure.database.models import (
    ConnectionORM,
    ExamAttemptORM,
    ExamORM,
    SchoolClassORM,
    StudentORM,
    UserORM,
)
from security.auth import hash_password, verify_password


class DuplicateUsernameError(ValueError):
    pass


class InvalidConnectionError(ValueError):
    pass


class SqlUserRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def create_user(
        self,
        username: str,
        full_name: str,
        role: UserRole,
        password: str,
        bio: str | None = None,
    ) -> UserProfile:
        clean_username = normalize_username(username)
        existing = self._session.scalars(
            select(UserORM).where(UserORM.username == clean_username)
        ).first()
        if existing:
            raise DuplicateUsernameError("این یوزرنیم قبلاً ثبت شده است.")

        # تولید کد یکتای ۶ تا ۸ رقمی (۸ رقمی)
        user_code = generate_user_code(8)
        while self._session.scalars(
            select(UserORM).where(UserORM.user_code == user_code)
        ).first():
            user_code = generate_user_code(8)

        user_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc)
        orm_user = UserORM(
            id=user_id,
            username=clean_username,
            user_code=user_code,
            full_name=full_name.strip(),
            role=role.value,
            password_hash=hash_password(password),
            bio=bio.strip() if bio else None,
            created_at=now,
        )
        self._session.add(orm_user)

        if role == UserRole.STUDENT:
            # ? اتصال مستقیم پروفایل دانش‌آموز به جدول students تا کل سیستم تصحیح و آنالیز کار کند
            self._session.add(
                StudentORM(
                    id=user_id,
                    full_name=full_name.strip(),
                    student_code=user_code,
                    user_id=user_id,
                    username=clean_username,
                )
            )

        self._session.commit()
        return user_from_orm(orm_user)

    def get_by_id(self, user_id: str) -> UserProfile | None:
        orm_user = self._session.get(UserORM, user_id)
        return user_from_orm(orm_user) if orm_user else None

    def get_by_identifier(self, identifier: str) -> UserProfile | None:
        raw = identifier.strip()
        if not raw:
            return None
        if raw.isdigit():
            orm_user = self._session.scalars(
                select(UserORM).where(UserORM.user_code == raw)
            ).first()
            if orm_user:
                return user_from_orm(orm_user)
        try:
            clean_u = normalize_username(raw)
        except ValueError:
            return None
        orm_user = self._session.scalars(
            select(UserORM).where(UserORM.username == clean_u)
        ).first()
        return user_from_orm(orm_user) if orm_user else None

    def verify_credentials(self, identifier: str, password: str) -> UserProfile | None:
        raw = identifier.strip()
        if not raw:
            return None
        orm_user = None
        if raw.isdigit():
            orm_user = self._session.scalars(
                select(UserORM).where(UserORM.user_code == raw)
            ).first()
        if orm_user is None:
            try:
                clean_u = normalize_username(raw)
                orm_user = self._session.scalars(
                    select(UserORM).where(UserORM.username == clean_u)
                ).first()
            except ValueError:
                return None
        if not orm_user or not verify_password(password, orm_user.password_hash):
            return None
        return user_from_orm(orm_user)

    def update_profile(
        self, user_id: str, full_name: str | None = None, bio: str | None = None
    ) -> UserProfile | None:
        orm_user = self._session.get(UserORM, user_id)
        if not orm_user:
            return None
        if full_name is not None and full_name.strip():
            orm_user.full_name = full_name.strip()
            if orm_user.role == UserRole.STUDENT.value:
                orm_student = self._session.get(StudentORM, user_id)
                if orm_student:
                    orm_student.full_name = orm_user.full_name
        if bio is not None:
            orm_user.bio = bio.strip() or None
        self._session.commit()
        return user_from_orm(orm_user)

    def search_users(
        self, query: str, role: UserRole | None = None, limit: int = 20
    ) -> list[UserProfile]:
        cleaned = query.strip().lstrip("@").lower()
        stmt = select(UserORM)
        if role is not None:
            stmt = stmt.where(UserORM.role == role.value)
        if cleaned:
            pattern = f"%{cleaned}%"
            stmt = stmt.where(
                or_(
                    UserORM.username.ilike(pattern),
                    UserORM.user_code.ilike(pattern),
                    UserORM.full_name.ilike(pattern),
                )
            )
        orm_users = self._session.scalars(stmt.limit(limit)).all()
        return [user_from_orm(u) for u in orm_users]

    def update_plan(
        self,
        user_id: str,
        plan: str,
        expires_at: datetime | None = None,
    ) -> UserProfile | None:
        orm_user = self._session.get(UserORM, user_id)
        if not orm_user:
            return None
        orm_user.plan = plan
        orm_user.plan_expires_at = expires_at
        self._session.commit()
        return user_from_orm(orm_user)

    def bump_token_version(self, user_id: str) -> int | None:
        orm_user = self._session.get(UserORM, user_id)
        if not orm_user:
            return None
        orm_user.token_version = int(getattr(orm_user, "token_version", 0) or 0) + 1
        self._session.commit()
        return orm_user.token_version

    def change_password(
        self, user_id: str, current_password: str, new_password: str
    ) -> UserProfile | None:
        orm_user = self._session.get(UserORM, user_id)
        if not orm_user:
            return None
        if not verify_password(current_password, orm_user.password_hash):
            return None
        orm_user.password_hash = hash_password(new_password)
        orm_user.token_version = int(getattr(orm_user, "token_version", 0) or 0) + 1
        self._session.commit()
        return user_from_orm(orm_user)

    def get_ai_usage_for_month(self, user_id: str, month_key: str) -> int:
        orm_user = self._session.get(UserORM, user_id)
        if not orm_user:
            return 0
        if orm_user.ai_usage_month != month_key:
            return 0
        return int(orm_user.ai_questions_used_this_month or 0)

    def increment_ai_usage(self, user_id: str, month_key: str, count: int = 1) -> int:
        orm_user = self._session.get(UserORM, user_id)
        if not orm_user:
            return 0
        if orm_user.ai_usage_month != month_key:
            orm_user.ai_usage_month = month_key
            orm_user.ai_questions_used_this_month = 0
        orm_user.ai_questions_used_this_month = int(orm_user.ai_questions_used_this_month or 0) + max(0, count)
        self._session.commit()
        return orm_user.ai_questions_used_this_month

    def claim_legacy_teacher_records(self, teacher_id: str) -> None:
        """
        اگر فقط یک معلم در سیستم ثبت شده باشد، آزمون‌ها و کلاس‌های قدیمی بدون مالک
        (ساخته‌شده قبل از افزودن حساب کاربری) را به نام همین معلم ثبت می‌کند.
        """
        teacher_count = self._session.scalar(
            select(func.count()).select_from(UserORM).where(
                UserORM.role == UserRole.TEACHER.value
            )
        )
        if teacher_count != 1:
            return
        self._session.execute(
            update(ExamORM)
            .where(ExamORM.owner_teacher_id.is_(None))
            .values(owner_teacher_id=teacher_id)
        )
        self._session.execute(
            update(SchoolClassORM)
            .where(SchoolClassORM.owner_teacher_id.is_(None))
            .values(owner_teacher_id=teacher_id)
        )
        self._session.commit()


class SqlConnectionRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def request_connection(
        self, requester: UserProfile, target: UserProfile
    ) -> TeacherStudentConnection:
        if requester.id == target.id:
            raise InvalidConnectionError("نمی‌توانید به خودتان درخواست ارتباط بدهید.")

        # ! قانون صریح: فقط ارتباط معلم <-> دانش‌آموز مجاز است؛ دانش‌آموز با دانش‌آموز ممنوع است
        if requester.role == target.role:
            if requester.role == UserRole.STUDENT:
                raise InvalidConnectionError(
                    "در حال حاضر امکان ارسال درخواست دوستی بین دانش‌آموز و دانش‌آموز وجود ندارد."
                )
            raise InvalidConnectionError(
                "درخواست ارتباط فقط بین معلم و دانش‌آموز امکان‌پذیر است."
            )

        teacher_id = requester.id if requester.role == UserRole.TEACHER else target.id
        student_id = requester.id if requester.role == UserRole.STUDENT else target.id

        existing = self._session.scalars(
            select(ConnectionORM).where(
                ConnectionORM.teacher_id == teacher_id,
                ConnectionORM.student_id == student_id,
            )
        ).first()

        now = datetime.now(timezone.utc)
        if existing:
            if existing.status == ConnectionStatus.ACCEPTED.value:
                raise InvalidConnectionError("این ارتباط از قبل برقرار است.")
            if existing.status == ConnectionStatus.PENDING.value:
                raise InvalidConnectionError("درخواست ارتباط قبلاً ارسال شده و در انتظار تأیید است.")
            existing.status = ConnectionStatus.PENDING.value
            existing.requester_id = requester.id
            existing.updated_at = now
            self._session.commit()
            return connection_from_orm(existing)

        conn = ConnectionORM(
            id=str(uuid.uuid4()),
            teacher_id=teacher_id,
            student_id=student_id,
            requester_id=requester.id,
            status=ConnectionStatus.PENDING.value,
            created_at=now,
            updated_at=None,
        )
        self._session.add(conn)
        self._session.commit()
        return connection_from_orm(conn)

    def respond(
        self, connection_id: str, acting_user_id: str, accept: bool
    ) -> TeacherStudentConnection:
        conn = self._session.get(ConnectionORM, connection_id)
        if not conn:
            raise InvalidConnectionError("درخواست ارتباط یافت نشد.")
        if acting_user_id not in (conn.teacher_id, conn.student_id):
            raise InvalidConnectionError("شما دسترسی به این درخواست ندارید.")
        if accept and conn.requester_id == acting_user_id:
            raise InvalidConnectionError("فقط گیرنده درخواست می‌تواند آن را تأیید کند.")

        conn.status = (
            ConnectionStatus.ACCEPTED.value if accept else ConnectionStatus.REJECTED.value
        )
        conn.updated_at = datetime.now(timezone.utc)
        self._session.commit()
        return connection_from_orm(conn)

    def list_for_user(self, user: UserProfile) -> list[ConnectionSummary]:
        if user.role == UserRole.TEACHER:
            rows = self._session.scalars(
                select(ConnectionORM).where(ConnectionORM.teacher_id == user.id)
            ).all()
            peer_ids = [r.student_id for r in rows]
        else:
            rows = self._session.scalars(
                select(ConnectionORM).where(ConnectionORM.student_id == user.id)
            ).all()
            peer_ids = [r.teacher_id for r in rows]

        if not rows:
            return []
        peers = {
            u.id: user_from_orm(u)
            for u in self._session.scalars(
                select(UserORM).where(UserORM.id.in_(peer_ids))
            ).all()
        }
        summaries: list[ConnectionSummary] = []
        for row in rows:
            if row.status == ConnectionStatus.REJECTED.value:
                continue
            pid = row.student_id if user.role == UserRole.TEACHER else row.teacher_id
            peer = peers.get(pid)
            if not peer:
                continue
            summaries.append(
                ConnectionSummary(
                    id=row.id,
                    status=row.status,
                    requester_id=row.requester_id,
                    created_at=row.created_at,
                    peer=peer,
                )
            )
        return summaries

    def is_connected(self, teacher_id: str, student_id: str) -> bool:
        row = self._session.scalars(
            select(ConnectionORM).where(
                ConnectionORM.teacher_id == teacher_id,
                ConnectionORM.student_id == student_id,
                ConnectionORM.status == ConnectionStatus.ACCEPTED.value,
            )
        ).first()
        return row is not None

    def list_connected_teacher_ids(self, student_id: str) -> list[str]:
        return list(
            self._session.scalars(
                select(ConnectionORM.teacher_id).where(
                    ConnectionORM.student_id == student_id,
                    ConnectionORM.status == ConnectionStatus.ACCEPTED.value,
                )
            ).all()
        )

    def list_connected_student_ids(self, teacher_id: str) -> list[str]:
        return list(
            self._session.scalars(
                select(ConnectionORM.student_id).where(
                    ConnectionORM.teacher_id == teacher_id,
                    ConnectionORM.status == ConnectionStatus.ACCEPTED.value,
                )
            ).all()
        )


class SqlExamAttemptRepository:
    """تاریخچه غیرقابل حذف شرکت دانش‌آموزان در آزمون‌ها."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def get_by_exam_and_student(
        self, exam_id: str, student_id: str
    ) -> ExamAttempt | None:
        orm = self._session.scalars(
            select(ExamAttemptORM).where(
                ExamAttemptORM.exam_id == exam_id,
                ExamAttemptORM.student_id == student_id,
            )
        ).first()
        return attempt_from_orm(orm) if orm else None

    def get_or_start(self, exam_id: str, student_id: str) -> ExamAttempt:
        existing = self.get_by_exam_and_student(exam_id, student_id)
        if existing:
            return existing
        orm = ExamAttemptORM(
            id=str(uuid.uuid4()),
            exam_id=exam_id,
            student_id=student_id,
            started_at=datetime.now(timezone.utc),
            submitted_at=None,
            status="in_progress",
        )
        self._session.add(orm)
        self._session.commit()
        return attempt_from_orm(orm)

    def mark_submitted(self, exam_id: str, student_id: str) -> ExamAttempt:
        orm = self._session.scalars(
            select(ExamAttemptORM).where(
                ExamAttemptORM.exam_id == exam_id,
                ExamAttemptORM.student_id == student_id,
            )
        ).first()
        now = datetime.now(timezone.utc)
        if not orm:
            orm = ExamAttemptORM(
                id=str(uuid.uuid4()),
                exam_id=exam_id,
                student_id=student_id,
                started_at=now,
                submitted_at=now,
                status="submitted",
            )
            self._session.add(orm)
        else:
            orm.submitted_at = orm.submitted_at or now
            orm.status = "submitted"
        self._session.commit()
        return attempt_from_orm(orm)

    def record_proctor_event(
        self,
        exam_id: str,
        student_id: str,
        event_type: str,
        question_id: str | None = None,
    ) -> ExamAttempt | None:
        orm = self._session.scalars(
            select(ExamAttemptORM).where(
                ExamAttemptORM.exam_id == exam_id,
                ExamAttemptORM.student_id == student_id,
            )
        ).first()
        if not orm or orm.status == "submitted":
            return attempt_from_orm(orm) if orm else None
        if event_type == "tab_switch":
            orm.tab_switch_count = int(orm.tab_switch_count or 0) + 1
        elif event_type == "blur":
            orm.blur_count = int(orm.blur_count or 0) + 1
        events = list(orm.anti_cheat_events or [])
        events.append(
            {
                "type": event_type,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                **({"question_id": question_id} if question_id else {}),
            }
        )
        orm.anti_cheat_events = events[-100:]
        orm.is_flagged = bool(
            int(orm.tab_switch_count or 0) >= 3 or int(orm.blur_count or 0) >= 5
        )
        self._session.commit()
        return attempt_from_orm(orm)

    def update_anti_cheat_summary(
        self,
        exam_id: str,
        student_id: str,
        tab_switch_count: int = 0,
        blur_count: int = 0,
        question_timings: dict[str, int] | None = None,
        events: list[dict] | None = None,
    ) -> ExamAttempt | None:
        orm = self._session.scalars(
            select(ExamAttemptORM).where(
                ExamAttemptORM.exam_id == exam_id,
                ExamAttemptORM.student_id == student_id,
            )
        ).first()
        if not orm:
            return None
        # ? merge با max() تا دانش‌آموز نتواند رویدادهای ثبت‌شده را صفر کند
        orm.tab_switch_count = max(int(orm.tab_switch_count or 0), max(0, int(tab_switch_count)))
        orm.blur_count = max(int(orm.blur_count or 0), max(0, int(blur_count)))
        if question_timings:
            merged_timings = dict(orm.question_timings or {})
            for qid, sec in question_timings.items():
                val = max(0, min(36_000, int(sec)))
                merged_timings[str(qid)] = max(int(merged_timings.get(str(qid), 0)), val)
            orm.question_timings = merged_timings
        if events:
            existing = list(orm.anti_cheat_events or [])
            seen = {(e.get("type"), e.get("timestamp")) for e in existing if isinstance(e, dict)}
            for ev in events:
                if isinstance(ev, dict):
                    key = (ev.get("type"), ev.get("timestamp"))
                    if key not in seen:
                        existing.append(ev)
                        seen.add(key)
            orm.anti_cheat_events = existing[-100:]
        orm.is_flagged = bool(
            int(orm.tab_switch_count or 0) >= 3 or int(orm.blur_count or 0) >= 5
        )
        self._session.commit()
        return attempt_from_orm(orm)

    def list_by_student(self, student_id: str) -> list[ExamAttempt]:
        rows = self._session.scalars(
            select(ExamAttemptORM)
            .where(ExamAttemptORM.student_id == student_id)
            .order_by(ExamAttemptORM.started_at.desc())
        ).all()
        return [attempt_from_orm(r) for r in rows]
