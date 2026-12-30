# * ==============================================================================
# *      Integration Tests: Printable QR Sheets & Online Anti-Cheat / Shuffle
# * ==============================================================================

import io

from fastapi.testclient import TestClient
from PIL import Image
import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.dependencies import get_db_session
from app.main import app
from domain.models.enums import QuestionType
from domain.models.exam import CorrectAnswer, Exam, Question
from export.exam_sheet_renderer import ExamSheetRenderOptions, ExamSheetRenderer
from export.qr_utils import (
    build_sheet_qr_payload,
    decode_sheet_qr_from_bytes,
    decode_sheet_qr_from_pdf,
    parse_sheet_qr_payload,
    render_qr_pil_image,
)
from infrastructure.database.migrations import run_migrations


@pytest.fixture()
def env():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def _set_fk(dbapi_conn, _conn_record):
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    run_migrations(engine)
    # Verify migrations remain idempotent on re-run
    run_migrations(engine)

    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    def override_get_db_session():
        session = TestingSessionLocal()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db_session] = override_get_db_session
    client = TestClient(app)

    def register(username: str, full_name: str, role: str, password: str = "Pass@1234"):
        r = client.post(
            "/auth/register",
            json={
                "username": username,
                "full_name": full_name,
                "role": role,
                "password": password,
            },
        )
        assert r.status_code == 201, r.text
        return r.json()

    def connect(teacher_hdr: dict, student_hdr: dict, student_username: str):
        req = client.post(
            "/connections/request",
            json={"identifier": student_username},
            headers=teacher_hdr,
        )
        assert req.status_code == 201, req.text
        conn_id = req.json()["id"]
        acc = client.post(f"/connections/{conn_id}/accept", headers=student_hdr)
        assert acc.status_code == 200, acc.text

    yield {"client": client, "register": register, "connect": connect}
    app.dependency_overrides.clear()


