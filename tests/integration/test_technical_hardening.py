# * ==============================================================================
# *                    Technical Hardening Tests
# * ==============================================================================

import logging

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from ai.fallback_provider import FallbackLLMClient
from ai.llm_client import LLMClient
from app.main import app
from app.routers import grading as grading_router
from config.settings import Settings, get_settings
from domain.models.rubric import Rubric, RubricCriterion
from grading.graders.essay_grader import EssayGrader
from infrastructure.database.migrations import run_migrations
from infrastructure.database.models import Base
from infrastructure.database.session import get_db_session
from security.auth import validate_production_security
from security.rate_limit import auth_rate_limiter


@pytest.fixture()
def isolated_env(monkeypatch):
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    def _override_db():
        session = TestingSession()
        try:
            yield session
        finally:
            session.close()

    auth_rate_limiter.reset()
    app.dependency_overrides[get_db_session] = _override_db
    monkeypatch.setattr(grading_router, "SessionLocal", TestingSession)
    try:
        yield TestClient(app), engine, TestingSession
    finally:
        app.dependency_overrides.clear()
        auth_rate_limiter.reset()
        engine.dispose()


def _register_teacher(client: TestClient, username: str = "t_harden", password: str = "secret123"):
    resp = client.post(
        "/auth/register",
        json={
            "username": username,
            "full_name": "معلم تست",
            "password": password,
            "role": "teacher",
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["access_token"]


def test_validate_production_security_blocks_insecure_defaults():
    insecure = Settings(environment="production", auth_secret_key="", cors_allowed_origins=["*"])
    with pytest.raises(RuntimeError, match="AUTH_SECRET_KEY"):
        validate_production_security(insecure)

    secure = Settings(
        environment="production",
        auth_secret_key="a-very-strong-production-secret-key",
        cors_allowed_origins=["https://examgrader.ir"],
    )
    validate_production_security(secure)


def test_teacher_endpoints_require_auth_in_production(isolated_env, monkeypatch):
    client, _, _ = isolated_env
    get_settings.cache_clear()
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("AUTH_SECRET_KEY", "a-very-strong-production-secret-key")
    monkeypatch.setenv("CORS_ALLOWED_ORIGINS", '["https://examgrader.ir"]')
    get_settings.cache_clear()
    try:
        assert client.get("/exams").status_code == 401
        assert client.get("/classes").status_code == 401
    finally:
        get_settings.cache_clear()


def test_logout_revokes_token_and_change_password_invalidates_old(isolated_env):
    client, _, _ = isolated_env
    token1 = _register_teacher(client, username="t_revoke", password="oldpassword")
    hdr1 = {"Authorization": f"Bearer {token1}"}

    assert client.get("/auth/me", headers=hdr1).status_code == 200
    assert client.post("/auth/logout", headers=hdr1).status_code == 204
    assert client.get("/auth/me", headers=hdr1).status_code == 401

    login_resp = client.post(
        "/auth/login", json={"identifier": "t_revoke", "password": "oldpassword"}
    )
    assert login_resp.status_code == 200
    token2 = login_resp.json()["access_token"]
    hdr2 = {"Authorization": f"Bearer {token2}"}

    # Wrong current password rejected
    bad = client.post(
        "/auth/change-password",
        headers=hdr2,
        json={"current_password": "wrong", "new_password": "newpassword1"},
    )
    assert bad.status_code == 400

    changed = client.post(
        "/auth/change-password",
        headers=hdr2,
        json={"current_password": "oldpassword", "new_password": "newpassword1"},
    )
    assert changed.status_code == 200
    token3 = changed.json()["access_token"]
    assert client.get("/auth/me", headers=hdr2).status_code == 401
    assert client.get("/auth/me", headers={"Authorization": f"Bearer {token3}"}).status_code == 200


def test_auth_login_rate_limiter_returns_429(isolated_env, monkeypatch):
    client, _, _ = isolated_env
    get_settings.cache_clear()
    monkeypatch.setenv("AUTH_RATE_LIMIT_MAX_ATTEMPTS", "3")
    monkeypatch.setenv("AUTH_RATE_LIMIT_WINDOW_SECONDS", "60")
    get_settings.cache_clear()
    try:
        for _ in range(3):
            resp = client.post(
                "/auth/login", json={"identifier": "nobody", "password": "wrong"}
            )
            assert resp.status_code == 401
        blocked = client.post(
            "/auth/login", json={"identifier": "nobody", "password": "wrong"}
        )
        assert blocked.status_code == 429
    finally:
        get_settings.cache_clear()


def test_free_plan_limits_and_select_plan_prod_guard(isolated_env, monkeypatch):
    client, _, _ = isolated_env
    get_settings.cache_clear()
    monkeypatch.setenv("AUTH_SECRET_KEY", "a-very-strong-production-secret-key")
    monkeypatch.setenv("CORS_ALLOWED_ORIGINS", '["https://examgrader.ir"]')
    get_settings.cache_clear()
    try:
        token = _register_teacher(client, username="t_free_limits")
        hdr = {"Authorization": f"Bearer {token}"}

        # Free plan: max_classes = 2
        assert client.post("/classes", headers=hdr, json={"name": "کلاس ۱"}).status_code == 201
        assert client.post("/classes", headers=hdr, json={"name": "کلاس ۲"}).status_code == 201
        assert client.post("/classes", headers=hdr, json={"name": "کلاس ۳"}).status_code == 403

        # Free plan: max_active_exams = 3
        for i in range(3):
            assert client.post("/exams", headers=hdr, json={"title": f"آزمون {i}"}).status_code == 201
        assert client.post("/exams", headers=hdr, json={"title": "آزمون ۴"}).status_code == 403

        # Production guard on /subscription/select-plan
        monkeypatch.setenv("ENVIRONMENT", "production")
        get_settings.cache_clear()
        resp = client.post(
            "/subscription/select-plan",
            headers=hdr,
            json={"plan": "pro", "billing_cycle": "monthly"},
        )
        assert resp.status_code == 403
    finally:
        get_settings.cache_clear()


def test_fallback_llm_logs_failure_and_tracks_last_provider(caplog):
    class _FailLLM(LLMClient):
        def complete(self, prompt: str) -> str:
            raise TimeoutError("timed out")

    class _OkLLM(LLMClient):
        def complete(self, prompt: str) -> str:
            return '{"ok": true}'

    client = FallbackLLMClient([("fail-p", _FailLLM()), ("ok-p", _OkLLM())])
    with caplog.at_level(logging.INFO, logger="ai.fallback_provider"):
        out = client.complete("secret prompt")
    assert out == '{"ok": true}'
    assert client.last_provider_used == "ok-p"
    assert any("fail-p" in rec.message for rec in caplog.records)
    assert any("ok-p" in rec.message for rec in caplog.records)
    assert not any("secret prompt" in rec.message for rec in caplog.records)


def test_essay_rubric_caps_by_criterion_id_and_normalized_text_and_dedupes():
    rubric = Rubric(
        criteria=[
            RubricCriterion(description="تعریف صحیح الگوریتم", points=2.0),
            RubricCriterion(description="ارائه مثال کاربردی", points=1.0),
        ]
    )
    parsed = {
        "criteria_scores": [
            # Over cap + duplicate criterion_id C1
            {"criterion_id": "C1", "description": "متفاوت", "points_awarded": 5.0},
            {"criterion_id": "C1", "description": "تکراری", "points_awarded": 2.0},
            # Arabic yeh / half-space variant without criterion_id
            {"description": "ارائه مثال كاربردي!", "points_awarded": 4.0},
        ]
    }
    total = EssayGrader._sum_criteria_scores(parsed, max_score=3.0, rubric=rubric)
    assert total == 3.0

    # Also ensure total is capped even below max_score when single criterion exceeds its own cap
    parsed_single = {
        "criteria_scores": [{"criterion_id": "C2", "points_awarded": 2.5}]
    }
    assert EssayGrader._sum_criteria_scores(parsed_single, max_score=3.0, rubric=rubric) == 1.0


def test_migrations_add_token_version_on_legacy_sqlite():
    engine = create_engine("sqlite://")
    with engine.begin() as conn:
        conn.execute(
            text(
                """
                CREATE TABLE users (
                    id VARCHAR PRIMARY KEY,
                    username VARCHAR UNIQUE NOT NULL,
                    user_code VARCHAR UNIQUE NOT NULL,
                    full_name VARCHAR NOT NULL,
                    role VARCHAR NOT NULL,
                    password_hash VARCHAR NOT NULL,
                    bio VARCHAR,
                    created_at DATETIME NOT NULL
                )
                """
            )
        )
    run_migrations(engine)
    cols = {c["name"] for c in inspect(engine).get_columns("users")}
    assert "token_version" in cols
    assert "plan" in cols
    engine.dispose()


def test_async_grade_job_lifecycle(isolated_env):
    client, _, _ = isolated_env
    token = _register_teacher(client, username="t_async_grade")
    hdr = {"Authorization": f"Bearer {token}"}

    exam = client.post("/exams", headers=hdr, json={"title": "آزمون غیرهمزمان"}).json()
    exam_id = exam["id"]
    q = client.post(
        f"/exams/{exam_id}/questions",
        headers=hdr,
        json={
            "question_text": "2+2؟",
            "question_type": "multiple_choice",
            "correct_answer": {"selected_option": "4"},
            "max_score": 1.0,
            "options": ["3", "4"],
        },
    ).json()
    student = client.post("/students", headers=hdr, json={"full_name": "سارا"}).json()
    ans_resp = client.post(
        f"/exams/{exam_id}/students/{student['id']}/answers",
        headers=hdr,
        json={
            "answers": [
                {"question_id": q["id"], "answer_content": {"selected_option": "4"}}
            ]
        },
    )
    assert ans_resp.status_code in (200, 201), ans_resp.text

    resp = client.post(f"/exams/{exam_id}/grade-async", headers=hdr)
    assert resp.status_code == 202
    job = resp.json()
    assert job["total_students"] == 1

    status_resp = client.get(f"/exams/{exam_id}/grade-jobs/{job['job_id']}", headers=hdr)
    assert status_resp.status_code == 200
    status_data = status_resp.json()
    assert status_data["status"] == "completed"
    assert status_data["completed_students"] == 1
    assert status_data["failed_students"] == 0
