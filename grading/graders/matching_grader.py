# * ==============================================================================
# *                           MatchingGrader
# * ==============================================================================
# ? نمره‌دهی نسبتی برای سؤالات وصل‌کردنی بر اساس تعداد جفت‌های صحیح.

from domain.models.exam import Question
from domain.models.student import StudentAnswer
from grading.base_grader import BaseGrader
from grading.rule_based_result import build_deterministic_result
from normalization.text_normalizer import normalize_text


class MatchingGrader(BaseGrader):
    def grade(self, question: Question, student_answer: StudentAnswer):
        expected = question.correct_answer.matching_pairs or {}
        submitted = student_answer.answer_content.matching_pairs or {}

        if not expected:
            return build_deterministic_result(
                question_id=question.id,
                student_id=student_answer.student_id,
                exam_id=question.exam_id,
                score=0,
                max_score=question.max_score,
                reasoning="کلید پاسخ برای این سؤال وصل‌کردنی تعریف نشده است.",
                graded_by=self.__class__.__name__,
            )

        if not submitted:
            return build_deterministic_result(
                question_id=question.id,
                student_id=student_answer.student_id,
                exam_id=question.exam_id,
                score=0,
                max_score=question.max_score,
                reasoning="دانش‌آموز پاسخی برای سؤال وصل‌کردنی ثبت نکرده است.",
                graded_by=self.__class__.__name__,
            )

        norm_submitted = {
            normalize_text(str(k)): normalize_text(str(v))
            for k, v in submitted.items()
            if str(v).strip()
        }

        total = len(expected)
        correct = 0
        notes: list[str] = []
        for left, right in expected.items():
            norm_left = normalize_text(str(left))
            norm_right = normalize_text(str(right))
            stu_right = norm_submitted.get(norm_left)
            if stu_right == norm_right:
                correct += 1
                notes.append(f"{left} ← صحیح")
            elif stu_right is None:
                notes.append(f"{left} ← بدون پاسخ")
            else:
                notes.append(f"{left} ← نادرست")

        score = round((question.max_score * (correct / total)) * 4) / 4
        return build_deterministic_result(
            question_id=question.id,
            student_id=student_answer.student_id,
            exam_id=question.exam_id,
            score=score,
            max_score=question.max_score,
            reasoning=f"{correct} از {total} جفت صحیح ({' · '.join(notes)}).",
            graded_by=self.__class__.__name__,
        )
