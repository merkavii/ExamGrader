# * ==============================================================================
# *                          Input Validation Helpers
# * ==============================================================================

from config.settings import get_settings


class InputValidationError(ValueError):
    """Raised when an uploaded file or structured input fails validation."""


def validate_file_size(content: bytes, max_bytes: int | None = None) -> None:
    if not content:
        raise InputValidationError("فایل آپلودشده خالی است.")
    limit = max_bytes if max_bytes is not None else get_settings().max_upload_size_bytes
    if len(content) > limit:
        limit_mb = round(limit / (1024 * 1024), 1)
        raise InputValidationError(
            f"حجم فایل بیشتر از حد مجاز ({limit_mb} مگابایت) است."
        )


def validate_image_upload(
    content: bytes, content_type: str | None, filename: str | None = None
) -> None:
    validate_file_size(content)
    ct = (content_type or "").split(";", 1)[0].strip().lower()
    fname = (filename or "").lower()
    if ct == "image/svg+xml" or fname.endswith(".svg"):
        raise InputValidationError("فرمت SVG مجاز نیست؛ لطفاً JPG، PNG یا WEBP آپلود کنید.")
    head = content[:256].lstrip().lower()
    if head.startswith(b"<svg") or (head.startswith(b"<?xml") and b"<svg" in content[:1024].lower()):
        raise InputValidationError("محتوای SVG مجاز نیست.")

    allowed_ext = (".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff")
    allowed_ct = {
        "image/jpeg",
        "image/jpg",
        "image/png",
        "image/webp",
        "image/bmp",
        "image/tiff",
    }
    has_image_ct = ct in allowed_ct
    has_image_ext = fname.endswith(allowed_ext)
    if not (has_image_ct or has_image_ext):
        raise InputValidationError("فایل آپلودشده باید تصویر معتبر (JPG/PNG/WEBP) باشد.")


def validate_pdf_upload(
    content: bytes, content_type: str | None, filename: str | None = None
) -> None:
    validate_file_size(content)
    is_pdf_ct = content_type in ("application/pdf", "application/x-pdf")
    is_pdf_ext = bool(filename and filename.lower().endswith(".pdf"))
    if not (is_pdf_ct or is_pdf_ext or content.lstrip().startswith(b"%PDF-")):
        raise InputValidationError("فایل آپلودشده باید با فرمت PDF باشد.")
    if b"%PDF-" not in content[:1024]:
        raise InputValidationError("ساختار فایل PDF نامعتبر یا خراب است.")


def validate_csv_upload(
    content: bytes, content_type: str | None, filename: str | None = None
) -> None:
    validate_file_size(content)
    allowed_ct = ("text/csv", "application/csv", "application/vnd.ms-excel", "text/plain")
    is_csv_ct = content_type in allowed_ct
    is_csv_ext = bool(filename and filename.lower().endswith(".csv"))
    if not (is_csv_ct or is_csv_ext):
        raise InputValidationError("فایل آپلودشده باید با فرمت CSV باشد.")
