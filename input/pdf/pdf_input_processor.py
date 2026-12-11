# * ==============================================================================
# *                         PDF Input Processor
# * ==============================================================================
# ? پردازشگر مستقل PDF: پشتیبانی از PDF متنی (دیجیتال) و PDF اسکن‌شده (تصویر).

import io
import re
import zlib

from PIL import Image
from pydantic import BaseModel

from domain.models.canonical import CanonicalAnswerRecord, SourceInformation
from domain.models.enums import AnswerSource
from domain.models.exam import Question
from domain.models.student import Student
from extraction.answer_sheet_extractor import (
    AnswerSheetExtractionResult,
    AnswerSheetExtractor,
)
from input.validation import InputValidationError, validate_pdf_upload
from ocr.ocr_client import OCRLine

_STREAM_RE = re.compile(
    rb"<<(?P<dict>.*?)>>\s*stream\r?\n(?P<data>.*?)\r?\n?endstream",
    re.DOTALL,
)
_BT_ET_RE = re.compile(r"BT\b(.*?)\bET", re.DOTALL)
_TEXT_OP_RE = re.compile(r"\((?:\\.|[^\\)])*\)\s*Tj|\[(.*?)\]\s*TJ|<([0-9A-Fa-f]+)>\s*Tj", re.DOTALL)
_PAREN_STR_RE = re.compile(r"\(((?:\\.|[^\\)])*)\)")
_HEX_STR_RE = re.compile(r"<([0-9A-Fa-f]+)>")

DIGITAL_TEXT_CONFIDENCE = 95.0


class PDFExtractionResult(BaseModel):
    page_count: int
    extraction_mode: str  # "text" | "ocr" | "hybrid"
    extraction: AnswerSheetExtractionResult


