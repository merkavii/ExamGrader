# * ==============================================================================
# *                            NumericGrader
# * ==============================================================================

from domain.models.enums import GradingMethod, GradingStatus
from domain.models.exam import Question
from domain.models.grading_result import ConfidenceScore, GradeResult
from domain.models.student import StudentAnswer
from grading.base_grader import BaseGrader
from grading.rule_based_result import build_deterministic_result
from normalization.number_normalizer import normalize_unit


class NumericGrader(BaseGrader):
    def grade(self, question: Question, student_answer: StudentAnswer):
        student_value = student_answer.answer_content.numeric_value
        correct_value = question.correct_answer.numeric_value
        tolerance = question.numeric_tolerance or 0.0

        if student_value is None:
            return build_deterministic_result(
                question_id=question.id,
                student_id=student_answer.student_id,
                exam_id=question.exam_id,
                score=0,
                max_score=question.max_score,
                reasoning="دانش‌آموز پاسخی برای این سؤال ثبت نکرده است.",
                graded_by=self.__class__.__name__,
            )

        difference = abs(student_value - correct_value)
        is_within_tolerance = difference <= (tolerance + 1e-9)

        expected_unit = normalize_unit(question.correct_answer.unit)
        student_unit = normalize_unit(student_answer.answer_content.unit)

        if is_within_tolerance and expected_unit:
            if student_unit is None:
                return GradeResult(
                    question_id=question.id,
                    student_id=student_answer.student_id,
                    exam_id=question.exam_id,
                    score=0,
                    max_score=question.max_score,
                    reasoning=(
                        f"مقدار عددی ({student_value}) درست است، اما واحد اندازه‌گیری "
                        f"(انتظار: {expected_unit}) ثبت نشده و نیازمند بررسی معلم است."
                    ),
                    confidence=ConfidenceScore(grading_confidence=45, final_score=45),
                    status=GradingStatus.NEEDS_REVIEW,
                    grading_method=GradingMethod.RULE_BASED,
                    graded_by=self.__class__.__name__,
                )
            if student_unit != expected_unit:
                return build_deterministic_result(
                    question_id=question.id,
                    student_id=student_answer.student_id,
                    exam_id=question.exam_id,
                    score=0,
                    max_score=question.max_score,
                    reasoning=(
                        f"مقدار عددی ({student_value}) در محدوده مجاز است، اما واحد "
                        f"پاسخ ({student_unit}) با واحد صحیح ({expected_unit}) مطابقت ندارد."
                    ),
                    graded_by=self.__class__.__name__,
                )

        unit_note = f" با واحد {expected_unit}" if expected_unit and is_within_tolerance else ""
        return build_deterministic_result(
            question_id=question.id,
            student_id=student_answer.student_id,
            exam_id=question.exam_id,
            score=question.max_score if is_within_tolerance else 0,
            max_score=question.max_score,
            reasoning=(
                f"پاسخ دانش‌آموز ({student_value}{unit_note}) با اختلاف {difference:.4g} از پاسخ "
                f"صحیح ({correct_value})، در محدوده خطای مجاز (±{tolerance}) قرار دارد."
                if is_within_tolerance
                else (
                    f"پاسخ دانش‌آموز ({student_value}) با اختلاف {difference:.4g} از پاسخ "
                    f"صحیح ({correct_value})، خارج از محدوده خطای مجاز (±{tolerance}) است."
                )
            ),
            graded_by=self.__class__.__name__,
        )
