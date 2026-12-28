# * ==============================================================================
# *           Router: Dedicated Admin & Super Admin Security Console
# * ==============================================================================
# ? تمام اندپوینت‌های این روتر به یک توکن مستقل با scope="admin_console" نیاز
# ? دارند که فقط از POST /admin/auth/login و با احراز مجدد رمز عبور صادر می‌شود.
# ? هر عملیات مدیریتی به‌صورت تغییرناپذیر در جدول admin_audit_logs ثبت می‌شود.

from datetime import datetime, timedelta, timezone
import uuid

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select

from app.dependencies import AdminConsoleDep, DbSession, SuperAdminDep, UserRepositoryDep
from domain.models.enums import GradingStatus
from domain.models.user import UserProfile
from infrastructure.database.mappers import user_from_orm
from infrastructure.database.models import (
    AdminAuditLogORM,
    ConnectionORM,
    ExamAttemptORM,
    ExamORM,
    GradeResultORM,
    PlatformSettingORM,
    SchoolClassORM,
    SubscriptionPlanORM,
    UserORM,
)
from security.auth import create_access_token, hash_password
from security.rate_limit import auth_rate_limiter

router = APIRouter(prefix="/admin", tags=["admin"])


# * ----------------------- Admin Schemas -----------------------


class AdminLoginRequest(BaseModel):
    identifier: str = Field(min_length=1)
    password: str = Field(min_length=1)


class AdminTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    admin_role: str
    expires_in_minutes: int = 480
    user: UserProfile


class AdminOverviewResponse(BaseModel):
    total_users: int
    teachers_count: int
    students_count: int
    admins_count: int
    super_admins_count: int
    suspended_count: int
    exams_count: int
    classes_count: int
    graded_results_count: int
    needs_review_count: int
    plans_summary: list[dict]


class AdminUserDetailResponse(BaseModel):
    user: UserProfile
    exams_owned: int
    classes_owned: int
    connections_count: int
    attempts_count: int


class ImpersonateRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=300)


class ImpersonateResponse(BaseModel):
    access_token: str
    expires_in_minutes: int = 30
    target_user: UserProfile
    impersonated_by: str


class SuspendUserRequest(BaseModel):
    is_suspended: bool
    reason: str = Field(min_length=3, max_length=300)


class UpdateUserPlanRequest(BaseModel):
    plan: str = Field(pattern="^(free|pro|school)$")
    days: int | None = Field(default=30, ge=1, le=3650)
    reason: str = Field(default="تغییر دستی توسط سوپرادمین", max_length=300)


class UpdateAdminRoleRequest(BaseModel):
    admin_role: str | None = Field(default=None, pattern="^(admin|super_admin)$")
    reason: str = Field(min_length=3, max_length=300)


class AdminResetPasswordRequest(BaseModel):
    new_password: str = Field(min_length=6, max_length=128)
    reason: str = Field(min_length=3, max_length=300)


class PlanUpdateRequest(BaseModel):
    label_fa: str | None = Field(default=None, min_length=1, max_length=80)
    subtitle_fa: str | None = Field(default=None, max_length=250)
    monthly_price_toman: int | None = Field(default=None, ge=0)
    yearly_price_toman: int | None = Field(default=None, ge=0)
    max_classes: int | None = None
    clear_max_classes: bool = False
    max_students: int | None = None
    clear_max_students: bool = False
    max_active_exams: int | None = None
    clear_max_active_exams: bool = False
    monthly_ai_questions: int | None = None
    clear_monthly_ai_questions: bool = False
    is_featured: bool | None = None


class PlanResponse(BaseModel):
    id: str
    label_fa: str
    subtitle_fa: str
    monthly_price_toman: int
    yearly_price_toman: int
    max_classes: int | None
    max_students: int | None
    max_active_exams: int | None
    monthly_ai_questions: int | None
    is_featured: bool
    updated_at: datetime | None = None
    updated_by: str | None = None


class PlatformSettingResponse(BaseModel):
    key: str
    value: dict
    description: str
    updated_at: datetime | None = None
    updated_by: str | None = None


class PlatformSettingUpdateRequest(BaseModel):
    value: dict


