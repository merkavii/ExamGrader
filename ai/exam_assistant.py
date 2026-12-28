# * ==============================================================================
# *             AI Exam & Question Assistant (Generator / Improver)
# * ==============================================================================

import json
import re
from typing import Literal

from pydantic import BaseModel, Field

from ai.json_response_parser import parse_json_response
from ai.llm_client import LLMClient
from domain.models.enums import QuestionType
from domain.models.exam import CorrectAnswer
from domain.models.rubric import Rubric, RubricCriterion
from normalization.number_normalizer import parse_number
from normalization.text_normalizer import normalize_text

DifficultyLevel = Literal["easy", "medium", "hard"]

_DIFFICULTY_FA: dict[DifficultyLevel, str] = {
    "easy": "آسان",
    "medium": "متوسط",
    "hard": "سخت و تحلیلی",
}

_TYPE_FA: dict[QuestionType, str] = {
    QuestionType.MULTIPLE_CHOICE: "چهارگزینه‌ای (تستی)",
    QuestionType.TRUE_FALSE: "صحیح / غلط",
    QuestionType.NUMERIC: "عددی",
    QuestionType.SHORT_ANSWER: "پاسخ کوتاه",
    QuestionType.FILL_IN_BLANK: "جای خالی",
    QuestionType.MATCHING: "وصل‌کردنی",
    QuestionType.ESSAY: "تشریحی",
}

_DEFAULT_SCORE_BY_TYPE: dict[QuestionType, float] = {
    QuestionType.MULTIPLE_CHOICE: 2.0,
    QuestionType.TRUE_FALSE: 1.0,
    QuestionType.NUMERIC: 2.0,
    QuestionType.SHORT_ANSWER: 2.5,
    QuestionType.FILL_IN_BLANK: 2.0,
    QuestionType.MATCHING: 3.0,
    QuestionType.ESSAY: 4.0,
}

# ? تشخیص حروف ناخواسته غیرفارسی (سیریلیک، چینی، ژاپنی، کره‌ای) که برخی مدل‌های کوچک تولید می‌کنند
_STRAY_SCRIPT_RE = re.compile(
    r"[\u0400-\u04FF\u3040-\u30FF\u3400-\u4DBF\u4E00-\u9FFF\uAC00-\uD7AF]"
)


def _has_stray_script(text: str | None) -> bool:
    return bool(text and _STRAY_SCRIPT_RE.search(text))


def _check_draft_stray_scripts(draft: "AIQuestionDraft") -> None:
    chunks: list[str] = [draft.question_text]
    if draft.options:
        chunks.extend(draft.options)
    if draft.correct_answer.text:
        chunks.append(draft.correct_answer.text)
    if draft.correct_answer.essay_reference:
        chunks.append(draft.correct_answer.essay_reference)
    if draft.correct_answer.selected_option:
        chunks.append(draft.correct_answer.selected_option)
    if draft.correct_answer.matching_pairs:
        for k, v in draft.correct_answer.matching_pairs.items():
            chunks.append(k)
            chunks.append(v)
    if draft.rubric:
        chunks.extend(c.description for c in draft.rubric.criteria)
    if any(_has_stray_script(chunk) for chunk in chunks):
        msg = "در خروجی این سؤال حروف غیرفارسی (مثل چینی یا سیریلیک) دیده شد؛ لطفاً قبل از ذخیره بازبینی یا با مدل قوی‌تر بازتولید کنید."
        if msg not in draft.warnings:
            draft.warnings.append(msg)

_SUPPORTED_TYPES = {
    QuestionType.MULTIPLE_CHOICE,
    QuestionType.TRUE_FALSE,
    QuestionType.NUMERIC,
    QuestionType.SHORT_ANSWER,
    QuestionType.FILL_IN_BLANK,
    QuestionType.MATCHING,
    QuestionType.ESSAY,
}

