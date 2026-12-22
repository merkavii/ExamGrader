# * ==============================================================================
# *                       ORM <-> Domain Mappers
# * ==============================================================================
# ? این فایل تنها نقطه‌ای است که مدل‌های ORM (infrastructure) و مدل‌های Domain
# ? (Pydantic) به هم تبدیل می‌شوند. هیچ کد دیگری در پروژه نباید مستقیماً
# ? ORM را به Domain (یا برعکس) تبدیل کند - این جلوی پخش‌شدن این منطق در کل
# ? پروژه را می‌گیرد و اگر ساختار ORM عوض شود، فقط همین فایل تغییر می‌کند.

from domain.models.exam import CorrectAnswer, Exam, Question, QuestionImage
from domain.models.grading_result import ConfidenceScore, GradeHistoryEntry, GradeResult
from domain.models.rubric import Rubric
from domain.models.school_class import SchoolClass
from domain.models.student import AnswerContent, Student, StudentAnswer
from infrastructure.database.models import (
    ExamORM,
    GradeHistoryORM,
    GradeResultORM,
    QuestionORM,
    SchoolClassORM,
    StudentAnswerORM,
    StudentORM,
)


def question_to_orm(question: Question) -> QuestionORM:
    return QuestionORM(
        id=question.id,
        exam_id=question.exam_id,
        question_text=question.question_text,
        question_type=question.question_type.value,
        correct_answer=question.correct_answer.model_dump(exclude_none=True),
        max_score=question.max_score,
        numeric_tolerance=question.numeric_tolerance,
        rubric=question.rubric.model_dump() if question.rubric else None,
        options=question.options,
        image=question.image.model_dump() if question.image else None,
        topic=question.topic,
    )


def question_from_orm(orm_question: QuestionORM) -> Question:
    return Question(
        id=orm_question.id,
        exam_id=orm_question.exam_id,
        question_text=orm_question.question_text,
        question_type=orm_question.question_type,
        correct_answer=CorrectAnswer(**orm_question.correct_answer),
        max_score=orm_question.max_score,
        numeric_tolerance=orm_question.numeric_tolerance,
        rubric=Rubric(**orm_question.rubric) if orm_question.rubric else None,
        options=orm_question.options,
        image=QuestionImage(**orm_question.image) if orm_question.image else None,
        topic=orm_question.topic,
    )


def exam_to_orm(exam: Exam) -> ExamORM:
    return ExamORM(
        id=exam.id,
        title=exam.title,
        created_at=exam.created_at,
        questions=[question_to_orm(question) for question in exam.questions],
    )


def exam_from_orm(orm_exam: ExamORM) -> Exam:
    return Exam(
        id=orm_exam.id,
        title=orm_exam.title,
        created_at=orm_exam.created_at,
        questions=[question_from_orm(q) for q in orm_exam.questions],
    )


def student_to_orm(student: Student) -> StudentORM:
    return StudentORM(
        id=student.id,
        full_name=student.full_name,
        student_code=student.student_code,
        class_id=student.class_id,
    )


def student_from_orm(orm_student: StudentORM) -> Student:
    return Student(
        id=orm_student.id,
        full_name=orm_student.full_name,
        student_code=orm_student.student_code,
        class_id=orm_student.class_id,
    )


def student_answer_to_orm(answer: StudentAnswer) -> StudentAnswerORM:
    return StudentAnswerORM(
        id=answer.id,
        exam_id=answer.exam_id,
        student_id=answer.student_id,
        question_id=answer.question_id,
        answer_content=answer.answer_content.model_dump(exclude_none=True),
        source=answer.source.value,
        extraction_confidence=answer.extraction_confidence,
        image_quality=answer.image_quality,
        extracted_text=answer.extracted_text,
        source_metadata=answer.source_metadata,
    )


def student_answer_from_orm(orm_answer: StudentAnswerORM) -> StudentAnswer:
    return StudentAnswer(
        id=orm_answer.id,
        exam_id=orm_answer.exam_id,
        student_id=orm_answer.student_id,
        question_id=orm_answer.question_id,
        answer_content=AnswerContent(**orm_answer.answer_content),
        source=orm_answer.source,
        extraction_confidence=orm_answer.extraction_confidence,
        image_quality=orm_answer.image_quality,
        extracted_text=orm_answer.extracted_text,
        source_metadata=orm_answer.source_metadata,
    )


def school_class_to_orm(school_class: SchoolClass) -> SchoolClassORM:
    return SchoolClassORM(
        id=school_class.id,
        name=school_class.name,
        academic_year=school_class.academic_year,
    )


def school_class_from_orm(orm_class: SchoolClassORM) -> SchoolClass:
    return SchoolClass(
        id=orm_class.id,
        name=orm_class.name,
        academic_year=orm_class.academic_year,
    )


def grade_result_to_orm(grade_result: GradeResult) -> GradeResultORM:
    return GradeResultORM(
        id=grade_result.id,
        exam_id=grade_result.exam_id,
        student_id=grade_result.student_id,
        question_id=grade_result.question_id,
        score=grade_result.score,
        max_score=grade_result.max_score,
        reasoning=grade_result.reasoning,
        confidence=grade_result.confidence.model_dump(),
        status=grade_result.status.value,
        grading_method=grade_result.grading_method.value,
        graded_by=grade_result.graded_by,
        created_at=grade_result.created_at,
        updated_at=grade_result.updated_at,
    )


def grade_result_from_orm(orm_result: GradeResultORM) -> GradeResult:
    return GradeResult(
        id=orm_result.id,
        exam_id=orm_result.exam_id,
        student_id=orm_result.student_id,
        question_id=orm_result.question_id,
        score=orm_result.score,
        max_score=orm_result.max_score,
        reasoning=orm_result.reasoning,
        confidence=ConfidenceScore(**orm_result.confidence),
        status=orm_result.status,
        grading_method=orm_result.grading_method,
        graded_by=orm_result.graded_by,
        created_at=orm_result.created_at,
        updated_at=orm_result.updated_at,
    )


def grade_history_to_orm(entry: GradeHistoryEntry) -> GradeHistoryORM:
    return GradeHistoryORM(
        id=entry.id,
        grade_result_id=entry.grade_result_id,
        exam_id=entry.exam_id,
        student_id=entry.student_id,
        question_id=entry.question_id,
        previous_score=entry.previous_score,
        new_score=entry.new_score,
        previous_status=entry.previous_status.value if entry.previous_status else None,
        new_status=entry.new_status.value,
        grading_method=entry.grading_method.value,
        graded_by=entry.graded_by,
        reasoning=entry.reasoning,
        changed_by=entry.changed_by,
        created_at=entry.created_at,
    )


def grade_history_from_orm(orm_entry: GradeHistoryORM) -> GradeHistoryEntry:
    return GradeHistoryEntry(
        id=orm_entry.id,
        grade_result_id=orm_entry.grade_result_id,
        exam_id=orm_entry.exam_id,
        student_id=orm_entry.student_id,
        question_id=orm_entry.question_id,
        previous_score=orm_entry.previous_score,
        new_score=orm_entry.new_score,
        previous_status=orm_entry.previous_status,
        new_status=orm_entry.new_status,
        grading_method=orm_entry.grading_method,
        graded_by=orm_entry.graded_by,
        reasoning=orm_entry.reasoning,
        changed_by=orm_entry.changed_by,
        created_at=orm_entry.created_at,
    )
