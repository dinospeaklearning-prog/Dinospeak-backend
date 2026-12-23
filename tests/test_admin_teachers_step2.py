"""End-to-end backend tests for Step 2 Admin Teacher Management (CRUD, duplicates, status, password reset, photo, no delete)."""

from fastapi.testclient import TestClient
from sqlalchemy import delete

from app.core.config import get_settings
from app.core.security import create_student_access_token
from app.db.session import SessionLocal
from app.main import app
from app.models.teacher import TeacherAccount

TEST_EMAIL = "step2.priya@dinospeak.test"
TEST_USER = "step2_priya_eng"


def _cleanup() -> None:
    with SessionLocal() as db:
        db.execute(delete(TeacherAccount).where(TeacherAccount.username == TEST_USER))
        db.commit()


def test_admin_teacher_management_full_lifecycle_without_delete() -> None:
    _cleanup()
    settings = get_settings()
    try:
        with TestClient(app) as client:
            # 1. Admin login + Student forbidden guard
            s_tok, _ = create_student_access_token(
                student_id=999998,
                class_level=8,
                full_name="Student Guard",
                settings=settings,
            )
            assert (
                client.get(
                    "/api/v1/admin/teachers",
                    headers={"Authorization": f"Bearer {s_tok}"},
                ).status_code
                == 403
            )

            adm = client.post(
                "/api/v1/admin/login",
                json={
                    "username": settings.ADMIN_USERNAME,
                    "password": settings.ADMIN_PASSWORD,
                },
            )
            assert adm.status_code == 200
            hdr = {"Authorization": f"Bearer {adm.json()['access_token']}"}

            # 2. Create teacher with temporary password, multiple classes, and strong validation
            bad_pw = client.post(
                "/api/v1/admin/teachers",
                headers=hdr,
                json={
                    "full_name": "Ms. Priya",
                    "email": TEST_EMAIL,
                    "username": TEST_USER,
                    "phone_number": "9876543210",
                    "password": "short",
                    "confirm_password": "short",
                    "subject_specialty": "English",
                    "eligible_classes": [6, 7, 8],
                    "board_preference": "Tamil Nadu State Board",
                    "preferred_language": "en",
                    "is_active": True,
                },
            )
            assert bad_pw.status_code == 422

            created = client.post(
                "/api/v1/admin/teachers",
                headers=hdr,
                json={
                    "full_name": "Ms. Priya S",
                    "email": TEST_EMAIL,
                    "username": TEST_USER,
                    "phone_number": "9876543210",
                    "password": "TempPass123",
                    "confirm_password": "TempPass123",
                    "subject_specialty": "English",
                    "eligible_classes": [6, 7, 8],
                    "board_preference": "Tamil Nadu State Board",
                    "preferred_language": "en",
                    "is_active": True,
                },
            )
            assert created.status_code == 201
            cbody = created.json()
            tid = cbody["teacher"]["id"]
            assert cbody["teacher"]["eligible_classes"] == [6, 7, 8]
            assert cbody["teacher"]["must_change_password"] is False
            assert "password_hash" not in str(cbody)

            # 3. Duplicate email & duplicate username rejected cleanly
            dup = client.post(
                "/api/v1/admin/teachers",
                headers=hdr,
                json={
                    "full_name": "Duplicate Teacher",
                    "email": TEST_EMAIL,
                    "username": "other_user_step2",
                    "phone_number": "9876543211",
                    "password": "TempPass123",
                    "confirm_password": "TempPass123",
                    "subject_specialty": "Mathematics",
                    "eligible_classes": [9],
                    "board_preference": "CBSE",
                    "preferred_language": "en",
                    "is_active": True,
                },
            )
            assert dup.status_code == 409

            # 4. Search & filters work against real DB
            lst = client.get(
                "/api/v1/admin/teachers",
                headers=hdr,
                params={"search": "Priya", "subject": "English", "class_level": 7, "status": "active"},
            )
            assert lst.status_code == 200
            lbody = lst.json()
            assert any(it["id"] == tid for it in lbody["items"])

            # 5. Profile photo upload (minimal valid PNG)
            png_bytes = (
                b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
                b"\x08\x06\x00\x00\x00\x1f\x15c4\x00\x00\x00\nIDATx\x9cc\x00\x01\x00"
                b"\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
            )
            up = client.post(
                f"/api/v1/admin/teachers/{tid}/photo",
                headers=hdr,
                files={"file": ("avatar.png", png_bytes, "image/png")},
            )
            assert up.status_code == 200
            assert up.json()["teacher"]["photo_url"]

            # 6. Edit Teacher details
            ed = client.patch(
                f"/api/v1/admin/teachers/{tid}",
                headers=hdr,
                json={"subject_specialty": "Mathematics", "eligible_classes": [9, 10]},
            )
            assert ed.status_code == 200
            assert ed.json()["teacher"]["subject_specialty"] == "Mathematics"
            assert ed.json()["teacher"]["eligible_classes"] == [9, 10]

            # 7. Teacher signs in -> Admin deactivates -> Teacher session rejected immediately
            tlog = client.post(
                "/api/v1/teacher/login",
                json={"identifier": TEST_USER, "password": "TempPass123"},
            )
            assert tlog.status_code == 200
            ttok = tlog.json()["access_token"]
            thdr = {"Authorization": f"Bearer {ttok}"}
            assert client.get("/api/v1/teacher/dashboard", headers=thdr).status_code == 200

            deact = client.post(
                f"/api/v1/admin/teachers/{tid}/toggle-status",
                headers=hdr,
                json={"is_active": False},
            )
            assert deact.status_code == 200
            assert deact.json()["teacher"]["is_active"] is False
            assert client.get("/api/v1/teacher/dashboard", headers=thdr).status_code == 401
            assert (
                client.post(
                    "/api/v1/teacher/login",
                    json={"identifier": TEST_USER, "password": "TempPass123"},
                ).status_code
                == 401
            )

            # 8. Reactivate + Reset Password
            act = client.post(
                f"/api/v1/admin/teachers/{tid}/toggle-status",
                headers=hdr,
                json={"is_active": True},
            )
            assert act.status_code == 200
            rst = client.post(
                f"/api/v1/admin/teachers/{tid}/reset-password",
                headers=hdr,
                json={"new_password": "NewTemp456", "confirm_password": "NewTemp456"},
            )
            assert rst.status_code == 200
            assert (
                client.post(
                    "/api/v1/teacher/login",
                    json={"identifier": TEST_EMAIL, "password": "NewTemp456"},
                ).status_code
                == 200
            )

            # 9. Audit trail captured & NO DELETE endpoint exists
            prof = client.get(f"/api/v1/admin/teachers/{tid}", headers=hdr)
            assert prof.status_code == 200
            actions = {a["action"] for a in prof.json()["recent_activity"]}
            assert {"created", "updated", "deactivated", "activated", "password_reset"}.issubset(
                actions
            )
            assert client.delete(f"/api/v1/admin/teachers/{tid}", headers=hdr).status_code == 405
    finally:
        _cleanup()