_BLANK_MARKER_RE = re.compile(r"(?:_{2,}|\[_{2,}\]|\[جای\s*خالی\]|\.{3,}|…)")


class AIAssistantError(Exception):
    """Base error raised when AI generation/improvement fails."""


class AIQuestionDraft(BaseModel):
    question_text: str = Field(min_length=1)
    question_type: QuestionType
    correct_answer: CorrectAnswer
    max_score: float = Field(gt=0)
    numeric_tolerance: float | None = Field(default=None, ge=0)
    rubric: Rubric | None = None
    options: list[str] | None = None
    topic: str | None = None
    warnings: list[str] = Field(default_factory=list)


class AIQuestionImprovement(BaseModel):
    improved: AIQuestionDraft
    changes_summary: list[str] = Field(default_factory=list)


class AIExamDraft(BaseModel):
    title: str
    questions: list[AIQuestionDraft]
    warnings: list[str] = Field(default_factory=list)


def _normalize_tf_value(raw: object) -> str:
    text = str(raw or "").strip().lower()
    if text in {"true", "1", "صحیح", "درست", "بله", "yes", "تایید", "ص"}:
        return "true"
    if text in {"false", "0", "غلط", "نادرست", "خیر", "no", "غ"}:
        return "false"
    return "true"


def _round_score(val: float) -> float:
    return round(max(0.25, val) * 4) / 4


