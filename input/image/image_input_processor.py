# * ==============================================================================
# *                        Image Input Processor
# * ==============================================================================

from domain.models.canonical import CanonicalAnswerRecord, SourceInformation
from domain.models.enums import AnswerSource
from domain.models.exam import Question
from domain.models.student import Student
from extraction.answer_sheet_extractor import (
    AnswerSheetExtractionResult,
    AnswerSheetExtractor,
)
from input.validation import validate_image_upload


class ImageInputProcessor:
    """Validates an image upload, extracts answers via OCR, and maps to Canonical Schema."""

    def __init__(self, extractor: AnswerSheetExtractor) -> None:
        self._extractor = extractor

    def process(
        self,
        image_bytes: bytes,
        questions: list[Question],
        content_type: str | None = None,
        filename: str | None = None,
        student: Student | None = None,
    ) -> tuple[AnswerSheetExtractionResult, list[CanonicalAnswerRecord]]:
        validate_image_upload(image_bytes, content_type, filename)
        extraction = self._extractor.extract(image_bytes, questions)

        records: list[CanonicalAnswerRecord] = []
        if student is not None:
            question_by_id = {q.id: q for q in questions}
            for item in extraction.extracted_answers:
                question = question_by_id.get(item.question_id)
                if not question:
                    continue
                records.append(
                    CanonicalAnswerRecord(
                        student_id=student.id,
                        student_name=student.full_name,
                        exam_id=question.exam_id,
                        question_id=question.id,
                        question_type=question.question_type,
                        student_answer=item.suggested_answer,
                        correct_answer=question.correct_answer,
                        max_score=question.max_score,
                        extracted_text=item.raw_text,
                        ocr_confidence=item.extraction_confidence,
                        image_quality=extraction.image_quality_score,
                        source_information=SourceInformation(
                            source=AnswerSource.IMAGE,
                            filename=filename,
                        ),
                    )
                )

        return extraction, records