class PDFInputProcessor:
    """Processes digital or scanned PDF exam sheets into AnswerSheetExtractionResult."""

    def __init__(self, extractor: AnswerSheetExtractor) -> None:
        self._extractor = extractor

    def process(
        self,
        pdf_bytes: bytes,
        questions: list[Question],
        content_type: str | None = None,
        filename: str | None = None,
        student: Student | None = None,
    ) -> tuple[PDFExtractionResult, list[CanonicalAnswerRecord]]:
        validate_pdf_upload(pdf_bytes, content_type, filename)

        if b"/Encrypt" in pdf_bytes:
            raise InputValidationError("فایل PDF رمزگذاری‌شده است و قابل خواندن نیست.")

        fitz_result = self._try_extract_with_pymupdf(pdf_bytes, questions)
        if fitz_result is not None:
            pdf_result = fitz_result
        else:
            pdf_result = self._extract_pure_python(pdf_bytes, questions)

        records: list[CanonicalAnswerRecord] = []
        if student is not None:
            question_by_id = {q.id: q for q in questions}
            for item in pdf_result.extraction.extracted_answers:
                question = question_by_id.get(item.question_id)
                if not question:
                    continue
                records.append(
                    CanonicalAnswerRecord(
                        student_id=student.id,
                        student_name=student.full_name,
                        exam_id=question.exam_id,
                        question_id=question.id,
                        question_type=question.question_type,
                        student_answer=item.suggested_answer,
                        correct_answer=question.correct_answer,
                        max_score=question.max_score,
                        extracted_text=item.raw_text,
                        ocr_confidence=item.extraction_confidence,
                        image_quality=pdf_result.extraction.image_quality_score,
                        source_information=SourceInformation(
                            source=AnswerSource.PDF,
                            filename=filename,
                            extra={"mode": pdf_result.extraction_mode},
                        ),
                    )
                )

        return pdf_result, records

    def _try_extract_with_pymupdf(
        self, pdf_bytes: bytes, questions: list[Question]
    ) -> PDFExtractionResult | None:
        try:
            import pymupdf as fitz  # type: ignore
        except ImportError:
            try:
                import fitz  # type: ignore
            except ImportError:
                return None

        try:
            doc = fitz.open(stream=pdf_bytes, filetype="pdf")
        except Exception as error:
            raise InputValidationError(f"فایل PDF خراب است: {error}") from error

        page_count = len(doc)
        if page_count == 0:
            raise InputValidationError("فایل PDF هیچ صفحه‌ای ندارد.")

        all_lines: list[OCRLine] = []
        quality_scores: list[float] = []
        issues: list[str] = []
        used_ocr = False
        used_text = False

        for page in doc:
            text = page.get_text("text").strip()
            if text:
                used_text = True
                for raw_line in text.splitlines():
                    cleaned = raw_line.strip()
                    if cleaned:
                        all_lines.append(OCRLine(text=cleaned, confidence=DIGITAL_TEXT_CONFIDENCE))
            else:
                used_ocr = True
                pix = page.get_pixmap(dpi=200)
                page_res = self._extractor.extract(pix.tobytes("png"), questions)
                quality_scores.append(page_res.image_quality_score)
                issues.extend(page_res.quality_issues)
                for ans in page_res.extracted_answers:
                    if ans.raw_text.strip():
                        all_lines.append(
                            OCRLine(text=ans.raw_text, confidence=ans.extraction_confidence)
                        )

        mode = "hybrid" if (used_ocr and used_text) else ("ocr" if used_ocr else "text")
        avg_quality = sum(quality_scores) / len(quality_scores) if quality_scores else 100.0
        mapped = self._extractor.map_lines_to_questions(
            lines=all_lines,
            questions=questions,
            image_quality_score=round(avg_quality, 2),
            quality_issues=list(dict.fromkeys(issues)),
        )
        return PDFExtractionResult(
            page_count=page_count,
            extraction_mode=mode,
            extraction=mapped,
        )

    def _extract_pure_python(
        self, pdf_bytes: bytes, questions: list[Question]
    ) -> PDFExtractionResult:
        embedded_images: list[bytes] = []
        text_lines: list[OCRLine] = []
        cmaps: dict[str, str] = {}

        matches = list(_STREAM_RE.finditer(pdf_bytes))
        # ? اول ToUnicode CMap ها را استخراج می‌کنیم تا متن فارسی/یونیکد هم درست خوانده شود
        decompressed_streams: list[tuple[bytes, bytes]] = []
        for match in matches:
            dict_bytes = match.group("dict")
            raw_data = match.group("data")
            is_image = b"/Subtype /Image" in dict_bytes or b"/Subtype/Image" in dict_bytes
            if is_image:
                img_bytes = self._decode_pdf_image(dict_bytes, raw_data)
                if img_bytes:
                    embedded_images.append(img_bytes)
                continue

            stream_data = self._maybe_flate_decompress(dict_bytes, raw_data)
            if stream_data is None:
                continue
            if b"beginbfchar" in stream_data or b"beginbfrange" in stream_data:
                cmaps.update(self._parse_tounicode_cmap(stream_data))
            else:
                decompressed_streams.append((dict_bytes, stream_data))

        for _, stream_data in decompressed_streams:
            text_lines.extend(self._extract_text_lines_from_stream(stream_data, cmaps))

        if embedded_images and not text_lines:
            # ? PDF اسکن‌شده: هر تصویر استخراج‌شده را از مسیر واقعی Quality + Preprocess + OCR رد می‌کنیم
            if len(embedded_images) == 1:
                extraction = self._extractor.extract(embedded_images[0], questions)
                return PDFExtractionResult(
                    page_count=1,
                    extraction_mode="ocr",
                    extraction=extraction,
                )

            all_lines: list[OCRLine] = []
            quality_scores: list[float] = []
            issues: list[str] = []
            for img_bytes in embedded_images:
                page_extraction = self._extractor.extract(img_bytes, questions)
                quality_scores.append(page_extraction.image_quality_score)
                issues.extend(page_extraction.quality_issues)
                for ans in page_extraction.extracted_answers:
                    if ans.raw_text.strip():
                        all_lines.append(
                            OCRLine(
                                text=ans.raw_text,
                                confidence=ans.extraction_confidence,
                            )
                        )
            avg_quality = sum(quality_scores) / len(quality_scores) if quality_scores else 100.0
            mapped = self._extractor.map_lines_to_questions(
                lines=all_lines,
                questions=questions,
                image_quality_score=round(avg_quality, 2),
                quality_issues=list(dict.fromkeys(issues)),
            )
            return PDFExtractionResult(
                page_count=len(embedded_images),
                extraction_mode="ocr",
                extraction=mapped,
            )

        if text_lines:
            page_count = max(1, pdf_bytes.count(b"/Type /Page") - pdf_bytes.count(b"/Type /Pages"))
            mapped = self._extractor.map_lines_to_questions(
                lines=text_lines,
                questions=questions,
                image_quality_score=100.0,
                quality_issues=[],
            )
            return PDFExtractionResult(
                page_count=max(1, page_count),
                extraction_mode="text",
                extraction=mapped,
            )

        raise InputValidationError(
            "هیچ متن یا تصویر قابل استخراجی در فایل PDF یافت نشد (ممکن است فایل خراب یا برداری بدون متن باشد)."
        )

    @staticmethod
    def _maybe_flate_decompress(dict_bytes: bytes, raw_data: bytes) -> bytes | None:
        if b"/FlateDecode" in dict_bytes:
            for candidate in (raw_data, raw_data.strip(b"\r\n")):
                try:
                    return zlib.decompress(candidate)
                except zlib.error:
                    continue
            return None
        return raw_data

    @staticmethod
    def _decode_pdf_image(dict_bytes: bytes, raw_data: bytes) -> bytes | None:
        if b"/DCTDecode" in dict_bytes:
            return raw_data.strip(b"\r\n")

        if b"/FlateDecode" in dict_bytes:
            width_m = re.search(rb"/Width\s+(\d+)", dict_bytes)
            height_m = re.search(rb"/Height\s+(\d+)", dict_bytes)
            if not (width_m and height_m):
                return None
            width, height = int(width_m.group(1)), int(height_m.group(1))
            try:
                pixels = zlib.decompress(raw_data.strip(b"\r\n"))
            except zlib.error:
                try:
                    pixels = zlib.decompress(raw_data)
                except zlib.error:
                    return None

            if b"/DeviceGray" in dict_bytes:
                mode = "L"
                expected = width * height
            elif b"/DeviceCMYK" in dict_bytes:
                mode = "CMYK"
                expected = width * height * 4
            else:
                mode = "RGB"
                expected = width * height * 3

            if len(pixels) < expected:
                return None
            try:
                img = Image.frombytes(mode, (width, height), pixels[:expected])
                if mode == "CMYK":
                    img = img.convert("RGB")
                buf = io.BytesIO()
                img.save(buf, format="PNG")
                return buf.getvalue()
            except Exception:
                return None
        return None

    @staticmethod
    def _parse_tounicode_cmap(stream_data: bytes) -> dict[str, str]:
        text = stream_data.decode("latin-1", errors="ignore")
        mapping: dict[str, str] = {}
        for src_hex, dst_hex in re.findall(r"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", text):
            try:
                mapping[src_hex.upper()] = bytes.fromhex(dst_hex).decode(
                    "utf-16-be", errors="ignore"
                )
            except ValueError:
                continue
        return mapping

    @classmethod
    def _extract_text_lines_from_stream(
        cls, stream_data: bytes, cmap: dict[str, str]
    ) -> list[OCRLine]:
        decoded = stream_data.decode("latin-1", errors="ignore")
        lines: list[OCRLine] = []
        for bt_block in _BT_ET_RE.findall(decoded):
            parts: list[str] = []
            for op_match in _TEXT_OP_RE.finditer(bt_block):
                full_op = op_match.group(0)
                if full_op.endswith("Tj") and full_op.startswith("("):
                    paren = _PAREN_STR_RE.match(full_op)
                    if paren:
                        parts.append(cls._unescape_pdf_string(paren.group(1)))
                elif full_op.endswith("Tj") and full_op.startswith("<"):
                    hex_str = op_match.group(2)
                    parts.append(cls._decode_hex_text(hex_str, cmap))
                elif op_match.group(1) is not None:
                    array_body = op_match.group(1)
                    for token in re.finditer(r"\(((?:\\.|[^\\)])*)\)|<([0-9A-Fa-f]+)>", array_body):
                        if token.group(1) is not None:
                            parts.append(cls._unescape_pdf_string(token.group(1)))
                        elif token.group(2) is not None:
                            parts.append(cls._decode_hex_text(token.group(2), cmap))
            joined = "".join(parts).strip()
            if joined:
                for subline in joined.splitlines():
                    if subline.strip():
                        lines.append(
                            OCRLine(text=subline.strip(), confidence=DIGITAL_TEXT_CONFIDENCE)
                        )
        return lines

    @staticmethod
    def _unescape_pdf_string(raw: str) -> str:
        raw = raw.replace(r"\(", "(").replace(r"\)", ")").replace(r"\\", "\\")
        raw = raw.replace(r"\n", "\n").replace(r"\r", "\r").replace(r"\t", "\t")
        if raw.startswith("\xfe\xff"):
            return raw.encode("latin-1").decode("utf-16-be", errors="ignore")
        return raw

    @staticmethod
    def _decode_hex_text(hex_str: str, cmap: dict[str, str]) -> str:
        upper = hex_str.upper()
        if upper.startswith("FEFF"):
            try:
                return bytes.fromhex(upper[4:]).decode("utf-16-be", errors="ignore")
            except ValueError:
                return ""
        if cmap:
            # ? نگاشت کاراکتر به کاراکتر (2-byte CID یا 1-byte glyph)
            step = 4 if len(upper) >= 4 and upper[:4] in cmap else 2
            out = []
            for i in range(0, len(upper), step):
                chunk = upper[i : i + step]
                out.append(cmap.get(chunk, ""))
            mapped = "".join(out)
            if mapped:
                return mapped
        try:
            return bytes.fromhex(upper).decode("utf-8", errors="ignore")
        except ValueError:
            return ""
