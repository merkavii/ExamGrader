# * ==============================================================================
# *                    Router: Teacher Subscription (DB-Backed)
# * ==============================================================================

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, HTTPException

from sqlalchemy import select

from ai.model_registry import PLAN_LABEL_FA, is_unrestricted_user, normalize_plan
from app.dependencies import DbSession, TeacherOrLegacyDep, UserRepositoryDep
from infrastructure.database.models import PlatformSettingORM, SubscriptionPlanORM
from app.schemas import (
    SubscriptionLimits,
    SubscriptionSelectRequest,
    SubscriptionStatusResponse,
)
from config.settings import get_settings

router = APIRouter(prefix="/subscription", tags=["subscription"])

PLAN_LIMITS: dict[str, SubscriptionLimits] = {
    "free": SubscriptionLimits(
        max_classes=2,
        max_students=20,
        max_active_exams=3,
        monthly_ai_questions=5,
    ),
    "pro": SubscriptionLimits(
        max_classes=10,
        max_students=150,
        max_active_exams=None,
        monthly_ai_questions=150,
    ),
    "school": SubscriptionLimits(
        max_classes=None,
        max_students=None,
        max_active_exams=None,
        monthly_ai_questions=None,
    ),
}


def current_usage_month() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m")


def get_effective_plan_for_user(user) -> tuple[str, bool]:
    settings = get_settings()
    if user is None:
        return "free", False
    if is_unrestricted_user(user.username, settings):
        return "school", True
    plan = normalize_plan(getattr(user, "plan", "free"))
    expires_at = getattr(user, "plan_expires_at", None)
    if expires_at is not None:
        exp_utc = expires_at if expires_at.tzinfo else expires_at.replace(tzinfo=timezone.utc)
        if exp_utc < datetime.now(timezone.utc):
            plan = "free"
    return plan, False


@router.get("/plans")
def list_public_subscription_plans(session: DbSession) -> list[dict]:
    """لیست عمومی و زنده پلن‌ها و قیمت‌ها (قابل ویرایش توسط سوپرادمین)."""
    order = {"free": 0, "pro": 1, "school": 2}
    rows = sorted(
        session.scalars(select(SubscriptionPlanORM)).all(),
        key=lambda p: order.get(p.id, 99),
    )
    if not rows:
        return [
            {
                "id": pid,
                "label_fa": PLAN_LABEL_FA[pid],
                "subtitle_fa": "",
                "monthly_price_toman": 0 if pid == "free" else (290000 if pid == "pro" else 790000),
                "yearly_price_toman": 0 if pid == "free" else (232000 if pid == "pro" else 632000),
                "max_classes": PLAN_LIMITS[pid].max_classes,
                "max_students": PLAN_LIMITS[pid].max_students,
                "max_active_exams": PLAN_LIMITS[pid].max_active_exams,
                "monthly_ai_questions": PLAN_LIMITS[pid].monthly_ai_questions,
                "is_featured": pid == "pro",
            }
            for pid in ("free", "pro", "school")
        ]
    return [
        {
            "id": p.id,
            "label_fa": p.label_fa,
            "subtitle_fa": p.subtitle_fa,
            "monthly_price_toman": p.monthly_price_toman,
            "yearly_price_toman": p.yearly_price_toman,
            "max_classes": p.max_classes,
            "max_students": p.max_students,
            "max_active_exams": p.max_active_exams,
            "monthly_ai_questions": p.monthly_ai_questions,
            "is_featured": bool(p.is_featured),
        }
        for p in rows
    ]


def get_plan_limits(plan: str, session=None) -> SubscriptionLimits:
    """دریافت سقف‌های زنده پلن از دیتابیس (با fallback به مقادیر پیش‌فرض)."""
    norm = normalize_plan(plan)
    if session is not None:
        try:
            row = session.get(SubscriptionPlanORM, norm)
        except Exception:
            row = None
        if row is not None:
            return SubscriptionLimits(
                max_classes=row.max_classes,
                max_students=row.max_students,
                max_active_exams=row.max_active_exams,
                monthly_ai_questions=row.monthly_ai_questions,
            )
    return PLAN_LIMITS[norm]


def is_demo_plan_switching_enabled(session=None) -> bool:
    """بررسی تنظیم allow_demo_plan_switching از دیتابیس (با fallback به Settings)."""
    settings = get_settings()
    if settings.environment == "production":
        return False
    if session is not None:
        try:
            row = session.get(PlatformSettingORM, "allow_demo_plan_switching")
        except Exception:
            row = None
        if row is not None and isinstance(row.value, dict) and "enabled" in row.value:
            return bool(row.value["enabled"])
    return bool(settings.allow_demo_plan_switching)


