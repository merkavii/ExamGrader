# * ==============================================================================
# *                   Tests: ExamSheetRenderer (A4 1 / 2 / N Pages)
# * ==============================================================================

import base64
import io
import zipfile

from PIL import Image

from domain.models.enums import QuestionType
from domain.models.exam import CorrectAnswer, Exam, Question, QuestionImage
from export.exam_sheet_renderer import ExamSheetRenderOptions, ExamSheetRenderer
from scripts.seed_sample_exam import build_sample_exam


def test_sample_exam_is_valid_20_marks_covering_all_5_types():
    exam = build_sample_exam()
    assert len(exam.questions) == 8
    assert exam.total_score == 20.0
    types = {q.question_type.value for q in exam.questions}
    assert types == {"multiple_choice", "true_false", "numeric", "short_answer", "essay"}


def test_renderer_produces_exact_1_2_and_n_a4_pages():
    exam = build_sample_exam()
    renderer = ExamSheetRenderer()

    for n in (1, 2, 3):
        rendered = renderer.render(
            exam, ExamSheetRenderOptions(page_size="a4", target_pages=n, dpi=150)
        )
        assert rendered.page_count == n
        assert len(rendered.pages) == n
        for page in rendered.pages:
            assert page.width == 1240
            assert page.height == 1754
            img = Image.open(io.BytesIO(page.png_bytes))
            assert img.size == (1240, 1754)


def test_renderer_auto_pagination_and_zip_pdf_exports():
    exam = build_sample_exam()
    renderer = ExamSheetRenderer()
    rendered = renderer.render(
        exam, ExamSheetRenderOptions(page_size="a4", target_pages=None, dpi=150)
    )
    assert rendered.page_count >= 1

    zip_bytes = rendered.to_zip_bytes()
    with zipfile.ZipFile(io.BytesIO(zip_bytes), "r") as zf:
        names = zf.namelist()
        assert len(names) == rendered.page_count
        assert "page-1.png" in names

    pdf_bytes = rendered.to_pdf_bytes()
    assert pdf_bytes.startswith(b"%PDF-")


def test_renderer_embeds_question_images_in_all_placements():
    sample_img = Image.new("RGB", (200, 120), color=(30, 100, 200))
    buf = io.BytesIO()
    sample_img.save(buf, format="PNG")
    data_url = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")

    exam = Exam(id="e-img", title="آزمون تصویردار")
    exam.questions = [
        Question(
            exam_id="e-img",
            question_text="نمودار بالا/پایین/چپ/راست را بررسی کنید",
            question_type=QuestionType.SHORT_ANSWER,
            correct_answer=CorrectAnswer(text="پاسخ"),
            max_score=2,
            image=QuestionImage(
                image_data_url=data_url,
                placement=placement,
                width_percent=40,
                max_height_px=180,
            ),
        )
        for placement in ("above", "below", "left", "right")
    ]

    rendered = ExamSheetRenderer().render(
        exam, ExamSheetRenderOptions(page_size="a4", target_pages=1, dpi=150)
    )
    assert rendered.page_count == 1
    out_img = Image.open(io.BytesIO(rendered.pages[0].png_bytes))
    assert out_img.size == (1240, 1754)
    # Verify non-white blue pixels from the embedded diagram actually exist on the rendered sheet
    colors = out_img.getcolors(maxcolors=100000) or []
    assert any(r < 80 and b > 150 for _, (r, _, b) in colors)
