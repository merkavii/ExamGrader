# * ==============================================================================
# *         Integration Test: New API Endpoints (PDF, CSV, Report, Review)
# * ==============================================================================

import io

from PIL import Image
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.dependencies import get_db_session, get_llm_client, get_ocr_client
from app.main import app
from infrastructure.database.models import Base
from ocr.ocr_client import OCRLine
from tests.unit.fakes import FakeLLMClient, FakeOCRClient


@pytest.fixture()
def client() -> TestClient:
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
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
    app.dependency_overrides[get_llm_client] = lambda: FakeLLMClient(
        '{"is_correct": true, "reasoning": "مبهم", "confidence": 40}'
    )
    app.dependency_overrides[get_ocr_client] = lambda: FakeOCRClient(
        lines=[OCRLine(text="تهران", confidence=50)]
    )
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_pdf_csv_processing_status_report_and_answer_correction(client: TestClient):
    exam_id = client.post("/exams", json={"title": "آزمون جامع"}).json()["id"]
    q1 = client.post(
        f"/exams/{exam_id}/questions",
        json={
            "question_text": "پایتخت ایران؟",
            "question_type": "short_answer",
            "correct_answer": {"text": "تهران"},
            "max_score": 2,
        },
    ).json()
    student = client.post(
        "/students", json={"full_name": "علی رضایی", "student_code": "S-1"}
    ).json()

    # * 1. Extract from PDF
    img = Image.new("RGB", (120, 80), color=(255, 255, 255))
    pdf_buf = io.BytesIO()
    img.save(pdf_buf, format="PDF")
    pdf_resp = client.post(
        f"/exams/{exam_id}/students/{student['id']}/answers/extract-from-pdf",
        files={"pdf": ("sheet.pdf", io.BytesIO(pdf_buf.getvalue()), "application/pdf")},
    )
    assert pdf_resp.status_code == 200
    assert pdf_resp.json()["extraction_mode"] == "ocr"

    # * 2. Import via CSV
    csv_bytes = "student_code,question_number,answer\nS-1,1,شهر پایتخت\n".encode("utf-8")
    csv_resp = client.post(
        f"/exams/{exam_id}/import-csv",
        files={"file": ("answers.csv", io.BytesIO(csv_bytes), "text/csv")},
    )
    assert csv_resp.status_code == 200
    assert csv_resp.json()["imported_count"] == 1

    # * 3. Grade and inspect processing status + review queue
    grade_resp = client.post(f"/exams/{exam_id}/grade")
    assert grade_resp.status_code == 200

    status_resp = client.get(f"/exams/{exam_id}/processing-status")
    assert status_resp.status_code == 200
    assert status_resp.json()["needs_review_count"] == 1

    queue = client.get("/review-queue", params={"exam_id": exam_id}).json()
    assert len(queue) == 1
    assert queue[0]["student_answer"]["text"] == "شهر پایتخت"

    # * 4. Teacher override with corrected student answer
    override_resp = client.post(
        f"/review-queue/{queue[0]['grade_result']['id']}/override",
        json={
            "final_score": 2,
            "teacher_reasoning": "اصلاح و تأیید شد",
            "corrected_answer": {"text": "تهران"},
        },
    )
    assert override_resp.status_code == 200

    saved_sheet = client.get(
        f"/exams/{exam_id}/students/{student['id']}/answers"
    ).json()
    assert saved_sheet[0]["answer_content"]["text"] == "تهران"

    # * 5. Dashboard summary, history & CSV report
    summary = client.get("/dashboard/summary").json()
    assert summary["exam_count"] == 1
    assert summary["graded_sheet_count"] == 1

    history = client.get(f"/exams/{exam_id}/history").json()
    assert len(history) == 2

    report = client.get(f"/exams/{exam_id}/report/csv")
    assert report.status_code == 200
    assert "S-1" in report.text

    # * 5b. Printable A4 endpoints (preview, PNG page, ZIP, PDF)
    preview = client.get(
        f"/exams/{exam_id}/printable/preview",
        params={"page_size": "a4", "target_pages": 2, "dpi": 150},
    )
    assert preview.status_code == 200
    assert preview.json()["page_count"] == 2
    assert preview.json()["pages"][0]["image_data_url"].startswith("data:image/png;base64,")

    png_resp = client.get(
        f"/exams/{exam_id}/printable/page/1.png",
        params={"page_size": "a4", "target_pages": 2},
    )
    assert png_resp.status_code == 200
    assert png_resp.content.startswith(b"\x89PNG")

    zip_resp = client.get(
        f"/exams/{exam_id}/printable/images.zip",
        params={"page_size": "a4", "target_pages": 2},
    )
    assert zip_resp.status_code == 200
    assert zip_resp.headers["content-type"] == "application/zip"

    pdf_print_resp = client.get(
        f"/exams/{exam_id}/printable/pdf",
        params={"page_size": "a4", "target_pages": 2},
    )
    assert pdf_print_resp.status_code == 200
    assert pdf_print_resp.content.startswith(b"%PDF-")

    bad_page = client.get(
        f"/exams/{exam_id}/printable/page/99.png",
        params={"page_size": "a4", "target_pages": 2},
    )
    assert bad_page.status_code == 404

    # * 5c. Upload question image + attach/update on question + render printable
    q_img = Image.new("RGB", (180, 90), color=(20, 140, 80))
    q_buf = io.BytesIO()
    q_img.save(q_buf, format="PNG")
    upload_resp = client.post(
        "/exams/upload-question-image",
        files={"image": ("diagram.png", io.BytesIO(q_buf.getvalue()), "image/png")},
    )
    assert upload_resp.status_code == 200
    data_url = upload_resp.json()["image_data_url"]
    assert data_url.startswith("data:image/jpeg;base64,") or data_url.startswith("data:image/png;base64,")

    patch_resp = client.patch(
        f"/exams/{exam_id}/questions/{q1['id']}/image",
        json={
            "image": {
                "image_data_url": data_url,
                "placement": "left",
                "width_percent": 45,
                "max_height_px": 200,
            }
        },
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["image"]["placement"] == "left"
    assert patch_resp.json()["image"]["width_percent"] == 45

    printable_with_img = client.get(
        f"/exams/{exam_id}/printable/preview",
        params={"page_size": "a4", "target_pages": 1},
    )
    assert printable_with_img.status_code == 200

    # * 6. Delete exam cleanly
    del_resp = client.delete(f"/exams/{exam_id}")
    assert del_resp.status_code == 204