@router.get("/me", response_model=SubscriptionStatusResponse)
def get_my_subscription(
    session: DbSession,
    current_teacher: TeacherOrLegacyDep,
    user_repository: UserRepositoryDep,
) -> SubscriptionStatusResponse:
    month_key = current_usage_month()
    if current_teacher is None:
        return SubscriptionStatusResponse(
            plan="free",
            plan_label=PLAN_LABEL_FA["free"],
            is_unrestricted=False,
            expires_at=None,
            usage_month=month_key,
            ai_questions_used=0,
            limits=get_plan_limits("free", session),
        )

    fresh = user_repository.get_by_id(current_teacher.id) or current_teacher
    plan, unrestricted = get_effective_plan_for_user(fresh)
    used = user_repository.get_ai_usage_for_month(fresh.id, month_key)
    return SubscriptionStatusResponse(
        plan=plan,
        plan_label=PLAN_LABEL_FA[plan],  # type: ignore[index]
        is_unrestricted=unrestricted,
        expires_at=fresh.plan_expires_at,
        usage_month=month_key,
        ai_questions_used=used,
        limits=get_plan_limits(plan, session),
    )


def ensure_class_limit(current_teacher, existing_count: int, session=None) -> None:
    if current_teacher is None:
        return
    plan, unrestricted = get_effective_plan_for_user(current_teacher)
    if unrestricted:
        return
    limit = get_plan_limits(plan, session).max_classes
    if limit is not None and existing_count >= limit:
        raise HTTPException(
            status_code=403,
            detail=f"سقف تعداد کلاس‌های پلن «{PLAN_LABEL_FA[plan]}» ({limit} کلاس) تکمیل شده است.",
        )


def ensure_student_limit(current_teacher, existing_count: int, session=None) -> None:
    if current_teacher is None:
        return
    plan, unrestricted = get_effective_plan_for_user(current_teacher)
    if unrestricted:
        return
    limit = get_plan_limits(plan, session).max_students
    if limit is not None and existing_count >= limit:
        raise HTTPException(
            status_code=403,
            detail=f"سقف تعداد دانش‌آموزان پلن «{PLAN_LABEL_FA[plan]}» ({limit} دانش‌آموز) تکمیل شده است.",
        )


def ensure_active_exam_limit(current_teacher, existing_count: int, session=None) -> None:
    if current_teacher is None:
        return
    plan, unrestricted = get_effective_plan_for_user(current_teacher)
    if unrestricted:
        return
    limit = get_plan_limits(plan, session).max_active_exams
    if limit is not None and existing_count >= limit:
        raise HTTPException(
            status_code=403,
            detail=f"سقف تعداد آزمون‌های فعال پلن «{PLAN_LABEL_FA[plan]}» ({limit} آزمون) تکمیل شده است.",
        )


@router.post("/select-plan", response_model=SubscriptionStatusResponse)
def select_subscription_plan(
    request: SubscriptionSelectRequest,
    session: DbSession,
    current_teacher: TeacherOrLegacyDep,
    user_repository: UserRepositoryDep,
) -> SubscriptionStatusResponse:
    if current_teacher is None:
        raise HTTPException(status_code=401, detail="برای تغییر پلن باید وارد حساب معلم شوید.")

    settings = get_settings()
    if not is_demo_plan_switching_enabled(session) and not is_unrestricted_user(
        current_teacher.username, settings
    ):
        raise HTTPException(
            status_code=403,
            detail="تغییر مستقیم پلن در حال حاضر غیرفعال است؛ لطفاً با مدیریت تماس بگیرید.",
        )

    now = datetime.now(timezone.utc)
    expires_at: datetime | None = None
    if request.plan != "free":
        days = 365 if request.billing_cycle == "yearly" else 30
        expires_at = now + timedelta(days=days)

    updated = user_repository.update_plan(
        user_id=current_teacher.id,
        plan=request.plan,
        expires_at=expires_at,
    )
    if not updated:
        raise HTTPException(status_code=404, detail="حساب کاربری یافت نشد.")

    plan, unrestricted = get_effective_plan_for_user(updated)
    month_key = current_usage_month()
    used = user_repository.get_ai_usage_for_month(updated.id, month_key)
    return SubscriptionStatusResponse(
        plan=plan,
        plan_label=PLAN_LABEL_FA[plan],  # type: ignore[index]
        is_unrestricted=unrestricted,
        expires_at=updated.plan_expires_at,
        usage_month=month_key,
        ai_questions_used=used,
        limits=get_plan_limits(plan, session),
    )