class AuditLogResponse(BaseModel):
    id: str
    actor_id: str
    actor_username: str
    actor_role: str
    action: str
    target_type: str
    target_id: str | None = None
    reason: str | None = None
    details: dict | None = None
    ip_address: str | None = None
    created_at: datetime


# * ----------------------- Audit Helper -----------------------


def _client_ip(request: Request | None) -> str | None:
    if request is None or request.client is None:
        return None
    return request.client.host


def _write_audit(
    session,
    *,
    actor: UserProfile,
    action: str,
    target_type: str,
    target_id: str | None = None,
    reason: str | None = None,
    details: dict | None = None,
    request: Request | None = None,
) -> None:
    entry = AdminAuditLogORM(
        id=str(uuid.uuid4()),
        actor_id=actor.id,
        actor_username=actor.username,
        actor_role=actor.admin_role or "admin",
        action=action,
        target_type=target_type,
        target_id=target_id,
        reason=(reason or "").strip()[:300] or None,
        details=details,
        ip_address=_client_ip(request),
        created_at=datetime.now(timezone.utc),
    )
    session.add(entry)
    session.commit()


def _plan_to_response(p: SubscriptionPlanORM) -> PlanResponse:
    return PlanResponse(
        id=p.id,
        label_fa=p.label_fa,
        subtitle_fa=p.subtitle_fa,
        monthly_price_toman=p.monthly_price_toman,
        yearly_price_toman=p.yearly_price_toman,
        max_classes=p.max_classes,
        max_students=p.max_students,
        max_active_exams=p.max_active_exams,
        monthly_ai_questions=p.monthly_ai_questions,
        is_featured=bool(p.is_featured),
        updated_at=p.updated_at,
        updated_by=p.updated_by,
    )


# * ----------------------- Admin Auth -----------------------


@router.post("/auth/login", response_model=AdminTokenResponse)
def admin_login(
    request: AdminLoginRequest,
    http_request: Request,
    session: DbSession,
    user_repository: UserRepositoryDep,
) -> AdminTokenResponse:
    ip = _client_ip(http_request) or "unknown"
    allowed, retry_after = auth_rate_limiter.check_and_record(
        key=f"admin_login:{ip}:{request.identifier.strip().lower()}",
        max_attempts=5,
        window_seconds=300,
    )
    if not allowed:
        raise HTTPException(
            status_code=429,
            detail="تلاش‌های ورود به پنل مدیریت بیش از حد مجاز است؛ ۵ دقیقه صبر کنید.",
            headers={"Retry-After": str(retry_after)},
        )

    user = user_repository.verify_credentials(request.identifier, request.password)
    if not user:
        raise HTTPException(status_code=401, detail="نام کاربری یا رمز عبور نادرست است.")
    if user.is_suspended:
        raise HTTPException(status_code=403, detail="این حساب کاربری مسدود شده است.")
    if user.admin_role not in ("admin", "super_admin"):
        raise HTTPException(status_code=403, detail="این حساب مجوز دسترسی به پنل مدیریت را ندارد.")

    token = create_access_token(
        user_id=user.id,
        role=user.role.value,
        token_version=user.token_version,
        scope="admin_console",
        expires_minutes=480,
    )
    _write_audit(
        session,
        actor=user,
        action="admin.login",
        target_type="user",
        target_id=user.id,
        request=http_request,
    )
    return AdminTokenResponse(
        access_token=token,
        admin_role=user.admin_role,
        expires_in_minutes=480,
        user=user,
    )


@router.get("/auth/me", response_model=UserProfile)
def admin_me(current_admin: AdminConsoleDep) -> UserProfile:
    return current_admin


# * ----------------------- Overview -----------------------


