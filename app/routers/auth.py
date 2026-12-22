# * ==============================================================================
# *                          Router: Auth & Profiles
# * ==============================================================================

from fastapi import APIRouter, HTTPException, Query

from app.dependencies import CurrentUserDep, UserRepositoryDep
from app.schemas import (
    AuthTokenResponse,
    LoginRequest,
    ProfileUpdateRequest,
    RegisterRequest,
)
from domain.models.user import UserProfile, UserRole
from infrastructure.repositories.sql_user_repository import DuplicateUsernameError
from security.auth import create_access_token

router = APIRouter(tags=["auth"])


@router.post("/auth/register", response_model=AuthTokenResponse, status_code=201)
def register(
    request: RegisterRequest, user_repository: UserRepositoryDep
) -> AuthTokenResponse:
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

    token = create_access_token(user_id=user.id, role=user.role.value)
    return AuthTokenResponse(access_token=token, user=user)


@router.post("/auth/login", response_model=AuthTokenResponse)
def login(
    request: LoginRequest, user_repository: UserRepositoryDep
) -> AuthTokenResponse:
    user = user_repository.verify_credentials(request.identifier, request.password)
    if not user:
        raise HTTPException(
            status_code=401, detail="نام کاربری/کد یا رمز عبور نادرست است."
        )
    if user.role == UserRole.TEACHER:
        user_repository.claim_legacy_teacher_records(user.id)
    token = create_access_token(user_id=user.id, role=user.role.value)
    return AuthTokenResponse(access_token=token, user=user)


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
