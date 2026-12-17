from fastapi.testclient import TestClient
import pymupdf as fitz
from sqlalchemy import delete

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.main import app
from app.models.student import Student
from app.models.study import Subject

STEP5_SUBJECT_PREFIX = "__Pytest_Step5_"
STEP5_PHONE = "+919666000501"
STEP5_EMAIL = "step5.student@example.com"


def _cleanup() -> None:
    with SessionLocal() as db:
        db.execute(delete(Subject).where(Subject.name.like(f"{STEP5_SUBJECT_PREFIX}%")))
        db.execute(delete(Student).where(Student.phone_number == STEP5_PHONE))
        db.commit()


def _make_sample_textbook_pdf() -> bytes:
    doc = fitz.open()
    p1 = doc.new_page()
    p1.insert_text(
        (50, 60),
        "Force and Laws of Motion\n"
        "Force is defined as a push or pull acting on an object.\n"
        "Newton's Second Law states that Force equals mass times acceleration.\n"
        "F = m * a\n"
        "For example, pushing a heavier cart requires more force to accelerate.",
        fontsize=11,
    )
    p2 = doc.new_page()
    p2.insert_text(
        (50, 60),
        "Momentum and Impulse\n"
        "Momentum refers to the product of mass and velocity of a moving body.\n"
        "p = m * v\n"
        "Conservation of momentum holds true in an isolated system without external forces.\n"
        "For example, a recoiling cannon moves backward as the shell shoots forward.",
        fontsize=11,
    )
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


def test_step5_admin_only_pdf_upload_validation_pymupdf_and_local_nlp(monkeypatch) -> None:
    _cleanup()
    monkeypatch.setenv("GEMINI_API_KEY", "")
    get_settings.cache_clear()

    client = TestClient(app)
    settings = get_settings()

    try:
        # 1. Student cannot upload PDF or create subjects/chapters (403)
        st_res = client.post(
            "/api/v1/students/register",
            json={
                "full_name": "Step5 Student",
                "email": STEP5_EMAIL,
                "phone_number": STEP5_PHONE,
                "class_level": 9,
                "password": "StudentPass@5",
                "confirm_password": "StudentPass@5",
            },
        )
        assert st_res.status_code == 201
        st_hdr = {"Authorization": f"Bearer {st_res.json()['access_token']}"}
        assert client.get("/api/v1/admin/subjects?class_level=9", headers=st_hdr).status_code == 403
        assert (
            client.post(
                "/api/v1/admin/materials/upload",
                headers=st_hdr,
                files={"file": ("test.pdf", _make_sample_textbook_pdf(), "application/pdf")},
                data={"class_level": "9", "subject_id": "1", "chapter_id": "1", "title": "Fail"},
            ).status_code
            == 403
        )

        # 2. Authenticate as sole owner admin
        admin_tok = client.post(
            "/api/v1/admin/login",
            json={"username": settings.ADMIN_USERNAME, "password": settings.ADMIN_PASSWORD},
        ).json()["access_token"]
        admin_hdr = {"Authorization": f"Bearer {admin_tok}"}

        # 3. Create Subject & Chapter across Classes 1-12 (test Class 9 and Class 4)
        subj = client.post(
            "/api/v1/admin/subjects",
            headers=admin_hdr,
            json={"class_level": 9, "name": f"{STEP5_SUBJECT_PREFIX}Physics", "education_board": "CBSE"},
        )
        assert subj.status_code == 201
        subject_id = subj.json()["id"]

        chap = client.post(
            "/api/v1/admin/chapters",
            headers=admin_hdr,
            json={"subject_id": subject_id, "chapter_number": 1, "title": "Force & Motion"},
        )
        assert chap.status_code == 201
        chapter_id = chap.json()["id"]

        # 4. Validate bad extension, bad MIME type, empty file, and invalid PDF header
        assert (
            client.post(
                "/api/v1/admin/materials/upload",
                headers=admin_hdr,
                files={"file": ("notes.txt", b"hello", "text/plain")},
                data={"class_level": "9", "subject_id": str(subject_id), "chapter_id": str(chapter_id), "title": "Bad"},
            ).status_code
            == 400
        )
        assert (
            client.post(
                "/api/v1/admin/materials/upload",
                headers=admin_hdr,
                files={"file": ("fake.pdf", b"%PDF-1.4...", "image/png")},
                data={"class_level": "9", "subject_id": str(subject_id), "chapter_id": str(chapter_id), "title": "Bad Mime"},
            ).status_code
            == 400
        )
        assert (
            client.post(
                "/api/v1/admin/materials/upload",
                headers=admin_hdr,
                files={"file": ("empty.pdf", b"", "application/pdf")},
                data={"class_level": "9", "subject_id": str(subject_id), "chapter_id": str(chapter_id), "title": "Empty"},
            ).status_code
            == 400
        )
        assert (
            client.post(
                "/api/v1/admin/materials/upload",
                headers=admin_hdr,
                files={"file": ("corrupt.pdf", b"not-a-pdf", "application/pdf")},
                data={"class_level": "9", "subject_id": str(subject_id), "chapter_id": str(chapter_id), "title": "Corrupt"},
            ).status_code
            == 400
        )

        # 5. Valid upload with ZERO Gemini API key -> PyMuPDF + Sumy LexRank local processing
        pdf_bytes = _make_sample_textbook_pdf()
        up = client.post(
            "/api/v1/admin/materials/upload",
            headers=admin_hdr,
            files={"file": ("laws_of_motion.pdf", pdf_bytes, "application/pdf")},
            data={
                "class_level": "9",
                "subject_id": str(subject_id),
                "chapter_id": str(chapter_id),
                "title": "Chapter 1 - Force and Motion",
                "education_board": "CBSE",
                "language": "english",
                "auto_generate": "true",
            },
        )
        assert up.status_code == 201
        mat = up.json()
        assert mat["class_level"] == 9
        assert mat["page_count"] == 2
        assert mat["processing_stage"] == "completed"
        assert mat["ai_engine_used"] == "local-extractive-fallback"
        assert mat["notes_count"] >= 4
        assert "Force" in mat["extracted_text_preview"]

        # 6. Status endpoint & persisted generated notes ready for Step 6
        status_res = client.get(f"/api/v1/admin/materials/{mat['id']}/status", headers=admin_hdr)
        assert status_res.status_code == 200
        assert status_res.json()["processing_stage"] == "completed"
        assert status_res.json()["published_notes_count"] == 0

        notes_res = client.get(
            "/api/v1/admin/notes",
            params={"material_id": mat["id"]},
            headers=admin_hdr,
        )
        assert notes_res.status_code == 200
        notes = notes_res.json()
        section_types = {n["section_type"] for n in notes}
        assert "summary" in section_types
        assert "formula" in section_types
        assert "mind_map" in section_types
        assert all(n["is_published"] is False for n in notes)

        # 7. Also verify Class 4 subject creation works across Classes 1-12
        subj4 = client.post(
            "/api/v1/admin/subjects",
            headers=admin_hdr,
            json={"class_level": 4, "name": f"{STEP5_SUBJECT_PREFIX}English", "education_board": "CBSE"},
        )
        assert subj4.status_code == 201
    finally:
        get_settings.cache_clear()
        _cleanup()
