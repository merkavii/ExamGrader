# * ==============================================================================
# *                          ShortAnswerGrader
# * ==============================================================================

import requests

from ai.json_response_parser import parse_json_response
from ai.llm_client import LLMClient
from ai.prompts.short_answer_grading_prompt import build_short_answer_grading_prompt
from domain.models.exam import Question
from domain.models.student import StudentAnswer
from grading.base_grader import BaseGrader
from grading.empty_answer import is_blank_text
from grading.llm_based_result import build_llm_based_result
from grading.rule_based_result import build_deterministic_result
from normalization.text_normalizer import text_similarity


def _round_quarter(score: float, max_score: float) -> float:
    clamped = max(0.0, min(max_score, score))
    return round(clamped * 4) / 4


class ShortAnswerGrader(BaseGrader):
    def __init__(
        self,
        llm_client: LLMClient | None = None,
        similarity_threshold: float = 0.85,
        prefer_deterministic_match: bool = False,
    ) -> None:
        self._llm_client = llm_client
        self._similarity_threshold = similarity_threshold
        self._prefer_deterministic_match = prefer_deterministic_match

    def grade(self, question: Question, student_answer: StudentAnswer):
        student_text = student_answer.answer_content.text

        if is_blank_text(student_text):
            return build_deterministic_result(
                question_id=question.id,
                student_id=student_answer.student_id,
                exam_id=question.exam_id,
                score=0,
                max_score=question.max_score,
                reasoning="دانش‌آموز پاسخی برای این سؤال ثبت نکرده است.",
                graded_by=self.__class__.__name__,
            )

        assert student_text is not None
        reference_text = question.correct_answer.text or ""
        mode = getattr(question.correct_answer, "short_answer_mode", "partial") or "partial"
        alternatives = getattr(question.correct_answer, "accepted_alternatives", None) or []

        similarity = text_similarity(student_text, reference_text)

        # ? ۱) تطابق کامل قطعی با پاسخ مرجع
        if similarity >= 0.999 and (self._prefer_deterministic_match or self._llm_client is None):
            return build_deterministic_result(
                question_id=question.id,
                student_id=student_answer.student_id,
                exam_id=question.exam_id,
                score=question.max_score,
                max_score=question.max_score,
                reasoning="پاسخ دانش‌آموز پس از نرمال‌سازی با پاسخ مرجع مطابقت کامل دارد.",
                graded_by=self.__class__.__name__,
            )

        # ? ۲) بررسی پاسخ‌های جایگزین/جزئی تعریف‌شده توسط معلم (بدون تماس با LLM)
        best_alt = None
        best_alt_sim = 0.0
        for alt in alternatives:
            alt_sim = text_similarity(student_text, alt.text)
            if alt_sim >= 0.95 and alt_sim > best_alt_sim:
                best_alt = alt
                best_alt_sim = alt_sim
        if best_alt is not None:
            awarded = _round_quarter(question.max_score * best_alt.score_ratio, question.max_score)
            pct = round(best_alt.score_ratio * 100)
            return build_deterministic_result(
                question_id=question.id,
                student_id=student_answer.student_id,
                exam_id=question.exam_id,
                score=awarded,
                max_score=question.max_score,
                reasoning=(
                    f"مطابق با پاسخ جایگزین تعریف‌شده توسط معلم («{best_alt.text}»، {pct}٪ بارم)."
                ),
                graded_by=self.__class__.__name__,
            )

        # ? ۳) حالت strict یا نبود LLM: مدیریت شباهت و غلط تایپی نزدیک
        if mode == "strict":
            if similarity >= 0.999:
                return build_deterministic_result(
                    question_id=question.id,
                    student_id=student_answer.student_id,
                    exam_id=question.exam_id,
                    score=question.max_score,
                    max_score=question.max_score,
                    reasoning="پاسخ دقیقاً مطابق پاسخ مرجع است (حالت سخت‌گیرانه).",
                    graded_by=self.__class__.__name__,
                )
            if similarity >= 0.72:
                return build_llm_based_result(
                    question_id=question.id,
                    student_id=student_answer.student_id,
                    exam_id=question.exam_id,
                    score=0,
                    max_score=question.max_score,
                    reasoning=(
                        f"در حالت سخت‌گیرانه تطابق دقیق برقرار نیست اما شباهت بالایی ({round(similarity * 100)}٪) دیده شد؛ "
                        "برای بررسی غلط تایپی احتمالی به صف بازبینی ارجاع شد."
                    ),
                    grading_confidence=55.0,
                    graded_by=self.__class__.__name__,
                )
            return build_deterministic_result(
                question_id=question.id,
                student_id=student_answer.student_id,
                exam_id=question.exam_id,
                score=0,
                max_score=question.max_score,
                reasoning="پاسخ با قالب دقیق مورد انتظار مطابقت ندارد (حالت سخت‌گیرانه).",
                graded_by=self.__class__.__name__,
            )

        if self._prefer_deterministic_match or self._llm_client is None:
            if similarity >= self._similarity_threshold:
                conf = round(similarity * 100, 2)
                return build_llm_based_result(
                    question_id=question.id,
                    student_id=student_answer.student_id,
                    exam_id=question.exam_id,
                    score=question.max_score,
                    max_score=question.max_score,
                    reasoning=f"تطابق متنی بالا با پاسخ مرجع (شباهت {round(similarity * 100)}٪).",
                    grading_confidence=conf,
                    graded_by=self.__class__.__name__,
                )
            if self._llm_client is None:
                conf = round(similarity * 100, 2)
                return build_llm_based_result(
                    question_id=question.id,
                    student_id=student_answer.student_id,
                    exam_id=question.exam_id,
                    score=0,
                    max_score=question.max_score,
                    reasoning=(
                        f"شباهت متنی ({round(similarity * 100)}٪) کمتر از آستانه اطمینان است "
                        "و بدون مدل زبانی نیاز به بررسی معلم دارد."
                    ),
                    grading_confidence=min(conf, 60.0),
                    graded_by=self.__class__.__name__,
                )

        # ? ۴) ارزیابی معنایی با LLM (پشتیبانی از score_ratio و سازگاری با is_correct)
        prompt = build_short_answer_grading_prompt(
            question_text=question.question_text,
            reference_answer=reference_text,
            student_answer=student_text,
            mode=mode,
        )

        try:
            raw_response = self._llm_client.complete(prompt)
            parsed = parse_json_response(raw_response)
            if "score_ratio" in parsed and parsed["score_ratio"] is not None:
                ratio = max(0.0, min(1.0, float(parsed["score_ratio"])))
            elif "is_correct" in parsed:
                ratio = 1.0 if bool(parsed["is_correct"]) else 0.0
            else:
                raise KeyError("missing score_ratio/is_correct")
            confidence = max(0.0, min(100.0, float(parsed["confidence"])))
            reasoning = str(parsed.get("reasoning") or "").strip()
            if not reasoning:
                reasoning = "ارزیابی معنایی پاسخ انجام شد."
                confidence = min(confidence, 50.0)
        except (
            ValueError,
            KeyError,
            TypeError,
            ConnectionError,
            TimeoutError,
            OSError,
            requests.exceptions.RequestException,
        ) as error:
            return build_llm_based_result(
                question_id=question.id,
                student_id=student_answer.student_id,
                exam_id=question.exam_id,
                score=0,
                max_score=question.max_score,
                reasoning=f"خطا در دریافت یا تفسیر پاسخ مدل: {error}",
                grading_confidence=0,
                graded_by=self.__class__.__name__,
            )

        # ? اگر نمره جزئی است و پاسخ خیلی به مرجع شبیه بوده (مثل غلط املایی flot)،
        # ? اطمینان را طوری می‌سنجیم که معلم بتواند موارد مرزی را در صف بازبینی ببیند.
        if 0.0 < ratio < 1.0:
            score = _round_quarter(question.max_score * ratio, question.max_score)
            confidence = min(confidence, 68.0)
        else:
            score = question.max_score if ratio >= 0.999 else 0.0

        return build_llm_based_result(
            question_id=question.id,
            student_id=student_answer.student_id,
            exam_id=question.exam_id,
            score=score,
            max_score=question.max_score,
            reasoning=reasoning,
            grading_confidence=confidence,
            graded_by=self.__class__.__name__,
        )
