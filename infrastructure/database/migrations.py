# * ==============================================================================
# *                          Database Migrations
# * ==============================================================================

import secrets

from sqlalchemy import Engine, inspect, text

from infrastructure.database.models import Base


def _existing_columns(conn, table_name: str) -> set[str]:
    inspector = inspect(conn)
    if table_name not in inspector.get_table_names():
        return set()
    return {col["name"] for col in inspector.get_columns(table_name)}


def _add_column_if_missing(conn, table: str, cols: set[str], name: str, ddl: str) -> None:
    if name not in cols:
        conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}"))
        cols.add(name)


def run_migrations(engine: Engine) -> None:
    """Create missing tables and safely add new columns/indexes on SQLite & PostgreSQL."""
    Base.metadata.create_all(bind=engine)

    dialect = engine.dialect.name
    if dialect not in {"sqlite", "postgresql"}:
        return

    dt_type = "DATETIME" if dialect == "sqlite" else "TIMESTAMP"
    bool_false = "0" if dialect == "sqlite" else "FALSE"

    with engine.begin() as conn:
        user_cols = _existing_columns(conn, "users")
        if user_cols:
            _add_column_if_missing(conn, "users", user_cols, "plan", "VARCHAR NOT NULL DEFAULT 'free'")
            _add_column_if_missing(conn, "users", user_cols, "plan_expires_at", dt_type)
            _add_column_if_missing(conn, "users", user_cols, "ai_usage_month", "VARCHAR")
            _add_column_if_missing(
                conn, "users", user_cols, "ai_questions_used_this_month", "INTEGER NOT NULL DEFAULT 0"
            )
            _add_column_if_missing(
                conn, "users", user_cols, "token_version", "INTEGER NOT NULL DEFAULT 0"
            )

        exam_cols = _existing_columns(conn, "exams")
        if exam_cols:
            _add_column_if_missing(conn, "exams", exam_cols, "owner_teacher_id", "VARCHAR")
            _add_column_if_missing(conn, "exams", exam_cols, "target_class_id", "VARCHAR")
            _add_column_if_missing(conn, "exams", exam_cols, "duration_minutes", "INTEGER")
            _add_column_if_missing(conn, "exams", exam_cols, "starts_at", dt_type)
            _add_column_if_missing(conn, "exams", exam_cols, "ends_at", dt_type)
            _add_column_if_missing(conn, "exams", exam_cols, "share_token", "VARCHAR")
            _add_column_if_missing(conn, "exams", exam_cols, "access_password_hash", "VARCHAR")
            _add_column_if_missing(
                conn, "exams", exam_cols, "auto_grade_and_publish", f"BOOLEAN NOT NULL DEFAULT {bool_false}"
            )
            _add_column_if_missing(
                conn, "exams", exam_cols, "results_published", f"BOOLEAN NOT NULL DEFAULT {bool_false}"
            )
            _add_column_if_missing(
                conn, "exams", exam_cols, "allow_student_photo_upload", f"BOOLEAN NOT NULL DEFAULT {bool_false}"
            )
            _add_column_if_missing(
                conn, "exams", exam_cols, "is_deleted", f"BOOLEAN NOT NULL DEFAULT {bool_false}"
            )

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

        class_cols = _existing_columns(conn, "classes")
        if class_cols:
            _add_column_if_missing(conn, "classes", class_cols, "owner_teacher_id", "VARCHAR")

        student_cols = _existing_columns(conn, "students")
        if student_cols:
            _add_column_if_missing(conn, "students", student_cols, "user_id", "VARCHAR")
            _add_column_if_missing(conn, "students", student_cols, "username", "VARCHAR")

        q_cols = _existing_columns(conn, "questions")
        if q_cols:
            _add_column_if_missing(conn, "questions", q_cols, "image", "JSON")

        ans_cols = _existing_columns(conn, "student_answers")
        if ans_cols:
            _add_column_if_missing(conn, "student_answers", ans_cols, "image_quality", "FLOAT")
            _add_column_if_missing(conn, "student_answers", ans_cols, "extracted_text", "VARCHAR")
            _add_column_if_missing(conn, "student_answers", ans_cols, "source_metadata", "JSON")

            if dialect == "sqlite":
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

        # ? ایندکس‌های کارایی روی کلیدهای خارجی و ستون‌های پرکاربرد فیلتر
        perf_indexes = [
            "CREATE INDEX IF NOT EXISTS ix_connections_student_id ON connections (student_id)",
            "CREATE INDEX IF NOT EXISTS ix_connections_status ON connections (status)",
            "CREATE INDEX IF NOT EXISTS ix_exams_owner_teacher_id ON exams (owner_teacher_id)",
            "CREATE INDEX IF NOT EXISTS ix_exams_target_class_id ON exams (target_class_id)",
            "CREATE INDEX IF NOT EXISTS ix_exams_is_deleted ON exams (is_deleted)",
            "CREATE INDEX IF NOT EXISTS ix_questions_exam_id ON questions (exam_id)",
            "CREATE INDEX IF NOT EXISTS ix_classes_owner_teacher_id ON classes (owner_teacher_id)",
            "CREATE INDEX IF NOT EXISTS ix_students_class_id ON students (class_id)",
            "CREATE INDEX IF NOT EXISTS ix_students_user_id ON students (user_id)",
            "CREATE INDEX IF NOT EXISTS ix_class_memberships_student_id ON class_memberships (student_id)",
            "CREATE INDEX IF NOT EXISTS ix_exam_attempts_student_id ON exam_attempts (student_id)",
            "CREATE INDEX IF NOT EXISTS ix_student_answers_student_id ON student_answers (student_id)",
            "CREATE INDEX IF NOT EXISTS ix_student_answers_question_id ON student_answers (question_id)",
            "CREATE INDEX IF NOT EXISTS ix_grade_results_student_id ON grade_results (student_id)",
            "CREATE INDEX IF NOT EXISTS ix_grade_results_status ON grade_results (status)",
            "CREATE INDEX IF NOT EXISTS ix_grade_history_exam_id ON grade_history (exam_id)",
            "CREATE INDEX IF NOT EXISTS ix_grade_history_student_id ON grade_history (student_id)",
            "CREATE INDEX IF NOT EXISTS ix_question_bank_owner_teacher_id ON question_bank_items (owner_teacher_id)",
            "CREATE INDEX IF NOT EXISTS ix_student_exam_pub_student_id ON student_exam_publications (student_id)",
            "CREATE INDEX IF NOT EXISTS ix_grade_objections_exam_id ON grade_objections (exam_id)",
            "CREATE INDEX IF NOT EXISTS ix_grade_objections_student_id ON grade_objections (student_id)",
        ]
        for idx_sql in perf_indexes:
            try:
                conn.execute(text(idx_sql))
            except Exception:
                # Table may not exist in minimal unit-test schemas
                pass
