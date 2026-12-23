# * ==============================================================================
# *                          Database Migrations
# * ==============================================================================

import secrets

from sqlalchemy import Engine, text

from infrastructure.database.models import Base


def run_migrations(engine: Engine) -> None:
    """Create missing tables and safely add new columns/indexes on SQLite."""
    Base.metadata.create_all(bind=engine)

    if engine.dialect.name != "sqlite":
        return

    with engine.begin() as conn:
        user_cols = {
            row[1]
            for row in conn.execute(text("PRAGMA table_info(users)")).fetchall()
        }
        if "plan" not in user_cols:
            conn.execute(text("ALTER TABLE users ADD COLUMN plan VARCHAR NOT NULL DEFAULT 'free'"))
        if "plan_expires_at" not in user_cols:
            conn.execute(text("ALTER TABLE users ADD COLUMN plan_expires_at DATETIME"))
        if "ai_usage_month" not in user_cols:
            conn.execute(text("ALTER TABLE users ADD COLUMN ai_usage_month VARCHAR"))
        if "ai_questions_used_this_month" not in user_cols:
            conn.execute(
                text("ALTER TABLE users ADD COLUMN ai_questions_used_this_month INTEGER NOT NULL DEFAULT 0")
            )

        exam_cols = {
            row[1]
            for row in conn.execute(text("PRAGMA table_info(exams)")).fetchall()
        }
        if "owner_teacher_id" not in exam_cols:
            conn.execute(text("ALTER TABLE exams ADD COLUMN owner_teacher_id VARCHAR"))
        if "target_class_id" not in exam_cols:
            conn.execute(text("ALTER TABLE exams ADD COLUMN target_class_id VARCHAR"))
        if "duration_minutes" not in exam_cols:
            conn.execute(text("ALTER TABLE exams ADD COLUMN duration_minutes INTEGER"))
        if "starts_at" not in exam_cols:
            conn.execute(text("ALTER TABLE exams ADD COLUMN starts_at DATETIME"))
        if "ends_at" not in exam_cols:
            conn.execute(text("ALTER TABLE exams ADD COLUMN ends_at DATETIME"))
        if "share_token" not in exam_cols:
            conn.execute(text("ALTER TABLE exams ADD COLUMN share_token VARCHAR"))
        if "access_password_hash" not in exam_cols:
            conn.execute(text("ALTER TABLE exams ADD COLUMN access_password_hash VARCHAR"))
        if "auto_grade_and_publish" not in exam_cols:
            conn.execute(
                text("ALTER TABLE exams ADD COLUMN auto_grade_and_publish BOOLEAN NOT NULL DEFAULT 0")
            )
        if "results_published" not in exam_cols:
            conn.execute(
                text("ALTER TABLE exams ADD COLUMN results_published BOOLEAN NOT NULL DEFAULT 0")
            )
        if "allow_student_photo_upload" not in exam_cols:
            conn.execute(
                text("ALTER TABLE exams ADD COLUMN allow_student_photo_upload BOOLEAN NOT NULL DEFAULT 0")
            )
        if "is_deleted" not in exam_cols:
            conn.execute(text("ALTER TABLE exams ADD COLUMN is_deleted BOOLEAN NOT NULL DEFAULT 0"))

        # ? برای آزمون‌های قدیمی بدون share_token یک توکن یکتا تولید می‌کنیم
        missing_tokens = conn.execute(
            text("SELECT id FROM exams WHERE share_token IS NULL OR share_token = ''")
        ).fetchall()
        for (exam_id,) in missing_tokens:
            conn.execute(
                text("UPDATE exams SET share_token = :tok WHERE id = :eid"),
                {"tok": secrets.token_urlsafe(8), "eid": exam_id},
            )
        conn.execute(
            text(
                "CREATE UNIQUE INDEX IF NOT EXISTS uq_exams_share_token_idx "
                "ON exams (share_token)"
            )
        )

        class_cols = {
            row[1]
            for row in conn.execute(text("PRAGMA table_info(classes)")).fetchall()
        }
        if "owner_teacher_id" not in class_cols:
            conn.execute(text("ALTER TABLE classes ADD COLUMN owner_teacher_id VARCHAR"))

        student_cols = {
            row[1]
            for row in conn.execute(text("PRAGMA table_info(students)")).fetchall()
        }
        if "user_id" not in student_cols:
            conn.execute(text("ALTER TABLE students ADD COLUMN user_id VARCHAR"))
        if "username" not in student_cols:
            conn.execute(text("ALTER TABLE students ADD COLUMN username VARCHAR"))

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
