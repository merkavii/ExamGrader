# * ==============================================================================
# *      Tests: DB Subscription, Question Bank, Exam Schedule & Script Guard
# * ==============================================================================

from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from ai.exam_assistant import AIExamAssistant, AIQuestionDraft, _check_draft_stray_scripts
from app.dependencies import get_ai_exam_assistant, get_db_session
from app.main import app
from domain.models.enums import QuestionType
from domain.models.exam import CorrectAnswer
from infrastructure.database.models import Base


@pytest.fixture()
def client() -> TestClient:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    def override_get_db_session():
        session = TestingSessionLocal()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db_session] = override_get_db_session
    yield TestClient(app)
    app.dependency_overrides.clear()


def _register_and_login(client: TestClient, username: str, role: str) -> tuple[dict, str]:
    reg = client.post(
        "/auth/register",
        json={
            "username": username,
            "full_name": f"کاربر {username}",
            "password": "password123",
            "role": role,
        },
    )
    assert reg.status_code == 201, reg.text
    token = reg.json()["access_token"]
    user_id = reg.json()["user"]["id"]
    return {"Authorization": f"Bearer {token}"}, user_id


def test_stray_script_detection_adds_warning() -> None:
    draft = AIQuestionDraft(
        question_text="پاسخ به آکсел چیست؟",
        question_type=QuestionType.SHORT_ANSWER,
        correct_answer=CorrectAnswer(text="جواب"),
        max_score=2.0,
    )
    _check_draft_stray_scripts(draft)
    assert any("غیرفارسی" in w for w in draft.warnings)

    clean = AIQuestionDraft(
        question_text="سرعت نور در خلأ چقدر است؟",
        question_type=QuestionType.NUMERIC,
        correct_answer=CorrectAnswer(numeric_value=300000, unit="km/s"),
        numeric_tolerance=100,
        max_score=2.0,
    )
    _check_draft_stray_scripts(clean)
    assert clean.warnings == []


def test_subscription_persistence_and_ai_quota_enforcement(client: TestClient) -> None:
    fake_assistant = MagicMock(spec=AIExamAssistant)
    fake_assistant.generate_question.return_value = AIQuestionDraft(
        question_text="یک سؤال نمونه؟",
        question_type=QuestionType.SHORT_ANSWER,
        correct_answer=CorrectAnswer(text="پاسخ"),
        max_score=2.0,
    )
    app.dependency_overrides[get_ai_exam_assistant] = lambda: fake_assistant

    teacher_hdr, _ = _register_and_login(client, "quota_teacher_1", "teacher")

    me = client.get("/subscription/me", headers=teacher_hdr)
    assert me.status_code == 200
    assert me.json()["plan"] == "free"
    assert me.json()["limits"]["monthly_ai_questions"] == 5

    for _ in range(5):
        r = client.post(
            "/ai/generate-question",
            json={"question_type": "short_answer", "topic": "فیزیک"},
            headers=teacher_hdr,
        )
        assert r.status_code == 200, r.text

    over = client.post(
        "/ai/generate-question",
        json={"question_type": "short_answer", "topic": "فیزیک"},
        headers=teacher_hdr,
    )
    assert over.status_code == 429

    up = client.post(
        "/subscription/select-plan",
        json={"plan": "pro", "billing_cycle": "monthly"},
        headers=teacher_hdr,
    )
    assert up.status_code == 200
    assert up.json()["plan"] == "pro"
    assert up.json()["ai_questions_used"] == 5

    after = client.post(
        "/ai/generate-question",
        json={"question_type": "short_answer", "topic": "فیزیک"},
        headers=teacher_hdr,
    )
    assert after.status_code == 200

    # کاربر alireza همیشه دسترسی نامحدود دارد
    admin_hdr, _ = _register_and_login(client, "alireza", "teacher")
    admin_me = client.get("/subscription/me", headers=admin_hdr)
    assert admin_me.status_code == 200
    assert admin_me.json()["is_unrestricted"] is True
    assert admin_me.json()["plan"] == "school"


def test_question_bank_crud_and_add_to_exam(client: TestClient) -> None:
    teacher_hdr, _ = _register_and_login(client, "bank_teacher_1", "teacher")

    created = client.post(
        "/question-bank",
        json={
            "question_text": "پایتخت ایران کدام است؟",
            "question_type": "multiple_choice",
            "options": ["تهران", "شیراز", "اصفهان", "تبریز"],
            "correct_answer": {"selected_option": "تهران"},
            "max_score": 2.0,
            "topic": "جغرافیا",
        },
        headers=teacher_hdr,
    )
    assert created.status_code == 201, created.text
    item_id = created.json()["id"]

    listed = client.get("/question-bank?q=ایران", headers=teacher_hdr)
    assert listed.status_code == 200
    assert any(i["id"] == item_id for i in listed.json())

    exam = client.post("/exams", json={"title": "آزمون جغرافیا"}, headers=teacher_hdr)
    assert exam.status_code == 201
    exam_id = exam.json()["id"]

    added = client.post(
        f"/question-bank/{item_id}/add-to-exam/{exam_id}",
        headers=teacher_hdr,
    )
    assert added.status_code == 201, added.text

    listed_after = client.get("/question-bank", headers=teacher_hdr)
    matched = [i for i in listed_after.json() if i["id"] == item_id]
    assert matched[0]["usage_count"] == 1

    deleted = client.delete(f"/question-bank/{item_id}", headers=teacher_hdr)
    assert deleted.status_code == 204


def test_exam_schedule_validation_and_student_enforcement(client: TestClient) -> None:
    teacher_hdr, _ = _register_and_login(client, "sched_teacher_1", "teacher")
    student_hdr, _ = _register_and_login(client, "sched_student_1", "student")

    req = client.post(
        "/connections/request",
        json={"identifier": "@sched_student_1"},
        headers=teacher_hdr,
    )
    assert req.status_code == 201
    conn_id = req.json()["id"]
    acc = client.post(f"/connections/{conn_id}/accept", headers=student_hdr)
    assert acc.status_code == 200

    now = datetime.now(timezone.utc)
    bad = client.post(
        "/exams",
        json={
            "title": "آزمون نامعتبر",
            "starts_at": (now + timedelta(hours=2)).isoformat(),
            "ends_at": (now + timedelta(hours=1)).isoformat(),
        },
        headers=teacher_hdr,
    )
    assert bad.status_code == 400

    future_exam = client.post(
        "/exams",
        json={
            "title": "آزمون آینده",
            "starts_at": (now + timedelta(hours=2)).isoformat(),
            "ends_at": (now + timedelta(hours=4)).isoformat(),
        },
        headers=teacher_hdr,
    )
    assert future_exam.status_code == 201
    share_token = future_exam.json()["share_token"]

    student_exams = client.get("/student/exams", headers=student_hdr)
    assert student_exams.status_code == 200
    found = [e for e in student_exams.json() if e["share_token"] == share_token]
    assert found[0]["schedule_status"] == "upcoming"

    unlock_future = client.post(
        f"/student/exams/access/{share_token}/unlock",
        json={},
        headers=student_hdr,
    )
    assert unlock_future.status_code == 403
