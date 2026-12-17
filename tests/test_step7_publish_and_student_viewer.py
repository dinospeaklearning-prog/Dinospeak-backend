from fastapi.testclient import TestClient
import pymupdf as fitz
from sqlalchemy import delete

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.main import app
from app.models.student import Student
from app.models.study import Subject

STEP7_SUBJECT_PREFIX = "__Pytest_Step7_"
STEP7_C11_PHONE = "+919666000711"
STEP7_C11_EMAIL = "step7.c11@example.com"
STEP7_C10_PHONE = "+919666000710"
STEP7_C10_EMAIL = "step7.c10@example.com"


def _cleanup() -> None:
    with SessionLocal() as db:
        db.execute(delete(Subject).where(Subject.name.like(f"{STEP7_SUBJECT_PREFIX}%")))
        db.execute(
            delete(Student).where(
                Student.phone_number.in_([STEP7_C11_PHONE, STEP7_C10_PHONE])
            )
        )
        db.commit()


def _make_sample_pdf() -> bytes:
    doc = fitz.open()
    p = doc.new_page()
    p.insert_text(
        (48, 60),
        "Newton's Laws of Motion and Momentum\n"
        "Newton's Second Law is defined as F = ma, where Force equals mass times acceleration.\n"
        "Momentum is defined as the product of mass and velocity (p = mv).\n"
        "For example, a heavy truck moving slowly carries high linear momentum.\n"
        "Conservation of momentum applies to isolated systems without external forces.",
        fontsize=11,
    )
    data = doc.tobytes()
    doc.close()
    return data


