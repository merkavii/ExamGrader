# * ==============================================================================
# *    Tests: FallbackLLMClient, ShortAnswer Modes, FillInBlank, Matching & Multi
# * ==============================================================================

from unittest.mock import MagicMock, patch

from ai.fallback_provider import FallbackLLMClient
from domain.models.enums import AnswerSource, GradingStatus, QuestionType
from domain.models.exam import AcceptedAlternative, CorrectAnswer, Question
from domain.models.student import AnswerContent, StudentAnswer
from extraction.answer_sheet_extractor import (
    AnswerSheetExtractionResult,
    ExtractedAnswer,
)
from grading.graders.fill_in_blank_grader import FillInBlankGrader
from grading.graders.matching_grader import MatchingGrader
from grading.graders.short_answer_grader import ShortAnswerGrader
from grading.orchestrator import GradingOrchestrator
from ocr.gemini_vision_client import extract_exam_sheet_multi_with_gemini


def _answer(q: Question, content: AnswerContent) -> StudentAnswer:
    return StudentAnswer(
        exam_id=q.exam_id,
        student_id="s1",
        question_id=q.id,
        answer_content=content,
        source=AnswerSource.MANUAL,
    )


def test_fallback_llm_client_switches_on_error() -> None:
    failing = MagicMock()
    failing.complete.side_effect = RuntimeError("rate limit 429")
    working = MagicMock()
    working.complete.return_value = "OK"

    client = FallbackLLMClient([("p1", failing), ("p2", working)])
    assert client.complete("hello") == "OK"
    failing.complete.assert_called_once()
    working.complete.assert_called_once()


def test_short_answer_strict_partial_and_alternatives() -> None:
    llm = MagicMock()
    grader = ShortAnswerGrader(llm_client=llm)

    # 1) accepted_alternatives without calling LLM
    q_alt = Question(
        exam_id="e1",
        question_text="خروجی print(type(12.5)) چیست؟",
        question_type=QuestionType.SHORT_ANSWER,
        correct_answer=CorrectAnswer(
            text="<class 'float'>",
            short_answer_mode="partial",
            accepted_alternatives=[AcceptedAlternative(text="float", score_ratio=0.67)],
        ),
        max_score=1.5,
    )
    res_alt = grader.grade(q_alt, _answer(q_alt, AnswerContent(text="float")))
    assert res_alt.score == 1.0
    llm.complete.assert_not_called()

    # 2) strict mode sends close typo to needs_review (confidence 55)
    q_strict = Question(
        exam_id="e1",
        question_text="خروجی print(type(12.5)) چیست؟",
        question_type=QuestionType.SHORT_ANSWER,
        correct_answer=CorrectAnswer(
            text="<class 'float'>",
            short_answer_mode="strict",
        ),
        max_score=1.5,
    )
    res_typo = grader.grade(q_strict, _answer(q_strict, AnswerContent(text="<class 'flot'>")))
    assert res_typo.confidence.grading_confidence < 70

    # 3) partial mode uses score_ratio from LLM
    llm.complete.return_value = '{"score_ratio": 0.67, "is_correct": false, "reasoning": "نوع داده درست است.", "confidence": 90}'
    res_partial = grader.grade(q_alt, _answer(q_alt, AnswerContent(text="نوع float")))
    assert res_partial.score == 1.0
    assert res_partial.confidence.grading_confidence <= 70


def test_fill_in_blank_single_and_multi_blank() -> None:
    grader = FillInBlankGrader()

    q_single = Question(
        exam_id="e1",
        question_text="پایتخت ایران ___ است.",
        question_type=QuestionType.FILL_IN_BLANK,
        correct_answer=CorrectAnswer(text="تهران"),
        max_score=2.0,
    )
    assert grader.grade(q_single, _answer(q_single, AnswerContent(text="تهران"))).score == 2.0
    assert grader.grade(q_single, _answer(q_single, AnswerContent(text="شیراز"))).score == 0.0

    q_multi = Question(
        exam_id="e1",
        question_text="___ پایتخت ___ است.",
        question_type=QuestionType.FILL_IN_BLANK,
        correct_answer=CorrectAnswer(text="تهران | ایران"),
        max_score=2.0,
    )
    half = grader.grade(q_multi, _answer(q_multi, AnswerContent(text="تهران | عراق")))
    assert half.score == 1.0


def test_matching_grader_and_orchestrator_registration() -> None:
    grader = MatchingGrader()
    q = Question(
        exam_id="e1",
        question_text="موارد مرتبط را وصل کنید",
        question_type=QuestionType.MATCHING,
        correct_answer=CorrectAnswer(
            matching_pairs={"ایران": "تهران", "فرانسه": "پاریس", "ژاپن": "توکیو"}
        ),
        max_score=3.0,
    )
    partial = grader.grade(
        q,
        _answer(
            q,
            AnswerContent(
                matching_pairs={"ایران": "تهران", "فرانسه": "پاریس", "ژاپن": "لندن"}
            ),
        ),
    )
    assert partial.score == 2.0

    orch = GradingOrchestrator()
    res = orch.grade_question(
        q,
        _answer(
            q,
            AnswerContent(
                matching_pairs={"ایران": "تهران", "فرانسه": "پاریس", "ژاپن": "توکیو"}
            ),
        ),
    )
    assert res.score == 3.0
    assert res.status == GradingStatus.GRADED


def test_extract_exam_sheet_multi_merges_best_confidence() -> None:
    q1 = Question(
        exam_id="e1",
        question_text="Q1",
        question_type=QuestionType.SHORT_ANSWER,
        correct_answer=CorrectAnswer(text="A1"),
        max_score=1.0,
    )
    q2 = Question(
        exam_id="e1",
        question_text="Q2",
        question_type=QuestionType.SHORT_ANSWER,
        correct_answer=CorrectAnswer(text="A2"),
        max_score=1.0,
    )

    page1 = AnswerSheetExtractionResult(
        image_quality_score=80.0,
        quality_issues=[],
        extracted_answers=[
            ExtractedAnswer(
                question_id=q1.id,
                raw_text="A1",
                suggested_answer=AnswerContent(text="A1"),
                extraction_confidence=92.0,
                image_quality=80.0,
            ),
            ExtractedAnswer(
                question_id=q2.id,
                raw_text="",
                suggested_answer=AnswerContent(),
                extraction_confidence=0.0,
                image_quality=80.0,
            ),
        ],
    )
    page2 = AnswerSheetExtractionResult(
        image_quality_score=90.0,
        quality_issues=[],
        extracted_answers=[
            ExtractedAnswer(
                question_id=q1.id,
                raw_text="A1?",
                suggested_answer=AnswerContent(text="A1?"),
                extraction_confidence=50.0,
                image_quality=90.0,
            ),
            ExtractedAnswer(
                question_id=q2.id,
                raw_text="A2",
                suggested_answer=AnswerContent(text="A2"),
                extraction_confidence=88.0,
                image_quality=90.0,
            ),
        ],
    )

    with patch(
        "ocr.gemini_vision_client.extract_exam_sheet_with_gemini",
        side_effect=[page1, page2],
    ):
        merged = extract_exam_sheet_multi_with_gemini(
            [(b"1", "image/png"), (b"2", "image/png")],
            [q1, q2],
        )
        by_id = {a.question_id: a for a in merged.extracted_answers}
        assert by_id[q1.id].raw_text == "A1"
        assert by_id[q2.id].raw_text == "A2"
        assert merged.image_quality_score == 85.0
