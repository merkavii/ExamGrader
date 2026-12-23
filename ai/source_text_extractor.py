# * ==============================================================================
# *                     AI Source Text Extractor (PDF / Image)
# * ==============================================================================

import io
import re
import zlib

from PIL import Image
from pydantic import BaseModel

from input.validation import InputValidationError, validate_image_upload, validate_pdf_upload
from ocr.ocr_client import OCRClient

MAX_SOURCE_TEXT_CHARS = 12_000

_STREAM_RE = re.compile(
    rb"<<(?P<dict>.*?)>>\s*stream\r?\n(?P<data>.*?)\r?\n?endstream",
    re.DOTALL,
)
_BT_ET_RE = re.compile(r"BT\b(.*?)\bET", re.DOTALL)
_TEXT_OP_RE = re.compile(r"\((?:\\.|[^\\)])*\)\s*Tj|\[(.*?)\]\s*TJ", re.DOTALL)
_PAREN_STR_RE = re.compile(r"\(((?:\\.|[^\\)])*)\)")


class ExtractedSourceTextResponse(BaseModel):
    text: str
    source_type: str  # "pdf" | "image"
    page_count: int
    char_count: int
    truncated: bool = False


def _finalize_source(text: str, source_type: str, page_count: int) -> ExtractedSourceTextResponse:
    cleaned = re.sub(r"\n{3,}", "\n\n", text.strip())
    if not cleaned:
        raise InputValidationError(
            "هیچ متن قابل‌خواندنی از فایل استخراج نشد. لطفاً کیفیت فایل را بررسی کنید یا متن را مستقیم وارد کنید."
        )
    truncated = len(cleaned) > MAX_SOURCE_TEXT_CHARS
    if truncated:
        cleaned = cleaned[:MAX_SOURCE_TEXT_CHARS].rstrip()
    return ExtractedSourceTextResponse(
        text=cleaned,
        source_type=source_type,
        page_count=page_count,
        char_count=len(cleaned),
        truncated=truncated,
    )


def extract_text_from_image_source(
    image_bytes: bytes,
    ocr_client: OCRClient,
    content_type: str | None = None,
    filename: str | None = None,
) -> ExtractedSourceTextResponse:
    validate_image_upload(image_bytes, content_type, filename)
    result = ocr_client.extract_text(image_bytes)
    text = "\n".join(line.text.strip() for line in result.lines if line.text and line.text.strip())
    return _finalize_source(text=text, source_type="image", page_count=1)


def extract_text_from_pdf_source(
    pdf_bytes: bytes,
    ocr_client: OCRClient,
    content_type: str | None = None,
    filename: str | None = None,
) -> ExtractedSourceTextResponse:
    validate_pdf_upload(pdf_bytes, content_type, filename)
    if b"/Encrypt" in pdf_bytes:
        raise InputValidationError("فایل PDF رمزگذاری‌شده است و قابل خواندن نیست.")

    # ? اولویت با PyMuPDF (fitz) برای استخراج دقیق متن فارسی/انگلیسی و OCR صفحات اسکن‌شده
    try:
        import fitz  # type: ignore

        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
        try:
            page_texts: list[str] = []
            page_count = len(doc)
            for page in doc:
                embedded = (page.get_text("text") or "").strip()
                if len(embedded) >= 20:
                    page_texts.append(embedded)
                else:
                    pix = page.get_pixmap(dpi=180)
                    img = Image.open(io.BytesIO(pix.tobytes("png")))
                    buf = io.BytesIO()
                    img.save(buf, format="PNG")
                    result = ocr_client.extract_text(buf.getvalue())
                    ocr_text = "\n".join(
                        ln.text.strip() for ln in result.lines if ln.text and ln.text.strip()
                    )
                    if ocr_text:
                        page_texts.append(ocr_text)
            return _finalize_source(
                text="\n\n".join(page_texts),
                source_type="pdf",
                page_count=max(page_count, 1),
            )
        finally:
            doc.close()
    except ImportError:
        pass
    except InputValidationError:
        raise
    except Exception:
        pass

    # ? Fallback ساده پایتونی برای PDFهای متنی بدون نصب PyMuPDF
    chunks: list[str] = []
    for match in _STREAM_RE.finditer(pdf_bytes):
        header = match.group("dict")
        data = match.group("data")
        if b"/FlateDecode" in header:
            try:
                data = zlib.decompress(data)
            except zlib.error:
                continue
        decoded = data.decode("latin-1", errors="ignore")
        for block in _BT_ET_RE.findall(decoded):
            for op in _TEXT_OP_RE.finditer(block):
                for s in _PAREN_STR_RE.findall(op.group(0)):
                    s_clean = s.replace(r"\(", "(").replace(r"\)", ")").replace(r"\\", "\\").strip()
                    if s_clean:
                        chunks.append(s_clean)

    return _finalize_source(text="\n".join(chunks), source_type="pdf", page_count=1)
