# * ==============================================================================
# *                   Tests: Upgraded Graders & Error Handling
# * ==============================================================================

import requests

from ai.llm_client import LLMClient
from domain.models.enums import AnswerSource, GradingStatus, QuestionType
from domain.models.exam import CorrectAnswer, Question
from domain.models.rubric import Rubric, RubricCriterion
from domain.models.student import AnswerContent, StudentAnswer
from grading.graders.essay_grader import EssayGrader
from grading.graders.multiple_choice_grader import MultipleChoiceGrader
from grading.graders.numeric_grader import NumericGrader
from grading.graders.short_answer_grader import ShortAnswerGrader
from grading.graders.true_false_grader import TrueFalseGrader
from tests.unit.fakes import FakeLLMClient


class _TimeoutLLMClient(LLMClient):
    def complete(self, prompt: str) -> str:
        raise requests.exceptions.ReadTimeout("Ollama read timed out")


class _HTTPErrorLLMClient(LLMClient):
    def complete(self, prompt: str) -> str:
        raise requests.exceptions.HTTPError("404 Model Not Found")


def test_multiple_choice_supports_option_letters_and_numbers():
    q = Question(
        id="q1",
        exam_id="e1",
        question_text="پایتخت ایران؟",
        question_type=QuestionType.MULTIPLE_CHOICE,
        correct_answer=CorrectAnswer(selected_option="تهران"),
        options=["اصفهان", "تهران", "شیراز"],
        max_score=2,
    )
    for label in ("ب", "B", "۲", "2", "تهران"):
        ans = StudentAnswer(
            exam_id="e1",
            student_id="s1",
            question_id="q1",
            answer_content=AnswerContent(selected_option=label),
            source=AnswerSource.IMAGE,
        )
        assert MultipleChoiceGrader().grade(q, ans).score == 2


def test_true_false_normalizes_variants_and_flags_unknown():
    q = Question(
        id="q1",
        exam_id="e1",
        question_text="آیا زمین گرد است؟",
        question_type=QuestionType.TRUE_FALSE,
        correct_answer=CorrectAnswer(selected_option="true"),
        max_score=1,
    )
    for variant in ("درست", "صحیح", "T", "1", "بله"):
        ans = StudentAnswer(
            exam_id="e1",
            student_id="s1",
            question_id="q1",
            answer_content=AnswerContent(selected_option=variant),
            source=AnswerSource.MANUAL,
        )
        assert TrueFalseGrader().grade(q, ans).score == 1

    unknown = StudentAnswer(
        exam_id="e1",
        student_id="s1",
        question_id="q1",
        answer_content=AnswerContent(selected_option="شاید"),
        source=AnswerSource.IMAGE,
    )
    res = TrueFalseGrader().grade(q, unknown)
    assert res.score == 0
    assert res.status == GradingStatus.NEEDS_REVIEW


def test_numeric_grader_checks_units_when_defined():
    q = Question(
        id="q1",
        exam_id="e1",
        question_text="طول میز؟",
        question_type=QuestionType.NUMERIC,
        correct_answer=CorrectAnswer(numeric_value=120, unit="cm"),
        numeric_tolerance=1,
        max_score=2,
    )
    ok = StudentAnswer(
        exam_id="e1",
        student_id="s1",
        question_id="q1",
        answer_content=AnswerContent(numeric_value=120.5, unit="سانتی‌متر"),
        source=AnswerSource.MANUAL,
    )
    assert NumericGrader().grade(q, ok).score == 2

    wrong_unit = StudentAnswer(
        exam_id="e1",
        student_id="s1",
        question_id="q1",
        answer_content=AnswerContent(numeric_value=120, unit="m"),
        source=AnswerSource.MANUAL,
    )
    assert NumericGrader().grade(q, wrong_unit).score == 0

    missing_unit = StudentAnswer(
        exam_id="e1",
        student_id="s1",
        question_id="q1",
        answer_content=AnswerContent(numeric_value=120),
        source=AnswerSource.MANUAL,
    )
    missing_res = NumericGrader().grade(q, missing_unit)
    assert missing_res.score == 0
    assert missing_res.status == GradingStatus.NEEDS_REVIEW


def test_short_answer_deterministic_fast_path_and_http_error_handling():
    q = Question(
        id="q1",
        exam_id="e1",
        question_text="پایتخت ایران؟",
        question_type=QuestionType.SHORT_ANSWER,
        correct_answer=CorrectAnswer(text="تهران"),
        max_score=2,
    )
    ans = StudentAnswer(
        exam_id="e1",
        student_id="s1",
        question_id="q1",
        answer_content=AnswerContent(text="تهران!"),
        source=AnswerSource.MANUAL,
    )
    fast_res = ShortAnswerGrader(
        _TimeoutLLMClient(), prefer_deterministic_match=True
    ).grade(q, ans)
    assert fast_res.score == 2
    assert fast_res.status == GradingStatus.GRADED

    # Non-matching text hitting HTTP error must gracefully become NEEDS_REVIEW
    diff_ans = StudentAnswer(
        exam_id="e1",
        student_id="s1",
        question_id="q1",
        answer_content=AnswerContent(text="پایتخت قدیمی"),
        source=AnswerSource.MANUAL,
    )
    err_res = ShortAnswerGrader(_HTTPErrorLLMClient()).grade(q, diff_ans)
    assert err_res.status == GradingStatus.NEEDS_REVIEW


def test_essay_grader_handles_timeout_and_clamps_negative_or_overshoot():
    q = Question(
        id="q1",
        exam_id="e1",
        question_text="توضیح دهید",
        question_type=QuestionType.ESSAY,
        correct_answer=CorrectAnswer(essay_reference="مرجع"),
        rubric=Rubric(criteria=[RubricCriterion(description="معیار ۱", points=2)]),
        max_score=2,
    )
    ans = StudentAnswer(
        exam_id="e1",
        student_id="s1",
        question_id="q1",
        answer_content=AnswerContent(text="پاسخ"),
        source=AnswerSource.MANUAL,
    )
    timeout_res = EssayGrader(_TimeoutLLMClient()).grade(q, ans)
    assert timeout_res.status == GradingStatus.NEEDS_REVIEW

    weird_llm = FakeLLMClient(
        '{"criteria_scores": [{"description": "معیار ۱", "points_awarded": -3}], "reasoning": "تست", "confidence": 150}'
    )
    clamped = EssayGrader(weird_llm).grade(q, ans)
    assert clamped.score == 0
    assert clamped.confidence.grading_confidence == 100
