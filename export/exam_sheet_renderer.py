# * ==============================================================================
# *                       Exam Sheet Printable Renderer
# * ==============================================================================
# ? رندر برگه‌های چاپی آزمون در اندازه A4 (یا A5/Letter) به‌صورت ۱، ۲ یا N تصویر
# ? PNG مجزا، فایل ZIP تصاویر، یا PDF چندصفحه‌ای آماده چاپ.

from __future__ import annotations

import base64
import io
import math
import os
import zipfile
from typing import Literal

from PIL import Image, ImageDraw, ImageFont, features
from pydantic import BaseModel, Field

from domain.models.enums import QuestionType
from domain.models.exam import Exam, Question
from export.qr_utils import build_sheet_qr_payload, render_qr_pil_image

# ابعاد فیزیکی استاندارد بر حسب اینچ (1 inch = 25.4 mm)
_PAGE_DIMENSIONS_INCHES: dict[str, tuple[float, float]] = {
    "a4": (8.27, 11.69),     # 210 x 297 mm
    "a5": (5.83, 8.27),      # 148 x 210 mm
    "letter": (8.5, 11.0),
}

_PERSIAN_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
_OPTION_LETTERS = ["الف", "ب", "ج", "د", "هـ", "و"]

_FONT_CANDIDATES_REGULAR = [
    r"C:\Windows\Fonts\tahoma.ttf",
    r"C:\Windows\Fonts\arial.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
]
_FONT_CANDIDATES_BOLD = [
    r"C:\Windows\Fonts\tahomabd.ttf",
    r"C:\Windows\Fonts\arialbd.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
]


def _to_persian_num(value: int | float | str) -> str:
    text = str(value)
    if text.endswith(".0"):
        text = text[:-2]
    return text.translate(_PERSIAN_DIGITS)


class ExamSheetRenderOptions(BaseModel):
    page_size: Literal["a4", "a5", "letter"] = "a4"
    target_pages: int | None = Field(default=None, ge=1, le=20)
    dpi: int = Field(default=150, ge=100, le=300)
    include_header: bool = True
    include_answer_boxes: bool = True
    include_qr: bool = True
    student_id: str | None = None
    student_name: str | None = None


class RenderedPage(BaseModel):
    page_number: int
    width: int
    height: int
    png_bytes: bytes


class RenderedExamSheet(BaseModel):
    exam_id: str
    exam_title: str
    page_size: str
    dpi: int
    page_count: int
    pages: list[RenderedPage]

    def to_zip_bytes(self) -> bytes:
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for page in self.pages:
                zf.writestr(f"page-{page.page_number}.png", page.png_bytes)
        return buf.getvalue()

    def to_pdf_bytes(self) -> bytes:
        if not self.pages:
            return b""
        pil_images = [
            Image.open(io.BytesIO(page.png_bytes)).convert("RGB")
            for page in self.pages
        ]
        buf = io.BytesIO()
        pil_images[0].save(
            buf,
            format="PDF",
            resolution=float(self.dpi),
            save_all=True,
            append_images=pil_images[1:],
        )
        return buf.getvalue()


class PrintablePagePreview(BaseModel):
    page_number: int
    width: int
    height: int
    image_data_url: str


class PrintableExamPreviewResponse(BaseModel):
    exam_id: str
    exam_title: str
    page_size: str
    dpi: int
    page_count: int
    pages: list[PrintablePagePreview]

    @classmethod
    def from_rendered(cls, rendered: RenderedExamSheet) -> "PrintableExamPreviewResponse":
        return cls(
            exam_id=rendered.exam_id,
            exam_title=rendered.exam_title,
            page_size=rendered.page_size,
            dpi=rendered.dpi,
            page_count=rendered.page_count,
            pages=[
                PrintablePagePreview(
                    page_number=p.page_number,
                    width=p.width,
                    height=p.height,
                    image_data_url=(
                        "data:image/png;base64,"
                        + base64.b64encode(p.png_bytes).decode("ascii")
                    ),
                )
                for p in rendered.pages
            ],
        )


