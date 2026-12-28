# * ==============================================================================
# *                          Router: Auth & Profiles
# * ==============================================================================

from fastapi import APIRouter, HTTPException, Query, Request

from app.dependencies import CurrentUserDep, DbSession, UserRepositoryDep
from infrastructure.database.models import PlatformSettingORM
from app.schemas import (
    AuthTokenResponse,
    ChangePasswordRequest,
    LoginRequest,
    ProfileUpdateRequest,
    RegisterRequest,
)
from config.settings import get_settings
from domain.models.user import UserProfile, UserRole
from infrastructure.repositories.sql_user_repository import DuplicateUsernameError
from security.auth import create_access_token
from security.rate_limit import auth_rate_limiter

router = APIRouter(tags=["auth"])


def _enforce_rate_limit(http_request: Request, action: str, identifier: str = "") -> None:
    settings = get_settings()
    client_host = http_request.client.host if http_request.client else "unknown"
    key = f"{action}:{client_host}:{identifier.strip().lower()}"
    allowed, retry_after = auth_rate_limiter.check_and_record(
        key=key,
        max_attempts=settings.auth_rate_limit_max_attempts,
        window_seconds=settings.auth_rate_limit_window_seconds,
    )
    if not allowed:
        raise HTTPException(
            status_code=429,
            detail="تعداد تلاش‌ها بیش از حد مجاز است. لطفاً کمی بعد دوباره امتحان کنید.",
            headers={"Retry-After": str(retry_after)},
        )


@router.post("/auth/register", response_model=AuthTokenResponse, status_code=201)
def register(
    request: RegisterRequest,
    http_request: Request,
    session: DbSession,
    user_repository: UserRepositoryDep,
) -> AuthTokenResponse:
    _enforce_rate_limit(http_request, "register")
    reg_setting = session.get(PlatformSettingORM, "registration_enabled")
    if reg_setting and isinstance(reg_setting.value, dict) and reg_setting.value.get("enabled") is False:
        raise HTTPException(status_code=403, detail="ثبت‌نام جدید در حال حاضر توسط مدیریت غیرفعال است.")
    try:
        user = user_repository.create_user(
            username=request.username,
            full_name=request.full_name,
            role=request.role,
            password=request.password,
            bio=request.bio,
        )
    except (DuplicateUsernameError, ValueError) as error:
        raise HTTPException(status_code=400, detail=str(error))

    if user.role == UserRole.TEACHER:
        user_repository.claim_legacy_teacher_records(user.id)

    token = create_access_token(
        user_id=user.id, role=user.role.value, token_version=user.token_version
    )
    return AuthTokenResponse(access_token=token, user=user)


@router.post("/auth/login", response_model=AuthTokenResponse)
def login(
    request: LoginRequest,
    http_request: Request,
    user_repository: UserRepositoryDep,
) -> AuthTokenResponse:
    _enforce_rate_limit(http_request, "login", request.identifier)
    user = user_repository.verify_credentials(request.identifier, request.password)
    if not user:
        raise HTTPException(
            status_code=401, detail="نام کاربری/کد یا رمز عبور نادرست است."
        )
    if user.is_suspended:
        raise HTTPException(
            status_code=403, detail="حساب کاربری شما موقتاً مسدود شده است. با پشتیبانی تماس بگیرید."
        )
    if user.role == UserRole.TEACHER:
        user_repository.claim_legacy_teacher_records(user.id)
    token = create_access_token(
        user_id=user.id, role=user.role.value, token_version=user.token_version
    )
    return AuthTokenResponse(access_token=token, user=user)


@router.post("/auth/logout", status_code=204)
def logout(
    current_user: CurrentUserDep,
    user_repository: UserRepositoryDep,
) -> None:
    user_repository.bump_token_version(current_user.id)


@router.post("/auth/change-password", response_model=AuthTokenResponse)
def change_password(
    request: ChangePasswordRequest,
    http_request: Request,
    current_user: CurrentUserDep,
    user_repository: UserRepositoryDep,
) -> AuthTokenResponse:
    _enforce_rate_limit(http_request, "change_password", current_user.id)
    updated = user_repository.change_password(
        user_id=current_user.id,
        current_password=request.current_password,
        new_password=request.new_password,
    )
    if not updated:
        raise HTTPException(status_code=400, detail="رمز عبور فعلی نادرست است.")
    token = create_access_token(
        user_id=updated.id, role=updated.role.value, token_version=updated.token_version
    )
    return AuthTokenResponse(access_token=token, user=updated)


@router.get("/auth/me", response_model=UserProfile)
def get_me(current_user: CurrentUserDep) -> UserProfile:
    return current_user


@router.patch("/auth/me", response_model=UserProfile)
def update_me(
    request: ProfileUpdateRequest,
    current_user: CurrentUserDep,
    user_repository: UserRepositoryDep,
) -> UserProfile:
    updated = user_repository.update_profile(
        current_user.id, full_name=request.full_name, bio=request.bio
    )
    if not updated:
        raise HTTPException(status_code=404, detail="کاربر یافت نشد.")
    return updated


@router.get("/users/search", response_model=list[UserProfile])
def search_users(
    current_user: CurrentUserDep,
    user_repository: UserRepositoryDep,
    q: str = Query(default=""),
    role: UserRole | None = Query(default=None),
) -> list[UserProfile]:
    # ? اگر دانش‌آموز جست‌وجو می‌کند و نقشی مشخص نکرده، معلم‌ها را نشان می‌دهیم
    effective_role = role
    if current_user.role == UserRole.STUDENT and effective_role is None:
        effective_role = UserRole.TEACHER
    results = user_repository.search_users(query=q, role=effective_role)
    return [u for u in results if u.id != current_user.id]
