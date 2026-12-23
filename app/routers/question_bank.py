# * ==============================================================================
# *                          Router: Question Bank
# * ==============================================================================

from fastapi import APIRouter, HTTPException, Query

from app.dependencies import (
    ExamRepositoryDep,
    QuestionBankRepositoryDep,
    TeacherOrLegacyDep,
)
from app.schemas import QuestionBankCreateRequest
from domain.models.exam import Question
from domain.models.question_bank import QuestionBankItem
from input.manual.manual_input_handler import build_question_from_manual_input

router = APIRouter(prefix="/question-bank", tags=["question-bank"])


def _ensure_bank_access(item: QuestionBankItem, current_teacher) -> None:
    if (
        current_teacher is not None
        and item.owner_teacher_id is not None
        and item.owner_teacher_id != current_teacher.id
    ):
        raise HTTPException(status_code=403, detail="شما به این سؤال دسترسی ندارید.")


@router.get("", response_model=list[QuestionBankItem])
def list_bank_items(
    bank_repository: QuestionBankRepositoryDep,
    current_teacher: TeacherOrLegacyDep,
    q: str = Query(default=""),
    question_type: str = Query(default=""),
    topic: str = Query(default=""),
) -> list[QuestionBankItem]:
    return bank_repository.list_all(
        teacher_id=current_teacher.id if current_teacher else None,
        query=q,
        question_type=question_type or None,
        topic=topic or None,
    )


@router.post("", response_model=QuestionBankItem, status_code=201)
def create_bank_item(
    request: QuestionBankCreateRequest,
    bank_repository: QuestionBankRepositoryDep,
    current_teacher: TeacherOrLegacyDep,
) -> QuestionBankItem:
    # ? اعتبارسنجی دقیق بر اساس قوانین Canonical Schema
    try:
        validated = build_question_from_manual_input(
            exam_id="question-bank",
            question_text=request.question_text,
            question_type=request.question_type,
            correct_answer=request.correct_answer,
            max_score=request.max_score,
            numeric_tolerance=request.numeric_tolerance,
            rubric=request.rubric,
            options=request.options,
            image=request.image,
            topic=request.topic,
        )
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error))

    item = QuestionBankItem(
        owner_teacher_id=current_teacher.id if current_teacher else None,
        question_text=validated.question_text,
        question_type=validated.question_type,
        correct_answer=validated.correct_answer,
        max_score=validated.max_score,
        numeric_tolerance=validated.numeric_tolerance,
        rubric=validated.rubric,
        options=validated.options,
        image=validated.image,
        topic=validated.topic,
    )
    return bank_repository.save(item)


@router.delete("/{item_id}", status_code=204)
def delete_bank_item(
    item_id: str,
    bank_repository: QuestionBankRepositoryDep,
    current_teacher: TeacherOrLegacyDep,
) -> None:
    item = bank_repository.get_by_id(item_id)
    if not item:
        raise HTTPException(status_code=404, detail="سؤال در بانک یافت نشد.")
    _ensure_bank_access(item, current_teacher)
    bank_repository.delete(item_id)


@router.post("/{item_id}/add-to-exam/{exam_id}", response_model=Question, status_code=201)
def add_bank_item_to_exam(
    item_id: str,
    exam_id: str,
    bank_repository: QuestionBankRepositoryDep,
    exam_repository: ExamRepositoryDep,
    current_teacher: TeacherOrLegacyDep,
) -> Question:
    item = bank_repository.get_by_id(item_id)
    if not item:
        raise HTTPException(status_code=404, detail="سؤال در بانک یافت نشد.")
    _ensure_bank_access(item, current_teacher)

    exam = exam_repository.get_by_id(exam_id)
    if not exam:
        raise HTTPException(status_code=404, detail="آزمون یافت نشد.")
    if (
        current_teacher is not None
        and exam.owner_teacher_id is not None
        and exam.owner_teacher_id != current_teacher.id
    ):
        raise HTTPException(status_code=403, detail="شما به این آزمون دسترسی ندارید.")

    question = build_question_from_manual_input(
        exam_id=exam_id,
        question_text=item.question_text,
        question_type=item.question_type,
        correct_answer=item.correct_answer,
        max_score=item.max_score,
        numeric_tolerance=item.numeric_tolerance,
        rubric=item.rubric,
        options=item.options,
        image=item.image,
        topic=item.topic,
    )
    exam_repository.add_question(question)
    bank_repository.increment_usage(item.id)
    return question
