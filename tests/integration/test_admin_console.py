# * ==============================================================================
# *        Integration Test: Admin & Super Admin Security Console
# * ==============================================================================

import json

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.dependencies import get_db_session
from app.main import app
from infrastructure.database.migrations import run_migrations
from infrastructure.database.models import UserORM
from security.auth import decode_access_token


@pytest.fixture()
def env():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def _set_fk(dbapi_conn, _conn_record):
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    run_migrations(engine)
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    def override_get_db_session():
        session = TestingSessionLocal()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db_session] = override_get_db_session
    client = TestClient(app)

    def register(username: str, full_name: str, role: str, password: str = "Pass@1234"):
        res = client.post(
            "/auth/register",
            json={
                "username": username,
                "full_name": full_name,
                "role": role,
                "password": password,
            },
        )
        assert res.status_code == 201, res.text
        return res.json()

    def set_admin_role(user_id: str, admin_role: str | None):
        with TestingSessionLocal() as db:
            row = db.get(UserORM, user_id)
            assert row is not None
            row.admin_role = admin_role
            db.commit()

    def admin_login(identifier: str, password: str = "Pass@1234"):
        return client.post(
            "/admin/auth/login",
            json={"identifier": identifier, "password": password},
        )

    yield {
        "client": client,
        "session_factory": TestingSessionLocal,
        "register": register,
        "set_admin_role": set_admin_role,
        "admin_login": admin_login,
    }
    app.dependency_overrides.clear()


