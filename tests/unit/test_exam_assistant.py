# * ==============================================================================
# *                   Unit Tests: AI Exam & Question Assistant
# * ==============================================================================

import json
import pytest

from ai.exam_assistant import AIAssistantError, AIExamAssistant
from ai.json_response_parser import parse_json_response
from ai.llm_client import LLMClient
from domain.models.enums import QuestionType
from domain.models.exam import CorrectAnswer


class FakeLLM(LLMClient):
    def __init__(self, responses: list[str] | None = None, error: Exception | None = None) -> None:
        self._responses = list(responses or [])
        self._error = error
        self.calls: list[str] = []

    def complete(self, prompt: str) -> str:
        self.calls.append(prompt)
        if self._error:
            raise self._error
        return self._responses.pop(0)


def test_parse_json_response_extracts_object_from_surrounding_prose():
    raw = 'این هم خروجی مورد نظر:\n{"question_text": "سوال تست"}\nامیدوارم مفید باشد.'
    parsed = parse_json_response(raw)
    assert parsed == {"question_text": "سوال تست"}


def test_generate_multiple_choice_normalizes_mismatched_correct_option():
    fake = FakeLLM(
        [
            json.dumps(
                {
                    "question_text": "پایتخت ایران چیست؟",
                    "question_type": "multiple_choice",
                    "max_score": 2,
                    "options": ["تهران", "شیراز", "تبریز", "اصفهان"],
                    "correct_answer": {"selected_option": "مشهد"},
                },
                ensure_ascii=False,
            )
        ]
    )
    draft = AIExamAssistant(fake).generate_question(
        question_type=QuestionType.MULTIPLE_CHOICE,
        topic="جغرافیا",
    )
    assert draft.correct_answer.selected_option == "تهران"
    assert len(draft.warnings) == 1


def test_generate_essay_repairs_rubric_sum_to_match_max_score():
    fake = FakeLLM(
        [
            json.dumps(
                {
                    "question_text": "فتوسنتز را توضیح دهید.",
                    "question_type": "essay",
                    "max_score": 4,
                    "correct_answer": {"essay_reference": "فرآیند ساخت غذا با نور خورشید"},
                    "rubric": {
                        "criteria": [
                            {"description": "تعریف", "points": 1},
                            {"description": "مثال", "points": 1},
                        ]
                    },
                },
                ensure_ascii=False,
            )
        ]
    )
    draft = AIExamAssistant(fake).generate_question(
        question_type=QuestionType.ESSAY,
        source_text="گیاهان با نور خورشید فتوسنتز انجام می‌دهند.",
        max_score=4,
    )
    assert draft.rubric is not None
    assert abs(sum(c.points for c in draft.rubric.criteria) - 4.0) < 0.01
    assert any("Rubric" in w for w in draft.warnings)


def test_generate_true_false_and_numeric_with_persian_digits():
    fake = FakeLLM(
        [
            json.dumps(
                {
                    "question_text": "خورشید یک ستاره است.",
                    "question_type": "true_false",
                    "max_score": 1,
                    "correct_answer": {"selected_option": "صحیح"},
                },
                ensure_ascii=False,
            ),
            json.dumps(
                {
                    "question_text": "حاصل ۱۰ + ۵ چیست؟",
                    "question_type": "numeric",
                    "max_score": 2,
                    "numeric_tolerance": "۰.۵",
                    "correct_answer": {"numeric_value": "۱۵", "unit": "عدد"},
                },
                ensure_ascii=False,
            ),
        ]
    )
    assistant = AIExamAssistant(fake)
    tf = assistant.generate_question(question_type=QuestionType.TRUE_FALSE, topic="نجوم")
    num = assistant.generate_question(question_type=QuestionType.NUMERIC, topic="ریاضی")
    assert tf.correct_answer.selected_option == "true"
    assert num.correct_answer.numeric_value == 15.0
    assert num.numeric_tolerance == 0.5


def test_improve_question_returns_changes_summary():
    fake = FakeLLM(
        [
            json.dumps(
                {
                    "improved": {
                        "question_text": "واحد اندازه‌گیری نیرو در سیستم SI کدام است؟",
                        "question_type": "multiple_choice",
                        "max_score": 2,
                        "options": ["نیوتن", "ژول", "وات", "پاسکال"],
                        "correct_answer": {"selected_option": "نیوتن"},
                    },
                    "changes_summary": ["اصلاح نگارش و علائم نگارشی", "شفاف‌سازی گزینه‌ها"],
                },
                ensure_ascii=False,
            )
        ]
    )
    res = AIExamAssistant(fake).improve_question(
        question_text="واحد نیرو چیه",
        question_type=QuestionType.MULTIPLE_CHOICE,
        options=["نیوتن", "ژول", "وات", "پاسکال"],
        correct_answer=CorrectAnswer(selected_option="نیوتن"),
        max_score=2,
    )
    assert "SI" in res.improved.question_text
    assert len(res.changes_summary) == 2


def test_generate_exam_falls_back_to_per_question_on_invalid_batch_json():
    fake = FakeLLM(
        [
            "not valid json at all",
            json.dumps(
                {
                    "question_text": "سؤال تستی ۱",
                    "question_type": "multiple_choice",
                    "max_score": 2,
                    "options": ["الف", "ب", "ج", "د"],
                    "correct_answer": {"selected_option": "الف"},
                },
                ensure_ascii=False,
            ),
            json.dumps(
                {
                    "question_text": "آب در ۱۰۰ درجه می‌جوشد.",
                    "question_type": "true_false",
                    "max_score": 1,
                    "correct_answer": {"selected_option": "true"},
                },
                ensure_ascii=False,
            ),
        ]
    )
    draft = AIExamAssistant(fake).generate_exam(
        topic="علوم",
        question_counts={QuestionType.MULTIPLE_CHOICE: 1, QuestionType.TRUE_FALSE: 1},
    )
    assert len(draft.questions) == 2
    assert any("مرحله‌ای" in w for w in draft.warnings)


def test_generate_exam_fails_fast_when_llm_unreachable():
    fake = FakeLLM(error=ConnectionError("refused"))
    with pytest.raises(AIAssistantError, match="برقرار نشد"):
        AIExamAssistant(fake).generate_exam(
            topic="علوم",
            question_counts={QuestionType.MULTIPLE_CHOICE: 3},
        )
    assert len(fake.calls) == 1
