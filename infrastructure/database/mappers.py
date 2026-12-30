# * ==============================================================================
# *                       ORM <-> Domain Mappers
# * ==============================================================================

import secrets

from domain.models.exam import CorrectAnswer, Exam, Question, QuestionImage
from domain.models.question_bank import QuestionBankItem
from domain.models.grading_result import ConfidenceScore, GradeHistoryEntry, GradeResult
from domain.models.rubric import Rubric
from domain.models.school_class import SchoolClass
from domain.models.student import AnswerContent, Student, StudentAnswer
from domain.models.user import ExamAttempt, TeacherStudentConnection, UserProfile
from infrastructure.database.models import (
    ConnectionORM,
    ExamAttemptORM,
    ExamORM,
    GradeHistoryORM,
    GradeResultORM,
    QuestionBankItemORM,
    QuestionORM,
    SchoolClassORM,
    StudentAnswerORM,
    StudentORM,
    UserORM,
)


def user_from_orm(orm_user: UserORM) -> UserProfile:
    return UserProfile(
        id=orm_user.id,
        username=orm_user.username,
        user_code=orm_user.user_code,
        full_name=orm_user.full_name,
        role=orm_user.role,
        bio=orm_user.bio,
        plan=getattr(orm_user, "plan", None) or "free",
        plan_expires_at=getattr(orm_user, "plan_expires_at", None),
        ai_usage_month=getattr(orm_user, "ai_usage_month", None),
        ai_questions_used_this_month=int(getattr(orm_user, "ai_questions_used_this_month", 0) or 0),
        token_version=int(getattr(orm_user, "token_version", 0) or 0),
        admin_role=getattr(orm_user, "admin_role", None),
        is_suspended=bool(getattr(orm_user, "is_suspended", False)),
        created_at=orm_user.created_at,
    )


def connection_from_orm(orm_conn: ConnectionORM) -> TeacherStudentConnection:
    return TeacherStudentConnection(
        id=orm_conn.id,
        teacher_id=orm_conn.teacher_id,
        student_id=orm_conn.student_id,
        requester_id=orm_conn.requester_id,
        status=orm_conn.status,
        created_at=orm_conn.created_at,
        updated_at=orm_conn.updated_at,
    )


def attempt_from_orm(orm_attempt: ExamAttemptORM) -> ExamAttempt:
    return ExamAttempt(
        id=orm_attempt.id,
        exam_id=orm_attempt.exam_id,
        student_id=orm_attempt.student_id,
        started_at=orm_attempt.started_at,
        submitted_at=orm_attempt.submitted_at,
        status=orm_attempt.status,
        tab_switch_count=int(getattr(orm_attempt, "tab_switch_count", 0) or 0),
        blur_count=int(getattr(orm_attempt, "blur_count", 0) or 0),
        question_timings=getattr(orm_attempt, "question_timings", None),
        anti_cheat_events=getattr(orm_attempt, "anti_cheat_events", None),
        is_flagged=bool(getattr(orm_attempt, "is_flagged", False)),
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


def exam_to_orm(exam: Exam, access_password_hash: str | None = None) -> ExamORM:
    return ExamORM(
        id=exam.id,
        title=exam.title,
        owner_teacher_id=exam.owner_teacher_id,
        target_class_id=exam.target_class_id,
        duration_minutes=exam.duration_minutes,
        starts_at=exam.starts_at,
        ends_at=exam.ends_at,
        share_token=exam.share_token,
        access_password_hash=access_password_hash,
        auto_grade_and_publish=exam.auto_grade_and_publish,
        results_published=exam.results_published,
        allow_student_photo_upload=exam.allow_student_photo_upload,
        shuffle_questions=exam.shuffle_questions,
        shuffle_options=exam.shuffle_options,
        track_tab_switches=exam.track_tab_switches,
        is_deleted=exam.is_deleted,
        created_at=exam.created_at,
        questions=[question_to_orm(question) for question in exam.questions],
    )


def exam_from_orm(orm_exam: ExamORM) -> Exam:
    return Exam(
        id=orm_exam.id,
        title=orm_exam.title,
        owner_teacher_id=orm_exam.owner_teacher_id,
        target_class_id=orm_exam.target_class_id,
        duration_minutes=orm_exam.duration_minutes,
        starts_at=getattr(orm_exam, "starts_at", None),
        ends_at=getattr(orm_exam, "ends_at", None),
        share_token=orm_exam.share_token or secrets.token_urlsafe(8),
        has_password=bool(orm_exam.access_password_hash),
        auto_grade_and_publish=bool(getattr(orm_exam, "auto_grade_and_publish", False)),
        results_published=bool(getattr(orm_exam, "results_published", False)),
        allow_student_photo_upload=bool(getattr(orm_exam, "allow_student_photo_upload", False)),
        shuffle_questions=bool(getattr(orm_exam, "shuffle_questions", False)),
        shuffle_options=bool(getattr(orm_exam, "shuffle_options", False)),
        track_tab_switches=bool(getattr(orm_exam, "track_tab_switches", True)),
        is_deleted=bool(orm_exam.is_deleted),
        created_at=orm_exam.created_at,
        questions=[question_from_orm(q) for q in orm_exam.questions],
    )


def student_to_orm(student: Student) -> StudentORM:
    return StudentORM(
        id=student.id,
        full_name=student.full_name,
        student_code=student.student_code,
        class_id=student.class_id,
        user_id=student.user_id,
        username=student.username,
    )


def student_from_orm(orm_student: StudentORM) -> Student:
    return Student(
        id=orm_student.id,
        full_name=orm_student.full_name,
        student_code=orm_student.student_code,
        class_id=orm_student.class_id,
        user_id=orm_student.user_id,
        username=orm_student.username,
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
        owner_teacher_id=school_class.owner_teacher_id,
    )


def school_class_from_orm(orm_class: SchoolClassORM) -> SchoolClass:
    return SchoolClass(
        id=orm_class.id,
        name=orm_class.name,
        academic_year=orm_class.academic_year,
        owner_teacher_id=orm_class.owner_teacher_id,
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


def question_bank_to_orm(item: QuestionBankItem) -> QuestionBankItemORM:
    return QuestionBankItemORM(
        id=item.id,
        owner_teacher_id=item.owner_teacher_id,
        question_text=item.question_text,
        question_type=item.question_type.value,
        correct_answer=item.correct_answer.model_dump(exclude_none=True),
        max_score=item.max_score,
        numeric_tolerance=item.numeric_tolerance,
        rubric=item.rubric.model_dump() if item.rubric else None,
        options=item.options,
        image=item.image.model_dump() if item.image else None,
        topic=item.topic,
        usage_count=item.usage_count,
        created_at=item.created_at,
    )


def question_bank_from_orm(orm_item: QuestionBankItemORM) -> QuestionBankItem:
    return QuestionBankItem(
        id=orm_item.id,
        owner_teacher_id=orm_item.owner_teacher_id,
        question_text=orm_item.question_text,
        question_type=orm_item.question_type,
        correct_answer=CorrectAnswer(**orm_item.correct_answer),
        max_score=orm_item.max_score,
        numeric_tolerance=orm_item.numeric_tolerance,
        rubric=Rubric(**orm_item.rubric) if orm_item.rubric else None,
        options=orm_item.options,
        image=QuestionImage(**orm_item.image) if orm_item.image else None,
        topic=orm_item.topic,
        usage_count=int(orm_item.usage_count or 0),
        created_at=orm_item.created_at,
    )