def test_step7_publish_unpublish_search_and_student_viewer_security(monkeypatch) -> None:
    _cleanup()
    monkeypatch.setenv("GEMINI_API_KEY", "")
    get_settings.cache_clear()

    client = TestClient(app)
    settings = get_settings()

    try:
        # 1. Register Class 11 student + Class 10 student for cross-class authorization tests
        s11 = client.post(
            "/api/v1/students/register",
            json={
                "full_name": "Step7 Class11 Student",
                "email": STEP7_C11_EMAIL,
                "phone_number": STEP7_C11_PHONE,
                "class_level": 11,
                "password": "StudentPass@11",
                "confirm_password": "StudentPass@11",
            },
        )
        assert s11.status_code == 201
        s11_hdr = {"Authorization": f"Bearer {s11.json()['access_token']}"}

        s10 = client.post(
            "/api/v1/students/register",
            json={
                "full_name": "Step7 Class10 Student",
                "email": STEP7_C10_EMAIL,
                "phone_number": STEP7_C10_PHONE,
                "class_level": 10,
                "password": "StudentPass@10",
                "confirm_password": "StudentPass@10",
            },
        )
        assert s10.status_code == 201
        s10_hdr = {"Authorization": f"Bearer {s10.json()['access_token']}"}

        # 2. Authenticate as owner admin and upload PDF + generate draft Smart Notes
        admin_tok = client.post(
            "/api/v1/admin/login",
            json={"username": settings.ADMIN_USERNAME, "password": settings.ADMIN_PASSWORD},
        ).json()["access_token"]
        admin_hdr = {"Authorization": f"Bearer {admin_tok}"}

        subj = client.post(
            "/api/v1/admin/subjects",
            headers=admin_hdr,
            json={
                "class_level": 11,
                "name": f"{STEP7_SUBJECT_PREFIX}Physics",
                "education_board": "CBSE",
            },
        ).json()
        chap = client.post(
            "/api/v1/admin/chapters",
            headers=admin_hdr,
            json={"subject_id": subj["id"], "chapter_number": 5, "title": "Laws of Motion"},
        ).json()

        up = client.post(
            "/api/v1/admin/materials/upload",
            headers=admin_hdr,
            data={
                "class_level": "11",
                "subject_id": str(subj["id"]),
                "chapter_id": str(chap["id"]),
                "title": "Laws of Motion Notes",
                "education_board": "CBSE",
                "language": "english",
                "auto_generate": "false",
            },
            files={
                "file": ("laws_of_motion.pdf", _make_sample_pdf(), "application/pdf"),
            },
        )
        assert up.status_code == 201
        mat = up.json()

        gen = client.post(
            f"/api/v1/admin/materials/{mat['id']}/generate-notes",
            headers=admin_hdr,
        )
        assert gen.status_code == 200
        assert gen.json()["generated_count"] >= 1

        # 3. Draft security: Class 11 student cannot view unpublished notes or PDF pages
        unauth_res = client.get(f"/api/v1/student/notes/material/{mat['id']}/viewer-info")
        assert unauth_res.status_code == 401

        draft_feed = client.get("/api/v1/student/notes", headers=s11_hdr)
        assert draft_feed.status_code == 200
        assert not any(n["material_id"] == mat["id"] for n in draft_feed.json()["notes"])

        assert (
            client.get(
                f"/api/v1/student/notes/material/{mat['id']}/viewer-info",
                headers=s11_hdr,
            ).status_code
            == 404
        )
        assert (
            client.get(
                f"/api/v1/student/notes/material/{mat['id']}/viewer-page/1",
                headers=s11_hdr,
            ).status_code
            == 404
        )

        # 4. Admin edits a note title cleanly and confirms Publish All
        notes_list = client.get(
            f"/api/v1/admin/notes?material_id={mat['id']}", headers=admin_hdr
        ).json()
        assert len(notes_list) >= 1
        first_note = notes_list[0]
        upd = client.patch(
            f"/api/v1/admin/notes/{first_note['id']}",
            headers=admin_hdr,
            json={"title": f"{first_note['title']} (Verified Step 7)"},
        )
        assert upd.status_code == 200

        pub_all = client.post(
            f"/api/v1/admin/materials/{mat['id']}/publish-all",
            headers=admin_hdr,
        )
        assert pub_all.status_code == 200

        # 5. Class 11 student sees published notes, search filters & section filters work
        c11_feed = client.get("/api/v1/student/notes", headers=s11_hdr)
        assert c11_feed.status_code == 200
        c11_data = c11_feed.json()
        assert c11_data["class_level"] == 11
        assert any(n["material_id"] == mat["id"] for n in c11_data["notes"])
        assert any("(Verified Step 7)" in n["title"] for n in c11_data["notes"])

        search_hit = client.get(
            "/api/v1/student/notes?search=Momentum", headers=s11_hdr
        )
        assert search_hit.status_code == 200
        assert any(n["material_id"] == mat["id"] for n in search_hit.json()["notes"])

        search_miss = client.get(
            "/api/v1/student/notes?search=UnrelatedTopicXYZ987", headers=s11_hdr
        )
        assert search_miss.status_code == 200
        assert len(search_miss.json()["notes"]) == 0

        # Class mismatch query parameter blocked (403)
        wrong_query = client.get("/api/v1/student/notes?class_level=10", headers=s11_hdr)
        assert wrong_query.status_code == 403

        # 6. Integrated Student Viewer endpoints return PNG pages & metadata
        v_info = client.get(
            f"/api/v1/student/notes/material/{mat['id']}/viewer-info",
            headers=s11_hdr,
        )
        assert v_info.status_code == 200
        info_json = v_info.json()
        assert info_json["page_count"] >= 1
        assert info_json["has_original_pdf"] is False
        assert info_json["original_page_count"] == 0
        assert info_json["class_level"] == 11

        png_hw = client.get(
            f"/api/v1/student/notes/material/{mat['id']}/viewer-page/1?kind=handwritten",
            headers=s11_hdr,
        )
        assert png_hw.status_code == 200
        assert png_hw.headers.get("content-type", "").startswith("image/png")
        assert "no-store" in png_hw.headers.get("cache-control", "")
        assert png_hw.content.startswith(b"\x89PNG\r\n\x1a\n")

        png_orig = client.get(
            f"/api/v1/student/notes/material/{mat['id']}/viewer-page/1?kind=original",
            headers=s11_hdr,
        )
        assert png_orig.status_code == 403

        bad_page = client.get(
            f"/api/v1/student/notes/material/{mat['id']}/viewer-page/999",
            headers=s11_hdr,
        )
        assert bad_page.status_code == 404

        # 7. Cross-class access strictly blocked (Class 10 student cannot access Class 11 viewer)
        c10_feed = client.get("/api/v1/student/notes", headers=s10_hdr)
        assert c10_feed.status_code == 200
        assert not any(n["material_id"] == mat["id"] for n in c10_feed.json()["notes"])

        assert (
            client.get(
                f"/api/v1/student/notes/material/{mat['id']}/viewer-info",
                headers=s10_hdr,
            ).status_code
            == 403
        )
        assert (
            client.get(
                f"/api/v1/student/notes/material/{mat['id']}/viewer-page/1",
                headers=s10_hdr,
            ).status_code
            == 403
        )
        assert (
            client.get(
                f"/api/v1/student/notes/material/{mat['id']}/original-pdf",
                headers=s10_hdr,
            ).status_code
            == 403
        )

        # 8. Admin unpublishes all notes -> immediately hidden again from Class 11 student
        for note in notes_list:
            unpub = client.post(
                f"/api/v1/admin/notes/{note['id']}/publish",
                headers=admin_hdr,
                json={"publish": False},
            )
            assert unpub.status_code == 200

        after_unpub = client.get("/api/v1/student/notes", headers=s11_hdr)
        assert after_unpub.status_code == 200
        assert not any(n["material_id"] == mat["id"] for n in after_unpub.json()["notes"])
        assert (
            client.get(
                f"/api/v1/student/notes/material/{mat['id']}/viewer-info",
                headers=s11_hdr,
            ).status_code
            == 404
        )
    finally:
        _cleanup()