def _normalize_question_draft(
    raw: dict,
    expected_type: QuestionType | None = None,
    fallback_max_score: float | None = None,
    fallback_topic: str | None = None,
) -> AIQuestionDraft:
    warnings: list[str] = []

    raw_type_str = str(raw.get("question_type") or "").strip().lower()
    q_type = expected_type
    if q_type is None:
        try:
            q_type = QuestionType(raw_type_str)
        except ValueError:
            q_type = QuestionType.SHORT_ANSWER
            warnings.append("نوع سؤال نامشخص بود و به «پاسخ کوتاه» تبدیل شد.")

    if q_type not in _SUPPORTED_TYPES:
        q_type = QuestionType.SHORT_ANSWER
        warnings.append("نوع سؤال پشتیبانی‌نشده به «پاسخ کوتاه» تبدیل شد.")

    question_text = str(raw.get("question_text") or "").strip()
    if not question_text:
        raise AIAssistantError("مدل هوش مصنوعی صورت سؤال معتبری برنگرداند.")

    raw_score = raw.get("max_score")
    score_val = fallback_max_score or _DEFAULT_SCORE_BY_TYPE[q_type]
    if raw_score is not None:
        parsed_score = parse_number(str(raw_score))
        if parsed_score is not None and parsed_score > 0:
            score_val = _round_score(parsed_score)
    score_val = _round_score(score_val)

    topic_raw = str(raw.get("topic") or fallback_topic or "").strip()
    topic = topic_raw or None

    raw_ca = raw.get("correct_answer")
    ca_dict = raw_ca if isinstance(raw_ca, dict) else {}

    options: list[str] | None = None
    numeric_tolerance: float | None = None
    rubric: Rubric | None = None
    correct_answer = CorrectAnswer()

    if q_type == QuestionType.MULTIPLE_CHOICE:
        raw_opts = raw.get("options") or []
        clean_opts: list[str] = []
        if isinstance(raw_opts, list):
            for opt in raw_opts:
                s = str(opt).strip()
                if s and s not in clean_opts:
                    clean_opts.append(s)
        if len(clean_opts) < 2:
            raise AIAssistantError("سؤال چهارگزینه‌ای تولیدشده کمتر از ۲ گزینه معتبر داشت.")
        options = clean_opts[:6]

        sel_raw = ca_dict.get("selected_option")
        if sel_raw is None and isinstance(raw_ca, str):
            sel_raw = raw_ca
        sel_str = str(sel_raw or "").strip()
        if sel_str in options:
            chosen = sel_str
        else:
            norm_sel = normalize_text(sel_str)
            matched = next(
                (opt for opt in options if normalize_text(opt) == norm_sel),
                None,
            )
            if matched:
                chosen = matched
            else:
                chosen = options[0]
                warnings.append(
                    "گزینه صحیح پیشنهادی با لیست گزینه‌ها دقیقاً منطبق نبود؛ لطفاً گزینه صحیح را بررسی کنید."
                )
        correct_answer = CorrectAnswer(selected_option=chosen)

    elif q_type == QuestionType.TRUE_FALSE:
        raw_tf = ca_dict.get("selected_option")
        if raw_tf is None and isinstance(raw_ca, (str, bool)):
            raw_tf = raw_ca
        chosen_tf = _normalize_tf_value(raw_tf)
        correct_answer = CorrectAnswer(selected_option=chosen_tf)

    elif q_type == QuestionType.NUMERIC:
        raw_num = ca_dict.get("numeric_value")
        if raw_num is None and isinstance(raw_ca, (int, float, str)):
            raw_num = raw_ca
        parsed_num = parse_number(str(raw_num)) if raw_num is not None else None
        if parsed_num is None:
            raise AIAssistantError("مقدار عددی معتبر برای پاسخ صحیح سؤال عددی تولید نشد.")
        raw_tol = raw.get("numeric_tolerance")
        parsed_tol = parse_number(str(raw_tol)) if raw_tol is not None else 0.0
        numeric_tolerance = max(0.0, parsed_tol if parsed_tol is not None else 0.0)
        unit_raw = str(ca_dict.get("unit") or "").strip() or None
        correct_answer = CorrectAnswer(numeric_value=parsed_num, unit=unit_raw)

    elif q_type == QuestionType.SHORT_ANSWER:
        raw_txt = ca_dict.get("text")
        if raw_txt is None and isinstance(raw_ca, str):
            raw_txt = raw_ca
        ans_text = str(raw_txt or "").strip()
        if not ans_text:
            ans_text = "پاسخ کوتاه پیشنهادی — لطفاً بررسی و تکمیل کنید."
            warnings.append("پاسخ مرجع کوتاه تولید نشد؛ لطفاً دستی وارد کنید.")
        correct_answer = CorrectAnswer(text=ans_text)

    elif q_type == QuestionType.FILL_IN_BLANK:
        raw_txt = ca_dict.get("text")
        if raw_txt is None and isinstance(raw_ca, str):
            raw_txt = raw_ca
        ans_text = str(raw_txt or "").strip()
        if not ans_text:
            ans_text = "پاسخ جای خالی"
            warnings.append("پاسخ صحیح جای خالی تولید نشد؛ لطفاً دستی وارد کنید.")
        if not _BLANK_MARKER_RE.search(question_text):
            question_text = f"{question_text.rstrip(' .؟?')} ____"
            warnings.append("نشانگر جای خالی (____) در متن نبود و به انتهای سؤال اضافه شد.")
        correct_answer = CorrectAnswer(text=ans_text)

    elif q_type == QuestionType.MATCHING:
        raw_pairs = ca_dict.get("matching_pairs")
        if raw_pairs is None and isinstance(raw.get("matching_pairs"), dict):
            raw_pairs = raw.get("matching_pairs")
        clean_pairs: dict[str, str] = {}
        if isinstance(raw_pairs, dict):
            for k, v in raw_pairs.items():
                ks = str(k).strip()
                vs = str(v).strip()
                if ks and vs:
                    clean_pairs[ks] = vs
        elif isinstance(raw_pairs, list):
            for item in raw_pairs:
                if isinstance(item, dict):
                    ks = str(item.get("left") or item.get("key") or "").strip()
                    vs = str(item.get("right") or item.get("value") or "").strip()
                    if ks and vs:
                        clean_pairs[ks] = vs
        if len(clean_pairs) < 2:
            raise AIAssistantError("سؤال وصل‌کردنی تولیدشده کمتر از ۲ جفت معتبر داشت.")
        correct_answer = CorrectAnswer(matching_pairs=clean_pairs)

    elif q_type == QuestionType.ESSAY:
        raw_ref = ca_dict.get("essay_reference") or ca_dict.get("text")
        if raw_ref is None and isinstance(raw_ca, str):
            raw_ref = raw_ca
        essay_ref = (
            str(raw_ref or "").strip()
            or "پاسخ نمونه بر اساس معیارهای Rubric و نکات کلیدی سؤال ارزیابی شود."
        )
        if not raw_ref or not str(raw_ref).strip():
            warnings.append("پاسخ نمونه تشریحی توسط مدل خالی بود؛ متن پیش‌فرض قرار داده شد.")

        criteria: list[RubricCriterion] = []
        raw_rubric = raw.get("rubric")
        raw_criteria = raw_rubric.get("criteria") if isinstance(raw_rubric, dict) else None
        if isinstance(raw_criteria, list):
            for item in raw_criteria:
                if not isinstance(item, dict):
                    continue
                desc = str(item.get("description") or "").strip()
                pts = parse_number(str(item.get("points", "")))
                if desc and pts is not None and pts > 0:
                    criteria.append(RubricCriterion(description=desc, points=round(pts, 2)))

        if not criteria:
            criteria = [
                RubricCriterion(description="پاسخ صحیح و پوشش کامل نکات کلیدی", points=score_val)
            ]
            warnings.append("معیارهای Rubric به‌صورت پیش‌فرض تنظیم شدند؛ می‌توانید آن‌ها را ویرایش کنید.")
        else:
            total_pts = sum(c.points for c in criteria)
            if abs(total_pts - score_val) > 0.01 and total_pts > 0:
                scale = score_val / total_pts
                adjusted: list[RubricCriterion] = []
                running = 0.0
                for idx, c in enumerate(criteria):
                    if idx == len(criteria) - 1:
                        last_pt = round(max(0.01, score_val - running), 2)
                        adjusted.append(RubricCriterion(description=c.description, points=last_pt))
                    else:
                        pt = round(max(0.01, c.points * scale), 2)
                        running += pt
                        adjusted.append(RubricCriterion(description=c.description, points=pt))
                criteria = adjusted
                warnings.append("جمع امتیاز معیارهای Rubric با بارم سؤال هماهنگ‌سازی شد.")

        rubric = Rubric(criteria=criteria)
        correct_answer = CorrectAnswer(essay_reference=essay_ref)

    draft = AIQuestionDraft(
        question_text=question_text,
        question_type=q_type,
        correct_answer=correct_answer,
        max_score=score_val,
        numeric_tolerance=numeric_tolerance,
        rubric=rubric,
        options=options,
        topic=topic,
        warnings=warnings,
    )
    _check_draft_stray_scripts(draft)
    return draft


