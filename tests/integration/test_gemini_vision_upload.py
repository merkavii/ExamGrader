# * ==============================================================================
# *     Tests: Gemini Vision Handwriting OCR & Student/Teacher Photo Upload
# * ==============================================================================

import io
from unittest.mock import patch

from fastapi.testclient import TestClient
from PIL import Image
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.dependencies import get_db_session
from app.main import app
from domain.models.enums import QuestionType
from domain.models.exam import CorrectAnswer, Question
from infrastructure.database.models import Base
from ocr.gemini_vision_client import (
    extract_exam_sheet_with_gemini,
    extract_single_answer_text,
)


def _tiny_png_bytes() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (32, 32), color=(255, 255, 255)).save(buf, format="PNG")
    return buf.getvalue()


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


def _register(client: TestClient, username: str, role: str) -> tuple[dict, str]:
    res = client.post(
        "/auth/register",
        json={
            "username": username,
            "full_name": f"کاربر {username}",
            "password": "password123",
            "role": role,
        },
    )
    assert res.status_code == 201, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}, res.json()["user"]["id"]


def test_gemini_vision_helpers_parse_json_cleanly() -> None:
    png = _tiny_png_bytes()
    q1 = Question(
        exam_id="e1",
        question_text="پایتخت ایران؟",
        question_type=QuestionType.SHORT_ANSWER,
        correct_answer=CorrectAnswer(text="تهران"),
        max_score=2.0,
    )
    q2 = Question(
        exam_id="e1",
        question_text="۲+۲=?",
        question_type=QuestionType.NUMERIC,
        correct_answer=CorrectAnswer(numeric_value=4),
        numeric_tolerance=0.0,
        max_score=2.0,
    )

    with patch(
        "ocr.gemini_vision_client._call_gemini_vision",
        return_value='{"text": "فتوسنتز در کلروپلاست", "confidence": 88}',
    ):
        text, conf = extract_single_answer_text(png)
        assert text == "فتوسنتز در کلروپلاست"
        assert conf == 88.0

    with patch(
        "ocr.gemini_vision_client._call_gemini_vision",
        return_value=(
            '{"image_quality_score": 90, "quality_issues": [], '
            f'"answers": [{{"question_id": "{q1.id}", "raw_text": "تهران", "confidence": 92}}, '
            f'{{"question_id": "{q2.id}", "raw_text": "4", "confidence": 95}}]}}'
        ),
    ):
        sheet = extract_exam_sheet_with_gemini(png, [q1, q2])
        assert sheet.image_quality_score == 90.0
        assert sheet.extracted_answers[0].suggested_answer.text == "تهران"
        assert sheet.extracted_answers[1].suggested_answer.numeric_value == 4.0


def test_teacher_ai_extract_and_student_photo_permission(client: TestClient) -> None:
    t_hdr, _ = _register(client, "photo_teacher_1", "teacher")
    s_hdr, s_id = _register(client, "photo_student_1", "student")

    req = client.post("/connections/request", json={"identifier": "@photo_student_1"}, headers=t_hdr)
    conn_id = req.json()["id"]
    client.post(f"/connections/{conn_id}/accept", headers=s_hdr)

    exam = client.post(
        "/exams",
        json={"title": "آزمون حضوری", "allow_student_photo_upload": False},
        headers=t_hdr,
    ).json()
    q = client.post(
        f"/exams/{exam['id']}/questions",
        json={
            "question_text": "توضیح کوتاه دهید",
            "question_type": "short_answer",
            "correct_answer": {"text": "پاسخ"},
            "max_score": 2.0,
        },
        headers=t_hdr,
    ).json()

    png = _tiny_png_bytes()

    # وقتی گزینه آپلود عکس دانش‌آموز خاموش است -> ۴۰۳
    blocked = client.post(
        f"/student/exams/{exam['id']}/extract-answer-photo",
        files={"image": ("ans.png", png, "image/png")},
        data={"question_id": q["id"]},
        headers=s_hdr,
    )
    assert blocked.status_code == 403

    # معلم گزینه را روشن می‌کند -> دانش‌آموز اجازه دارد
    upd = client.patch(
        f"/exams/{exam['id']}",
        json={"allow_student_photo_upload": True},
        headers=t_hdr,
    )
    assert upd.status_code == 200
    assert upd.json()["allow_student_photo_upload"] is True

    with patch(
        "app.routers.student_portal.extract_single_answer_text",
        return_value=("متن دست‌نویس", 86.0),
    ):
        ok_student = client.post(
            f"/student/exams/{exam['id']}/extract-answer-photo",
            files={"image": ("ans.png", png, "image/png")},
            data={"question_id": q["id"]},
            headers=s_hdr,
        )
        assert ok_student.status_code == 200
        assert ok_student.json()["text"] == "متن دست‌نویس"

    # معلم برای برگه حضوری دانش‌آموز عکس آپلود می‌کند و AI استخراج می‌کند
    with patch(
        "app.routers.sheets.extract_exam_sheet_with_gemini",
        return_value=extract_exam_sheet_with_gemini_mock(q["id"]),
    ):
        ok_teacher = client.post(
            f"/exams/{exam['id']}/students/{s_id}/answers/extract-with-ai",
            files={"image": ("sheet.png", png, "image/png")},
            headers=t_hdr,
        )
        assert ok_teacher.status_code == 200
        assert ok_teacher.json()["extracted_answers"][0]["suggested_answer"]["text"] == "پاسخ برگه"


def extract_exam_sheet_with_gemini_mock(qid: str):
    from domain.models.student import AnswerContent
    from extraction.answer_sheet_extractor import (
        AnswerSheetExtractionResult,
        ExtractedAnswer,
    )

    return AnswerSheetExtractionResult(
        image_quality_score=91.0,
        quality_issues=[],
        extracted_answers=[
            ExtractedAnswer(
                question_id=qid,
                raw_text="پاسخ برگه",
                suggested_answer=AnswerContent(text="پاسخ برگه"),
                extraction_confidence=89.0,
                image_quality=91.0,
            )
        ],
    )
