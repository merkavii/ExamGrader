# * ==============================================================================
# *                              FastAPI App
# * ==============================================================================

from contextlib import asynccontextmanager
import os

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
import pytesseract
import requests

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
from infrastructure.database.session import init_db
from security.auth import validate_production_security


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
