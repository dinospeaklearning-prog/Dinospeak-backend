from fastapi.testclient import TestClient
import pytest
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError

from app.core.config import get_settings
from app.core.security import configure_single_owner_admin
from app.db.session import SessionLocal
from app.main import app
from app.models.admin import AdminAccount, AdminSession
from app.models.student import Student

STEP4_PHONES = ["+919777000101", "+919777000102"]
STEP4_EMAILS = ["step4.aarav@example.com", "step4.divya@example.com"]


def _cleanup_students() -> None:
    with SessionLocal() as db:
        db.execute(delete(Student).where(Student.phone_number.in_(STEP4_PHONES)))
        db.execute(delete(Student).where(Student.email.in_(STEP4_EMAILS)))
        db.commit()


def test_single_active_owner_admin_enforced_and_prior_sessions_revoked() -> None:
    client = TestClient(app)
    settings = get_settings()

    # 1. Login with test admin A and verify /admin/me works
    res_a = client.post(
        "/api/v1/admin/login",
        json={"username": settings.ADMIN_USERNAME, "password": settings.ADMIN_PASSWORD},
    )
    assert res_a.status_code == 200
    token_a = res_a.json()["access_token"]
    hdr_a = {"Authorization": f"Bearer {token_a}"}
    assert client.get("/api/v1/admin/me", headers=hdr_a).status_code == 200

    # 2. Configure new owner admin B -> must disable A and revoke A's session token
    with SessionLocal() as db:
        account_b, disabled_cnt, revoked_cnt = configure_single_owner_admin(
            db,
            username="owner_sole_admin",
            password="OwnerPass#Step4_99",
        )
        assert disabled_cnt >= 1
        assert revoked_cnt >= 1
        active_cnt = int(
            db.execute(
                select(func.count(AdminAccount.id)).where(AdminAccount.is_active.is_(True))
            ).scalar_one()
        )
        assert active_cnt == 1
        assert account_b.password_hash.startswith("pbkdf2_sha256$")

    # 3. Previous admin A credentials & previous session token MUST be rejected
    assert client.get("/api/v1/admin/me", headers=hdr_a).status_code == 401
    assert client.get("/api/v1/admin/dashboard", headers=hdr_a).status_code == 401
    old_login = client.post(
        "/api/v1/admin/login",
        json={"username": settings.ADMIN_USERNAME, "password": settings.ADMIN_PASSWORD},
    )
    assert old_login.status_code == 401

    # 4. PostgreSQL partial unique index prevents creating a second active admin row directly
    with SessionLocal() as db:
        db.add(
            AdminAccount(
                username="illegal_second_admin",
                password_hash="pbkdf2_sha256$200000$salt$hash",
                is_active=True,
            )
        )
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()

    # 5. Sole owner B can sign in, check settings, and logout revokes session in PostgreSQL
    res_b = client.post(
        "/api/v1/admin/login",
        json={"username": "owner_sole_admin", "password": "OwnerPass#Step4_99"},
    )
    assert res_b.status_code == 200
    token_b = res_b.json()["access_token"]
    hdr_b = {"Authorization": f"Bearer {token_b}"}

    settings_res = client.get("/api/v1/admin/settings", headers=hdr_b)
    assert settings_res.status_code == 200
    s_body = settings_res.json()
    assert s_body["active_admin_username"] == "owner_sole_admin"
    assert s_body["active_admin_count"] == 1
    assert len(s_body["scheduled_features"]) == 3

    assert client.post("/api/v1/admin/logout", headers=hdr_b).status_code == 200
    assert client.get("/api/v1/admin/me", headers=hdr_b).status_code == 401
    with SessionLocal() as db:
        active_sessions = int(
            db.execute(
                select(func.count(AdminSession.id)).where(AdminSession.is_revoked.is_(False))
            ).scalar_one()
        )
        assert active_sessions == 0


def test_step4_directory_pagination_student_detail_and_classes_endpoints() -> None:
    _cleanup_students()
    client = TestClient(app)
    settings = get_settings()

    try:
        # Register 2 isolated test students
        r1 = client.post(
            "/api/v1/students/register",
            json={
                "full_name": "Aarav Step4",
                "email": "step4.aarav@example.com",
                "phone_number": "+91 97770 00101",
                "class_level": 5,
                "password": "StudentPass@4",
                "confirm_password": "StudentPass@4",
            },
        )
        assert r1.status_code == 201
        st1 = r1.json()
        st1_hdr = {"Authorization": f"Bearer {st1['access_token']}"}

        r2 = client.post(
            "/api/v1/students/register",
            json={
                "full_name": "Divya Step4",
                "email": "step4.divya@example.com",
                "phone_number": "+91 97770 00102",
                "class_level": 12,
                "password": "StudentPass@4",
                "confirm_password": "StudentPass@4",
            },
        )
        assert r2.status_code == 201

        # Student token MUST be blocked from all new Step 4 admin endpoints
        for route in (
            "/api/v1/admin/students/directory",
            f"/api/v1/admin/students/{st1['id']}",
            "/api/v1/admin/classes",
            "/api/v1/admin/settings",
        ):
            assert client.get(route, headers=st1_hdr).status_code == 403

        admin_tok = client.post(
            "/api/v1/admin/login",
            json={"username": settings.ADMIN_USERNAME, "password": settings.ADMIN_PASSWORD},
        ).json()["access_token"]
        admin_hdr = {"Authorization": f"Bearer {admin_tok}"}

        # Paginated directory search by email, class, date filter, sort
        dir_res = client.get(
            "/api/v1/admin/students/directory",
            params={
                "search": "step4.aarav@example.com",
                "class_level": 5,
                "date_filter": "today",
                "sort_by": "name_asc",
                "page": 1,
                "page_size": 8,
            },
            headers=admin_hdr,
        )
        assert dir_res.status_code == 200
        dir_body = dir_res.json()
        assert dir_body["total"] == 1
        assert dir_body["items"][0]["full_name"] == "Aarav Step4"
        assert "pin_hash" not in dir_body["items"][0]

        # Individual student details endpoint (no destructive delete, no password leaks)
        detail_res = client.get(f"/api/v1/admin/students/{st1['id']}", headers=admin_hdr)
        assert detail_res.status_code == 200
        detail_body = detail_res.json()
        assert detail_body["email"] == "step4.aarav@example.com"
        assert detail_body["class_level"] == 5
        assert "pin_hash" not in detail_body

        # Class Management (1-12) endpoint
        classes_res = client.get("/api/v1/admin/classes", headers=admin_hdr)
        assert classes_res.status_code == 200
        classes = classes_res.json()
        assert len(classes) == 12
        cls12 = next(c for c in classes if c["class_level"] == 12)
        assert cls12["students_count"] >= 1
        assert any(s["full_name"] == "Divya Step4" for s in cls12["students"])

        # Dashboard trends & weekly activity arrays populated cleanly
        dash_res = client.get("/api/v1/admin/dashboard", headers=admin_hdr)
        assert dash_res.status_code == 200
        dash = dash_res.json()
        assert len(dash["registration_trends"]) == 7
        assert len(dash["weekly_learning_activity"]) == 7
    finally:
        _cleanup_students()
