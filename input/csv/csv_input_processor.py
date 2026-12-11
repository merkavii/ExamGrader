# * ==============================================================================
# *                         CSV Input Processor
# * ==============================================================================
# ? پردازشگر مستقل فایل CSV برای وارد کردن دسته‌ای پاسخ‌های دانش‌آموزان و تبدیل
# ? به Canonical Schema بدون وابستگی به API یا UI.

import csv
import io

from pydantic import BaseModel

from domain.models.canonical import CanonicalAnswerRecord, SourceInformation
from domain.models.enums import AnswerSource
from domain.models.exam import Question
from domain.models.student import AnswerContent, Student
from extraction.answer_sheet_extractor import AnswerSheetExtractor
from input.validation import InputValidationError, validate_csv_upload
from normalization.number_normalizer import normalize_unit
from normalization.text_normalizer import normalize_text


class CSVRowError(BaseModel):
    row_number: int
    detail: str


class CSVImportResult(BaseModel):
    total_rows: int
    imported_count: int
    skipped_count: int
    errors: list[CSVRowError]
    records: list[CanonicalAnswerRecord]


class CSVInputProcessor:
    """Parses and validates CSV student answer sheets into CanonicalAnswerRecord items."""

    def process(
        self,
        csv_bytes: bytes,
        questions: list[Question],
        students: list[Student],
        content_type: str | None = None,
        filename: str | None = None,
    ) -> CSVImportResult:
        validate_csv_upload(csv_bytes, content_type, filename)
        text = self._decode_csv_bytes(csv_bytes)

        reader = csv.DictReader(io.StringIO(text))
        if not reader.fieldnames:
            raise InputValidationError("فایل CSV فاقد هدر ستون‌ها است.")

        normalized_headers = {h.strip().lower(): h for h in reader.fieldnames if h}
        rows = list(reader)
        if not rows:
            raise InputValidationError("فایل CSV هیچ ردیف داده‌ای ندارد.")

        students_by_id = {s.id: s for s in students}
        students_by_code = {
            s.student_code.strip().lower(): s for s in students if s.student_code
        }
        students_by_name = {normalize_text(s.full_name).lower(): s for s in students}

        questions_by_id = {q.id: q for q in questions}

        is_long_format = (
            "answer" in normalized_headers
            and (
                "question_id" in normalized_headers
                or "question_number" in normalized_headers
            )
        )

        records: list[CanonicalAnswerRecord] = []
        errors: list[CSVRowError] = []

        for row_idx, raw_row in enumerate(rows, start=2):
            row = {k.strip().lower(): (v or "").strip() for k, v in raw_row.items() if k}
            student = self._resolve_student(
                row, students_by_id, students_by_code, students_by_name
            )
            if student is None:
                errors.append(
                    CSVRowError(
                        row_number=row_idx,
                        detail="دانش‌آموز مشخص‌شده در این ردیف یافت نشد.",
                    )
                )
                continue

            if is_long_format:
                q = self._resolve_question_long(row, questions, questions_by_id)
                if q is None:
                    errors.append(
                        CSVRowError(
                            row_number=row_idx,
                            detail="سؤال مشخص‌شده در این ردیف معتبر نیست.",
                        )
                    )
                    continue
                raw_answer = row.get("answer", "")
                unit = row.get("unit") or None
                record, err = self._build_record(
                    student, q, raw_answer, unit, filename, row_idx
                )
                if err:
                    errors.append(CSVRowError(row_number=row_idx, detail=err))
                elif record:
                    records.append(record)
            else:
                wide_cols = self._resolve_wide_question_columns(
                    normalized_headers, questions, questions_by_id
                )
                if not wide_cols:
                    raise InputValidationError(
                        "ستون‌های فایل CSV معتبر نیستند. از ستون‌های "
                        "(student_code/student_name, question_number/question_id, answer) "
                        "یا ستون‌های q1, q2, ... استفاده کنید."
                    )
                for col_key, question in wide_cols:
                    raw_answer = row.get(col_key, "")
                    record, err = self._build_record(
                        student, question, raw_answer, None, filename, row_idx
                    )
                    if err:
                        errors.append(CSVRowError(row_number=row_idx, detail=err))
                    elif record:
                        records.append(record)

        return CSVImportResult(
            total_rows=len(rows),
            imported_count=len(records),
            skipped_count=len(errors),
            errors=errors,
            records=records,
        )

    @staticmethod
    def _decode_csv_bytes(csv_bytes: bytes) -> str:
        for encoding in ("utf-8-sig", "utf-8", "cp1256"):
            try:
                return csv_bytes.decode(encoding)
            except UnicodeDecodeError:
                continue
        raise InputValidationError("رمزگذاری (Encoding) فایل CSV قابل خواندن نیست.")

    @staticmethod
    def _resolve_student(
        row: dict[str, str],
        by_id: dict[str, Student],
        by_code: dict[str, Student],
        by_name: dict[str, Student],
    ) -> Student | None:
        sid = row.get("student_id")
        if sid and sid in by_id:
            return by_id[sid]
        code = row.get("student_code")
        if code and code.lower() in by_code:
            return by_code[code.lower()]
        name = row.get("student_name") or row.get("full_name")
        if name and normalize_text(name).lower() in by_name:
            return by_name[normalize_text(name).lower()]
        return None

    @staticmethod
    def _resolve_question_long(
        row: dict[str, str],
        questions: list[Question],
        by_id: dict[str, Question],
    ) -> Question | None:
        qid = row.get("question_id")
        if qid and qid in by_id:
            return by_id[qid]
        qnum_raw = row.get("question_number")
        if qnum_raw:
            try:
                idx = int(qnum_raw) - 1
                if 0 <= idx < len(questions):
                    return questions[idx]
            except ValueError:
                return None
        return None

    @staticmethod
    def _resolve_wide_question_columns(
        normalized_headers: dict[str, str],
        questions: list[Question],
        by_id: dict[str, Question],
    ) -> list[tuple[str, Question]]:
        mapping: list[tuple[str, Question]] = []
        for header_lower in normalized_headers:
            if header_lower in by_id:
                mapping.append((header_lower, by_id[header_lower]))
                continue
            cleaned = header_lower.lstrip("q")
            if cleaned.isdigit():
                idx = int(cleaned) - 1
                if 0 <= idx < len(questions):
                    mapping.append((header_lower, questions[idx]))
        return mapping

    @staticmethod
    def _build_record(
        student: Student,
        question: Question,
        raw_answer: str,
        explicit_unit: str | None,
        filename: str | None,
        row_number: int,
    ) -> tuple[CanonicalAnswerRecord | None, str | None]:
        cleaned = normalize_text(raw_answer) if raw_answer else ""
        if not cleaned:
            content = AnswerContent()
            parsed_ok = True
        else:
            content, parsed_ok = AnswerSheetExtractor._parse_for_question_type(
                question, cleaned
            )
            if not parsed_ok:
                return (
                    None,
                    f"مقدار '{raw_answer}' برای نوع سؤال {question.question_type.value} قابل تفسیر نیست.",
                )
            if explicit_unit and question.question_type == "numeric":
                content = AnswerContent(
                    numeric_value=content.numeric_value,
                    unit=normalize_unit(explicit_unit),
                )

        return (
            CanonicalAnswerRecord(
                student_id=student.id,
                student_name=student.full_name,
                exam_id=question.exam_id,
                question_id=question.id,
                question_type=question.question_type,
                student_answer=content,
                correct_answer=question.correct_answer,
                max_score=question.max_score,
                extracted_text=raw_answer,
                ocr_confidence=None,
                source_information=SourceInformation(
                    source=AnswerSource.EXCEL,
                    filename=filename,
                    row_number=row_number,
                    extra={"format": "csv"},
                ),
            ),
            None,
        )
