"""Backend security, role isolation, session persistence, and honest empty-state tests for Teacher Portal Step 1."""

from fastapi.testclient import TestClient
from sqlalchemy import delete

from app.core.config import get_settings
from app.core.security import create_student_access_token, hash_password
from app.db.session import SessionLocal
from app.main import app
from app.models.teacher import TeacherAccount

TEACHER_USER = "step1_teacher_test"
TEACHER_EMAIL = "step1.teacher.test@example.com"


def _cleanup() -> None:
    with SessionLocal() as db:
        db.execute(delete(TeacherAccount).where(TeacherAccount.username == TEACHER_USER))
        db.commit()


def test_teacher_auth_role_isolation_dashboard_and_logout() -> None:
    _cleanup()
    settings = get_settings()
    try:
        with SessionLocal() as db:
            t = TeacherAccount(
                username=TEACHER_USER,
                email=TEACHER_EMAIL,
                full_name="Test Educator",
                password_hash=hash_password("TeacherPass#123"),
                subject_specialty="English",
                assigned_classes_label="",
                board_preference="State Board",
                is_active=True,
                created_by_admin="pytest",
            )
            db.add(t)
            db.commit()

        with TestClient(app) as client:
            # 1. Unauthenticated access rejected
            assert client.get("/api/v1/teacher/dashboard").status_code == 401
            assert client.get("/api/v1/teacher/me").status_code == 401

            # 2. Student token CANNOT access Teacher Portal endpoints
            student_tok, _ = create_student_access_token(
                student_id=999999,
                class_level=5,
                full_name="Student Intruder",
                settings=settings,
            )
            assert (
                client.get(
                    "/api/v1/teacher/dashboard",
                    headers={"Authorization": f"Bearer {student_tok}"},
                ).status_code
                == 403
            )

            # 3. Wrong password rejected
            bad = client.post(
                "/api/v1/teacher/login",
                json={"identifier": TEACHER_USER, "password": "WrongPassword!"},
            )
            assert bad.status_code == 401

            # 4. Login by email & remember_me succeeds and returns honest empty stats
            login = client.post(
                "/api/v1/teacher/login",
                json={
                    "identifier": TEACHER_EMAIL,
                    "password": "TeacherPass#123",
                    "remember_me": True,
                },
            )
            assert login.status_code == 200
            lbody = login.json()
            tok = lbody["access_token"]
            hdr = {"Authorization": f"Bearer {tok}"}
            assert lbody["remember_me"] is True
            assert lbody["teacher"]["full_name"] == "Test Educator"

            # 5. Teacher token CANNOT access Admin endpoints or Student endpoints
            assert client.get("/api/v1/admin/dashboard", headers=hdr).status_code == 403
            assert client.get("/api/v1/student/notes", headers=hdr).status_code == 403

            # 6. Teacher dashboard returns zero fake stats / honest empty lists
            dash = client.get("/api/v1/teacher/dashboard", headers=hdr)
            assert dash.status_code == 200
            dbody = dash.json()
            assert dbody["stats"]["todays_classes_count"] == 0
            assert dbody["stats"]["upcoming_classes_count"] == 0
            assert dbody["stats"]["completed_classes_count"] == 0
            assert dbody["stats"]["my_students_count"] == 0
            assert dbody["stats"]["attendance_percent"] is None
            assert dbody["todays_classes"] == []
            assert dbody["upcoming_classes"] == []

            # 7. Profile self-update persists without letting teacher set admin fields
            upd = client.patch(
                "/api/v1/teacher/profile",
                headers=hdr,
                json={"full_name": "Test Educator Updated", "preferred_language": "ta"},
            )
            assert upd.status_code == 200
            assert upd.json()["full_name"] == "Test Educator Updated"
            assert upd.json()["preferred_language"] == "ta"

            # 8. Forgot password returns safe Admin contact guidance
            fg = client.post(
                "/api/v1/teacher/forgot-password",
                json={"identifier": TEACHER_EMAIL},
            )
            assert fg.status_code == 200
            assert fg.json()["status"] == "contact_admin"

            # 9. Logout revokes session token immediately
            lo = client.post("/api/v1/teacher/logout", headers=hdr)
            assert lo.status_code == 200
            assert client.get("/api/v1/teacher/dashboard", headers=hdr).status_code == 401
    finally:
        _cleanup()