def _format_schema_example(question_type: QuestionType, max_score: float) -> str:
    if question_type == QuestionType.MULTIPLE_CHOICE:
        return json.dumps(
            {
                "question_text": "متن سؤال چهارگزینه‌ای",
                "question_type": "multiple_choice",
                "max_score": max_score,
                "topic": "نام مبحث",
                "options": ["گزینه اول", "گزینه دوم", "گزینه سوم", "گزینه چهارم"],
                "correct_answer": {"selected_option": "گزینه اول"},
            },
            ensure_ascii=False,
        )
    if question_type == QuestionType.TRUE_FALSE:
        return json.dumps(
            {
                "question_text": "یک گزاره علمی واضح",
                "question_type": "true_false",
                "max_score": max_score,
                "topic": "نام مبحث",
                "correct_answer": {"selected_option": "true"},
            },
            ensure_ascii=False,
        )
    if question_type == QuestionType.NUMERIC:
        return json.dumps(
            {
                "question_text": "مسئله عددی واضح",
                "question_type": "numeric",
                "max_score": max_score,
                "numeric_tolerance": 0.1,
                "topic": "نام مبحث",
                "correct_answer": {"numeric_value": 10, "unit": "m"},
            },
            ensure_ascii=False,
        )
    if question_type == QuestionType.SHORT_ANSWER:
        return json.dumps(
            {
                "question_text": "سؤال کوتاه و مشخص",
                "question_type": "short_answer",
                "max_score": max_score,
                "topic": "نام مبحث",
                "correct_answer": {"text": "پاسخ کوتاه و دقیق"},
            },
            ensure_ascii=False,
        )
    if question_type == QuestionType.FILL_IN_BLANK:
        return json.dumps(
            {
                "question_text": "پایتخت کشور ایران شهر ____ است و واحد پول آن ____ می‌باشد.",
                "question_type": "fill_in_blank",
                "max_score": max_score,
                "topic": "نام مبحث",
                "correct_answer": {"text": "تهران | ریال"},
            },
            ensure_ascii=False,
        )
    if question_type == QuestionType.MATCHING:
        return json.dumps(
            {
                "question_text": "موارد ستون الف را به گزینه‌های مناسب در ستون ب وصل کنید:",
                "question_type": "matching",
                "max_score": max_score,
                "topic": "نام مبحث",
                "correct_answer": {
                    "matching_pairs": {
                        "مورد اول": "پاسخ اول",
                        "مورد دوم": "پاسخ دوم",
                        "مورد سوم": "پاسخ سوم",
                    }
                },
            },
            ensure_ascii=False,
        )
    return json.dumps(
        {
            "question_text": "سؤال تشریحی تحلیلی",
            "question_type": "essay",
            "max_score": max_score,
            "topic": "نام مبحث",
            "correct_answer": {"essay_reference": "پاسخ نمونه کامل"},
            "rubric": {
                "criteria": [
                    {"description": "تعریف دقیق مفهوم", "points": round(max_score / 2, 2)},
                    {
                        "description": "مثال یا نتیجه‌گیری درست",
                        "points": round(max_score - round(max_score / 2, 2), 2),
                    },
                ]
            },
        },
        ensure_ascii=False,
    )


