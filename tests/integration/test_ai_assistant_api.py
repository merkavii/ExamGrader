# * ==============================================================================
# *             Integration Tests: AI Assistant API Endpoints
# * ==============================================================================

import io
import json
import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from ai.exam_assistant import AIExamAssistant
from ai.llm_client import LLMClient
from app.dependencies import get_ai_exam_assistant, get_db_session, get_ocr_client
from app.main import app
from infrastructure.database.models import Base
from ocr.ocr_client import OCRClient, OCRLine, OCRResult


class StubLLM(LLMClient):
    def complete(self, prompt: str) -> str:
        if "improve" in prompt or "ویراستار" in prompt:
            return json.dumps(
                {
                    "improved": {
                        "question_text": "واحد اندازه‌گیری نیرو چیست؟",
                        "question_type": "short_answer",
                        "max_score": 2,
                        "correct_answer": {"text": "نیوتن"},
                    },
                    "changes_summary": ["نگارش سؤال روان‌تر شد."],
                },
                ensure_ascii=False,
            )
        if "questions" in prompt and "آرایه" in prompt:
            return json.dumps(
                {
                    "title": "آزمون نمونه فیزیک",
                    "questions": [
                        {
                            "question_text": "واحد نیرو چیست؟",
                            "question_type": "multiple_choice",
                            "max_score": 2,
                            "options": ["نیوتن", "وات", "ژول", "اهم"],
                            "correct_answer": {"selected_option": "نیوتن"},
                        }
                    ],
                },
                ensure_ascii=False,
            )
        return json.dumps(
            {
                "question_text": "شتاب گرانش زمین تقریباً چند متر بر مجذور ثانیه است؟",
                "question_type": "numeric",
                "max_score": 2,
                "numeric_tolerance": 0.2,
                "correct_answer": {"numeric_value": 9.8, "unit": "m/s2"},
            },
            ensure_ascii=False,
        )


class StubOCR(OCRClient):
    def extract_text(self, image_bytes: bytes) -> OCRResult:
        _ = image_bytes
        return OCRResult(
            lines=[OCRLine(text="متن استخراج‌شده از جزوه علوم", confidence=92.0)],
            overall_confidence=92.0,
        )


@pytest.fixture()
def client() -> TestClient:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    def override_db():
        session = TestingSessionLocal()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db_session] = override_db
    app.dependency_overrides[get_ai_exam_assistant] = lambda: AIExamAssistant(StubLLM())
    app.dependency_overrides[get_ocr_client] = lambda: StubOCR()
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_ai_endpoints_happy_path_and_student_forbidden(client: TestClient):
    # Register student -> 403 on AI teacher tools
    student = client.post(
        "/auth/register",
        json={"username": "st_ai", "full_name": "دانش‌آموز", "password": "p1234", "role": "student"},
    ).json()
    s_hdr = {"Authorization": f"Bearer {student['access_token']}"}
    assert (
        client.post(
            "/ai/generate-question",
            headers=s_hdr,
            json={"question_type": "numeric", "topic": "فیزیک"},
        ).status_code
        == 403
    )

    # Register teacher -> all AI tools work
    teacher = client.post(
        "/auth/register",
        json={"username": "t_ai", "full_name": "معلم", "password": "p1234", "role": "teacher"},
    ).json()
    t_hdr = {"Authorization": f"Bearer {teacher['access_token']}"}

    # Generate question
    gen_q = client.post(
        "/ai/generate-question",
        headers=t_hdr,
        json={"question_type": "numeric", "topic": "گرانش"},
    )
    assert gen_q.status_code == 200
    assert gen_q.json()["correct_answer"]["numeric_value"] == 9.8

    # Improve question
    imp_q = client.post(
        "/ai/improve-question",
        headers=t_hdr,
        json={
            "question_text": "واحد نیرو چیه",
            "question_type": "short_answer",
            "correct_answer": {"text": "نیوتن"},
            "max_score": 2,
        },
    )
    assert imp_q.status_code == 200
    assert len(imp_q.json()["changes_summary"]) == 1

    # Generate exam
    gen_e = client.post(
        "/ai/generate-exam",
        headers=t_hdr,
        json={"topic": "فیزیک", "question_counts": {"multiple_choice": 1}},
    )
    assert gen_e.status_code == 200
    assert gen_e.json()["title"] == "آزمون نمونه فیزیک"
    assert len(gen_e.json()["questions"]) == 1

    # Extract source text from image
    buf = io.BytesIO()
    Image.new("RGB", (64, 32), color="white").save(buf, format="PNG")
    ext = client.post(
        "/ai/extract-source",
        headers=t_hdr,
        files={"file": ("note.png", buf.getvalue(), "image/png")},
    )
    assert ext.status_code == 200
    assert "متن استخراج‌شده" in ext.json()["text"]
