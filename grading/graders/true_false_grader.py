# * ==============================================================================
# *                          TrueFalseGrader
# * ==============================================================================

from domain.models.enums import GradingMethod, GradingStatus
from domain.models.exam import Question
from domain.models.grading_result import ConfidenceScore, GradeResult
from domain.models.student import StudentAnswer
from grading.base_grader import BaseGrader
from grading.empty_answer import is_blank_text
from grading.rule_based_result import build_deterministic_result
from normalization.text_normalizer import normalize_for_comparison

_TRUE_FALSE_NORMALIZE = {
    "true": "true",
    "t": "true",
    "yes": "true",
    "1": "true",
    "درست": "true",
    "صحیح": "true",
    "بله": "true",
    "آری": "true",
    "اری": "true",
    "false": "false",
    "f": "false",
    "no": "false",
    "0": "false",
    "غلط": "false",
    "نادرست": "false",
    "خیر": "false",
    "نه": "false",
}


class TrueFalseGrader(BaseGrader):
    def grade(self, question: Question, student_answer: StudentAnswer):
        selected = student_answer.answer_content.selected_option
        correct = question.correct_answer.selected_option

        if is_blank_text(selected):
            return build_deterministic_result(
                question_id=question.id,
                student_id=student_answer.student_id,
                exam_id=question.exam_id,
                score=0,
                max_score=question.max_score,
                reasoning="دانش‌آموز پاسخی برای این سؤال ثبت نکرده است.",
                graded_by=self.__class__.__name__,
            )

        normalized_selected = _TRUE_FALSE_NORMALIZE.get(
            normalize_for_comparison(selected)
        )
        if normalized_selected is None:
            return GradeResult(
                question_id=question.id,
                student_id=student_answer.student_id,
                exam_id=question.exam_id,
                score=0,
                max_score=question.max_score,
                reasoning=f'پاسخ "{selected}" به‌عنوان درست/غلط قابل تشخیص نیست و نیاز به بررسی معلم دارد.',
                confidence=ConfidenceScore(grading_confidence=25, final_score=25),
                status=GradingStatus.NEEDS_REVIEW,
                grading_method=GradingMethod.RULE_BASED,
                graded_by=self.__class__.__name__,
            )

        is_correct = normalized_selected == correct
        persian_label = {"true": "درست", "false": "غلط"}
        return build_deterministic_result(
            question_id=question.id,
            student_id=student_answer.student_id,
            exam_id=question.exam_id,
            score=question.max_score if is_correct else 0,
            max_score=question.max_score,
            reasoning=(
                f"پاسخ دانش‌آموز ({persian_label.get(normalized_selected, normalized_selected)}) صحیح است."
                if is_correct
                else (
                    f"پاسخ دانش‌آموز ({persian_label.get(normalized_selected, normalized_selected)}) بود؛ "
                    f"پاسخ صحیح ({persian_label.get(correct, correct)}) است."
                )
            ),
            graded_by=self.__class__.__name__,
        )
