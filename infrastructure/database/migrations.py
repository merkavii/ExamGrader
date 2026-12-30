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
    bool_true = "1" if dialect == "sqlite" else "TRUE"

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
            _add_column_if_missing(conn, "users", user_cols, "admin_role", "VARCHAR")
            _add_column_if_missing(
                conn, "users", user_cols, "is_suspended", f"BOOLEAN NOT NULL DEFAULT {bool_false}"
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
                conn, "exams", exam_cols, "shuffle_questions", f"BOOLEAN NOT NULL DEFAULT {bool_false}"
            )
            _add_column_if_missing(
                conn, "exams", exam_cols, "shuffle_options", f"BOOLEAN NOT NULL DEFAULT {bool_false}"
            )
            _add_column_if_missing(
                conn, "exams", exam_cols, "track_tab_switches", f"BOOLEAN NOT NULL DEFAULT {bool_true}"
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

        attempt_cols = _existing_columns(conn, "exam_attempts")
        if attempt_cols:
            _add_column_if_missing(
                conn, "exam_attempts", attempt_cols, "tab_switch_count", "INTEGER NOT NULL DEFAULT 0"
            )
            _add_column_if_missing(
                conn, "exam_attempts", attempt_cols, "blur_count", "INTEGER NOT NULL DEFAULT 0"
            )
            _add_column_if_missing(conn, "exam_attempts", attempt_cols, "question_timings", "JSON")
            _add_column_if_missing(conn, "exam_attempts", attempt_cols, "anti_cheat_events", "JSON")
            _add_column_if_missing(
                conn, "exam_attempts", attempt_cols, "is_flagged", f"BOOLEAN NOT NULL DEFAULT {bool_false}"
            )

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
            "CREATE INDEX IF NOT EXISTS ix_users_admin_role ON users (admin_role)",
            "CREATE INDEX IF NOT EXISTS ix_users_is_suspended ON users (is_suspended)",
            "CREATE INDEX IF NOT EXISTS ix_admin_audit_logs_actor_id ON admin_audit_logs (actor_id)",
            "CREATE INDEX IF NOT EXISTS ix_admin_audit_logs_created_at ON admin_audit_logs (created_at)",
        ]
        for idx_sql in perf_indexes:
            try:
                conn.execute(text(idx_sql))
            except Exception:
                # Table may not exist in minimal unit-test schemas
                pass

        # ? مقداردهی اولیه پلن‌های اشتراک و تنظیمات پلتفرم در صورت خالی بودن
        try:
            existing_plans = conn.execute(text("SELECT COUNT(*) FROM subscription_plans")).scalar() or 0
            if existing_plans == 0:
                default_plans = [
                    ("free", "پایه (رایگان)", "مناسب برای شروع و آزمایش سامانه با یک کلاس کوچک", 0, 0, 2, 20, 3, 5, False),
                    ("pro", "حرفه‌ای (Pro)", "پیشنهادی برای دبیران فعال، معلمان خصوصی و کلاس‌های پرتعداد", 290000, 232000, 10, 150, None, 150, True),
                    ("school", "مدرسه و آموزشگاه", "مناسب مدارس، آموزشگاه‌ها و دبیران با ظرفیت بسیار بالا", 790000, 632000, None, None, None, None, False),
                ]
                for pid, label, sub, mp, yp, mc, ms, me, mai, feat in default_plans:
                    conn.execute(
                        text(
                            "INSERT INTO subscription_plans "
                            "(id, label_fa, subtitle_fa, monthly_price_toman, yearly_price_toman, "
                            "max_classes, max_students, max_active_exams, monthly_ai_questions, is_featured) "
                            "VALUES (:id, :label, :sub, :mp, :yp, :mc, :ms, :me, :mai, :feat)"
                        ),
                        {"id": pid, "label": label, "sub": sub, "mp": mp, "yp": yp, "mc": mc, "ms": ms, "me": me, "mai": mai, "feat": feat},
                    )
        except Exception:
            pass

        try:
            import json as _json

            default_settings = [
                ("maintenance_mode", {"enabled": False}, "فعال‌سازی حالت تعمیرات و توقف موقت دسترسی کاربران عادی"),
                ("registration_enabled", {"enabled": True}, "اجازه ثبت‌نام کاربران جدید در سامانه"),
                ("allow_demo_plan_switching", {"enabled": True}, "اجازه تغییر دمو پلن توسط معلم (در محیط عملیاتی خاموش شود)"),
                ("announcement_banner", {"enabled": False, "text": ""}, "پیام اطلاع‌رسانی عمومی در بالای پنل کاربران"),
            ]
            for key, val, desc in default_settings:
                exists = conn.execute(
                    text("SELECT 1 FROM platform_settings WHERE key = :k"), {"k": key}
                ).first()
                if not exists:
                    conn.execute(
                        text(
                            "INSERT INTO platform_settings (key, value, description) "
                            "VALUES (:k, :v, :d)"
                        ),
                        {"k": key, "v": _json.dumps(val, ensure_ascii=False), "d": desc},
                    )
        except Exception:
            pass