class ExamSheetRenderer:
    """Renders an Exam into 1, 2, or N printable A4/A5/Letter PNG pages."""

    def __init__(self) -> None:
        self._has_raqm = features.check("raqm")
        self._regular_font_path = self._find_font(_FONT_CANDIDATES_REGULAR)
        self._bold_font_path = self._find_font(_FONT_CANDIDATES_BOLD) or self._regular_font_path

    @staticmethod
    def _find_font(candidates: list[str]) -> str | None:
        for path in candidates:
            if os.path.exists(path):
                return path
        return None

    def _load_font(self, size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
        path = self._bold_font_path if bold else self._regular_font_path
        if path:
            try:
                return ImageFont.truetype(path, size=max(10, size))
            except OSError:
                pass
        return ImageFont.load_default()

    def _draw_rtl_text(
        self,
        draw: ImageDraw.ImageDraw,
        xy: tuple[float, float],
        text: str,
        font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
        fill: tuple[int, int, int] = (20, 24, 34),
        anchor: str = "ra",
    ) -> None:
        kwargs: dict = {"font": font, "fill": fill, "anchor": anchor}
        if self._has_raqm:
            kwargs["direction"] = "rtl"
            kwargs["language"] = "fa"
        try:
            draw.text(xy, text, **kwargs)
        except (ValueError, KeyError, OSError):
            # Fallback for default bitmap font or environments without anchor/direction
            kwargs.pop("direction", None)
            kwargs.pop("language", None)
            kwargs.pop("anchor", None)
            draw.text((max(10.0, xy[0] - len(text) * 6), xy[1]), text, **kwargs)

    def _measure_text_width(
        self,
        draw: ImageDraw.ImageDraw,
        text: str,
        font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    ) -> float:
        kwargs: dict = {"font": font}
        if self._has_raqm:
            kwargs["direction"] = "rtl"
            kwargs["language"] = "fa"
        try:
            bbox = draw.textbbox((0, 0), text, **kwargs)
            return float(bbox[2] - bbox[0])
        except Exception:
            return float(len(text) * 8)

    def _wrap_text(
        self,
        draw: ImageDraw.ImageDraw,
        text: str,
        font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
        max_width: float,
    ) -> list[str]:
        paragraphs = text.splitlines() or [""]
        lines: list[str] = []
        for para in paragraphs:
            words = para.split()
            if not words:
                lines.append("")
                continue
            current = words[0]
            for word in words[1:]:
                candidate = f"{current} {word}"
                if self._measure_text_width(draw, candidate, font) <= max_width:
                    current = candidate
                else:
                    lines.append(current)
                    current = word
            lines.append(current)
        return lines

    def render(
        self, exam: Exam, options: ExamSheetRenderOptions | None = None
    ) -> RenderedExamSheet:
        opts = options or ExamSheetRenderOptions()
        in_w, in_h = _PAGE_DIMENSIONS_INCHES[opts.page_size]
        page_w = int(round(in_w * opts.dpi))
        page_h = int(round(in_h * opts.dpi))

        questions = exam.questions
        if opts.target_pages is not None:
            buckets = self._partition_into_n_pages(questions, opts.target_pages)
        else:
            buckets = self._auto_paginate(exam, page_w, page_h, opts)

        total_pages = len(buckets)
        rendered_pages: list[RenderedPage] = []

        start_num = 1
        for page_idx, page_questions in enumerate(buckets, start=1):
            png_bytes = self._render_single_page(
                exam=exam,
                page_questions=page_questions,
                start_question_number=start_num,
                page_number=page_idx,
                total_pages=total_pages,
                page_w=page_w,
                page_h=page_h,
                opts=opts,
            )
            rendered_pages.append(
                RenderedPage(
                    page_number=page_idx,
                    width=page_w,
                    height=page_h,
                    png_bytes=png_bytes,
                )
            )
            start_num += len(page_questions)

        return RenderedExamSheet(
            exam_id=exam.id,
            exam_title=exam.title,
            page_size=opts.page_size,
            dpi=opts.dpi,
            page_count=total_pages,
            pages=rendered_pages,
        )

    def _estimate_question_weight(self, question: Question) -> float:
        text_lines = max(1, math.ceil(len(question.question_text) / 55))
        base = 2.0 + text_lines * 1.1
        if question.image is not None:
            base += 3.5 if question.image.placement in ("above", "below") else 2.0
        match question.question_type:
            case QuestionType.MULTIPLE_CHOICE:
                opts = len(question.options or [])
                return base + math.ceil(opts / 2) * 1.4
            case QuestionType.TRUE_FALSE:
                return base + 1.4
            case QuestionType.NUMERIC:
                return base + 1.8
            case QuestionType.SHORT_ANSWER:
                return base + 2.6
            case QuestionType.FILL_IN_BLANK:
                return base + 0.9
            case QuestionType.MATCHING:
                pairs_cnt = len(question.correct_answer.matching_pairs or {})
                return base + max(2, pairs_cnt) * 1.3 + 1.5
            case QuestionType.ESSAY:
                return base + 6.0
            case _:
                return base + 2.5

    def _partition_into_n_pages(
        self, questions: list[Question], target_pages: int
    ) -> list[list[Question]]:
        """Distribute questions evenly by visual weight across exactly target_pages pages."""
        if not questions:
            return [[] for _ in range(target_pages)]

        if target_pages == 1:
            return [list(questions)]

        weights = [self._estimate_question_weight(q) for q in questions]
        total_weight = sum(weights)
        buckets: list[list[Question]] = [[] for _ in range(target_pages)]

        current_page = 0
        current_weight = 0.0
        target_per_page = total_weight / target_pages

        for idx, (question, w) in enumerate(zip(questions, weights)):
            remaining_questions = len(questions) - idx
            remaining_pages = target_pages - current_page
            # ? اگر به اندازه صفحات باقی‌مانده سؤال مانده، بقیه را تک‌تک به صفحات بعدی بده تا صفحه خالی نماند
            if (
                current_page < target_pages - 1
                and buckets[current_page]
                and (
                    current_weight + w * 0.5 > target_per_page
                    or remaining_questions == remaining_pages - 1
                )
            ):
                current_page += 1
                current_weight = 0.0

            buckets[current_page].append(question)
            current_weight += w

        return buckets

    def _auto_paginate(
        self,
        exam: Exam,
        page_w: int,
        page_h: int,
        opts: ExamSheetRenderOptions,
    ) -> list[list[Question]]:
        if not exam.questions:
            return [[]]

        scale = opts.dpi / 150.0
        margin = int(72 * scale)
        header_h = int(200 * scale) if opts.include_header else int(55 * scale)
        footer_h = int(55 * scale)
        usable_first = page_h - margin - header_h - footer_h
        usable_next = page_h - margin * 2 - int(45 * scale) - footer_h

        dummy = Image.new("RGB", (page_w, page_h), (255, 255, 255))
        draw = ImageDraw.Draw(dummy)
        font_q = self._load_font(int(21 * scale))
        content_w = page_w - 2 * margin - int(24 * scale)

        pages: list[list[Question]] = [[]]
        used_h = 0.0
        limit = usable_first

        for q in exam.questions:
            est_h = self._measure_question_block_height(draw, q, font_q, content_w, scale, opts)
            if pages[-1] and used_h + est_h > limit:
                pages.append([])
                used_h = 0.0
                limit = usable_next
            pages[-1].append(q)
            used_h += est_h + int(16 * scale)

        return pages

    def _decode_and_resize_question_image(
        self, question: Question, content_w: float, scale: float
    ) -> Image.Image | None:
        if not question.image:
            return None
        try:
            _, b64_part = question.image.image_data_url.split(",", 1)
            raw = base64.b64decode(b64_part)
            pil_img = Image.open(io.BytesIO(raw))
            if pil_img.mode in ("RGBA", "LA") or (
                pil_img.mode == "P" and "transparency" in pil_img.info
            ):
                rgba = pil_img.convert("RGBA")
                bg = Image.new("RGB", rgba.size, (255, 255, 255))
                bg.paste(rgba, mask=rgba.split()[3])
                pil_img = bg
            elif pil_img.mode != "RGB":
                pil_img = pil_img.convert("RGB")
        except Exception:
            return None

        orig_w, orig_h = pil_img.size
        if orig_w <= 0 or orig_h <= 0:
            return None

        pct = question.image.width_percent / 100.0
        if question.image.placement in ("left", "right"):
            pct = min(pct, 0.65)
        target_w = max(24, int(content_w * pct))
        target_h = max(24, int(orig_h * (target_w / orig_w)))

        if question.image.max_height_px is not None:
            cap_h = max(24, int(question.image.max_height_px * scale))
            if target_h > cap_h:
                ratio = cap_h / target_h
                target_h = cap_h
                target_w = max(24, int(target_w * ratio))

        return pil_img.resize((target_w, target_h), Image.Resampling.LANCZOS)

    def _measure_question_block_height(
        self,
        draw: ImageDraw.ImageDraw,
        question: Question,
        font_q: ImageFont.FreeTypeFont | ImageFont.ImageFont,
        content_w: float,
        scale: float,
        opts: ExamSheetRenderOptions,
    ) -> float:
        q_img = self._decode_and_resize_question_image(question, content_w, scale)
        text_w = content_w - int(90 * scale)
        if q_img is not None and question.image and question.image.placement in ("left", "right"):
            text_w = max(120, content_w - q_img.width - int(110 * scale))

        lines = self._wrap_text(draw, question.question_text, font_q, text_w)
        line_h = int(30 * scale)
        text_h = len(lines) * line_h

        if q_img is not None and question.image:
            if question.image.placement in ("left", "right"):
                h = max(text_h, q_img.height) + int(22 * scale)
            else:
                h = text_h + q_img.height + int(34 * scale)
        else:
            h = text_h + int(22 * scale)

        if question.question_type == QuestionType.MULTIPLE_CHOICE:
            opt_count = len(question.options or [])
            rows = max(1, math.ceil(opt_count / 2))
            h += rows * int(36 * scale) + int(12 * scale)
        elif question.question_type == QuestionType.TRUE_FALSE:
            h += int(42 * scale)
        elif question.question_type == QuestionType.NUMERIC:
            h += int(52 * scale) if opts.include_answer_boxes else int(24 * scale)
        elif question.question_type == QuestionType.SHORT_ANSWER:
            h += int(72 * scale) if opts.include_answer_boxes else int(28 * scale)
        elif question.question_type == QuestionType.FILL_IN_BLANK:
            h += int(14 * scale)
        elif question.question_type == QuestionType.MATCHING:
            pair_count = max(2, len(question.correct_answer.matching_pairs or {}))
            h += pair_count * int(38 * scale) + int(38 * scale)
        elif question.question_type == QuestionType.ESSAY:
            h += int(175 * scale) if opts.include_answer_boxes else int(40 * scale)
        else:
            h += int(60 * scale)
        return float(h)

    def _render_single_page(
        self,
        exam: Exam,
        page_questions: list[Question],
        start_question_number: int,
        page_number: int,
        total_pages: int,
        page_w: int,
        page_h: int,
        opts: ExamSheetRenderOptions,
    ) -> bytes:
        img = Image.new("RGB", (page_w, page_h), color=(255, 255, 255))
        draw = ImageDraw.Draw(img)

        scale = opts.dpi / 150.0
        margin = int(68 * scale)
        content_w = page_w - 2 * margin
        right_x = page_w - margin

        # حاشیه بیرونی ظریف برای برگه امتحانی
        border_pad = int(28 * scale)
        draw.rectangle(
            [border_pad, border_pad, page_w - border_pad, page_h - border_pad],
            outline=(210, 215, 224),
            width=max(1, int(2 * scale)),
        )

        # مارکرهای چهار گوشه برای تراز آسان‌تر هنگام اسکن مجدد
        marker_s = int(12 * scale)
        for mx, my in [
            (border_pad + 8, border_pad + 8),
            (page_w - border_pad - 8 - marker_s, border_pad + 8),
            (border_pad + 8, page_h - border_pad - 8 - marker_s),
            (page_w - border_pad - 8 - marker_s, page_h - border_pad - 8 - marker_s),
        ]:
            draw.rectangle([mx, my, mx + marker_s, my + marker_s], fill=(45, 55, 72))

        cursor_y = margin

        # سربرگ صفحه اول (یا سربرگ فشرده صفحات بعدی)
        qr_img: Image.Image | None = None
        if opts.include_qr:
            qr_payload = build_sheet_qr_payload(exam.id, opts.student_id)
            qr_size = int((128 if page_number == 1 and opts.include_header else 78) * scale)
            qr_img = render_qr_pil_image(qr_payload, target_px=max(64, qr_size))

        if page_number == 1 and opts.include_header:
            cursor_y = self._draw_exam_header(
                draw,
                exam,
                margin,
                right_x,
                content_w,
                cursor_y,
                scale,
                canvas_img=img,
                qr_img=qr_img,
                student_name=opts.student_name,
            )
        else:
            mini_font = self._load_font(int(17 * scale), bold=True)
            if qr_img is not None:
                img.paste(qr_img, (margin, cursor_y - int(8 * scale)))
            self._draw_rtl_text(
                draw,
                (right_x, cursor_y),
                f"{exam.title}  —  ادامه سؤالات",
                mini_font,
                fill=(70, 80, 95),
            )
            header_step = max(int(36 * scale), (qr_img.height if qr_img is not None else 0) - int(2 * scale))
            cursor_y += header_step
            draw.line([(margin, cursor_y), (right_x, cursor_y)], fill=(200, 206, 218), width=max(1, int(scale)))
            cursor_y += int(20 * scale)

        footer_y = page_h - margin - int(18 * scale)
        available_h = footer_y - cursor_y - int(14 * scale)

        # محاسبه ضریب فشرده‌سازی/کشیدگی خودکار تا سؤالات دقیقاً در همین صفحه جا بگیرند
        base_font_q = self._load_font(int(21 * scale))
        inner_w = content_w - int(28 * scale)
        total_needed = sum(
            self._measure_question_block_height(draw, q, base_font_q, inner_w, scale, opts)
            for q in page_questions
        )
        spacing_count = max(1, len(page_questions))
        raw_total = total_needed + spacing_count * int(14 * scale)

        fit_ratio = 1.0
        if raw_total > available_h and raw_total > 0:
            fit_ratio = max(0.55, available_h / raw_total)

        q_scale = scale * fit_ratio
        font_q = self._load_font(int(21 * q_scale), bold=True)
        font_opt = self._load_font(int(19 * q_scale))
        font_meta = self._load_font(int(16 * q_scale))

        # اگر فضای اضافی روی صفحه وجود دارد، بین سؤالات به شکل متوازن پخش می‌شود
        extra_gap = 0.0
        if page_questions and fit_ratio == 1.0 and available_h > raw_total:
            extra_gap = min(int(36 * scale), (available_h - raw_total) / max(1, len(page_questions)))

        for offset, question in enumerate(page_questions):
            q_num = start_question_number + offset
            cursor_y = self._draw_question_block(
                canvas_img=img,
                draw=draw,
                question=question,
                q_number=q_num,
                left_x=margin,
                right_x=right_x,
                top_y=cursor_y,
                scale=q_scale,
                font_q=font_q,
                font_opt=font_opt,
                font_meta=font_meta,
                opts=opts,
                extra_box_bonus=extra_gap * 0.45 if question.question_type == QuestionType.ESSAY else 0.0,
            )
            cursor_y += int(14 * q_scale) + extra_gap * (0.55 if question.question_type == QuestionType.ESSAY else 1.0)
            if cursor_y >= footer_y:
                break

        # پاورقی شماره صفحه
        footer_font = self._load_font(int(16 * scale))
        self._draw_rtl_text(
            draw,
            (right_x, footer_y),
            "موفق باشید",
            footer_font,
            fill=(110, 118, 132),
        )
        self._draw_rtl_text(
            draw,
            (margin, footer_y),
            f"صفحه {_to_persian_num(page_number)} از {_to_persian_num(total_pages)}",
            footer_font,
            fill=(90, 98, 112),
            anchor="la",
        )

        out = io.BytesIO()
        img.save(out, format="PNG")
        return out.getvalue()

    def _draw_exam_header(
        self,
        draw: ImageDraw.ImageDraw,
        exam: Exam,
        left_x: int,
        right_x: int,
        content_w: int,
        top_y: int,
        scale: float,
        canvas_img: Image.Image | None = None,
        qr_img: Image.Image | None = None,
        student_name: str | None = None,
    ) -> int:
        header_h = int(172 * scale)
        draw.rounded_rectangle(
            [left_x, top_y, right_x, top_y + header_h],
            radius=int(10 * scale),
            fill=(245, 247, 251),
            outline=(180, 190, 210),
            width=max(1, int(2 * scale)),
        )

        font_title = self._load_font(int(26 * scale), bold=True)
        font_info = self._load_font(int(18 * scale))
        font_small = self._load_font(int(17 * scale))

        pad = int(18 * scale)
        info_left_x = left_x + pad
        if qr_img is not None and canvas_img is not None:
            qr_x = left_x + int(14 * scale)
            qr_y = top_y + max(int(10 * scale), (header_h - qr_img.height) // 2)
            draw.rectangle(
                [qr_x - 3, qr_y - 3, qr_x + qr_img.width + 3, qr_y + qr_img.height + 3],
                fill=(255, 255, 255),
                outline=(185, 196, 214),
                width=1,
            )
            canvas_img.paste(qr_img, (qr_x, qr_y))
            info_left_x = qr_x + qr_img.width + int(18 * scale)

        title_text = f"{exam.title}" + (f"  ({student_name})" if student_name else "")
        self._draw_rtl_text(
            draw,
            (right_x - pad, top_y + int(16 * scale)),
            title_text,
            font_title,
            fill=(24, 38, 72),
        )

        total_score_str = _to_persian_num(round(exam.total_score, 2))
        q_count_str = _to_persian_num(len(exam.questions))
        self._draw_rtl_text(
            draw,
            (info_left_x, top_y + int(20 * scale)),
            f"تعداد سؤال: {q_count_str}  |  بارم کل: {total_score_str} نمره",
            font_small,
            fill=(65, 78, 102),
            anchor="la",
        )

        sep_y = top_y + int(62 * scale)
        draw.line([(info_left_x, sep_y), (right_x - pad, sep_y)], fill=(205, 212, 226), width=max(1, int(scale)))

        row1_y = sep_y + int(18 * scale)
        row2_y = sep_y + int(58 * scale)
        usable_header_w = max(200, (right_x - pad) - info_left_x)
        mid_x = info_left_x + int(usable_header_w * 0.48)

        name_line = (
            f"نام و نام خانوادگی: {student_name}"
            if student_name
            else "نام و نام خانوادگی: ..............................."
        )
        self._draw_rtl_text(draw, (right_x - pad, row1_y), name_line, font_info)
        self._draw_rtl_text(draw, (mid_x, row1_y), "کد دانش‌آموزی: .....................", font_info)
        self._draw_rtl_text(draw, (right_x - pad, row2_y), "کلاس / پایه: ...........................", font_info)
        self._draw_rtl_text(draw, (mid_x, row2_y), "تاریخ:  .... / .... / ........", font_info)

        return top_y + header_h + int(22 * scale)

    def _draw_question_block(
        self,
        canvas_img: Image.Image,
        draw: ImageDraw.ImageDraw,
        question: Question,
        q_number: int,
        left_x: int,
        right_x: int,
        top_y: float,
        scale: float,
        font_q: ImageFont.FreeTypeFont | ImageFont.ImageFont,
        font_opt: ImageFont.FreeTypeFont | ImageFont.ImageFont,
        font_meta: ImageFont.FreeTypeFont | ImageFont.ImageFont,
        opts: ExamSheetRenderOptions,
        extra_box_bonus: float = 0.0,
    ) -> float:
        pad = int(14 * scale)
        content_w = (right_x - left_x) - 2 * pad
        q_img = self._decode_and_resize_question_image(question, content_w, scale)
        placement = question.image.placement if (question.image and q_img is not None) else None

        score_label = f"({_to_persian_num(question.max_score)} نمره)"
        # نوار بارم در سمت چپ سؤال
        self._draw_rtl_text(
            draw,
            (left_x + pad, top_y + int(4 * scale)),
            score_label,
            font_meta,
            fill=(75, 85, 105),
            anchor="la",
        )

        y = top_y
        line_h = int(30 * scale)
        gap = int(14 * scale)
        import re as _re

        rendered_q_text = question.question_text
        if question.question_type == QuestionType.FILL_IN_BLANK:
            rendered_q_text = _re.sub(
                r"(?:_{2,}|\[_{2,}\]|\[جای\s*خالی\]|\.{3,}|…)",
                " ................ ",
                rendered_q_text,
            )
        header_text = f"{_to_persian_num(q_number)}. {rendered_q_text}"

        if placement == "above" and q_img is not None:
            img_x = int(right_x - pad - q_img.width)
            canvas_img.paste(q_img, (img_x, int(y)))
            y += q_img.height + int(10 * scale)
            inner_w = max(120, content_w - int(90 * scale))
            for line in self._wrap_text(draw, header_text, font_q, inner_w):
                self._draw_rtl_text(draw, (right_x - pad, y), line, font_q, fill=(18, 22, 32))
                y += line_h
        elif placement == "left" and q_img is not None:
            img_x = int(left_x + pad)
            img_y = int(y + int(24 * scale))
            canvas_img.paste(q_img, (img_x, img_y))
            text_w = max(120, content_w - q_img.width - gap - int(80 * scale))
            text_y = y
            for line in self._wrap_text(draw, header_text, font_q, text_w):
                self._draw_rtl_text(draw, (right_x - pad, text_y), line, font_q, fill=(18, 22, 32))
                text_y += line_h
            y = max(text_y, img_y + q_img.height)
        elif placement == "right" and q_img is not None:
            img_x = int(right_x - pad - q_img.width)
            canvas_img.paste(q_img, (img_x, int(y)))
            text_right = img_x - gap
            text_w = max(120, (text_right - (left_x + pad)) - int(85 * scale))
            text_y = y
            for line in self._wrap_text(draw, header_text, font_q, text_w):
                self._draw_rtl_text(draw, (text_right, text_y), line, font_q, fill=(18, 22, 32))
                text_y += line_h
            y = max(text_y, y + q_img.height)
        else:
            inner_w = max(120, content_w - int(90 * scale))
            for line in self._wrap_text(draw, header_text, font_q, inner_w):
                self._draw_rtl_text(draw, (right_x - pad, y), line, font_q, fill=(18, 22, 32))
                y += line_h
            if placement == "below" and q_img is not None:
                y += int(6 * scale)
                img_x = int(right_x - pad - q_img.width)
                canvas_img.paste(q_img, (img_x, int(y)))
                y += q_img.height + int(6 * scale)

        y += int(6 * scale)

        if question.question_type == QuestionType.MULTIPLE_CHOICE and question.options:
            col_w = content_w // 2
            for idx, option in enumerate(question.options):
                col = idx % 2
                row = idx // 2
                opt_x = (right_x - pad) if col == 0 else (right_x - pad - col_w)
                opt_y = y + row * int(34 * scale)
                letter = _OPTION_LETTERS[idx] if idx < len(_OPTION_LETTERS) else _to_persian_num(idx + 1)
                self._draw_rtl_text(
                    draw,
                    (opt_x - int(12 * scale), opt_y),
                    f"☐  {letter}) {option}",
                    font_opt,
                    fill=(35, 42, 56),
                )
            y += math.ceil(len(question.options) / 2) * int(34 * scale) + int(6 * scale)

        elif question.question_type == QuestionType.TRUE_FALSE:
            self._draw_rtl_text(
                draw,
                (right_x - pad - int(14 * scale), y),
                "☐  درست          ☐  غلط",
                font_opt,
                fill=(35, 42, 56),
            )
            y += int(36 * scale)

        elif question.question_type == QuestionType.NUMERIC:
            if opts.include_answer_boxes:
                box_h = int(40 * scale)
                box_w = int(220 * scale)
                draw.rounded_rectangle(
                    [right_x - pad - box_w, y, right_x - pad, y + box_h],
                    radius=int(6 * scale),
                    outline=(160, 170, 188),
                    width=max(1, int(scale)),
                )
                # واحد را (در صورت وجود) بیرون کادر نمایش می‌دهیم تا داخل کادر کاملاً خالی بماند
                if question.correct_answer.unit:
                    self._draw_rtl_text(
                        draw,
                        (right_x - pad - box_w - int(10 * scale), y + int(9 * scale)),
                        question.correct_answer.unit,
                        font_meta,
                        fill=(95, 105, 120),
                    )
                y += box_h + int(8 * scale)
            else:
                y += int(18 * scale)

        elif question.question_type == QuestionType.FILL_IN_BLANK:
            # جای خالی داخل خود متن سؤال با خط‌چین نمایش داده می‌شود؛ نیازی به کادر اضافه نیست.
            y += int(10 * scale)

        elif question.question_type == QuestionType.SHORT_ANSWER:
            if opts.include_answer_boxes:
                box_h = int(58 * scale)
                draw.rounded_rectangle(
                    [left_x + pad, y, right_x - pad, y + box_h],
                    radius=int(6 * scale),
                    outline=(175, 184, 198),
                    width=max(1, int(scale)),
                )
                y += box_h + int(8 * scale)
            else:
                y += int(20 * scale)

        elif question.question_type == QuestionType.MATCHING:
            pairs = list((question.correct_answer.matching_pairs or {}).items())
            if pairs:
                import random as _rnd

                left_items = [k for k, _ in pairs]
                right_items = [v for _, v in pairs]
                _rnd.Random(question.id).shuffle(right_items)

                col_w = (content_w - 2 * pad) // 2
                col_a_x = right_x - pad
                col_b_x = right_x - pad - col_w - int(12 * scale)
                row_h = int(36 * scale)

                self._draw_rtl_text(
                    draw, (col_a_x - int(6 * scale), y), "ستون الف", font_meta, fill=(55, 65, 81)
                )
                self._draw_rtl_text(
                    draw, (col_b_x - int(6 * scale), y), "ستون ب", font_meta, fill=(55, 65, 81)
                )
                y += int(26 * scale)
                for idx in range(len(pairs)):
                    num_fa = _to_persian_num(idx + 1)
                    opt_letter = _OPTION_LETTERS[idx] if idx < len(_OPTION_LETTERS) else num_fa
                    left_lbl = f"{num_fa}) {left_items[idx]}   ( .... )"
                    right_lbl = f"{opt_letter}) {right_items[idx]}"
                    self._draw_rtl_text(
                        draw,
                        (col_a_x - int(6 * scale), y + int(4 * scale)),
                        left_lbl,
                        font_opt,
                        fill=(35, 42, 56),
                    )
                    self._draw_rtl_text(
                        draw,
                        (col_b_x - int(6 * scale), y + int(4 * scale)),
                        right_lbl,
                        font_opt,
                        fill=(35, 42, 56),
                    )
                    y += row_h
                y += int(8 * scale)
            else:
                y += int(20 * scale)

        elif question.question_type == QuestionType.ESSAY:
            if opts.include_answer_boxes:
                box_h = int(155 * scale + extra_box_bonus)
                draw.rounded_rectangle(
                    [left_x + pad, y, right_x - pad, y + box_h],
                    radius=int(6 * scale),
                    outline=(175, 184, 198),
                    width=max(1, int(scale)),
                )
                # خطوط راهنمای نوشتن داخل کادر تشریحی
                line_step = int(34 * scale)
                line_y = y + line_step
                while line_y < y + box_h - int(12 * scale):
                    draw.line(
                        [(left_x + pad + int(14 * scale), line_y), (right_x - pad - int(14 * scale), line_y)],
                        fill=(228, 232, 240),
                        width=1,
                    )
                    line_y += line_step
                y += box_h + int(8 * scale)
            else:
                y += int(28 * scale)

        # جداکننده ملایم بین سؤالات
        draw.line(
            [(left_x + pad, y), (right_x - pad, y)],
            fill=(235, 238, 244),
            width=1,
        )
        return y + int(6 * scale)