def _hdr(tok: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {tok}"}


def test_qr_unit_roundtrip_and_jpeg_resilience():
    payload = build_sheet_qr_payload("exam-123", "stu-456")
    parsed = parse_sheet_qr_payload(payload)
    assert parsed is not None
    assert parsed.exam_id == "exam-123"
    assert parsed.student_id == "stu-456"

    exam_only = parse_sheet_qr_payload(build_sheet_qr_payload("exam-999", None))
    assert exam_only is not None and exam_only.student_id is None
    assert parse_sheet_qr_payload("random-non-eg-qr") is None
    assert parse_sheet_qr_payload("EG1||stu") is None

    # JPEG compressed & slightly downscaled QR still decodes cleanly
    qr_img = render_qr_pil_image(payload, target_px=128)
    buf = io.BytesIO()
    qr_img.save(buf, format="JPEG", quality=65)
    decoded = decode_sheet_qr_from_bytes(buf.getvalue())
    assert decoded is not None
    assert decoded.exam_id == "exam-123"
    assert decoded.student_id == "stu-456"


def test_printable_a4_qr_roundtrip_png_multipage_and_pdf():
    exam = Exam(id="qr-exam-1", title="آزمون ریاضی QR")
    for idx in range(1, 9):
        exam.questions.append(
            Question(
                id=f"q-{idx}",
                exam_id=exam.id,
                question_text=f"سؤال تستی شماره {idx} برای بررسی کد QR برگه چاپی؟",
                question_type=QuestionType.MULTIPLE_CHOICE,
                options=["گزینه الف", "گزینه ب", "گزینه ج", "گزینه د"],
                correct_answer=CorrectAnswer(selected_option="گزینه الف"),
                max_score=1.0,
            )
        )

    renderer = ExamSheetRenderer()
    rendered = renderer.render(
        exam,
        ExamSheetRenderOptions(
            page_size="a4",
            target_pages=2,
            dpi=150,
            include_qr=True,
            student_id="stu-abc",
            student_name="سارا رضایی",
        ),
    )
    assert rendered.page_count == 2

    # Page 1 PNG decodes exact exam_id + student_id
    info_p1 = decode_sheet_qr_from_bytes(rendered.pages[0].png_bytes)
    assert info_p1 is not None
    assert info_p1.exam_id == "qr-exam-1"
    assert info_p1.student_id == "stu-abc"

    # Page 2 PNG alone ALSO decodes exact exam_id + student_id
    info_p2 = decode_sheet_qr_from_bytes(rendered.pages[1].png_bytes)
    assert info_p2 is not None
    assert info_p2.exam_id == "qr-exam-1"
    assert info_p2.student_id == "stu-abc"

    # Full PDF decodes cleanly too
    pdf_bytes = rendered.to_pdf_bytes()
    info_pdf = decode_sheet_qr_from_pdf(pdf_bytes)
    assert info_pdf is not None
    assert info_pdf.exam_id == "qr-exam-1"
    assert info_pdf.student_id == "stu-abc"


def test_detect_qr_api_security_and_cross_teacher_isolation(env):
    client = env["client"]
    t1 = env["register"]("t_qr_one", "معلم یک", "teacher")
    t2 = env["register"]("t_qr_two", "معلم دو", "teacher")
    h1, h2 = _hdr(t1["access_token"]), _hdr(t2["access_token"])

    exam = client.post("/exams", json={"title": "آزمون فیزیک QR"}, headers=h1).json()
    q_res = client.post(
        f"/exams/{exam['id']}/questions",
        json={
            "question_text": "یکای نیرو چیست؟",
            "question_type": "multiple_choice",
            "options": ["نیوتن", "ژول", "وات", "پاسکال"],
            "correct_answer": {"selected_option": "نیوتن"},
            "max_score": 2.0,
        },
        headers=h1,
    )
    assert q_res.status_code == 201

    stu = client.post("/students", json={"full_name": "علی کریمی"}, headers=h1).json()

    # Invalid student_id on printable route -> 404
    assert (
        client.get(
            f"/exams/{exam['id']}/printable/page/1.png?student_id=missing-id",
            headers=h1,
        ).status_code
        == 404
    )

    # Download personalized QR-tagged PNG & PDF
    png_res = client.get(
        f"/exams/{exam['id']}/printable/page/1.png?include_qr=true&student_id={stu['id']}",
        headers=h1,
    )
    assert png_res.status_code == 200
    pdf_res = client.get(
        f"/exams/{exam['id']}/printable/pdf?include_qr=true&student_id={stu['id']}",
        headers=h1,
    )
    assert pdf_res.status_code == 200

    # Teacher 1 detects PNG accurately
    det_png = client.post(
        "/sheets/detect-qr",
        files={"file": ("sheet.png", png_res.content, "image/png")},
        headers=h1,
    )
    assert det_png.status_code == 200, det_png.text
    assert det_png.json()["detected"] is True
    assert det_png.json()["exam_id"] == exam["id"]
    assert det_png.json()["student_id"] == stu["id"]
    assert det_png.json()["student_full_name"] == "علی کریمی"

    # Teacher 1 detects PDF accurately
    det_pdf = client.post(
        "/sheets/detect-qr",
        files={"file": ("sheet.pdf", pdf_res.content, "application/pdf")},
        headers=h1,
    )
    assert det_pdf.status_code == 200
    assert det_pdf.json()["detected"] is True
    assert det_pdf.json()["student_id"] == stu["id"]

    # Teacher 2 trying to scan Teacher 1's QR sheet gets 403!
    forbidden = client.post(
        "/sheets/detect-qr",
        files={"file": ("sheet.png", png_res.content, "image/png")},
        headers=h2,
    )
    assert forbidden.status_code == 403

    # Blank white image without QR returns detected=False gracefully
    blank = Image.new("RGB", (300, 300), (255, 255, 255))
    b_buf = io.BytesIO()
    blank.save(b_buf, format="PNG")
    det_blank = client.post(
        "/sheets/detect-qr",
        files={"file": ("blank.png", b_buf.getvalue(), "image/png")},
        headers=h1,
    )
    assert det_blank.status_code == 200
    assert det_blank.json()["detected"] is False

    # Exam-only QR (no student_id)
    exam_only_png = client.get(
        f"/exams/{exam['id']}/printable/page/1.png?include_qr=true",
        headers=h1,
    )
    det_exam_only = client.post(
        "/sheets/detect-qr",
        files={"file": ("exam.png", exam_only_png.content, "image/png")},
        headers=h1,
    )
    assert det_exam_only.status_code == 200
    assert det_exam_only.json()["detected"] is True
    assert det_exam_only.json()["exam_id"] == exam["id"]
    assert det_exam_only.json()["student_id"] is None

    # Corrupted bytes rejected with 400
    bad = client.post(
        "/sheets/detect-qr",
        files={"file": ("bad.png", b"not-an-image", "image/png")},
        headers=h1,
    )
    assert bad.status_code == 400


def test_deterministic_shuffle_and_anti_cheat_tamper_resistance(env):
    client = env["client"]
    teacher = env["register"]("t_proctor", "دبیر ناظر", "teacher")
    s1 = env["register"]("stu_ac_1", "دانش‌آموز اول", "student")
    s2 = env["register"]("stu_ac_2", "دانش‌آموز دوم", "student")
    ht, h1, h2 = _hdr(teacher["access_token"]), _hdr(s1["access_token"]), _hdr(s2["access_token"])

    env["connect"](ht, h1, "stu_ac_1")
    env["connect"](ht, h2, "stu_ac_2")

    exam = client.post(
        "/exams",
        json={
            "title": "آزمون ضدتقلب",
            "shuffle_questions": True,
            "shuffle_options": True,
            "track_tab_switches": True,
            "auto_grade_and_publish": True,
        },
        headers=ht,
    ).json()

    q_ids = []
    for i in range(6):
        q = client.post(
            f"/exams/{exam['id']}/questions",
            json={
                "question_text": f"سؤال {i + 1}",
                "question_type": "multiple_choice",
                "options": [f"گزینه {i}-1", f"گزینه {i}-2", f"گزینه {i}-3", f"گزینه {i}-4"],
                "correct_answer": {"selected_option": f"گزینه {i}-1"},
                "max_score": 1.0,
            },
            headers=ht,
        )
        assert q.status_code == 201
        q_ids.append(q.json()["id"])

    tok = exam["share_token"]

    # Deterministic per student: refreshing /unlock keeps the exact same order
    u1_a = client.post(f"/student/exams/access/{tok}/unlock", json={}, headers=h1).json()
    u1_b = client.post(f"/student/exams/access/{tok}/unlock", json={}, headers=h1).json()
    u2 = client.post(f"/student/exams/access/{tok}/unlock", json={}, headers=h2).json()

    order_1a = [q["id"] for q in u1_a["questions"]]
    order_1b = [q["id"] for q in u1_b["questions"]]
    order_2 = [q["id"] for q in u2["questions"]]
    assert order_1a == order_1b
    assert set(order_1a) == set(q_ids)
    assert order_1a != order_2 or any(
        qa["options"] != qb["options"]
        for qa in u1_a["questions"]
        for qb in u2["questions"]
        if qa["id"] == qb["id"]
    )

    # Record 3 tab switches live -> auto-flagged!
    for idx in range(3):
        ev = client.post(
            f"/student/exams/{exam['id']}/proctor-event",
            json={"event_type": "tab_switch", "question_id": q_ids[idx]},
            headers=h1,
        )
        assert ev.status_code == 200
        assert ev.json()["tab_switch_count"] == idx + 1
    assert ev.json()["is_flagged"] is True

    # Student attempts to zero out counts on submit -> server keeps max()!
    answers_payload = [
        {"question_id": q_ids[i], "answer_content": {"selected_option": f"گزینه {i}-1"}}
        for i in range(6)
    ]
    sub = client.post(
        f"/student/exams/{exam['id']}/submit",
        json={
            "answers": answers_payload,
            "anti_cheat": {
                "tab_switch_count": 0,
                "blur_count": 0,
                "question_timings": {q_ids[0]: 14, q_ids[1]: 27},
            },
        },
        headers=h1,
    )
    assert sub.status_code == 200, sub.text
    # Grading still gives 100% even though options were shuffled!
    assert sub.json()["total_score"] == 6.0

    # Events AFTER submission are ignored (cannot mutate submitted attempt)
    after = client.post(
        f"/student/exams/{exam['id']}/proctor-event",
        json={"event_type": "tab_switch"},
        headers=h1,
    )
    assert after.status_code == 200
    assert after.json()["tab_switch_count"] == 3

    # Teacher processing-status endpoint exposes anti-cheat metrics + timings
    status = client.get(f"/exams/{exam['id']}/processing-status", headers=ht)
    assert status.status_code == 200
    s1_row = next(s for s in status.json()["sheets"] if s["student_id"] == s1["user"]["id"])
    assert s1_row["tab_switch_count"] == 3
    assert s1_row["is_flagged"] is True
    assert s1_row["question_timings"][q_ids[0]] == 14
    assert s1_row["question_timings"][q_ids[1]] == 27

    # When track_tab_switches is disabled, events are ignored
    client.patch(
        f"/exams/{exam['id']}",
        json={"track_tab_switches": False},
        headers=ht,
    )
    off = client.post(
        f"/student/exams/{exam['id']}/proctor-event",
        json={"event_type": "tab_switch"},
        headers=h2,
    )
    assert off.status_code == 200
    assert off.json()["tab_switch_count"] == 0
    assert off.json()["is_flagged"] is False
