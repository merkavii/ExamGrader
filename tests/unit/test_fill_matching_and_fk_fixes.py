# * ==============================================================================
# *         Regression Tests: FK Flush, AI Fill/Matching, A4 Renderer
# * ==============================================================================

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from ai.exam_assistant import AIExamAssistant
from domain.models.enums import GradingMethod, GradingStatus, QuestionType
from domain.models.exam import CorrectAnswer, Exam, Question
from domain.models.grading_result import ConfidenceScore, GradeResult
from domain.models.student import Student
from export.exam_sheet_renderer import ExamSheetRenderOptions, ExamSheetRenderer
from infrastructure.database.models import Base
from infrastructure.repositories.sql_exam_repository import SqlExamRepository
from infrastructure.repositories.sql_grade_result_repository import (
    SqlGradeResultRepository,
)
from infrastructure.repositories.sql_student_repository import SqlStudentRepository
from tests.unit.fakes import FakeLLMClient


def test_grade_result_save_succeeds_with_sqlite_foreign_keys_on():
    engine = create_engine("sqlite://")

    @event.listens_for(engine, "connect")
    def _fk_on(dbapi_conn, _):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON;")
        cur.close()

    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    try:
        exam = Exam(title="FK test")
        q = Question(
            exam_id=exam.id,
            question_text="2+2?",
            question_type=QuestionType.MULTIPLE_CHOICE,
            correct_answer=CorrectAnswer(selected_option="4"),
            options=["3", "4"],
            max_score=2.0,
        )
        exam.questions = [q]
        student = Student(full_name="Ali")
        SqlExamRepository(session).save(exam)
        SqlStudentRepository(session).save(student)

        grade_repo = SqlGradeResultRepository(session)
        result = GradeResult(
            question_id=q.id,
            student_id=student.id,
            exam_id=exam.id,
            score=2.0,
            max_score=2.0,
            reasoning="درست",
            confidence=ConfidenceScore(grading_confidence=100, final_score=100),
            status=GradingStatus.GRADED,
            grading_method=GradingMethod.RULE_BASED,
            graded_by="MultipleChoiceGrader",
        )
        grade_repo.save(result)
        saved = grade_repo.get_by_student_and_exam(student.id, exam.id)
        assert len(saved) == 1
        assert saved[0].score == 2.0
        history = grade_repo.list_history(exam_id=exam.id)
        assert len(history) == 1
    finally:
        session.close()
        engine.dispose()


def test_ai_assistant_generates_fill_in_blank_and_matching():
    fill_json = (
        '{"question_text": "پایتخت ایران شهر است", "question_type": "fill_in_blank", '
        '"max_score": 2, "topic": "جغرافیا", "correct_answer": {"text": "تهران"}}'
    )
    assistant_fill = AIExamAssistant(FakeLLMClient(fixed_response=fill_json))
    fill_draft = assistant_fill.generate_question(
        question_type=QuestionType.FILL_IN_BLANK, topic="جغرافیا"
    )
    assert fill_draft.question_type == QuestionType.FILL_IN_BLANK
    assert "____" in fill_draft.question_text
    assert fill_draft.correct_answer.text == "تهران"

    match_json = (
        '{"question_text": "موارد زیر را به هم وصل کنید", "question_type": "matching", '
        '"max_score": 3, "topic": "علوم", '
        '"correct_answer": {"matching_pairs": {"آب": "H2O", "نمک": "NaCl", "اکسیژن": "O2"}}}'
    )
    assistant_match = AIExamAssistant(FakeLLMClient(fixed_response=match_json))
    match_draft = assistant_match.generate_question(
        question_type=QuestionType.MATCHING, topic="علوم"
    )
    assert match_draft.question_type == QuestionType.MATCHING
    assert match_draft.correct_answer.matching_pairs is not None
    assert len(match_draft.correct_answer.matching_pairs) == 3


def test_a4_renderer_includes_fill_in_blank_and_matching():
    exam = Exam(title="آزمون تستی A4")
    exam.questions = [
        Question(
            exam_id=exam.id,
            question_text="پایتخت ایران ____ است.",
            question_type=QuestionType.FILL_IN_BLANK,
            correct_answer=CorrectAnswer(text="تهران"),
            max_score=1.0,
        ),
        Question(
            exam_id=exam.id,
            question_text="ستون الف را به ستون ب وصل کنید:",
            question_type=QuestionType.MATCHING,
            correct_answer=CorrectAnswer(
                matching_pairs={"ایران": "تهران", "فرانسه": "پاریس", "ژاپن": "توکیو"}
            ),
            max_score=3.0,
        ),
    ]
    renderer = ExamSheetRenderer()
    preview = renderer.render(exam, ExamSheetRenderOptions(page_size="a4", dpi=100))
    assert preview.page_count >= 1
    assert len(preview.pages) >= 1
    assert preview.pages[0].width > 0
    assert preview.pages[0].height > 0
