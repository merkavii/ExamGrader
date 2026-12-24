# * ==============================================================================
# *                          GradingOrchestrator
# * ==============================================================================
# ? این کلاس بر اساس question_type، Grader مناسب را از یک Registry انتخاب
# ? و صدا می‌زند. این پیاده‌سازی Strategy Pattern است.
#
# ! این کلاس نباید منطق نمره‌دهی هیچ نوع سؤالی را مستقیماً پیاده‌سازی کند -
# ! فقط مسئول "انتخاب" است، نه "تصحیح".

from domain.models.enums import QuestionType
from domain.models.exam import Question
from domain.models.grading_result import GradeResult
from domain.models.student import StudentAnswer
from ai.llm_client import LLMClient
from grading.base_grader import BaseGrader
from grading.empty_answer import is_answer_empty
from grading.graders.essay_grader import EssayGrader
from grading.graders.fill_in_blank_grader import FillInBlankGrader
from grading.graders.matching_grader import MatchingGrader
from grading.graders.multiple_choice_grader import MultipleChoiceGrader
from grading.graders.numeric_grader import NumericGrader
from grading.graders.short_answer_grader import ShortAnswerGrader
from grading.graders.true_false_grader import TrueFalseGrader
from grading.rule_based_result import build_deterministic_result


class UnsupportedQuestionTypeError(Exception):
    """? برای انواع سؤالی که هنوز Grader ندارند (مثلاً Matching در فاز ۳)."""


class GradingOrchestrator:
    def __init__(
        self,
        graders: dict[QuestionType, BaseGrader] | None = None,
        llm_client: LLMClient | None = None,
        short_answer_similarity_threshold: float = 0.85,
        prefer_deterministic_short_answer: bool = False,
    ) -> None:
        # ? اگر graders صریحاً داده شود (مثلاً در تست‌ها)، همان استفاده می‌شود
        # ? و llm_client نادیده گرفته می‌شود - کنترل کامل دست صداکننده است.
        if graders is not None:
            self._graders: dict[QuestionType, BaseGrader] = graders
            return

        self._graders = {
            QuestionType.MULTIPLE_CHOICE: MultipleChoiceGrader(),
            QuestionType.TRUE_FALSE: TrueFalseGrader(),
            QuestionType.NUMERIC: NumericGrader(),
            QuestionType.FILL_IN_BLANK: FillInBlankGrader(),
            QuestionType.MATCHING: MatchingGrader(),
        }

        if llm_client is not None:
            self._graders[QuestionType.SHORT_ANSWER] = ShortAnswerGrader(
                llm_client,
                similarity_threshold=short_answer_similarity_threshold,
                prefer_deterministic_match=prefer_deterministic_short_answer,
            )
            self._graders[QuestionType.ESSAY] = EssayGrader(llm_client)

    def grade_question(
        self, question: Question, student_answer: StudentAnswer
    ) -> GradeResult:
        # ! اطمینان از این‌که پاسخ واقعاً متعلق به همین سؤال است - جلوگیری از
        # ! باگ ظریف که یک StudentAnswer اشتباه به Grader سؤال دیگری داده شود.
        if student_answer.question_id != question.id:
            raise ValueError(
                f"StudentAnswer.question_id ({student_answer.question_id}) does not "
                f"match Question.id ({question.id})"
            )

        # ? تشخیص پاسخ خالی همیشه قبل از انتخاب/فراخوانی Grader انجام می‌شود -
        # ? یعنی قبل از هر تماس احتمالی با LLM. حتی برای نوعی که هنوز Grader
        # ? واقعی ندارد (مثلاً MATCHING)، پاسخ خالی نیازی به آن Grader ندارد.
        if is_answer_empty(question.question_type, student_answer.answer_content):
            return build_deterministic_result(
                question_id=question.id,
                student_id=student_answer.student_id,
                exam_id=question.exam_id,
                score=0,
                max_score=question.max_score,
                reasoning="دانش‌آموز پاسخی برای این سؤال ثبت نکرده است.",
                # ? نام مجزا و شفاف: هیچ Grader تخصصی‌ای اینجا اجرا نشده -
                # ? برای Audit/تحلیل بعدی روشن باشد این نمره از کجا آمده.
                graded_by="EmptyAnswerHandler",
            )

        grader = self._graders.get(question.question_type)
        if grader is None:
            raise UnsupportedQuestionTypeError(
                f"No grader registered for question_type={question.question_type}"
            )

        return grader.grade(question, student_answer)