@router.get("/overview", response_model=AdminOverviewResponse)
def admin_overview(session: DbSession, current_admin: AdminConsoleDep) -> AdminOverviewResponse:
    _ = current_admin
    total_users = int(session.scalar(select(func.count(UserORM.id))) or 0)
    teachers_count = int(
        session.scalar(select(func.count(UserORM.id)).where(UserORM.role == "teacher")) or 0
    )
    students_count = int(
        session.scalar(select(func.count(UserORM.id)).where(UserORM.role == "student")) or 0
    )
    admins_count = int(
        session.scalar(select(func.count(UserORM.id)).where(UserORM.admin_role == "admin")) or 0
    )
    super_admins_count = int(
        session.scalar(select(func.count(UserORM.id)).where(UserORM.admin_role == "super_admin")) or 0
    )
    suspended_count = int(
        session.scalar(select(func.count(UserORM.id)).where(UserORM.is_suspended.is_(True))) or 0
    )
    exams_count = int(
        session.scalar(select(func.count(ExamORM.id)).where(ExamORM.is_deleted.is_(False))) or 0
    )
    classes_count = int(session.scalar(select(func.count(SchoolClassORM.id))) or 0)
    graded_results_count = int(session.scalar(select(func.count(GradeResultORM.id))) or 0)
    needs_review_count = int(
        session.scalar(
            select(func.count(GradeResultORM.id)).where(
                GradeResultORM.status == GradingStatus.NEEDS_REVIEW.value
            )
        )
        or 0
    )

    plans = session.scalars(select(SubscriptionPlanORM)).all()
    plans_summary = [
        {
            "id": p.id,
            "label_fa": p.label_fa,
            "monthly_price_toman": p.monthly_price_toman,
            "users_count": int(
                session.scalar(
                    select(func.count(UserORM.id)).where(
                        UserORM.role == "teacher", UserORM.plan == p.id
                    )
                )
                or 0
            ),
        }
        for p in plans
    ]

    return AdminOverviewResponse(
        total_users=total_users,
        teachers_count=teachers_count,
        students_count=students_count,
        admins_count=admins_count,
        super_admins_count=super_admins_count,
        suspended_count=suspended_count,
        exams_count=exams_count,
        classes_count=classes_count,
        graded_results_count=graded_results_count,
        needs_review_count=needs_review_count,
        plans_summary=plans_summary,
    )


# * ----------------------- Users & Support Actions -----------------------


