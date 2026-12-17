from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.main import app
from app.models.student import Student

STEP1_TEST_PHONES = ["+919811122233", "9811122233", "+919811122244", "9811122255"]
STEP1_TEST_EMAILS = ["tamil.student@example.com", "meena.s@example.com", "legacy.step1@example.com"]


def _cleanup() -> None:
    with SessionLocal() as db:
        db.execute(delete(Student).where(Student.phone_number.in_(STEP1_TEST_PHONES)))
        db.execute(delete(Student).where(Student.email.in_(STEP1_TEST_EMAILS)))
        db.commit()


def test_step1_registration_email_indian_mobile_password_and_admin_visibility() -> None:
    _cleanup()
    client = TestClient(app)
    settings = get_settings()

    try:
        # 1. Invalid email, non-Indian mobile, short password, and mismatched confirm fail 422
        bad = client.post(
            "/api/v1/students/register",
            json={
                "full_name": "   ",
                "email": "not-an-email",
                "phone_number": "1234567890",
                "class_level": 13,
                "password": "short",
                "confirm_password": "other",
            },
        )
        assert bad.status_code == 422

        # 2. Password mismatch fails 422
        mismatch = client.post(
            "/api/v1/students/register",
            json={
                "full_name": "Meena S",
                "email": "Meena.S@Example.com",
                "phone_number": "+91 98111 22233",
                "class_level": 10,
                "password": "DinoSpeak@2026",
                "confirm_password": "DinoSpeak@Different",
            },
        )
        assert mismatch.status_code == 422

        # 3. Valid registration (normalized email + Indian mobile, Tamil name supported too)
        reg = client.post(
            "/api/v1/students/register",
            json={
                "full_name": "மீனா சுந்தர்",
                "email": "  Meena.S@Example.com ",
                "phone_number": "+91 98111 22233",
                "class_level": 10,
                "password": "DinoSpeak@2026",
                "confirm_password": "DinoSpeak@2026",
            },
        )
        assert reg.status_code == 201
        reg_data = reg.json()
        assert reg_data["email"] == "meena.s@example.com"
        assert reg_data["phone_number"] == "+919811122233"
        assert reg_data["class_level"] == 10
        assert reg_data["account_status"] == "active"
        assert reg_data["last_login_at"] is None
        assert "pin_hash" not in reg_data
        assert "password" not in reg_data

        # Verify hashed in DB cleanly
        with SessionLocal() as db:
            row = db.execute(
                select(Student).where(Student.id == reg_data["id"])
            ).scalar_one()
            assert row.pin_hash and row.pin_hash.startswith("pbkdf2_sha256$")
            assert row.pin_hash != "DinoSpeak@2026"
            assert row.last_login_at is None

        # 4. Duplicate email rejected 409
        dup_email = client.post(
            "/api/v1/students/register",
            json={
                "full_name": "Another User",
                "email": "meena.s@example.com",
                "phone_number": "9811122244",
                "class_level": 8,
                "password": "DinoSpeak@2026",
                "confirm_password": "DinoSpeak@2026",
            },
        )
        assert dup_email.status_code == 409

        # 5. Duplicate mobile (without +91) rejected 409
        dup_phone = client.post(
            "/api/v1/students/register",
            json={
                "full_name": "Another User",
                "email": "tamil.student@example.com",
                "phone_number": "9811122233",
                "class_level": 8,
                "password": "DinoSpeak@2026",
                "confirm_password": "DinoSpeak@2026",
            },
        )
        assert dup_phone.status_code == 409

        # 6. Invalid login fails 401
        bad_login = client.post(
            "/api/v1/student/access",
            json={"email": "meena.s@example.com", "password": "WrongPassword123"},
        )
        assert bad_login.status_code == 401

        # 7. Valid login with email + password + remember_me=True updates last_login_at & extends TTL
        good_login = client.post(
            "/api/v1/student/access",
            json={
                "email": "Meena.S@Example.com",
                "password": "DinoSpeak@2026",
                "remember_me": True,
            },
        )
        assert good_login.status_code == 200
        login_data = good_login.json()
        assert login_data["email"] == "meena.s@example.com"
        assert login_data["class_level"] == 10
        assert login_data["last_login_at"] is not None
        assert login_data["expires_in"] >= 30 * 24 * 3600 - 60

        student_hdr = {"Authorization": f"Bearer {login_data['access_token']}"}
        assert client.get("/api/v1/admin/dashboard", headers=student_hdr).status_code == 403
        assert client.get("/api/v1/admin/students", headers=student_hdr).status_code == 403

        # 8. Admin portal sees newly registered student automatically with full safe details (no pin_hash)
        admin_login = client.post(
            "/api/v1/admin/login",
            json={"username": settings.ADMIN_USERNAME, "password": settings.ADMIN_PASSWORD},
        )
        assert admin_login.status_code == 200
        admin_hdr = {"Authorization": f"Bearer {admin_login.json()['access_token']}"}

        dash = client.get("/api/v1/admin/dashboard?search=meena.s@example.com", headers=admin_hdr)
        assert dash.status_code == 200
        dash_json = dash.json()
        assert dash_json["total_students"] >= 1
        assert dash_json["today_registrations"] >= 1
        assert len(dash_json["students"]) == 1
        stu_admin = dash_json["students"][0]
        assert stu_admin["full_name"] == "மீனா சுந்தர்"
        assert stu_admin["email"] == "meena.s@example.com"
        assert stu_admin["phone_number"] == "+919811122233"
        assert stu_admin["class_level"] == 10
        assert stu_admin["account_status"] == "active"
        assert stu_admin["last_login_at"] is not None
        assert "pin_hash" not in stu_admin
        assert "password" not in stu_admin

        # 9. Authenticated profile completion safely adds missing email to legacy student
        leg_reg = client.post(
            "/api/v1/students/register",
            json={
                "full_name": "Legacy Learner",
                "phone_number": "9811122255",
                "class_level": 7,
                "location": "Madurai",
                "passcode": "Dino1234",
            },
        )
        assert leg_reg.status_code == 201
        leg_hdr = {"Authorization": f"Bearer {leg_reg.json()['access_token']}"}
        comp = client.post(
            "/api/v1/student/profile/complete",
            headers=leg_hdr,
            json={"email": "Legacy.Step1@Example.com"},
        )
        assert comp.status_code == 200
        assert comp.json()["email"] == "legacy.step1@example.com"

        # Logout revokes student token
        assert client.post("/api/v1/student/logout", headers=leg_hdr).status_code == 200
        assert client.get("/api/v1/student/me", headers=leg_hdr).status_code == 401
    finally:
        _cleanup()
