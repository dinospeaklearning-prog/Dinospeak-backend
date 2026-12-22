"""Step 3 end-to-end tests: Admin-Teacher connection, temp password change, profile/photo sync, status & security."""

from fastapi.testclient import TestClient
from sqlalchemy import delete

from app.core.config import get_settings
from app.core.security import create_student_access_token
from app.db.session import SessionLocal
from app.main import app
from app.models.teacher import TeacherAccount

S3_EMAIL = "step3.sync.teacher@dinospeak.test"
S3_USER = "step3_sync_teacher"


def _cleanup() -> None:
    with SessionLocal() as db:
        db.execute(delete(TeacherAccount).where(TeacherAccount.username == S3_USER))
        db.commit()


def test_step3_admin_teacher_connection_and_sync() -> None:
    _cleanup()
    settings = get_settings()
    try:
        with TestClient(app) as client:
            adm = client.post(
                "/api/v1/admin/login",
                json={
                    "username": settings.ADMIN_USERNAME,
                    "password": settings.ADMIN_PASSWORD,
                },
            )
            assert adm.status_code == 200
            ahdr = {"Authorization": f"Bearer {adm.json()['access_token']}"}

            # 1. Admin creates teacher account -> stored in Supabase/PostgreSQL
            c = client.post(
                "/api/v1/admin/teachers",
                headers=ahdr,
                json={
                    "full_name": "Step3 Sync Educator",
                    "email": S3_EMAIL,
                    "username": S3_USER,
                    "phone_number": "9876500112",
                    "password": "TempSync123",
                    "confirm_password": "TempSync123",
                    "subject_specialty": "English",
                    "eligible_classes": [5, 6, 7],
                    "board_preference": "Tamil Nadu State Board",
                    "preferred_language": "en",
                    "is_active": True,
                },
            )
            assert c.status_code == 201
            tid = c.json()["teacher"]["id"]

            # 2. Teacher logs in via Email -> must_change_password == True
            l_email = client.post(
                "/api/v1/teacher/login",
                json={"identifier": S3_EMAIL, "password": "TempSync123", "remember_me": True},
            )
            assert l_email.status_code == 200
            assert l_email.json()["teacher"]["must_change_password"] is True
            assert l_email.json()["teacher"]["eligible_classes"] == [5, 6, 7]
            tok1 = l_email.json()["access_token"]
            thdr1 = {"Authorization": f"Bearer {tok1}"}

            # 3. Teacher completes first-login password change -> must_change_password becomes False
            bad_new = client.post(
                "/api/v1/teacher/change-password",
                headers=thdr1,
                json={"current_password": "TempSync123", "new_password": "onlyletters"},
            )
            assert bad_new.status_code == 422

            ok_new = client.post(
                "/api/v1/teacher/change-password",
                headers=thdr1,
                json={"current_password": "TempSync123", "new_password": "MyNewPass789"},
            )
            assert ok_new.status_code == 200

            me_after_pw = client.get("/api/v1/teacher/me", headers=thdr1)
            assert me_after_pw.status_code == 200
            assert me_after_pw.json()["must_change_password"] is False

            # 4. Login via Username with new password & Remember Me persistent refresh
            l_user = client.post(
                "/api/v1/teacher/login",
                json={"identifier": S3_USER, "password": "MyNewPass789", "remember_me": True},
            )
            assert l_user.status_code == 200
            tok2 = l_user.json()["access_token"]
            ref = client.post(
                "/api/v1/teacher/refresh",
                headers={"Authorization": f"Bearer {tok2}"},
                params={"remember_me": True},
            )
            assert ref.status_code == 200
            tok3 = ref.json()["access_token"]
            thdr3 = {"Authorization": f"Bearer {tok3}"}

            # 5. Admin edits profile & uploads photo -> syncs to Teacher Portal
            png_bytes = (
                b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
                b"\x08\x06\x00\x00\x00\x1f\x15c4\x00\x00\x00\nIDATx\x9cc\x00\x01\x00"
                b"\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
            )
            client.post(
                f"/api/v1/admin/teachers/{tid}/photo",
                headers=ahdr,
                files={"file": ("t.png", png_bytes, "image/png")},
            )
            client.patch(
                f"/api/v1/admin/teachers/{tid}",
                headers=ahdr,
                json={"full_name": "Step3 Synced Name", "eligible_classes": [5, 8]},
            )
            dash = client.get("/api/v1/teacher/dashboard", headers=thdr3)
            assert dash.status_code == 200
            tprof = dash.json()["teacher"]
            assert tprof["full_name"] == "Step3 Synced Name"
            assert tprof["eligible_classes"] == [5, 8]
            assert tprof["photo_url"] is not None

            # 6. Role isolation checks (Student/Teacher/Admin strictly separated)
            stu_tok, _ = create_student_access_token(
                student_id=999997, class_level=5, full_name="Stu", settings=settings
            )
            assert client.get("/api/v1/teacher/dashboard", headers={"Authorization": f"Bearer {stu_tok}"}).status_code == 403
            assert client.get("/api/v1/admin/teachers", headers=thdr3).status_code == 403

            # 7. Admin deactivation & password reset invalidates old sessions
            client.post(
                f"/api/v1/admin/teachers/{tid}/toggle-status",
                headers=ahdr,
                json={"is_active": False},
            )
            assert client.get("/api/v1/teacher/dashboard", headers=thdr3).status_code == 401
            assert client.post("/api/v1/teacher/login", json={"identifier": S3_USER, "password": "MyNewPass789"}).status_code == 401

            client.post(
                f"/api/v1/admin/teachers/{tid}/toggle-status",
                headers=ahdr,
                json={"is_active": True},
            )
            client.post(
                f"/api/v1/admin/teachers/{tid}/reset-password",
                headers=ahdr,
                json={"new_password": "ResetTemp999", "confirm_password": "ResetTemp999"},
            )
            assert client.post("/api/v1/teacher/login", json={"identifier": S3_USER, "password": "MyNewPass789"}).status_code == 401
            l_rst = client.post("/api/v1/teacher/login", json={"identifier": S3_USER, "password": "ResetTemp999"})
            assert l_rst.status_code == 200
            assert l_rst.json()["teacher"]["must_change_password"] is True
            tok_final = l_rst.json()["access_token"]
            assert client.post("/api/v1/teacher/logout", headers={"Authorization": f"Bearer {tok_final}"}).status_code == 200
            assert client.get("/api/v1/teacher/dashboard", headers={"Authorization": f"Bearer {tok_final}"}).status_code == 401
    finally:
        _cleanup()
