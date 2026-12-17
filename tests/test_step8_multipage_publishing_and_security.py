from fastapi.testclient import TestClient
import pymupdf as fitz
from sqlalchemy import delete

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.main import app
from app.models.student import Student
from app.models.study import Subject

STEP8_PREFIX = "__Pytest_Step8_"
STEP8_C12_PHONE = "+919666000812"
STEP8_C12_EMAIL = "step8.c12@example.com"


def _cleanup() -> None:
    with SessionLocal() as db:
        db.execute(delete(Subject).where(Subject.name.like(f"{STEP8_PREFIX}%")))
        db.execute(delete(Student).where(Student.phone_number == STEP8_C12_PHONE))
        db.commit()


def _make_dense_single_page_pdf() -> bytes:
    """Create a rich 1-page PDF whose generated handwritten Smart Notes span 2+ pages."""
    doc = fitz.open()
    page = doc.new_page()
    rich_text = (
        "Electrochemistry & Nernst Equation Master Chapter\n"
        "Electrochemistry is defined as the branch of chemistry studying chemical reactions and electrical energy.\n"
        "Galvanic cell converts chemical energy directly into electrical energy through spontaneous redox reactions.\n"
        "Oxidation occurs at the anode and reduction occurs at the cathode inside every electrochemical cell.\n"
        "E_cell = E0_cell - (0.0591 / n) * log10(Q)\n"
        "Gibbs free energy is defined as Delta G = -n * F * E_cell where F = 96485 C/mol.\n"
        "For example, in a Daniell cell, zinc acts as anode and copper acts as cathode with 1.10 V.\n"
        "Kohlrausch law states that limiting molar conductivity equals the sum of ionic conductivities.\n"
        "Lambda_m0 = v+ * lambda0+ + v- * lambda0-\n"
        "Faraday's First Law is defined as mass deposited W = Z * I * t during electrolysis.\n"
        "For example, passing 2 Amperes for 965 seconds deposits proportional metal equivalents.\n"
        "Conductivity kappa decreases upon dilution because ions per unit volume decrease.\n"
        "Molar conductivity increases with dilution as interionic attraction weakens in weak electrolytes.\n"
        "Primary batteries cannot be recharged whereas secondary lead-acid batteries are rechargeable.\n"
        "Fuel cells convert combustion energy of hydrogen and oxygen cleanly into electricity and water.\n"
        "Corrosion is an electrochemical oxidation of metals like iron in moist oxygen environments.\n"
        "Galvanization protects iron using a thin sacrificial zinc coating over the metal surface."
    )
    page.insert_textbox(fitz.Rect(36, 36, 560, 800), rich_text, fontsize=11)
    data = doc.tobytes()
    doc.close()
    return data


def test_step8_single_page_upload_publishes_all_multipage_smart_notes_to_students(
    monkeypatch,
) -> None:
    _cleanup()
    monkeypatch.setenv("GEMINI_API_KEY", "")
    get_settings.cache_clear()

    client = TestClient(app)
    settings = get_settings()

    try:
        # 1. Register Class 12 student
        st = client.post(
            "/api/v1/students/register",
            json={
                "full_name": "Step8 Senior Student",
                "email": STEP8_C12_EMAIL,
                "phone_number": STEP8_C12_PHONE,
                "class_level": 12,
                "password": "StudentPass@8",
                "confirm_password": "StudentPass@8",
            },
        )
        assert st.status_code == 201
        st_hdr = {"Authorization": f"Bearer {st.json()['access_token']}"}

        # 2. Admin uploads a 1-page PDF and generates Smart Notes
        admin_tok = client.post(
            "/api/v1/admin/login",
            json={"username": settings.ADMIN_USERNAME, "password": settings.ADMIN_PASSWORD},
        ).json()["access_token"]
        admin_hdr = {"Authorization": f"Bearer {admin_tok}"}

        subj = client.post(
            "/api/v1/admin/subjects",
            headers=admin_hdr,
            json={
                "class_level": 12,
                "name": f"{STEP8_PREFIX}Chemistry",
                "education_board": "CBSE",
            },
        ).json()
        chap = client.post(
            "/api/v1/admin/chapters",
            headers=admin_hdr,
            json={"subject_id": subj["id"], "chapter_number": 3, "title": "Electrochemistry"},
        ).json()

        up = client.post(
            "/api/v1/admin/materials/upload",
            headers=admin_hdr,
            data={
                "class_level": "12",
                "subject_id": str(subj["id"]),
                "chapter_id": str(chap["id"]),
                "title": "Electrochemistry Complete Notes",
                "education_board": "CBSE",
                "language": "english",
                "auto_generate": "false",
            },
            files={
                "file": (
                    "electrochem_1page.pdf",
                    _make_dense_single_page_pdf(),
                    "application/pdf",
                ),
            },
        )
        assert up.status_code == 201
        mat = up.json()
        assert mat["page_count"] == 1

        gen = client.post(
            f"/api/v1/admin/materials/{mat['id']}/generate-notes",
            headers=admin_hdr,
        )
        assert gen.status_code == 200
        assert gen.json()["generated_count"] >= 3

        # 3. Measure Admin Preview PDF page count (must be multi-page >= 2)
        admin_pdf = client.get(
            f"/api/v1/admin/materials/{mat['id']}/export-pdf?inline=true",
            headers=admin_hdr,
        )
        assert admin_pdf.status_code == 200
        with fitz.open(stream=admin_pdf.content, filetype="pdf") as admin_doc:
            admin_pages = admin_doc.page_count
        assert admin_pages >= 2

        # 4. Admin publishes full Smart Notes PDF via publish-all
        pub_all = client.post(
            f"/api/v1/admin/materials/{mat['id']}/publish-all",
            headers=admin_hdr,
        )
        assert pub_all.status_code == 200
        assert len(pub_all.json()) == gen.json()["generated_count"]

        # 5. Student feed & viewer MUST match Admin generated page count (NOT original 1-page PDF)
        feed = client.get("/api/v1/student/notes", headers=st_hdr)
        assert feed.status_code == 200
        mat_refs = [m for m in feed.json()["materials"] if m["id"] == mat["id"]]
        assert len(mat_refs) == 1
        assert mat_refs[0]["smart_notes_page_count"] == admin_pages
        assert mat_refs[0]["published_notes_count"] == gen.json()["generated_count"]

        v_info = client.get(
            f"/api/v1/student/notes/material/{mat['id']}/viewer-info",
            headers=st_hdr,
        )
        assert v_info.status_code == 200
        assert v_info.json()["page_count"] == admin_pages

        # 6. Every single generated page 1..admin_pages must render cleanly as PNG
        for page_num in range(1, admin_pages + 1):
            page_png = client.get(
                f"/api/v1/student/notes/material/{mat['id']}/viewer-page/{page_num}?kind=handwritten",
                headers=st_hdr,
            )
            assert page_png.status_code == 200
            assert page_png.headers.get("content-type", "").startswith("image/png")
            assert page_png.content.startswith(b"\x89PNG\r\n\x1a\n")
    finally:
        _cleanup()
