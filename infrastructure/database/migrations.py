# * ==============================================================================
# *                          Database Migrations
# * ==============================================================================
# ? مهاجرت ایمن و idempotent برای ارتقای جدول‌های موجود SQLite بدون حذف داده‌ها.

from sqlalchemy import Engine, text

from infrastructure.database.models import Base


def run_migrations(engine: Engine) -> None:
    """Create missing tables and safely add new columns/indexes on SQLite."""
    Base.metadata.create_all(bind=engine)

    if engine.dialect.name != "sqlite":
        return

    with engine.begin() as conn:
        q_cols = {
            row[1]
            for row in conn.execute(text("PRAGMA table_info(questions)")).fetchall()
        }
        if "image" not in q_cols:
            conn.execute(text("ALTER TABLE questions ADD COLUMN image JSON"))

        cols = {
            row[1]
            for row in conn.execute(text("PRAGMA table_info(student_answers)")).fetchall()
        }
        if "image_quality" not in cols:
            conn.execute(text("ALTER TABLE student_answers ADD COLUMN image_quality FLOAT"))
        if "extracted_text" not in cols:
            conn.execute(text("ALTER TABLE student_answers ADD COLUMN extracted_text VARCHAR"))
        if "source_metadata" not in cols:
            conn.execute(text("ALTER TABLE student_answers ADD COLUMN source_metadata JSON"))

        # ? حذف رکوردهای تکراری قدیمی قبل از ایجاد UNIQUE INDEX تا migration روی DB های قبلی نشکند
        conn.execute(
            text(
                """
                DELETE FROM student_answers
                WHERE rowid NOT IN (
                    SELECT MAX(rowid)
                    FROM student_answers
                    GROUP BY exam_id, student_id, question_id
                )
                """
            )
        )
        conn.execute(
            text(
                "CREATE UNIQUE INDEX IF NOT EXISTS uq_student_answer_triple_idx "
                "ON student_answers (exam_id, student_id, question_id)"
            )
        )