class AIExamAssistant:
    def __init__(self, llm_client: LLMClient) -> None:
        self._llm = llm_client

    def _call_llm_json(self, prompt: str) -> dict:
        try:
            raw_text = self._llm.complete(prompt)
        except Exception as error:
            raise AIAssistantError(
                f"ارتباط با سرویس هوش مصنوعی برقرار نشد ({type(error).__name__})."
            ) from error
        try:
            data = parse_json_response(raw_text)
        except ValueError as error:
            raise AIAssistantError(
                "خروجی هوش مصنوعی در قالب JSON معتبر نبود. لطفاً دوباره تلاش کنید."
            ) from error
        if not isinstance(data, dict):
            raise AIAssistantError("ساختار JSON دریافت‌شده از مدل معتبر نبود.")
        return data

    def generate_question(
        self,
        question_type: QuestionType,
        topic: str | None = None,
        source_text: str | None = None,
        grade_level: str | None = None,
        difficulty: DifficultyLevel = "medium",
        max_score: float | None = None,
    ) -> AIQuestionDraft:
        if question_type not in _SUPPORTED_TYPES:
            raise AIAssistantError("این نوع سؤال برای تولید هوشمند پشتیبانی نمی‌شود.")
        if not (topic and topic.strip()) and not (source_text and source_text.strip()):
            raise AIAssistantError("لطفاً موضوع سؤال یا متن منبع را وارد کنید.")

        target_score = _round_score(max_score or _DEFAULT_SCORE_BY_TYPE[question_type])
        example_json = _format_schema_example(question_type, target_score)

        source_block = (
            f"\nمتن منبع (سؤال باید دقیقاً بر اساس همین متن باشد):\n\"\"\"\n{source_text.strip()[:6000]}\n\"\"\"\n"
            if source_text and source_text.strip()
            else ""
        )
        topic_line = f"موضوع: {topic.strip()}\n" if topic and topic.strip() else ""
        grade_line = f"پایه/مقطع: {grade_level.strip()}\n" if grade_level and grade_level.strip() else ""

        prompt = (
            "تو یک معلم حرفه‌ای و طراح سؤال استاندارد فارسی هستی.\n"
            "فقط یک شیء JSON معتبر بدون هیچ متن اضافه قبل یا بعد برگردان.\n"
            f"نوع سؤال درخواستی: {_TYPE_FA[question_type]} ({question_type.value})\n"
            f"سطح دشواری: {_DIFFICULTY_FA[difficulty]}\n"
            f"بارم سؤال: {target_score}\n"
            f"{topic_line}{grade_line}{source_block}\n"
            "قوانین:\n"
            "- زبان متن سؤال، گزینه‌ها، پاسخ مرجع و Rubric باید فارسی روان و بدون غلط باشد.\n"
            "- اکیداً از حروف چینی، ژاپنی، کره‌ای یا روسی/سیریلیک استفاده نکن؛ فقط حروف فارسی و در صورت نیاز علمی کلمات/نمادهای انگلیسی مجاز است.\n"
            "- برای سؤال چهارگزینه‌ای دقیقاً ۴ گزینه متفاوت بساز و مقدار selected_option باید دقیقاً برابر یکی از عناصر options باشد.\n"
            '- برای صحیح/غلط مقدار selected_option فقط "true" یا "false" باشد.\n'
            f"- جمع points در rubric برای تشریحی باید دقیقاً برابر {target_score} باشد.\n"
            f"ساختار خروجی نمونه:\n{example_json}\n"
        )

        data = self._call_llm_json(prompt)
        return _normalize_question_draft(
            data,
            expected_type=question_type,
            fallback_max_score=target_score,
            fallback_topic=topic,
        )

    def improve_question(
        self,
        question_text: str,
        question_type: QuestionType,
        correct_answer: CorrectAnswer,
        max_score: float,
        options: list[str] | None = None,
        numeric_tolerance: float | None = None,
        rubric: Rubric | None = None,
        topic: str | None = None,
        instructions: str | None = None,
    ) -> AIQuestionImprovement:
        if not question_text.strip():
            raise AIAssistantError("برای بهبود سؤال، ابتدا صورت سؤال را وارد کنید.")

        current_obj: dict = {
            "question_text": question_text.strip(),
            "question_type": question_type.value,
            "max_score": max_score,
            "topic": topic,
            "correct_answer": correct_answer.model_dump(exclude_none=True),
        }
        if options is not None:
            current_obj["options"] = options
        if numeric_tolerance is not None:
            current_obj["numeric_tolerance"] = numeric_tolerance
        if rubric is not None:
            current_obj["rubric"] = rubric.model_dump()

        custom_note = (
            f"\nدستور ویژه معلم: {instructions.strip()}\n"
            if instructions and instructions.strip()
            else ""
        )

        prompt = (
            "تو یک ویراستار آموزشی و طراح سؤال حرفه‌ای فارسی هستی.\n"
            "سؤال زیر را از نظر نگارش فارسی، وضوح، نبود ابهام و کیفیت گزینه‌ها/پاسخ بهبود بده.\n"
            "زبان خروجی باید فارسی روان و بدون حروف چینی/ژاپنی/روسی باشد.\n"
            "معنی علمی و پاسخ صحیح سؤال را عوض نکن مگر اینکه غلط تایپی یا املایی باشد.\n"
            "فقط یک شیء JSON معتبر با دو کلید `improved` و `changes_summary` برگردان.\n"
            f"{custom_note}"
            f"سؤال فعلی:\n{json.dumps(current_obj, ensure_ascii=False)}\n\n"
            "ساختار خروجی:\n"
            '{"improved": {...همان فیلدهای question_text, question_type, max_score, topic, options (در صورت تستی), numeric_tolerance (در صورت عددی), rubric (در صورت تشریحی), correct_answer...}, '
            '"changes_summary": ["توضیح کوتاه تغییر اول", "توضیح کوتاه تغییر دوم"]}\n'
        )

        data = self._call_llm_json(prompt)
        improved_raw = data.get("improved")
        if not isinstance(improved_raw, dict):
            # ? برخی مدل‌ها فیلدها را در سطح ریشه برمی‌گردانند
            improved_raw = data

        improved = _normalize_question_draft(
            improved_raw,
            expected_type=question_type,
            fallback_max_score=max_score,
            fallback_topic=topic,
        )
        raw_changes = data.get("changes_summary")
        changes: list[str] = []
        if isinstance(raw_changes, list):
            changes = [str(item).strip() for item in raw_changes if str(item).strip()]
        if not changes:
            changes = ["نگارش و خوانایی سؤال و پاسخ بررسی و بازنویسی شد."]

        return AIQuestionImprovement(improved=improved, changes_summary=changes)

    def generate_exam(
        self,
        question_counts: dict[QuestionType, int],
        title: str | None = None,
        topic: str | None = None,
        source_text: str | None = None,
        grade_level: str | None = None,
        difficulty: DifficultyLevel = "medium",
    ) -> AIExamDraft:
        if not (topic and topic.strip()) and not (source_text and source_text.strip()):
            raise AIAssistantError("برای ساخت آزمون، موضوع یا متن منبع را وارد کنید.")

        plan_types: list[QuestionType] = []
        for q_type, count in question_counts.items():
            if q_type not in _SUPPORTED_TYPES or count <= 0:
                continue
            plan_types.extend([q_type] * min(count, 10))

        if not plan_types:
            raise AIAssistantError("حداقل تعداد یک نوع سؤال باید بیشتر از صفر باشد.")
        if len(plan_types) > 15:
            raise AIAssistantError("در هر بار ساخت آزمون با AI حداکثر ۱۵ سؤال مجاز است.")

        breakdown_lines = [
            f"- {_TYPE_FA[qt]} ({qt.value}): {sum(1 for x in plan_types if x == qt)} سؤال"
            for qt in dict.fromkeys(plan_types)
        ]
        source_block = (
            f"\nمتن منبع (تمام سؤالات باید مستقیماً از همین منبع طرح شوند):\n\"\"\"\n{source_text.strip()[:9000]}\n\"\"\"\n"
            if source_text and source_text.strip()
            else ""
        )
        topic_line = f"موضوع آزمون: {topic.strip()}\n" if topic and topic.strip() else ""
        grade_line = f"پایه/مقطع: {grade_level.strip()}\n" if grade_level and grade_level.strip() else ""

        prompt = (
            "تو یک معلم حرفه‌ای و طراح آزمون استاندارد فارسی هستی.\n"
            "بر اساس مشخصات زیر یک آزمون کامل با سؤالات متنوع و غیرتکراری طراحی کن.\n"
            "فقط یک شیء JSON معتبر با دو کلید `title` و `questions` برگردان.\n"
            f"سطح دشواری: {_DIFFICULTY_FA[difficulty]}\n"
            f"{topic_line}{grade_line}"
            f"ترکیب سؤالات:\n" + "\n".join(breakdown_lines) + "\n"
            f"{source_block}\n"
            "قوانین مهم:\n"
            "- زبان کل سؤالات، گزینه‌ها، پاسخ‌ها و معیارها باید فارسی روان باشد.\n"
            "- اکیداً از حروف چینی، ژاپنی، کره‌ای یا روسی/سیریلیک استفاده نکن.\n"
            "- هر سؤال داخل آرایه `questions` باید فیلدهای `question_text`, `question_type`, `max_score`, `topic`, `correct_answer` را داشته باشد.\n"
            "- برای `multiple_choice` آرایه `options` با ۴ گزینه بده و `correct_answer.selected_option` دقیقاً یکی از گزینه‌ها باشد.\n"
            '- برای `true_false` مقدار `correct_answer.selected_option` فقط `"true"` یا `"false"` باشد.\n'
            "- برای `numeric` حتماً `numeric_tolerance` و `correct_answer.numeric_value` بده.\n"
            "- برای `short_answer` حتماً `correct_answer.text` بده.\n"
            "- برای `fill_in_blank` در متن سؤال دقیقاً جای خالی‌ها را با `____` مشخص کن و پاسخ‌ها را در `correct_answer.text` قرار بده (اگر چند جا خالی است با `|` جدا کن، مثل `\"تهران | ریال\"`).\n"
            "- برای `matching` حداقل ۳ جفت در `correct_answer.matching_pairs` به‌شکل شیء JSON مثل `{\"مورد ۱\": \"پاسخ ۱\", \"مورد ۲\": \"پاسخ ۲\"}` بده.\n"
            "- برای `essay` حتماً هم `correct_answer.essay_reference` غیرخالی و هم `rubric.criteria` بده طوری که جمع points برابر `max_score` باشد.\n"
            'قالب خروجی: {"title": "عنوان پیشنهادی آزمون", "questions": [ ... ]}\n'
        )

        warnings: list[str] = []
        questions: list[AIQuestionDraft] = []

        try:
            data = self._call_llm_json(prompt)
            raw_list = data.get("questions")
            if isinstance(raw_list, list) and raw_list:
                for idx, item in enumerate(raw_list):
                    if not isinstance(item, dict):
                        continue
                    try:
                        expected = plan_types[idx] if idx < len(plan_types) else None
                        questions.append(
                            _normalize_question_draft(
                                item,
                                expected_type=expected,
                                fallback_topic=topic,
                            )
                        )
                    except AIAssistantError as err:
                        warnings.append(f"سؤال {idx + 1} رد شد: {err}")
            exam_title = (title and title.strip()) or str(data.get("title") or "").strip()
        except AIAssistantError as first_err:
            if "برقرار نشد" in str(first_err):
                raise first_err
            # ? Fallback برای مدل‌های کوچک‌تر (مثل 3B) که روی آرایه بزرگ JSON خطا می‌دهند:
            # ? سؤال‌ها را یکی‌یکی تولید می‌کنیم تا معلم دست خالی برنگردد.
            exam_title = (title and title.strip()) or (
                f"آزمون {topic.strip()}" if topic and topic.strip() else "آزمون طراحی‌شده با هوش مصنوعی"
            )
            warnings.append("تولید یکجای آزمون با خطا مواجه شد؛ سؤالات به‌صورت مرحله‌ای ساخته شدند.")
            for idx, q_type in enumerate(plan_types):
                try:
                    questions.append(
                        self.generate_question(
                            question_type=q_type,
                            topic=topic,
                            source_text=source_text,
                            grade_level=grade_level,
                            difficulty=difficulty,
                        )
                    )
                except AIAssistantError as q_err:
                    warnings.append(f"ساخت سؤال {idx + 1} ({_TYPE_FA[q_type]}) ناموفق بود: {q_err}")
            if not questions:
                raise first_err

        if not questions:
            raise AIAssistantError("هیچ سؤال معتبری از پاسخ هوش مصنوعی استخراج نشد.")

        final_title = (title and title.strip()) or exam_title or (
            f"آزمون {topic.strip()}" if topic and topic.strip() else "آزمون هوشمند"
        )
        return AIExamDraft(title=final_title, questions=questions, warnings=warnings)
