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

        reference_text = question.correct_answer.text or ""
        similarity = text_similarity(student_text, reference_text)

        if self._prefer_deterministic_match or self._llm_client is None:
            if similarity >= 0.999:
                return build_deterministic_result(
                    question_id=question.id,
                    student_id=student_answer.student_id,
                    exam_id=question.exam_id,
                    score=question.max_score,
                    max_score=question.max_score,
                    reasoning="پاسخ دانش‌آموز پس از نرمال‌سازی با پاسخ مرجع مطابقت کامل دارد.",
                    graded_by=self.__class__.__name__,
                )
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

        prompt = build_short_answer_grading_prompt(
            question_text=question.question_text,
            reference_answer=reference_text,
            student_answer=student_text,
        )

        try:
            raw_response = self._llm_client.complete(prompt)
            parsed = parse_json_response(raw_response)
            is_correct = bool(parsed["is_correct"])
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

        return build_llm_based_result(
            question_id=question.id,
            student_id=student_answer.student_id,
            exam_id=question.exam_id,
            score=question.max_score if is_correct else 0,
            max_score=question.max_score,
            reasoning=reasoning,
            grading_confidence=confidence,
            graded_by=self.__class__.__name__,
        )
