from fastapi.testclient import TestClient
import pymupdf as fitz
from sqlalchemy import delete

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.main import app
from app.models.student import Student
from app.models.study import Subject

STEP6_SUBJECT_PREFIX = "__Pytest_Step6_"
STEP6_PHONE = "+919666000601"
STEP6_EMAIL = "step6.student@example.com"


def _cleanup() -> None:
    with SessionLocal() as db:
        db.execute(delete(Subject).where(Subject.name.like(f"{STEP6_SUBJECT_PREFIX}%")))
        db.execute(delete(Student).where(Student.phone_number == STEP6_PHONE))
        db.commit()


def _make_bilingual_pdf() -> bytes:
    doc = fitz.open()
    for page_num in range(1, 3):
        p = doc.new_page()
        p.insert_text(
            (48, 60),
            f"Photosynthesis & Plant Nutrition (Part {page_num})\n"
            "Photosynthesis is defined as the process by which green plants convert sunlight into glucose.\n"
            "6CO2 + 6H2O -> C6H12O6 + 6O2\n"
            "Chlorophyll refers to the green pigment inside chloroplasts that absorbs light energy.\n"
            "For example, spinach and neem leaves produce starch in the presence of sunlight.\n"
            "Stomata are tiny pores on the leaf surface that allow carbon dioxide gas exchange.",
            fontsize=11,
        )
    data = doc.tobytes()
    doc.close()
    return data


