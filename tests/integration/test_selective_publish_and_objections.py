# * ==============================================================================
# *       Tests: Roster Status, Selective Student Publish & Grade Objections
# * ==============================================================================

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.dependencies import get_db_session
from app.main import app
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


def test_roster_selective_publish_and_objections_flow(client: TestClient) -> None:
    t_hdr, _ = _register(client, "pub_teacher", "teacher")
    s1_hdr, s1_id = _register(client, "pub_student_1", "student")
    s2_hdr, s2_id = _register(client, "pub_student_2", "student")

    for uname, shdr in [("pub_student_1", s1_hdr), ("pub_student_2", s2_hdr)]:
        req = client.post("/connections/request", json={"identifier": f"@{uname}"}, headers=t_hdr)
        conn_id = req.json()["id"]
        client.post(f"/connections/{conn_id}/accept", headers=shdr)

    exam = client.post("/exams", json={"title": "آزمون فیزیک"}, headers=t_hdr).json()
    q = client.post(
        f"/exams/{exam['id']}/questions",
        json={
            "question_text": "۲+۳ چند است؟",
            "question_type": "numeric",
            "correct_answer": {"numeric_value": 5},
            "numeric_tolerance": 0.0,
            "max_score": 10.0,
        },
        headers=t_hdr,
    ).json()

    # فقط دانش‌آموز ۱ پاسخ می‌دهد و معلم تصحیح می‌کند
    client.post(f"/student/exams/access/{exam['share_token']}/unlock", json={}, headers=s1_hdr)
    client.post(
        f"/student/exams/{exam['id']}/submit",
        json={"answers": [{"question_id": q["id"], "answer_content": {"numeric_value": 5}}]},
        headers=s1_hdr,
    )
    client.post(f"/exams/{exam['id']}/grade", headers=t_hdr)

    # processing-status باید هر دو دانش‌آموز را برگرداند (s1 روشن و اول، s2 خاموش و دوم)
    proc = client.get(f"/exams/{exam['id']}/processing-status", headers=t_hdr)
    assert proc.status_code == 200
    sheets = proc.json()["sheets"]
    assert len(sheets) == 2
    assert sheets[0]["student_id"] == s1_id
    assert sheets[0]["answered_questions"] == 1
    assert sheets[0]["results_published"] is False
    assert sheets[1]["student_id"] == s2_id
    assert sheets[1]["answered_questions"] == 0

    # قبل از انتشار، s1 نباید کارنامه را ببیند
    assert client.get(f"/student/history/{exam['id']}/result", headers=s1_hdr).status_code == 404

    # معلم فقط s1 را منتشر می‌کند
    pub = client.post(
        f"/exams/{exam['id']}/publish-students",
        json={"student_ids": [s1_id], "publish": True},
        headers=t_hdr,
    )
    assert pub.status_code == 200
    assert client.get(f"/student/history/{exam['id']}/result", headers=s1_hdr).status_code == 200

    # s1 اعتراض بدون دلیل ثبت می‌کند (اختیاری)
    obj1 = client.post(
        f"/student/history/{exam['id']}/objections",
        json={"question_id": q["id"], "reason": None},
        headers=s1_hdr,
    )
    assert obj1.status_code == 201, obj1.text
    assert obj1.json()["reason"] is None

    # معلم اعتراض را می‌بیند و پاسخ می‌دهد
    t_objs = client.get(f"/objections?exam_id={exam['id']}", headers=t_hdr)
    assert t_objs.status_code == 200
    assert len(t_objs.json()) == 1

    resp = client.post(
        f"/objections/{obj1.json()['id']}/respond",
        json={"status": "resolved", "teacher_note": "بررسی شد"},
        headers=t_hdr,
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "resolved"

    s_objs = client.get(f"/student/history/{exam['id']}/objections", headers=s1_hdr)
    assert s_objs.status_code == 200
    assert s_objs.json()[0]["teacher_note"] == "بررسی شد"