def _hdr(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_admin_auth_and_bidirectional_token_isolation(env):
    client = env["client"]
    # Unauthenticated
    assert client.get("/admin/overview").status_code == 401

    teacher = env["register"]("t_normal", "معلم عادی", "teacher")
    # Normal teacher cannot log in to admin console
    assert env["admin_login"]("t_normal").status_code == 403
    # Normal app token cannot access /admin/*
    assert client.get("/admin/overview", headers=_hdr(teacher["access_token"])).status_code == 403

    # Promote to super_admin and obtain isolated admin_console token
    env["set_admin_role"](teacher["user"]["id"], "super_admin")
    a_res = env["admin_login"]("t_normal")
    assert a_res.status_code == 200, a_res.text
    admin_token = a_res.json()["access_token"]
    payload = decode_access_token(admin_token)
    assert payload is not None
    assert payload["scope"] == "admin_console"

    # Admin console token works on /admin/*
    assert client.get("/admin/auth/me", headers=_hdr(admin_token)).status_code == 200
    assert client.get("/admin/overview", headers=_hdr(admin_token)).status_code == 200

    # Admin console token CANNOT be used on regular user routes
    assert client.get("/auth/me", headers=_hdr(admin_token)).status_code == 403


def test_admin_login_rate_limit(env):
    sup = env["register"]("rl_admin", "ادمین محدود", "teacher")
    env["set_admin_role"](sup["user"]["id"], "admin")

    for _ in range(5):
        res = env["admin_login"]("rl_admin", password="wrong_password")
        assert res.status_code == 401
    blocked = env["admin_login"]("rl_admin", password="wrong_password")
    assert blocked.status_code == 429
    assert "Retry-After" in blocked.headers


def test_admin_vs_super_admin_rbac_impersonation_and_suspend(env):
    client = env["client"]
    super_u = env["register"]("boss_sa", "سوپرادمین", "teacher")
    admin_u = env["register"]("helper_ad", "ادمین پشتیبان", "teacher")
    admin_2 = env["register"]("other_ad", "ادمین دوم", "teacher")
    student_u = env["register"]("stu_one", "دانش‌آموز یک", "student")

    env["set_admin_role"](super_u["user"]["id"], "super_admin")
    env["set_admin_role"](admin_u["user"]["id"], "admin")
    env["set_admin_role"](admin_2["user"]["id"], "admin")

    sa_tok = env["admin_login"]("boss_sa").json()["access_token"]
    ad_tok = env["admin_login"]("helper_ad").json()["access_token"]

    # Admin can inspect overview, list users, get detail
    ov = client.get("/admin/overview", headers=_hdr(ad_tok))
    assert ov.status_code == 200
    assert ov.json()["total_users"] == 4
    assert ov.json()["super_admins_count"] == 1
    assert ov.json()["admins_count"] == 2

    det = client.get(f"/admin/users/{student_u['user']['id']}", headers=_hdr(ad_tok))
    assert det.status_code == 200
    assert det.json()["user"]["username"] == "stu_one"

    # Admin CANNOT impersonate or suspend super_admin or another admin
    assert (
        client.post(
            f"/admin/users/{super_u['user']['id']}/impersonate",
            json={"reason": "بررسی حساب"},
            headers=_hdr(ad_tok),
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/admin/users/{admin_2['user']['id']}/impersonate",
            json={"reason": "بررسی حساب"},
            headers=_hdr(ad_tok),
        ).status_code
        == 403
    )
    assert (
        client.patch(
            f"/admin/users/{super_u['user']['id']}/status",
            json={"is_suspended": True, "reason": "تست امنیتی"},
            headers=_hdr(ad_tok),
        ).status_code
        == 403
    )

    # Admin CANNOT execute super_admin mutations
    assert (
        client.patch(
            f"/admin/users/{student_u['user']['id']}/plan",
            json={"plan": "pro", "days": 30, "reason": "ارتقا"},
            headers=_hdr(ad_tok),
        ).status_code
        == 403
    )
    assert (
        client.patch(
            f"/admin/users/{student_u['user']['id']}/admin-role",
            json={"admin_role": "admin", "reason": "ارتقای نقش"},
            headers=_hdr(ad_tok),
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/admin/users/{student_u['user']['id']}/reset-password",
            json={"new_password": "NewPassword123", "reason": "ریست"},
            headers=_hdr(ad_tok),
        ).status_code
        == 403
    )
    assert (
        client.patch(
            "/admin/plans/pro",
            json={"monthly_price_toman": 1000},
            headers=_hdr(ad_tok),
        ).status_code
        == 403
    )
    assert (
        client.patch(
            "/admin/settings/registration_enabled",
            json={"value": {"enabled": False}},
            headers=_hdr(ad_tok),
        ).status_code
        == 403
    )

    # Admin CAN impersonate normal student (30-min token with imp_by)
    imp = client.post(
        f"/admin/users/{student_u['user']['id']}/impersonate",
        json={"reason": "رفع مشکل مشاهده کارنامه"},
        headers=_hdr(ad_tok),
    )
    assert imp.status_code == 200, imp.text
    imp_tok = imp.json()["access_token"]
    assert imp.json()["expires_in_minutes"] == 30
    assert imp.json()["impersonated_by"] == "helper_ad"

    me = client.get("/auth/me", headers=_hdr(imp_tok))
    assert me.status_code == 200
    assert me.json()["username"] == "stu_one"
    assert me.json()["impersonated_by"] == "helper_ad"

    # Super Admin CAN impersonate admin
    imp_ad = client.post(
        f"/admin/users/{admin_2['user']['id']}/impersonate",
        json={"reason": "بازبینی پشتیبانی"},
        headers=_hdr(sa_tok),
    )
    assert imp_ad.status_code == 200

    # Admin CAN suspend normal student → invalidates active token & blocks login
    stu_tok = student_u["access_token"]
    sus = client.patch(
        f"/admin/users/{student_u['user']['id']}/status",
        json={"is_suspended": True, "reason": "تخلف موقت"},
        headers=_hdr(ad_tok),
    )
    assert sus.status_code == 200
    assert sus.json()["is_suspended"] is True
    assert client.get("/auth/me", headers=_hdr(stu_tok)).status_code == 401
    assert (
        client.post(
            "/auth/login",
            json={"identifier": "stu_one", "password": "Pass@1234"},
        ).status_code
        == 403
    )

    # Unsuspend restores login
    unsus = client.patch(
        f"/admin/users/{student_u['user']['id']}/status",
        json={"is_suspended": False, "reason": "رفع مسدودی"},
        headers=_hdr(ad_tok),
    )
    assert unsus.status_code == 200
    assert (
        client.post(
            "/auth/login",
            json={"identifier": "stu_one", "password": "Pass@1234"},
        ).status_code
        == 200
    )


def test_super_admin_pricing_settings_password_reset_and_audit_logs(env):
    client = env["client"]
    super_u = env["register"]("sa_root", "مدیر کل", "teacher")
    teacher_u = env["register"]("t_target", "معلم هدف", "teacher")
    env["set_admin_role"](super_u["user"]["id"], "super_admin")

    sa_tok = env["admin_login"]("sa_root").json()["access_token"]

    # Super admin cannot demote themselves
    assert (
        client.patch(
            f"/admin/users/{super_u['user']['id']}/admin-role",
            json={"admin_role": None, "reason": "حذف خودم"},
            headers=_hdr(sa_tok),
        ).status_code
        == 400
    )

    # Super admin updates plan pricing & limits → reflected live in public GET /subscription/plans
    p_res = client.patch(
        "/admin/plans/pro",
        json={
            "monthly_price_toman": 350000,
            "yearly_price_toman": 280000,
            "max_classes": 20,
            "monthly_ai_questions": 300,
        },
        headers=_hdr(sa_tok),
    )
    assert p_res.status_code == 200, p_res.text

    public_plans = client.get("/subscription/plans")
    assert public_plans.status_code == 200
    pro = next(p for p in public_plans.json() if p["id"] == "pro")
    assert pro["monthly_price_toman"] == 350000
    assert pro["yearly_price_toman"] == 280000
    assert pro["max_classes"] == 20
    assert pro["monthly_ai_questions"] == 300

    # Super admin updates user plan
    up_plan = client.patch(
        f"/admin/users/{teacher_u['user']['id']}/plan",
        json={"plan": "school", "days": 90, "reason": "قرارداد مدرسه"},
        headers=_hdr(sa_tok),
    )
    assert up_plan.status_code == 200
    assert up_plan.json()["plan"] == "school"

    # Super admin resets user password → old token invalidated, new password works
    old_tok = teacher_u["access_token"]
    secret_new_pw = "UltraSecretReset!99"
    rst = client.post(
        f"/admin/users/{teacher_u['user']['id']}/reset-password",
        json={"new_password": secret_new_pw, "reason": "درخواست تلفنی معلم"},
        headers=_hdr(sa_tok),
    )
    assert rst.status_code == 204
    assert client.get("/auth/me", headers=_hdr(old_tok)).status_code == 401
    assert (
        client.post(
            "/auth/login", json={"identifier": "t_target", "password": secret_new_pw}
        ).status_code
        == 200
    )

    # Super admin disables registration → /auth/register returns 403
    set_res = client.patch(
        "/admin/settings/registration_enabled",
        json={"value": {"enabled": False}},
        headers=_hdr(sa_tok),
    )
    assert set_res.status_code == 200
    blocked_reg = client.post(
        "/auth/register",
        json={
            "username": "new_blocked",
            "full_name": "مسدود",
            "role": "student",
            "password": "Pass@1234",
        },
    )
    assert blocked_reg.status_code == 403

    # Audit logs record all actions and NEVER leak plaintext passwords or tokens
    logs_res = client.get("/admin/audit-logs", headers=_hdr(sa_tok))
    assert logs_res.status_code == 200
    logs = logs_res.json()
    actions = {entry["action"] for entry in logs}
    assert {
        "admin.login",
        "plan.update",
        "user.update_plan",
        "user.reset_password",
        "setting.update",
    }.issubset(actions)

    serialized = json.dumps(logs, ensure_ascii=False)
    assert secret_new_pw not in serialized
    assert sa_tok not in serialized
    assert old_tok not in serialized


def test_live_plan_limits_and_platform_settings_enforcement(env):
    client = env["client"]
    super_u = env["register"]("sa_enforce", "سوپرادمین تست", "teacher")
    teacher_u = env["register"]("t_limited", "معلم محدود", "teacher")
    env["set_admin_role"](super_u["user"]["id"], "super_admin")

    sa_tok = env["admin_login"]("sa_enforce").json()["access_token"]
    t_tok = teacher_u["access_token"]

    # Super admin lowers free plan max_classes to 1 → teacher can create 1 class, 2nd returns 403
    assert (
        client.patch(
            "/admin/plans/free",
            json={"max_classes": 1},
            headers=_hdr(sa_tok),
        ).status_code
        == 200
    )
    me_sub = client.get("/subscription/me", headers=_hdr(t_tok))
    assert me_sub.status_code == 200
    assert me_sub.json()["limits"]["max_classes"] == 1

    c1 = client.post("/classes", json={"name": "کلاس اول"}, headers=_hdr(t_tok))
    assert c1.status_code == 201
    c2 = client.post("/classes", json={"name": "کلاس دوم"}, headers=_hdr(t_tok))
    assert c2.status_code == 403

    # Disabling allow_demo_plan_switching in DB blocks teacher self-upgrade
    assert (
        client.patch(
            "/admin/settings/allow_demo_plan_switching",
            json={"value": {"enabled": False}},
            headers=_hdr(sa_tok),
        ).status_code
        == 200
    )
    sel = client.post(
        "/subscription/select-plan",
        json={"plan": "pro", "billing_cycle": "monthly"},
        headers=_hdr(t_tok),
    )
    assert sel.status_code == 403

    # Announcement banner + maintenance_mode reflected on /platform/status and enforced with 503
    assert (
        client.patch(
            "/admin/settings/announcement_banner",
            json={"value": {"enabled": True, "text": "اطلاعیه تست سامانه"}},
            headers=_hdr(sa_tok),
        ).status_code
        == 200
    )
    assert (
        client.patch(
            "/admin/settings/maintenance_mode",
            json={"value": {"enabled": True}},
            headers=_hdr(sa_tok),
        ).status_code
        == 200
    )
    status_res = client.get("/platform/status")
    assert status_res.status_code == 200
    assert status_res.json()["maintenance_mode"] is True
    assert status_res.json()["allow_demo_plan_switching"] is False
    assert status_res.json()["announcement_banner"] == {
        "enabled": True,
        "text": "اطلاعیه تست سامانه",
    }

    # Normal teacher blocked (503) while admin console & health stay accessible
    assert client.get("/classes", headers=_hdr(t_tok)).status_code == 503
    assert client.get("/health").status_code == 200
    assert client.get("/admin/overview", headers=_hdr(sa_tok)).status_code == 200

    # Turn off maintenance mode → teacher access resumes
    assert (
        client.patch(
            "/admin/settings/maintenance_mode",
            json={"value": {"enabled": False}},
            headers=_hdr(sa_tok),
        ).status_code
        == 200
    )
    assert client.get("/classes", headers=_hdr(t_tok)).status_code == 200

