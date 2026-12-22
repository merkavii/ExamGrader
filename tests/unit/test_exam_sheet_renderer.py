# * ==============================================================================
# *                   Tests: ExamSheetRenderer (A4 1 / 2 / N Pages)
# * ==============================================================================

import io
import zipfile

from PIL import Image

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
