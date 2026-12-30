# * ==============================================================================
# *                 QR Code Generation & Decoding for Exam Sheets
# * ==============================================================================
# ? فرمت فشرده: EG1|<exam_id>|<student_id یا '-'>
# ? استفاده از payload کوتاه باعث ماژول‌های درشت‌تر و تشخیص پایدارتر با دوربین گوشی
# ? می‌شود (بدون نیاز به کتابخانه C خارجی؛ تولید با segno و خواندن با OpenCV).

from __future__ import annotations

import io
from typing import Literal

import cv2
import fitz
import numpy as np
from PIL import Image
from pydantic import BaseModel
import segno

_QR_PREFIX = "EG1"


class SheetQRInfo(BaseModel):
    raw: str
    exam_id: str
    student_id: str | None = None
    source: Literal["image", "pdf"] = "image"


def build_sheet_qr_payload(exam_id: str, student_id: str | None = None) -> str:
    eid = exam_id.strip()
    sid = (student_id or "").strip() or "-"
    return f"{_QR_PREFIX}|{eid}|{sid}"


def parse_sheet_qr_payload(raw: str | None, source: Literal["image", "pdf"] = "image") -> SheetQRInfo | None:
    if not raw:
        return None
    parts = raw.strip().split("|")
    if len(parts) != 3 or parts[0] != _QR_PREFIX:
        return None
    exam_id = parts[1].strip()
    if not exam_id or exam_id == "-":
        return None
    student_id = parts[2].strip()
    if not student_id or student_id == "-":
        student_id = None
    return SheetQRInfo(raw=raw.strip(), exam_id=exam_id, student_id=student_id, source=source)


def render_qr_pil_image(payload: str, target_px: int = 150) -> Image.Image:
    """تولید تصویر واضح QR با حاشیه سفید استاندارد (quiet zone = 4)."""
    qr = segno.make(payload, error="m")
    buf = io.BytesIO()
    qr.save(buf, kind="png", scale=6, border=4, dark="#000000", light="#FFFFFF")
    buf.seek(0)
    img = Image.open(buf).convert("RGB")
    if target_px > 0 and img.width != target_px:
        img = img.resize((target_px, target_px), Image.Resampling.NEAREST)
    return img


def _try_detect_qr(detector: cv2.QRCodeDetector, mat: np.ndarray) -> str | None:
    try:
        data, _, _ = detector.detectAndDecode(mat)
        if data and data.strip():
            return data.strip()
    except Exception:
        pass
    try:
        ok, decoded_info, _, _ = detector.detectAndDecodeMulti(mat)
        if ok and decoded_info:
            for item in decoded_info:
                if item and item.strip() and item.strip().startswith(f"{_QR_PREFIX}|"):
                    return item.strip()
    except Exception:
        pass
    return None


def decode_sheet_qr_from_bytes(
    image_bytes: bytes,
    source: Literal["image", "pdf"] = "image",
) -> SheetQRInfo | None:
    """تشخیص خودکار QR برگه امتحانی با چند استراتژی پیش‌پردازش تصویر."""
    if not image_bytes:
        return None
    arr = np.frombuffer(image_bytes, dtype=np.uint8)
    bgr = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if bgr is None:
        return None

    detector = cv2.QRCodeDetector()
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    h, w = gray.shape[:2]

    candidates: list[np.ndarray] = [
        bgr,
        gray,
        cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)[1],
    ]

    # ? برش ناحیه بالا-چپ و نیمه بالایی (محل استاندارد QR روی برگه چاپی) + بزرگ‌نمایی
    if h > 200 and w > 200:
        top_half = gray[: h // 2, :]
        top_left = gray[: max(150, h // 3), : max(150, w // 2)]
        candidates.append(top_half)
        candidates.append(top_left)
        candidates.append(
            cv2.resize(top_left, None, fx=2.0, fy=2.0, interpolation=cv2.INTER_NEAREST)
        )
        candidates.append(
            cv2.adaptiveThreshold(
                top_left,
                255,
                cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                cv2.THRESH_BINARY,
                31,
                10,
            )
        )

    for mat in candidates:
        raw = _try_detect_qr(detector, mat)
        if raw:
            parsed = parse_sheet_qr_payload(raw, source=source)
            if parsed:
                return parsed
    return None


def decode_sheet_qr_from_pdf(pdf_bytes: bytes) -> SheetQRInfo | None:
    """استخراج QR از صفحه اول (یا دوم) فایل PDF آپلودشده."""
    if not pdf_bytes:
        return None
    try:
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    except Exception:
        return None
    try:
        for page_index in range(min(2, len(doc))):
            page = doc.load_page(page_index)
            pix = page.get_pixmap(dpi=200, alpha=False)
            info = decode_sheet_qr_from_bytes(pix.tobytes("png"), source="pdf")
            if info:
                return info
    finally:
        doc.close()
    return None
