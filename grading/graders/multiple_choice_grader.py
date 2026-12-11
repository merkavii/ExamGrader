# * ==============================================================================
# *                        MultipleChoiceGrader
# * ==============================================================================
# ? مقایسه مستقیم گزینه انتخابی دانش‌آموز با گزینه صحیح - بدون نیاز به AI.

from domain.models.exam import Question
from domain.models.student import StudentAnswer
from grading.base_grader import BaseGrader
from grading.empty_answer import is_blank_text
from grading.rule_based_result import build_deterministic_result
from normalization.text_normalizer import normalize_for_comparison

_OPTION_INDEX_LABELS: list[tuple[str, ...]] = [
    ("a", "1", "۱", "الف"),
    ("b", "2", "۲", "ب"),
    ("c", "3", "۳", "ج", "پ"),
    ("d", "4", "۴", "د", "ت"),
    ("e", "5", "۵", "ه"),
    ("f", "6", "۶", "و"),
]


class MultipleChoiceGrader(BaseGrader):
    @staticmethod
    def _resolve_option(raw_selected: str, options: list[str] | None) -> str:
        comp = normalize_for_comparison(raw_selected)
        if not options:
            return raw_selected.strip()
        for option in options:
            if normalize_for_comparison(option) == comp:
                return option
        for idx, option in enumerate(options):
            if idx < len(_OPTION_INDEX_LABELS) and comp in _OPTION_INDEX_LABELS[idx]:
                return option
        return raw_selected.strip()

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

        resolved_selected = self._resolve_option(selected, question.options)
        is_correct = normalize_for_comparison(resolved_selected) == normalize_for_comparison(
            correct or ""
        )
        return build_deterministic_result(
            question_id=question.id,
            student_id=student_answer.student_id,
            exam_id=question.exam_id,
            score=question.max_score if is_correct else 0,
            max_score=question.max_score,
            reasoning=(
                f'پاسخ دانش‌آموز "{resolved_selected}" با پاسخ صحیح "{correct}" مطابقت دارد.'
                if is_correct
                else f'پاسخ دانش‌آموز "{resolved_selected}" بود؛ پاسخ صحیح "{correct}" است.'
            ),
            graded_by=self.__class__.__name__,
        )
