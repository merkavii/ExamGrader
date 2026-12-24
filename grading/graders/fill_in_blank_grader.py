# * ==============================================================================
# *                          FillInBlankGrader
# * ==============================================================================
# ? پشتیبانی از جای خالی تکی و چندتایی (جداشده با | یا , یا ،).

import re

from domain.models.exam import Question
from domain.models.student import StudentAnswer
from grading.base_grader import BaseGrader
from grading.empty_answer import is_blank_text
from grading.llm_based_result import build_llm_based_result
from grading.rule_based_result import build_deterministic_result
from normalization.text_normalizer import normalize_text, text_similarity

_SPLIT_RE = re.compile(r"\s*[|,،;؛]\s*")


def _split_blanks(text: str) -> list[str]:
    parts = [p.strip() for p in _SPLIT_RE.split(text.strip()) if p.strip()]
    return parts


class FillInBlankGrader(BaseGrader):
    def grade(self, question: Question, student_answer: StudentAnswer):
        raw_student = student_answer.answer_content.text
        if is_blank_text(raw_student):
            return build_deterministic_result(
                question_id=question.id,
                student_id=student_answer.student_id,
                exam_id=question.exam_id,
                score=0,
                max_score=question.max_score,
                reasoning="دانش‌آموز پاسخی برای جای خالی ثبت نکرده است.",
                graded_by=self.__class__.__name__,
            )

        assert raw_student is not None
        raw_ref = question.correct_answer.text or ""
        mode = getattr(question.correct_answer, "short_answer_mode", "partial") or "partial"
        alternatives = getattr(question.correct_answer, "accepted_alternatives", None) or []

        # ? اگر تک‌جای‌خالی باشد، ابتدا پاسخ‌های جایگزین معلم بررسی می‌شود
        ref_parts = _split_blanks(raw_ref)
        stu_parts = _split_blanks(raw_student)

        if len(ref_parts) <= 1:
            norm_stu = normalize_text(raw_student)
            norm_ref = normalize_text(raw_ref)
            if norm_stu == norm_ref:
                return build_deterministic_result(
                    question_id=question.id,
                    student_id=student_answer.student_id,
                    exam_id=question.exam_id,
                    score=question.max_score,
                    max_score=question.max_score,
                    reasoning="پاسخ جای خالی کاملاً صحیح است.",
                    graded_by=self.__class__.__name__,
                )
            for alt in alternatives:
                if text_similarity(raw_student, alt.text) >= 0.95:
                    awarded = round(question.max_score * alt.score_ratio * 4) / 4
                    return build_deterministic_result(
                        question_id=question.id,
                        student_id=student_answer.student_id,
                        exam_id=question.exam_id,
                        score=awarded,
                        max_score=question.max_score,
                        reasoning=f"مطابق پاسخ جایگزین تعریف‌شده توسط معلم («{alt.text}»).",
                        graded_by=self.__class__.__name__,
                    )
            sim = text_similarity(raw_student, raw_ref)
            if sim >= 0.85 and mode != "strict":
                return build_llm_based_result(
                    question_id=question.id,
                    student_id=student_answer.student_id,
                    exam_id=question.exam_id,
                    score=question.max_score,
                    max_score=question.max_score,
                    reasoning=f"پاسخ جای خالی با شباهت بالا ({round(sim * 100)}٪) پذیرفته شد.",
                    grading_confidence=round(sim * 100, 2),
                    graded_by=self.__class__.__name__,
                )
            if sim >= 0.72:
                return build_llm_based_result(
                    question_id=question.id,
                    student_id=student_answer.student_id,
                    exam_id=question.exam_id,
                    score=0,
                    max_score=question.max_score,
                    reasoning=(
                        f"پاسخ جای خالی («{raw_student}») شباهت ({round(sim * 100)}٪) به «{raw_ref}» دارد؛ "
                        "برای بررسی غلط املایی به صف بازبینی ارجاع شد."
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
                reasoning=f"پاسخ جای خالی نادرست است (پاسخ صحیح: «{raw_ref}»).",
                graded_by=self.__class__.__name__,
            )

        # ? چند جای خالی: نمره‌دهی نسبتی بر اساس تعداد جای خالی صحیح
        total = len(ref_parts)
        correct_count = 0
        details: list[str] = []
        for idx, ref_val in enumerate(ref_parts):
            stu_val = stu_parts[idx] if idx < len(stu_parts) else ""
            if not stu_val:
                details.append(f"جای خالی {idx + 1}: بدون پاسخ")
                continue
            sim = text_similarity(stu_val, ref_val)
            if sim >= (0.999 if mode == "strict" else 0.85):
                correct_count += 1
                details.append(f"جای خالی {idx + 1}: صحیح")
            else:
                details.append(f"جای خالی {idx + 1}: نادرست («{stu_val}» ≠ «{ref_val}»)")

        score = round((question.max_score * (correct_count / total)) * 4) / 4
        return build_deterministic_result(
            question_id=question.id,
            student_id=student_answer.student_id,
            exam_id=question.exam_id,
            score=score,
            max_score=question.max_score,
            reasoning=f"{correct_count} از {total} جای خالی صحیح ({' · '.join(details)}).",
            graded_by=self.__class__.__name__,
        )
