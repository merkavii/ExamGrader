# * ==============================================================================
# *                   Tests: Image, PDF & CSV Input Processors
# * ==============================================================================

import io
import zlib

from PIL import Image
import pytest

from domain.models.enums import AnswerSource, QuestionType
from domain.models.exam import CorrectAnswer, Question
from domain.models.student import Student
from extraction.answer_sheet_extractor import AnswerSheetExtractor, InvalidImageError
from input.csv.csv_input_processor import CSVInputProcessor
from input.image.image_input_processor import ImageInputProcessor
from input.pdf.pdf_input_processor import PDFInputProcessor
from input.validation import InputValidationError
from ocr.ocr_client import OCRLine
from tests.unit.fakes import FakeOCRClient


def _sample_questions() -> list[Question]:
    return [
        Question(
            id="q1",
            exam_id="exam-1",
            question_text="پایتخت ایران؟",
            question_type=QuestionType.SHORT_ANSWER,
            correct_answer=CorrectAnswer(text="تهران"),
            max_score=1,
        ),
        Question(
            id="q2",
            exam_id="exam-1",
            question_text="شتاب جاذبه؟",
            question_type=QuestionType.NUMERIC,
            correct_answer=CorrectAnswer(numeric_value=9.81, unit="m/s2"),
            numeric_tolerance=0.05,
            max_score=2,
        ),
    ]


def _build_digital_pdf(lines: list[str]) -> bytes:
    content_ops = "\n".join(f"BT /F1 12 Tf 50 700 Td ({line}) Tj ET" for line in lines)
    compressed = zlib.compress(content_ops.encode("latin-1"))
    return (
        b"%PDF-1.4\n"
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n"
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n"
        b"3 0 obj << /Type /Page /Parent 2 0 R /Contents 4 0 R >> endobj\n"
        b"4 0 obj << /Length " + str(len(compressed)).encode() + b" /Filter /FlateDecode >>\n"
        b"stream\n" + compressed + b"\nendstream\nendobj\n%%EOF"
    )


def test_image_processor_rejects_corrupted_image_bytes():
    extractor = AnswerSheetExtractor(FakeOCRClient([]))
    processor = ImageInputProcessor(extractor)
    with pytest.raises(InvalidImageError):
        processor.process(
            b"not-an-image",
            _sample_questions(),
            content_type="image/png",
            filename="bad.png",
        )


def test_pdf_processor_extracts_scanned_pillow_pdf_via_ocr():
    img = Image.new("RGB", (200, 100), color=(255, 255, 255))
    buf = io.BytesIO()
    img.save(buf, format="PDF")
    pdf_bytes = buf.getvalue()

    fake_ocr = FakeOCRClient(
        [OCRLine(text="تهران", confidence=90), OCRLine(text="9.81 m/s2", confidence=88)]
    )
    processor = PDFInputProcessor(AnswerSheetExtractor(fake_ocr))
    student = Student(id="s1", full_name="سارا محمدی")

    result, records = processor.process(
        pdf_bytes,
        _sample_questions(),
        content_type="application/pdf",
        filename="sheet.pdf",
        student=student,
    )
    assert result.extraction_mode == "ocr"
    assert len(result.extraction.extracted_answers) == 2
    assert result.extraction.extracted_answers[1].suggested_answer.numeric_value == pytest.approx(9.81)
    assert result.extraction.extracted_answers[1].suggested_answer.unit == "m/s2"
    assert len(records) == 2
    assert records[0].source_information.source == AnswerSource.PDF


def test_pdf_processor_extracts_digital_text_pdf():
    pdf_bytes = _build_digital_pdf(["1. Tehran", "2. 9.81 m/s2"])
    processor = PDFInputProcessor(AnswerSheetExtractor(FakeOCRClient([])))
    result, _ = processor.process(
        pdf_bytes, _sample_questions(), content_type="application/pdf", filename="digital.pdf"
    )
    assert result.extraction_mode == "text"
    assert result.extraction.extracted_answers[0].suggested_answer.text == "Tehran"
    assert result.extraction.extracted_answers[1].suggested_answer.numeric_value == pytest.approx(9.81)


def test_pdf_processor_rejects_invalid_and_encrypted_pdf():
    processor = PDFInputProcessor(AnswerSheetExtractor(FakeOCRClient([])))
    with pytest.raises(InputValidationError):
        processor.process(b"not a pdf", _sample_questions(), filename="x.pdf")

    with pytest.raises(InputValidationError):
        processor.process(b"%PDF-1.4 /Encrypt ", _sample_questions(), filename="enc.pdf")


def test_csv_processor_handles_long_and_wide_formats_with_row_validation():
    students = [Student(id="s1", full_name="سارا محمدی", student_code="1001")]
    questions = _sample_questions()
    processor = CSVInputProcessor()

    long_csv = (
        "student_code,question_number,answer\n"
        "1001,1,تهران\n"
        "1001,2,9.81 m/s2\n"
        "9999,1,اصفهان\n"
        "1001,2,عدد_نامعتبر\n"
    ).encode("utf-8-sig")

    long_res = processor.process(long_csv, questions, students, filename="answers.csv")
    assert long_res.imported_count == 2
    assert long_res.skipped_count == 2
    assert long_res.records[1].student_answer.numeric_value == pytest.approx(9.81)
    assert long_res.records[1].student_answer.unit == "m/s2"

    wide_csv = "student_name,q1,q2\nسارا محمدی,تهران,9.8 m/s2\n".encode("utf-8")
    wide_res = processor.process(wide_csv, questions, students, filename="wide.csv")
    assert wide_res.imported_count == 2
    assert wide_res.skipped_count == 0
