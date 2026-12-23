# * ==============================================================================
# *     Integration Test: Auth, Connections, Exam CRUD & Student Portal
# * ==============================================================================

import pytest
from fastapi.testclient import TestClient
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


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_registration_unique_username_duplicate_fullname_and_code_login(client: TestClient):
    t_res = client.post(
        "/auth/register",
        json={
            "username": "@Prof_Rezaei",
            "full_name": "علی رضایی",
            "password": "secret123",
            "role": "teacher",
            "bio": "دبیر ریاضی",
        },
    )
    assert t_res.status_code == 201
    t_data = t_res.json()
    assert t_data["user"]["username"] == "prof_rezaei"
    assert len(t_data["user"]["user_code"]) == 8
    assert t_data["user"]["user_code"].isdigit()

    # Duplicate full_name with different username is allowed
    s1_res = client.post(
        "/auth/register",
        json={
            "username": "sara_m",
            "full_name": "سارا محمدی",
            "password": "pass1234",
            "role": "student",
        },
    )
    assert s1_res.status_code == 201
    s1_code = s1_res.json()["user"]["user_code"]

    s2_res = client.post(
        "/auth/register",
        json={
            "username": "sara_other",
            "full_name": "سارا محمدی",
            "password": "pass1234",
            "role": "student",
        },
    )
    assert s2_res.status_code == 201

    # Duplicate username (case-insensitive) is rejected
    dup_res = client.post(
        "/auth/register",
        json={
            "username": "SARA_M",
            "full_name": "نام دیگر",
            "password": "pass1234",
            "role": "student",
        },
    )
    assert dup_res.status_code == 400

    # Login with 8-digit user_code works
    login_code = client.post(
        "/auth/login",
        json={"identifier": s1_code, "password": "pass1234"},
    )
    assert login_code.status_code == 200
    assert login_code.json()["user"]["username"] == "sara_m"

    # Login with @username works and profile can be edited
    login_user = client.post(
        "/auth/login",
        json={"identifier": "@prof_rezaei", "password": "secret123"},
    )
    assert login_user.status_code == 200
    patch_res = client.patch(
        "/auth/me",
        headers=_auth_header(login_user.json()["access_token"]),
        json={"full_name": "دکتر علی رضایی", "bio": "ریاضی و فیزیک"},
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["full_name"] == "دکتر علی رضایی"


def test_connections_forbid_student_to_student_and_allow_teacher_student(client: TestClient):
    t = client.post(
        "/auth/register",
        json={"username": "teacher1", "full_name": "معلم یک", "password": "p1234", "role": "teacher"},
    ).json()
    s1 = client.post(
        "/auth/register",
        json={"username": "stud1", "full_name": "دانش‌آموز یک", "password": "p1234", "role": "student"},
    ).json()
    s2 = client.post(
        "/auth/register",
        json={"username": "stud2", "full_name": "دانش‌آموز دو", "password": "p1234", "role": "student"},
    ).json()

    # Student -> Student MUST fail
    s2s = client.post(
        "/connections/request",
        headers=_auth_header(s1["access_token"]),
        json={"identifier": f"@{s2['user']['username']}"},
    )
    assert s2s.status_code == 400

    # Student -> Teacher using teacher's 8-digit code succeeds
    s2t = client.post(
        "/connections/request",
        headers=_auth_header(s1["access_token"]),
        json={"identifier": t["user"]["user_code"]},
    )
    assert s2t.status_code == 201
    conn_id = s2t.json()["id"]
    assert s2t.json()["status"] == "pending"

    # Both sides see pending request in GET /connections with requester_id
    s1_conns = client.get("/connections", headers=_auth_header(s1["access_token"])).json()
    t_conns = client.get("/connections", headers=_auth_header(t["access_token"])).json()
    assert len(s1_conns) == 1
    assert s1_conns[0]["requester_id"] == s1["user"]["id"]
    assert s1_conns[0]["peer"]["username"] == "teacher1"
    assert len(t_conns) == 1
    assert t_conns[0]["requester_id"] == s1["user"]["id"]
    assert t_conns[0]["peer"]["username"] == "stud1"

    # Teacher accepts connection
    acc = client.post(
        f"/connections/{conn_id}/accept",
        headers=_auth_header(t["access_token"]),
    )
    assert acc.status_code == 200
    assert acc.json()["status"] == "accepted"

    # Student sees teacher in /student/teachers
    my_teachers = client.get("/student/teachers", headers=_auth_header(s1["access_token"]))
    assert my_teachers.status_code == 200
    assert [u["username"] for u in my_teachers.json()] == ["teacher1"]


def test_rbac_class_assignment_protected_exam_crud_and_permanent_history(client: TestClient):
    t = client.post(
        "/auth/register",
        json={"username": "t_math", "full_name": "استاد کریمی", "password": "p1234", "role": "teacher"},
    ).json()
    s_connected = client.post(
        "/auth/register",
        json={"username": "s_ali", "full_name": "علی نوری", "password": "p1234", "role": "student"},
    ).json()
    s_outsider = client.post(
        "/auth/register",
        json={"username": "s_reza", "full_name": "رضا جلالی", "password": "p1234", "role": "student"},
    ).json()

    t_hdr = _auth_header(t["access_token"])
    s_conn_hdr = _auth_header(s_connected["access_token"])
    s_out_hdr = _auth_header(s_outsider["access_token"])

    # Student cannot access teacher endpoints
    assert client.get("/exams", headers=s_conn_hdr).status_code == 403
    assert client.get("/classes", headers=s_conn_hdr).status_code == 403
    assert client.get("/dashboard/summary", headers=s_conn_hdr).status_code == 403

    # Establish connection between t_math and s_ali
    req_conn = client.post(
        "/connections/request",
        headers=t_hdr,
        json={"identifier": "@s_ali"},
    ).json()
    client.post(f"/connections/{req_conn['id']}/accept", headers=s_conn_hdr)

    # Create & edit class, search class
    cls = client.post(
        "/classes",
        headers=t_hdr,
        json={"name": "نهم الف", "academic_year": "1404"},
    ).json()
    cls_upd = client.patch(
        f"/classes/{cls['id']}",
        headers=t_hdr,
        json={"name": "نهم الف - ریاضی", "academic_year": "1404-1405"},
    )
    assert cls_upd.status_code == 200
    assert cls_upd.json()["name"] == "نهم الف - ریاضی"

    search_cls = client.get("/classes?q=ریاضی", headers=t_hdr)
    assert len(search_cls.json()) == 1

    # Unconnected student cannot be added to teacher's class
    bad_assign = client.post(
        f"/classes/{cls['id']}/students",
        headers=t_hdr,
        json={"student_id": s_outsider["user"]["id"]},
    )
    assert bad_assign.status_code == 403

    # Connected student initially not in class -> create exam restricted to cls
    exam = client.post(
        "/exams",
        headers=t_hdr,
        json={
            "title": "آزمون فصل اول",
            "duration_minutes": 30,
            "target_class_id": cls["id"],
            "access_password": "exam77",
        },
    ).json()
    assert exam["has_password"] is True
    assert exam["duration_minutes"] == 30
    assert exam["target_class_id"] == cls["id"]
    share_token = exam["share_token"]

    # Add 2 questions, edit Q1, delete Q2
    q1 = client.post(
        f"/exams/{exam['id']}/questions",
        headers=t_hdr,
        json={
            "question_text": "حاصل ۲ + ۳ چیست؟",
            "question_type": "numeric",
            "correct_answer": {"numeric_value": 5},
            "max_score": 5,
            "numeric_tolerance": 0,
        },
    ).json()
    q2 = client.post(
        f"/exams/{exam['id']}/questions",
        headers=t_hdr,
        json={
            "question_text": "سوال اضافی",
            "question_type": "true_false",
            "correct_answer": {"selected_option": "true"},
            "max_score": 2,
        },
    ).json()

    upd_q1 = client.patch(
        f"/exams/{exam['id']}/questions/{q1['id']}",
        headers=t_hdr,
        json={
            "question_text": "حاصل ۲ + ۳ برابر چند است؟",
            "question_type": "numeric",
            "correct_answer": {"numeric_value": 5},
            "max_score": 10,
            "numeric_tolerance": 0,
        },
    )
    assert upd_q1.status_code == 200
    assert upd_q1.json()["max_score"] == 10

    del_q2 = client.delete(f"/exams/{exam['id']}/questions/{q2['id']}", headers=t_hdr)
    assert del_q2.status_code == 204

    # Edit exam title
    upd_exam = client.patch(
        f"/exams/{exam['id']}",
        headers=t_hdr,
        json={"title": "آزمون نهایی فصل اول"},
    )
    assert upd_exam.status_code == 200
    assert upd_exam.json()["title"] == "آزمون نهایی فصل اول"

    # Outsider student cannot unlock exam
    assert (
        client.post(
            f"/student/exams/access/{share_token}/unlock",
            headers=s_out_hdr,
            json={"password": "exam77"},
        ).status_code
        == 403
    )

    # Connected student NOT yet in target_class cannot see or unlock exam
    assert (
        client.post(
            f"/student/exams/access/{share_token}/unlock",
            headers=s_conn_hdr,
            json={"password": "exam77"},
        ).status_code
        == 403
    )

    # Teacher assigns connected student to target_class
    assign_ok = client.post(
        f"/classes/{cls['id']}/students",
        headers=t_hdr,
        json={"student_id": s_connected["user"]["id"]},
    )
    assert assign_ok.status_code == 200
    assert len(assign_ok.json()) == 1

    # Wrong password rejected
    assert (
        client.post(
            f"/student/exams/access/{share_token}/unlock",
            headers=s_conn_hdr,
            json={"password": "wrong"},
        ).status_code
        == 403
    )

    # Correct password unlocks exam without leaking correct_answer
    unlocked = client.post(
        f"/student/exams/access/{share_token}/unlock",
        headers=s_conn_hdr,
        json={"password": "exam77"},
    )
    assert unlocked.status_code == 200
    u_body = unlocked.json()
    assert u_body["duration_minutes"] == 30
    assert u_body["expires_at"] is not None
    assert u_body["expires_at"].endswith("Z") or u_body["expires_at"].endswith("+00:00")
    assert len(u_body["questions"]) == 1
    assert "correct_answer" not in u_body["questions"][0]

    # Submit student exam -> by default stays unpublished until teacher grades & publishes
    sub_res = client.post(
        f"/student/exams/{exam['id']}/submit",
        headers=s_conn_hdr,
        json={
            "answers": [
                {"question_id": q1["id"], "answer_content": {"numeric_value": 5}}
            ]
        },
    )
    assert sub_res.status_code == 200
    assert sub_res.json()["attempt_status"] == "submitted"
    assert sub_res.json()["is_graded"] is False

    # Student cannot view unpublished result detail yet
    assert client.get(f"/student/history/{exam['id']}/result", headers=s_conn_hdr).status_code == 404

    # Teacher grades the exam -> visible to teacher, still hidden from student until published
    grade_res = client.post(f"/exams/{exam['id']}/grade", headers=t_hdr)
    assert grade_res.status_code == 200

    dash = client.get("/dashboard/summary", headers=t_hdr).json()
    assert dash["graded_sheet_count"] == 1
    assert len(client.get(f"/exams/{exam['id']}/results", headers=t_hdr).json()) == 1
    assert client.get("/student/history", headers=s_conn_hdr).json()[0]["is_graded"] is False

    # Teacher CANNOT modify student's online-submitted answer
    tamper_res = client.post(
        f"/exams/{exam['id']}/students/{s_connected['user']['id']}/answers",
        headers=t_hdr,
        json={
            "answers": [
                {"question_id": q1["id"], "answer_content": {"numeric_value": 999}}
            ]
        },
    )
    assert tamper_res.status_code == 403

    grade_res_list = client.get(
        f"/exams/{exam['id']}/students/{s_connected['user']['id']}/results",
        headers=t_hdr,
    ).json()
    tamper_override = client.post(
        f"/review-queue/{grade_res_list[0]['id']}/override",
        headers=t_hdr,
        json={
            "final_score": 8,
            "teacher_reasoning": "تصحیح",
            "corrected_answer": {"numeric_value": 999},
        },
    )
    assert tamper_override.status_code == 403

    # Re-submitting is rejected
    dup_sub = client.post(
        f"/student/exams/{exam['id']}/submit",
        headers=s_conn_hdr,
        json={
            "answers": [
                {"question_id": q1["id"], "answer_content": {"numeric_value": 99}}
            ]
        },
    )
    assert dup_sub.status_code == 400

    # Teacher publishes results -> now student sees graded result in history & detail
    pub_res = client.post(f"/exams/{exam['id']}/publish", json={"publish": True}, headers=t_hdr)
    assert pub_res.status_code == 200
    assert pub_res.json()["results_published"] is True

    # Student sees graded result in history & detail
    history = client.get("/student/history", headers=s_conn_hdr)
    assert history.status_code == 200
    assert len(history.json()) == 1
    assert history.json()[0]["is_graded"] is True
    assert history.json()[0]["total_score"] == 10
    assert history.json()[0]["teacher_name"] == "استاد کریمی"

    detail = client.get(f"/student/history/{exam['id']}/result", headers=s_conn_hdr)
    assert detail.status_code == 200
    assert detail.json()["percentage"] == 100

    # Teacher deletes the exam -> soft-deleted so student history MUST remain intact!
    del_exam = client.delete(f"/exams/{exam['id']}", headers=t_hdr)
    assert del_exam.status_code == 204
    assert client.get("/exams", headers=t_hdr).json() == []

    history_after_delete = client.get("/student/history", headers=s_conn_hdr)
    assert history_after_delete.status_code == 200
    assert len(history_after_delete.json()) == 1
    assert history_after_delete.json()[0]["exam_title"] == "آزمون نهایی فصل اول"
    assert history_after_delete.json()[0]["total_score"] == 10

    # Teacher can delete manual students cleanly, and disconnect registered students
    manual_st = client.post(
        "/students",
        headers=t_hdr,
        json={"full_name": "دانش‌آموز دستی موقت", "student_code": "M-999"},
    ).json()
    assert client.delete(f"/students/{manual_st['id']}", headers=t_hdr).status_code == 204
    assert client.get(f"/students/{manual_st['id']}", headers=t_hdr).status_code == 404

    # Deleting connected student disconnects from teacher while preserving student history
    assert client.delete(f"/students/{s_connected['user']['id']}", headers=t_hdr).status_code == 204
    assert all(
        st["id"] != s_connected["user"]["id"]
        for st in client.get("/students", headers=t_hdr).json()
    )
    assert len(client.get("/student/history", headers=s_conn_hdr).json()) == 1
