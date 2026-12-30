# * ==============================================================================
# *                              FastAPI App
# * ==============================================================================

from contextlib import asynccontextmanager
import os

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
import pytesseract
import requests

from app.dependencies import DbSession, get_db_session
from app.routers import (
    admin,
    ai_assistant,
    analytics,
    auth,
    classes,
    connections,
    exams,
    grading,
    objections,
    question_bank,
    review,
    sheets,
    student_portal,
    students,
    subscription,
)
from config.settings import get_settings
from infrastructure.database.models import PlatformSettingORM, UserORM
from infrastructure.database.session import SessionLocal, init_db
from security.auth import decode_access_token, validate_production_security


@asynccontextmanager
async def lifespan(_: FastAPI):
    validate_production_security(get_settings())
    init_db()
    yield


app = FastAPI(title="Exam Grader API", version="0.2.0", lifespan=lifespan)

settings = get_settings()
app.add_middleware(GZipMiddleware, minimum_size=1024)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_allowed_origins,
    allow_credentials="*" not in settings.cors_allowed_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)


_MAINTENANCE_EXEMPT_PREFIXES = (
    "/admin",
    "/health",
    "/platform/status",
    "/auth/login",
    "/subscription/plans",
    "/docs",
    "/redoc",
    "/openapi.json",
)


def _open_request_session():
    override = app.dependency_overrides.get(get_db_session)
    if override is not None:
        gen = override()
        return gen, next(gen)
    db = SessionLocal()
    return None, db


def _close_request_session(gen, db) -> None:
    if gen is not None:
        try:
            next(gen)
        except StopIteration:
            pass
    else:
        db.close()


def _is_maintenance_enabled(session) -> bool:
    try:
        row = session.get(PlatformSettingORM, "maintenance_mode")
        return bool(row and isinstance(row.value, dict) and row.value.get("enabled") is True)
    except Exception:
        return False


def _caller_is_admin(request: Request, session) -> bool:
    auth_header = request.headers.get("authorization", "")
    if not auth_header.lower().startswith("bearer "):
        return False
    payload = decode_access_token(auth_header.split(" ", 1)[1].strip())
    if not payload or "sub" not in payload:
        return False
    try:
        user = session.get(UserORM, payload["sub"])
        if not user or user.is_suspended:
            return False
        if int(payload.get("tv", 0)) != int(user.token_version or 0):
            return False
        return user.admin_role in ("admin", "super_admin")
    except Exception:
        return False


@app.middleware("http")
async def enforce_maintenance_mode(request: Request, call_next):
    path = request.url.path
    if request.method != "OPTIONS" and not path.startswith(_MAINTENANCE_EXEMPT_PREFIXES):
        gen, db = _open_request_session()
        try:
            if _is_maintenance_enabled(db) and not _caller_is_admin(request, db):
                return JSONResponse(
                    status_code=503,
                    content={
                        "detail": "سامانه موقتاً در حالت تعمیرات و به‌روزرسانی است. لطفاً کمی بعد دوباره تلاش کنید.",
                        "maintenance_mode": True,
                    },
                )
        finally:
            _close_request_session(gen, db)
    return await call_next(request)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault(
        "Permissions-Policy", "camera=(), microphone=(), geolocation=()"
    )
    # ? برای API و صفحات Swagger از یک CSP ایمن و سازگار استفاده می‌کنیم
    if request.url.path in ("/docs", "/redoc"):
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self' https://cdn.jsdelivr.net 'unsafe-inline'; img-src 'self' data: https://fastapi.tiangolo.com; frame-ancestors 'none'",
        )
    else:
        response.headers.setdefault(
            "Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'"
        )
    if settings.environment == "production":
        response.headers.setdefault(
            "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
        )
    return response

app.include_router(auth.router)
app.include_router(admin.router)
app.include_router(connections.router)
app.include_router(student_portal.router)
app.include_router(classes.router)
app.include_router(exams.router)
app.include_router(students.router)
app.include_router(sheets.router)
app.include_router(sheets.sheet_status_router)
app.include_router(sheets.qr_router)
app.include_router(grading.router)
app.include_router(review.router)
app.include_router(analytics.router)
app.include_router(ai_assistant.router)
app.include_router(subscription.router)
app.include_router(question_bank.router)
app.include_router(objections.router)


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/platform/status")
def platform_status(session: DbSession) -> dict:
    """وضعیت عمومی سامانه برای نمایش بنر اطلاع‌رسانی و حالت تعمیرات."""
    def _get(key: str, default: dict) -> dict:
        row = session.get(PlatformSettingORM, key)
        return row.value if row and isinstance(row.value, dict) else default

    maint = _get("maintenance_mode", {"enabled": False})
    reg = _get("registration_enabled", {"enabled": True})
    demo = _get(
        "allow_demo_plan_switching",
        {"enabled": get_settings().allow_demo_plan_switching},
    )
    banner = _get("announcement_banner", {"enabled": False, "text": ""})
    return {
        "maintenance_mode": bool(maint.get("enabled", False)),
        "registration_enabled": bool(reg.get("enabled", True)),
        "allow_demo_plan_switching": (
            False
            if get_settings().environment == "production"
            else bool(demo.get("enabled", True))
        ),
        "announcement_banner": {
            "enabled": bool(banner.get("enabled", False)),
            "text": str(banner.get("text") or "").strip(),
        },
    }


@app.get("/health/services")
def services_health() -> dict:
    settings = get_settings()

    if settings.tesseract_cmd and os.path.exists(settings.tesseract_cmd):
        pytesseract.pytesseract.tesseract_cmd = settings.tesseract_cmd
    try:
        tess_version = str(pytesseract.get_tesseract_version())
        tess_langs = pytesseract.get_languages(config="")
        tesseract_status = {
            "available": True,
            "version": tess_version,
            "languages": tess_langs,
            "configured_language": settings.ocr_language,
        }
    except Exception as error:
        tesseract_status = {"available": False, "error": str(error)}

    ollama_status: dict = {
        "available": False,
        "base_url": settings.ollama_base_url,
        "configured_model": settings.ollama_model,
        "models": [],
    }
    try:
        resp = requests.get(f"{settings.ollama_base_url.rstrip('/')}/api/tags", timeout=3)
        resp.raise_for_status()
        models = [m.get("name") for m in resp.json().get("models", []) if m.get("name")]
        ollama_status["available"] = True
        ollama_status["models"] = models
        ollama_status["model_ready"] = any(
            m == settings.ollama_model or m.startswith(f"{settings.ollama_model}:")
            for m in models
        )
    except Exception as error:
        ollama_status["error"] = str(error)

    return {
        "ocr_provider": settings.ocr_provider,
        "tesseract": tesseract_status,
        "ollama": ollama_status,
    }
