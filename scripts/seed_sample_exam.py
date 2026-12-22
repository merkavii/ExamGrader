# * ==============================================================================
# *                    Seed & Render Sample Exam (20 Marks)
# * ==============================================================================

from pathlib import Path

from domain.models.enums import QuestionType
from domain.models.exam import CorrectAnswer, Exam, Question
from domain.models.rubric import Rubric, RubricCriterion
from export.exam_sheet_renderer import ExamSheetRenderOptions, ExamSheetRenderer
from infrastructure.database.session import SessionLocal, init_db
from infrastructure.repositories.sql_exam_repository import SqlExamRepository

SAMPLE_EXAM_TITLE = "آزمون جامع علوم و فیزیک پایه — نوبت اول"


def build_sample_exam(exam_id: str | None = None) -> Exam:
    exam = Exam(title=SAMPLE_EXAM_TITLE) if exam_id is None else Exam(id=exam_id, title=SAMPLE_EXAM_TITLE)
    eid = exam.id
    exam.questions = [
        Question(
            exam_id=eid,
            question_text="کدام اندامک در سلول‌های گیاهی وظیفه انجام فتوسنتز را بر عهده دارد؟",
            question_type=QuestionType.MULTIPLE_CHOICE,
            correct_answer=CorrectAnswer(selected_option="کلروپلاست"),
            options=["میتوکندری", "کلروپلاست", "ریبوزوم", "دستگاه گلژی"],
            max_score=2.0,
            topic="زیست‌شناسی",
        ),
        Question(
            exam_id=eid,
            question_text="یکای استاندارد اندازه‌گیری نیرو در دستگاه بین‌المللی (SI) کدام است؟",
            question_type=QuestionType.MULTIPLE_CHOICE,
            correct_answer=CorrectAnswer(selected_option="نیوتن"),
            options=["ژول", "وات", "نیوتن", "پاسکال"],
            max_score=2.0,
            topic="فیزیک",
        ),
        Question(
            exam_id=eid,
            question_text="در فشار یک اتمسفر، آب خالص در دمای صفر درجه سانتی‌گراد یخ می‌زند.",
            question_type=QuestionType.TRUE_FALSE,
            correct_answer=CorrectAnswer(selected_option="true"),
            max_score=1.5,
            topic="شیمی",
        ),
        Question(
            exam_id=eid,
            question_text="سرعت نور در خلا کمتر از سرعت صوت در هوا است.",
            question_type=QuestionType.TRUE_FALSE,
            correct_answer=CorrectAnswer(selected_option="false"),
            max_score=1.5,
            topic="فیزیک",
        ),
        Question(
            exam_id=eid,
            question_text="مقدار شتاب جاذبه زمین در سطح دریا بر حسب متر بر مجذور ثانیه (با خطای مجاز ±۰.۰۵) چقدر است؟",
            question_type=QuestionType.NUMERIC,
            correct_answer=CorrectAnswer(numeric_value=9.81, unit="m/s2"),
            numeric_tolerance=0.05,
            max_score=2.5,
            topic="مکانیک",
        ),
        Question(
            exam_id=eid,
            question_text="اگر جسمی به جرم ۴ کیلوگرم با شتاب ۳ متر بر مجذور ثانیه حرکت کند، بزرگی نیروی وارد بر آن چند نیوتن است؟",
            question_type=QuestionType.NUMERIC,
            correct_answer=CorrectAnswer(numeric_value=12.0, unit="N"),
            numeric_tolerance=0.1,
            max_score=2.5,
            topic="مکانیک",
        ),
        Question(
            exam_id=eid,
            question_text="به فرآیند تبدیل مستقیم ماده از حالت جامد به گاز (بدون عبور از حالت مایع) چه می‌گویند؟",
            question_type=QuestionType.SHORT_ANSWER,
            correct_answer=CorrectAnswer(text="تصعید"),
            max_score=3.0,
            topic="شیمی",
        ),
        Question(
            exam_id=eid,
            question_text="فرآیند فتوسنتز را توضیح دهید و بنویسید گیاهان برای ساخت غذا به چه موادی نیاز دارند و چه محصولاتی تولید می‌کنند.",
            question_type=QuestionType.ESSAY,
            correct_answer=CorrectAnswer(
                essay_reference=(
                    "گیاهان سبز با استفاده از نور خورشید و کلروفیل، آب و کربن دی‌اکسید را جذب کرده "
                    "و طی فرآیند فتوسنتز به گلوکز (ماده غذایی) و گاز اکسیژن تبدیل می‌کنند."
                )
            ),
            rubric=Rubric(
                criteria=[
                    RubricCriterion(description="اشاره به نیاز به نور خورشید و کلروفیل", points=1.5),
                    RubricCriterion(description="اشاره به مصرف آب و کربن دی‌اکسید به‌عنوان مواد اولیه", points=1.5),
                    RubricCriterion(description="اشاره به تولید گلوکز (قند) و آزادسازی اکسیژن", points=2.0),
                ]
            ),
            max_score=5.0,
            topic="زیست‌شناسی",
        ),
    ]
    return exam


def seed_and_export(export_dir: Path | None = None) -> Exam:
    init_db()
    session = SessionLocal()
    try:
        repo = SqlExamRepository(session)
        existing = next((e for e in repo.list_all() if e.title == SAMPLE_EXAM_TITLE), None)
        if existing and existing.questions:
            exam = existing
        else:
            exam = build_sample_exam()
            repo.save(exam)
    finally:
        session.close()

    if export_dir is not None:
        export_dir.mkdir(parents=True, exist_ok=True)
        renderer = ExamSheetRenderer()

        one_page = renderer.render(
            exam, ExamSheetRenderOptions(page_size="a4", target_pages=1, dpi=150)
        )
        (export_dir / "sample_exam_1page_a4.png").write_bytes(one_page.pages[0].png_bytes)

        two_pages = renderer.render(
            exam, ExamSheetRenderOptions(page_size="a4", target_pages=2, dpi=150)
        )
        for page in two_pages.pages:
            (export_dir / f"sample_exam_2pages_a4_p{page.page_number}.png").write_bytes(
                page.png_bytes
            )
        (export_dir / "sample_exam_2pages_a4.pdf").write_bytes(two_pages.to_pdf_bytes())

    return exam


if __name__ == "__main__":
    seeded = seed_and_export(Path("exports"))
    print(f"Seeded exam: {seeded.id} | {seeded.title} | {len(seeded.questions)} questions | {seeded.total_score} marks")
