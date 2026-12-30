# * ==============================================================================
# *                     User, Profile, Connection & Attempt
# * ==============================================================================

from datetime import datetime, timezone
from enum import Enum
import re
import secrets
import uuid

from pydantic import BaseModel, Field, field_validator

_USERNAME_RE = re.compile(r"^[a-zA-Z0-9_]{3,30}$")


def normalize_username(raw: str) -> str:
    cleaned = raw.strip()
    if cleaned.startswith("@"):
        cleaned = cleaned[1:]
    cleaned = cleaned.lower()
    if not _USERNAME_RE.match(cleaned):
        raise ValueError(
            "یوزرنیم باید بین ۳ تا ۳۰ کاراکتر شامل حروف انگلیسی، عدد یا _ باشد."
        )
    return cleaned


def generate_user_code(length: int = 8) -> str:
    """Generate a numeric 6-8 digit unique user code (first digit non-zero)."""
    first = str(secrets.randbelow(9) + 1)
    rest = "".join(str(secrets.randbelow(10)) for _ in range(length - 1))
    return first + rest


class UserRole(str, Enum):
    TEACHER = "teacher"
    STUDENT = "student"


class ConnectionStatus(str, Enum):
    PENDING = "pending"
    ACCEPTED = "accepted"
    REJECTED = "rejected"


class UserProfile(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    username: str
    user_code: str = Field(default_factory=lambda: generate_user_code(8))
    full_name: str = Field(min_length=1)
    role: UserRole
    bio: str | None = None
    plan: str = "free"  # "free" | "pro" | "school"
    plan_expires_at: datetime | None = None
    ai_usage_month: str | None = None
    ai_questions_used_this_month: int = 0
    token_version: int = 0
    admin_role: str | None = None  # None | "admin" | "super_admin"
    is_suspended: bool = False
    impersonated_by: str | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    @field_validator("username")
    @classmethod
    def validate_username(cls, value: str) -> str:
        return normalize_username(value)


class TeacherStudentConnection(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    teacher_id: str
    student_id: str
    requester_id: str
    status: ConnectionStatus = ConnectionStatus.PENDING
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime | None = None


class ConnectionSummary(BaseModel):
    id: str
    status: ConnectionStatus
    requester_id: str
    created_at: datetime
    peer: UserProfile


class ExamAttempt(BaseModel):
    """تاریخچه غیرقابل حذف شرکت دانش‌آموز در یک آزمون."""

    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    exam_id: str
    student_id: str
    started_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    submitted_at: datetime | None = None
    status: str = "in_progress"  # "in_progress" | "submitted"
    tab_switch_count: int = 0
    blur_count: int = 0
    question_timings: dict[str, int] | None = None
    anti_cheat_events: list[dict] | None = None
    is_flagged: bool = False