@router.get("/users", response_model=list[UserProfile])
def list_users(
    session: DbSession,
    current_admin: AdminConsoleDep,
    q: str = Query(default=""),
    role: str | None = Query(default=None),
    admin_role: str | None = Query(default=None),
    plan: str | None = Query(default=None),
    suspended: bool | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> list[UserProfile]:
    _ = current_admin
    stmt = select(UserORM)
    if q.strip():
        pat = f"%{q.strip().lstrip('@').lower()}%"
        stmt = stmt.where(
            or_(
                UserORM.username.ilike(pat),
                UserORM.full_name.ilike(pat),
                UserORM.user_code.ilike(pat),
            )
        )
    if role in ("teacher", "student"):
        stmt = stmt.where(UserORM.role == role)
    if admin_role in ("admin", "super_admin"):
        stmt = stmt.where(UserORM.admin_role == admin_role)
    if plan in ("free", "pro", "school"):
        stmt = stmt.where(UserORM.plan == plan)
    if suspended is not None:
        stmt = stmt.where(UserORM.is_suspended.is_(suspended))
    rows = session.scalars(stmt.order_by(UserORM.created_at.desc()).offset(offset).limit(limit)).all()
    return [user_from_orm(u) for u in rows]


@router.get("/users/{user_id}", response_model=AdminUserDetailResponse)
def get_user_detail(
    user_id: str,
    session: DbSession,
    current_admin: AdminConsoleDep,
) -> AdminUserDetailResponse:
    _ = current_admin
    orm_user = session.get(UserORM, user_id)
    if not orm_user:
        raise HTTPException(status_code=404, detail="کاربر یافت نشد.")

    exams_owned = int(
        session.scalar(
            select(func.count(ExamORM.id)).where(
                ExamORM.owner_teacher_id == user_id, ExamORM.is_deleted.is_(False)
            )
        )
        or 0
    )
    classes_owned = int(
        session.scalar(
            select(func.count(SchoolClassORM.id)).where(SchoolClassORM.owner_teacher_id == user_id)
        )
        or 0
    )
    connections_count = int(
        session.scalar(
            select(func.count(ConnectionORM.id)).where(
                or_(ConnectionORM.teacher_id == user_id, ConnectionORM.student_id == user_id)
            )
        )
        or 0
    )
    attempts_count = int(
        session.scalar(
            select(func.count(ExamAttemptORM.id)).where(ExamAttemptORM.student_id == user_id)
        )
        or 0
    )
    return AdminUserDetailResponse(
        user=user_from_orm(orm_user),
        exams_owned=exams_owned,
        classes_owned=classes_owned,
        connections_count=connections_count,
        attempts_count=attempts_count,
    )


@router.post("/users/{user_id}/impersonate", response_model=ImpersonateResponse)
def impersonate_user(
    user_id: str,
    body: ImpersonateRequest,
    http_request: Request,
    session: DbSession,
    current_admin: AdminConsoleDep,
) -> ImpersonateResponse:
    target = session.get(UserORM, user_id)
    if not target:
        raise HTTPException(status_code=404, detail="کاربر یافت نشد.")
    if target.id == current_admin.id:
        raise HTTPException(status_code=400, detail="نمی‌توانید وارد حساب خودتان شوید.")
    if target.admin_role == "super_admin":
        raise HTTPException(status_code=403, detail="ورود به حساب سوپرادمین مجاز نیست.")
    if target.admin_role == "admin" and current_admin.admin_role != "super_admin":
        raise HTTPException(status_code=403, detail="فقط سوپرادمین می‌تواند به حساب ادمین دیگر وارد شود.")

    token = create_access_token(
        user_id=target.id,
        role=target.role,
        token_version=int(target.token_version or 0),
        scope="app",
        impersonated_by=current_admin.username,
        expires_minutes=30,
    )
    _write_audit(
        session,
        actor=current_admin,
        action="user.impersonate",
        target_type="user",
        target_id=target.id,
        reason=body.reason,
        details={"target_username": target.username, "target_role": target.role},
        request=http_request,
    )
    profile = user_from_orm(target).model_copy(update={"impersonated_by": current_admin.username})
    return ImpersonateResponse(
        access_token=token,
        expires_in_minutes=30,
        target_user=profile,
        impersonated_by=current_admin.username,
    )


@router.post("/users/{user_id}/revoke-sessions", status_code=204)
def revoke_user_sessions(
    user_id: str,
    http_request: Request,
    session: DbSession,
    current_admin: AdminConsoleDep,
) -> None:
    target = session.get(UserORM, user_id)
    if not target:
        raise HTTPException(status_code=404, detail="کاربر یافت نشد.")
    if target.admin_role == "super_admin" and current_admin.admin_role != "super_admin":
        raise HTTPException(status_code=403, detail="دسترسی مجاز نیست.")
    target.token_version = int(target.token_version or 0) + 1
    session.commit()
    _write_audit(
        session,
        actor=current_admin,
        action="user.revoke_sessions",
        target_type="user",
        target_id=target.id,
        details={"target_username": target.username},
        request=http_request,
    )


@router.patch("/users/{user_id}/status", response_model=UserProfile)
def update_user_status(
    user_id: str,
    body: SuspendUserRequest,
    http_request: Request,
    session: DbSession,
    current_admin: AdminConsoleDep,
) -> UserProfile:
    target = session.get(UserORM, user_id)
    if not target:
        raise HTTPException(status_code=404, detail="کاربر یافت نشد.")
    if target.id == current_admin.id:
        raise HTTPException(status_code=400, detail="نمی‌توانید حساب خودتان را مسدود کنید.")
    if target.admin_role == "super_admin":
        raise HTTPException(status_code=403, detail="مسدودسازی سوپرادمین مجاز نیست.")
    if target.admin_role == "admin" and current_admin.admin_role != "super_admin":
        raise HTTPException(status_code=403, detail="فقط سوپرادمین می‌تواند ادمین را مسدود کند.")

    target.is_suspended = body.is_suspended
    if body.is_suspended:
        target.token_version = int(target.token_version or 0) + 1
    session.commit()
    _write_audit(
        session,
        actor=current_admin,
        action="user.suspend" if body.is_suspended else "user.unsuspend",
        target_type="user",
        target_id=target.id,
        reason=body.reason,
        details={"target_username": target.username},
        request=http_request,
    )
    return user_from_orm(target)


# * ----------------------- Super Admin Controls -----------------------


@router.patch("/users/{user_id}/plan", response_model=UserProfile)
def update_user_plan_admin(
    user_id: str,
    body: UpdateUserPlanRequest,
    http_request: Request,
    session: DbSession,
    current_super: SuperAdminDep,
) -> UserProfile:
    target = session.get(UserORM, user_id)
    if not target:
        raise HTTPException(status_code=404, detail="کاربر یافت نشد.")
    old_plan = target.plan
    target.plan = body.plan
    target.plan_expires_at = (
        None if body.plan == "free" else datetime.now(timezone.utc) + timedelta(days=body.days or 30)
    )
    session.commit()
    _write_audit(
        session,
        actor=current_super,
        action="user.update_plan",
        target_type="user",
        target_id=target.id,
        reason=body.reason,
        details={"target_username": target.username, "old_plan": old_plan, "new_plan": body.plan, "days": body.days},
        request=http_request,
    )
    return user_from_orm(target)


@router.patch("/users/{user_id}/admin-role", response_model=UserProfile)
def update_user_admin_role(
    user_id: str,
    body: UpdateAdminRoleRequest,
    http_request: Request,
    session: DbSession,
    current_super: SuperAdminDep,
) -> UserProfile:
    target = session.get(UserORM, user_id)
    if not target:
        raise HTTPException(status_code=404, detail="کاربر یافت نشد.")
    if target.id == current_super.id and body.admin_role != "super_admin":
        raise HTTPException(status_code=400, detail="نمی‌توانید سطح سوپرادمین خودتان را بردارید.")

    old_role = target.admin_role
    target.admin_role = body.admin_role
    target.token_version = int(target.token_version or 0) + 1
    session.commit()
    _write_audit(
        session,
        actor=current_super,
        action="user.update_admin_role",
        target_type="user",
        target_id=target.id,
        reason=body.reason,
        details={"target_username": target.username, "old_admin_role": old_role, "new_admin_role": body.admin_role},
        request=http_request,
    )
    return user_from_orm(target)


@router.post("/users/{user_id}/reset-password", status_code=204)
def admin_reset_password(
    user_id: str,
    body: AdminResetPasswordRequest,
    http_request: Request,
    session: DbSession,
    current_super: SuperAdminDep,
) -> None:
    target = session.get(UserORM, user_id)
    if not target:
        raise HTTPException(status_code=404, detail="کاربر یافت نشد.")
    target.password_hash = hash_password(body.new_password)
    target.token_version = int(target.token_version or 0) + 1
    session.commit()
    _write_audit(
        session,
        actor=current_super,
        action="user.reset_password",
        target_type="user",
        target_id=target.id,
        reason=body.reason,
        details={"target_username": target.username},
        request=http_request,
    )


# * ----------------------- Plans & Pricing -----------------------


@router.get("/plans", response_model=list[PlanResponse])
def admin_list_plans(session: DbSession, current_admin: AdminConsoleDep) -> list[PlanResponse]:
    _ = current_admin
    order = {"free": 0, "pro": 1, "school": 2}
    rows = sorted(
        session.scalars(select(SubscriptionPlanORM)).all(),
        key=lambda p: order.get(p.id, 99),
    )
    return [_plan_to_response(p) for p in rows]


@router.patch("/plans/{plan_id}", response_model=PlanResponse)
def admin_update_plan(
    plan_id: str,
    body: PlanUpdateRequest,
    http_request: Request,
    session: DbSession,
    current_super: SuperAdminDep,
) -> PlanResponse:
    plan = session.get(SubscriptionPlanORM, plan_id)
    if not plan:
        raise HTTPException(status_code=404, detail="پلن یافت نشد.")

    changes: dict[str, object] = {}
    if body.label_fa is not None:
        plan.label_fa = body.label_fa.strip()
        changes["label_fa"] = plan.label_fa
    if body.subtitle_fa is not None:
        plan.subtitle_fa = body.subtitle_fa.strip()
        changes["subtitle_fa"] = plan.subtitle_fa
    if body.monthly_price_toman is not None:
        changes["monthly_price_toman"] = {"old": plan.monthly_price_toman, "new": body.monthly_price_toman}
        plan.monthly_price_toman = body.monthly_price_toman
    if body.yearly_price_toman is not None:
        changes["yearly_price_toman"] = {"old": plan.yearly_price_toman, "new": body.yearly_price_toman}
        plan.yearly_price_toman = body.yearly_price_toman
    if body.clear_max_classes:
        plan.max_classes = None
    elif body.max_classes is not None:
        plan.max_classes = body.max_classes
    if body.clear_max_students:
        plan.max_students = None
    elif body.max_students is not None:
        plan.max_students = body.max_students
    if body.clear_max_active_exams:
        plan.max_active_exams = None
    elif body.max_active_exams is not None:
        plan.max_active_exams = body.max_active_exams
    if body.clear_monthly_ai_questions:
        plan.monthly_ai_questions = None
    elif body.monthly_ai_questions is not None:
        plan.monthly_ai_questions = body.monthly_ai_questions
    if body.is_featured is not None:
        plan.is_featured = body.is_featured

    plan.updated_at = datetime.now(timezone.utc)
    plan.updated_by = current_super.username
    session.commit()

    _write_audit(
        session,
        actor=current_super,
        action="plan.update",
        target_type="subscription_plan",
        target_id=plan_id,
        details=changes,
        request=http_request,
    )
    return _plan_to_response(plan)


# * ----------------------- Platform Settings -----------------------


@router.get("/settings", response_model=list[PlatformSettingResponse])
def admin_list_settings(
    session: DbSession, current_admin: AdminConsoleDep
) -> list[PlatformSettingResponse]:
    _ = current_admin
    rows = session.scalars(select(PlatformSettingORM).order_by(PlatformSettingORM.key)).all()
    return [
        PlatformSettingResponse(
            key=r.key,
            value=r.value,
            description=r.description,
            updated_at=r.updated_at,
            updated_by=r.updated_by,
        )
        for r in rows
    ]


@router.patch("/settings/{key}", response_model=PlatformSettingResponse)
def admin_update_setting(
    key: str,
    body: PlatformSettingUpdateRequest,
    http_request: Request,
    session: DbSession,
    current_super: SuperAdminDep,
) -> PlatformSettingResponse:
    row = session.get(PlatformSettingORM, key)
    if not row:
        raise HTTPException(status_code=404, detail="تنظیم موردنظر یافت نشد.")
    old_val = row.value
    row.value = body.value
    row.updated_at = datetime.now(timezone.utc)
    row.updated_by = current_super.username
    session.commit()
    _write_audit(
        session,
        actor=current_super,
        action="setting.update",
        target_type="platform_setting",
        target_id=key,
        details={"old": old_val, "new": body.value},
        request=http_request,
    )
    return PlatformSettingResponse(
        key=row.key,
        value=row.value,
        description=row.description,
        updated_at=row.updated_at,
        updated_by=row.updated_by,
    )


# * ----------------------- Audit Logs -----------------------


@router.get("/audit-logs", response_model=list[AuditLogResponse])
def admin_list_audit_logs(
    session: DbSession,
    current_admin: AdminConsoleDep,
    action: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=300),
    offset: int = Query(default=0, ge=0),
) -> list[AuditLogResponse]:
    _ = current_admin
    stmt = select(AdminAuditLogORM)
    if action and action.strip():
        stmt = stmt.where(AdminAuditLogORM.action.ilike(f"%{action.strip()}%"))
    rows = session.scalars(
        stmt.order_by(AdminAuditLogORM.created_at.desc()).offset(offset).limit(limit)
    ).all()
    return [
        AuditLogResponse(
            id=r.id,
            actor_id=r.actor_id,
            actor_username=r.actor_username,
            actor_role=r.actor_role,
            action=r.action,
            target_type=r.target_type,
            target_id=r.target_id,
            reason=r.reason,
            details=r.details,
            ip_address=r.ip_address,
            created_at=r.created_at,
        )
        for r in rows
    ]
