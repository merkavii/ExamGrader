# * ==============================================================================
# *        Integration Test: Confidence Propagation, Upsert & Audit History
# * ==============================================================================

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from confidence.review_queue import ReviewQueue
from domain.models.enums import AnswerSource, GradingMethod, GradingStatus, QuestionType
from domain.models.exam import CorrectAnswer, Exam, Question
from domain.models.student import AnswerContent, Student
from grading.grading_service import GradingService
from grading.orchestrator import GradingOrchestrator
from infrastructure.database.migrations import run_migrations
from infrastructure.repositories.sql_exam_repository import SqlExamRepository
from infrastructure.repositories.sql_grade_result_repository import (
    SqlGradeResultRepository,
)
from infrastructure.repositories.sql_student_repository import (
    SqlStudentAnswerRepository,
    SqlStudentRepository,
)
from input.manual.manual_input_handler import build_student_answer_from_manual_input
from tests.unit.fakes import FakeLLMClient


def test_extraction_confidence_propagates_to_review_queue_and_history_is_logged():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    run_migrations(engine)
    session = sessionmaker(bind=engine, autoflush=False, autocommit=False)()

    exam_repo = SqlExamRepository(session)
    student_repo = SqlStudentRepository(session)
    answer_repo = SqlStudentAnswerRepository(session)
    grade_repo = SqlGradeResultRepository(session)

    exam = Exam(title="آزمون فیزیک")
    exam_repo.save(exam)
    q = Question(
        exam_id=exam.id,
        question_text="کدام گزینه درست است؟",
        question_type=QuestionType.MULTIPLE_CHOICE,
        correct_answer=CorrectAnswer(selected_option="الف"),
        options=["الف", "ب"],
        max_score=2,
    )
    exam_repo.add_question(q)
    exam.questions = [q]

    student = Student(full_name="سارا محمدی")
    student_repo.save(student)

    # ? پاسخ تستی است (grading_confidence=100) اما استخراج OCR و کیفیت تصویر پایین بوده است
    first_answer = build_student_answer_from_manual_input(
        exam_id=exam.id,
        student_id=student.id,
        question_id=q.id,
        answer_content=AnswerContent(selected_option="ب"),
        source=AnswerSource.IMAGE,
        extraction_confidence=25.0,
        image_quality=30.0,
        extracted_text="ب؟",
    )
    answer_repo.save(first_answer)

    # ? ذخیره مجدد برای همان triple باید Upsert شود، نه رکورد تکراری
    updated_answer = build_student_answer_from_manual_input(
        exam_id=exam.id,
        student_id=student.id,
        question_id=q.id,
        answer_content=AnswerContent(selected_option="الف"),
        source=AnswerSource.IMAGE,
        extraction_confidence=25.0,
        image_quality=30.0,
        extracted_text="الف؟",
    )
    answer_repo.save(updated_answer)
    assert len(answer_repo.get_by_student_and_exam(student.id, exam.id)) == 1

    service = GradingService(
        exam_repository=exam_repo,
        student_repository=student_repo,
        student_answer_repository=answer_repo,
        grade_result_repository=grade_repo,
        orchestrator=GradingOrchestrator(llm_client=FakeLLMClient("{}")),
    )
    results = service.grade_student(exam.id, student.id)
    assert len(results) == 1
    # (30 + 25 + 100) / 3 = 51.67 < 70 => باید برود در Review Queue!
    assert results[0].status == GradingStatus.NEEDS_REVIEW
    assert results[0].confidence.image_quality == 30.0
    assert results[0].confidence.extraction_confidence == 25.0

    # ? Override معلم باید تاریخچه بسازد
    overridden = ReviewQueue.apply_teacher_override(
        results[0], final_score=2.0, teacher_reasoning="برگه توسط معلم تأیید شد"
    )
    grade_repo.save(overridden, changed_by="teacher")

    history = grade_repo.list_history(exam_id=exam.id, student_id=student.id)
    assert len(history) == 2
    assert history[0].changed_by == "teacher"
    assert history[0].grading_method == GradingMethod.TEACHER
    assert history[0].previous_status == GradingStatus.NEEDS_REVIEW
    assert history[0].new_status == GradingStatus.TEACHER_OVERRIDDEN


def test_migration_upgrades_legacy_student_answers_table():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE exams (id VARCHAR PRIMARY KEY, title VARCHAR, created_at DATETIME)"))
        conn.execute(text("CREATE TABLE students (id VARCHAR PRIMARY KEY, full_name VARCHAR, student_code VARCHAR, class_id VARCHAR)"))
        conn.execute(text("CREATE TABLE questions (id VARCHAR PRIMARY KEY, exam_id VARCHAR, question_text VARCHAR, question_type VARCHAR, correct_answer JSON, max_score FLOAT, numeric_tolerance FLOAT, rubric JSON, options JSON, topic VARCHAR)"))
        conn.execute(
            text(
                "CREATE TABLE student_answers (id VARCHAR PRIMARY KEY, exam_id VARCHAR, student_id VARCHAR, question_id VARCHAR, answer_content JSON, source VARCHAR, extraction_confidence FLOAT)"
            )
        )
        conn.execute(
            text(
                "INSERT INTO student_answers VALUES ('a1', 'e1', 's1', 'q1', '{}', 'manual', NULL)"
            )
        )
        conn.execute(
            text(
                "INSERT INTO student_answers VALUES ('a2', 'e1', 's1', 'q1', '{}', 'manual', NULL)"
            )
        )

    run_migrations(engine)

    with engine.connect() as conn:
        q_cols = {row[1] for row in conn.execute(text("PRAGMA table_info(questions)")).fetchall()}
        assert "image" in q_cols
        cols = {row[1] for row in conn.execute(text("PRAGMA table_info(student_answers)")).fetchall()}
        assert {"image_quality", "extracted_text", "source_metadata"}.issubset(cols)
        rows = conn.execute(text("SELECT id FROM student_answers")).fetchall()
        assert len(rows) == 1
