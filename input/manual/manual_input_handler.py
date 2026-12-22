# * ==============================================================================
# *                          Manual Input Handler
# * ==============================================================================

from domain.models.exam import CorrectAnswer, Question, QuestionImage
from domain.models.student import AnswerContent, StudentAnswer
from normalization.number_normalizer import normalize_unit
from normalization.text_normalizer import normalize_text


def _normalize_correct_answer(raw: CorrectAnswer) -> CorrectAnswer:
    return CorrectAnswer(
        selected_option=(
            normalize_text(raw.selected_option) if raw.selected_option else None
        ),
        text=normalize_text(raw.text) if raw.text else None,
        numeric_value=raw.numeric_value,
        unit=normalize_unit(raw.unit) if raw.unit else None,
        matching_pairs=raw.matching_pairs,
        essay_reference=(
            normalize_text(raw.essay_reference) if raw.essay_reference else None
        ),
    )


def build_question_from_manual_input(
    exam_id: str,
    question_text: str,
    question_type,
    correct_answer: CorrectAnswer,
    max_score: float,
    numeric_tolerance: float | None = None,
    rubric=None,
    options: list[str] | None = None,
    topic: str | None = None,
    image: QuestionImage | None = None,
) -> Question:
    normalized_options = (
        [normalize_text(option) for option in options] if options else None
    )

    return Question(
        exam_id=exam_id,
        question_text=normalize_text(question_text),
        question_type=question_type,
        correct_answer=_normalize_correct_answer(correct_answer),
        max_score=max_score,
        numeric_tolerance=numeric_tolerance,
        rubric=rubric,
        options=normalized_options,
        image=image,
        topic=normalize_text(topic) if topic else None,
    )


def build_student_answer_from_manual_input(
    exam_id: str,
    student_id: str,
    question_id: str,
    answer_content: AnswerContent,
    source,
    extraction_confidence: float | None = None,
    image_quality: float | None = None,
    extracted_text: str | None = None,
    source_metadata: dict[str, str] | None = None,
) -> StudentAnswer:
    normalized_content = AnswerContent(
        selected_option=(
            normalize_text(answer_content.selected_option)
            if answer_content.selected_option
            else None
        ),
        text=normalize_text(answer_content.text) if answer_content.text else None,
        numeric_value=answer_content.numeric_value,
        unit=normalize_unit(answer_content.unit) if answer_content.unit else None,
        matching_pairs=answer_content.matching_pairs,
    )

    return StudentAnswer(
        exam_id=exam_id,
        student_id=student_id,
        question_id=question_id,
        answer_content=normalized_content,
        source=source,
        extraction_confidence=extraction_confidence,
        image_quality=image_quality,
        extracted_text=extracted_text,
        source_metadata=source_metadata,
    )