def test_step6_reportlab_handwritten_pdf_edit_draft_and_student_isolation(monkeypatch) -> None:
    _cleanup()
    monkeypatch.setenv("GEMINI_API_KEY", "")
    get_settings.cache_clear()

    client = TestClient(app)
    settings = get_settings()

    try:
        # 1. Register Class 10 student for isolation verification
        st_res = client.post(
            "/api/v1/students/register",
            json={
                "full_name": "Step6 Student",
                "email": STEP6_EMAIL,
                "phone_number": STEP6_PHONE,
                "class_level": 10,
                "password": "StudentPass@6",
                "confirm_password": "StudentPass@6",
            },
        )
        assert st_res.status_code == 201
        st_hdr = {"Authorization": f"Bearer {st_res.json()['access_token']}"}

        # 2. Authenticate as owner admin
        admin_tok = client.post(
            "/api/v1/admin/login",
            json={"username": settings.ADMIN_USERNAME, "password": settings.ADMIN_PASSWORD},
        ).json()["access_token"]
        admin_hdr = {"Authorization": f"Bearer {admin_tok}"}

        subj = client.post(
            "/api/v1/admin/subjects",
            headers=admin_hdr,
            json={"class_level": 10, "name": f"{STEP6_SUBJECT_PREFIX}Biology", "education_board": "CBSE"},
        ).json()
        chap = client.post(
            "/api/v1/admin/chapters",
            headers=admin_hdr,
            json={"subject_id": subj["id"], "chapter_number": 1, "title": "Life Processes"},
        ).json()

        # 3. Upload PDF with auto_generate=False first, then trigger Generate Smart Notes button
        up = client.post(
            "/api/v1/admin/materials/upload",
            headers=admin_hdr,
            files={"file": ("life_processes.pdf", _make_bilingual_pdf(), "application/pdf")},
            data={
                "class_level": "10",
                "subject_id": str(subj["id"]),
                "chapter_id": str(chap["id"]),
                "title": "Life Processes Notes",
                "language": "bilingual",
                "auto_generate": "false",
            },
        )
        assert up.status_code == 201
        mat = up.json()
        assert mat["notes_count"] == 0
        assert "Photosynthesis" in mat["extracted_text"]

        # 4. Edit extracted content before generating Smart Notes (English + Tamil)
        edited_text = (
            "[Page 1]\n"
            "ஒளிச்சேர்க்கை (Photosynthesis)\n"
            "Photosynthesis is defined as the process by which green plants make glucose food.\n"
            "6CO2 + 6H2O -> C6H12O6 + 6O2\n"
            "Chlorophyll refers to the pigment absorbing solar energy (பச்சையம்).\n"
            "For example, Banyan and Neem leaves synthesize carbohydrates during daytime.\n"
            "[Page 2]\n"
            "Transpiration & Stomata\n"
            "Stomata refers to microscopic pores regulating gas exchange and water vapor loss.\n"
            "Rate = Water Lost / Time"
        )
        edit_ext = client.patch(
            f"/api/v1/admin/materials/{mat['id']}/extracted-text",
            headers=admin_hdr,
            json={"extracted_text": edited_text},
        )
        assert edit_ext.status_code == 200
        assert "Transpiration" in edit_ext.json()["extracted_text"]

        # 5. Generate Smart Notes -> stored strictly as Draft (is_published == False)
        gen = client.post(
            f"/api/v1/admin/materials/{mat['id']}/generate-notes",
            headers=admin_hdr,
        )
        assert gen.status_code == 200
        gen_body = gen.json()
        assert gen_body["engine"] == "local-extractive-fallback"
        assert gen_body["generated_count"] >= 4
        assert all(n["is_published"] is False for n in gen_body["notes"])

        # Confirm Save as Draft explicitly keeps notes unpublished
        draft_res = client.post(
            f"/api/v1/admin/materials/{mat['id']}/save-draft",
            headers=admin_hdr,
        )
        assert draft_res.status_code == 200
        assert all(n["is_published"] is False for n in draft_res.json())

        # 6. Draft notes & PDF downloads remain strictly blocked to students
        st_notes = client.get("/api/v1/student/notes", headers=st_hdr)
        assert st_notes.status_code == 200
        assert not any(n["material_id"] == mat["id"] for n in st_notes.json()["notes"])
        assert (
            client.get(
                f"/api/v1/student/notes/material/{mat['id']}/export-pdf",
                headers=st_hdr,
            ).status_code
            == 404
        )
        assert (
            client.get(
                f"/api/v1/admin/materials/{mat['id']}/export-pdf",
                headers=st_hdr,
            ).status_code
            == 403
        )
        assert (
            client.patch(
                f"/api/v1/admin/materials/{mat['id']}/extracted-text",
                headers=st_hdr,
                json={"extracted_text": "blocked attempt"},
            ).status_code
            == 403
        )

        # 7. Admin previews (inline=true) and downloads ReportLab multi-page handwritten PDF
        prev_res = client.get(
            f"/api/v1/admin/materials/{mat['id']}/export-pdf",
            params={"inline": "true"},
            headers=admin_hdr,
        )
        assert prev_res.status_code == 200
        assert "inline" in prev_res.headers.get("content-disposition", "")
        assert prev_res.content.startswith(b"%PDF-")

        dl_res = client.get(
            f"/api/v1/admin/materials/{mat['id']}/export-pdf",
            headers=admin_hdr,
        )
        assert dl_res.status_code == 200
        assert "attachment" in dl_res.headers.get("content-disposition", "")

        # Verify generated ReportLab PDF text, multi-page auto-pagination & Tamil support
        pdf_doc = fitz.open(stream=dl_res.content, filetype="pdf")
        assert pdf_doc.page_count >= 2
        full_pdf_text = "\n".join(pdf_doc[i].get_text("text") for i in range(pdf_doc.page_count))
        pdf_doc.close()

        assert "DinoSpeak" in full_pdf_text
        assert "Photosynthesis" in full_pdf_text
        assert (
            "6CO2 + 6H2O → C6H12O6 + 6O2" in full_pdf_text
            or "6CO2 + 6H2O -> C6H12O6 + 6O2" in full_pdf_text
        )
        assert "ஒளிச்சேர்க்கை" in full_pdf_text
        assert "Transpiration" in full_pdf_text
        assert "Page 1 of" in full_pdf_text
        assert "\x00" not in full_pdf_text
    finally:
        get_settings.cache_clear()
        _cleanup()
