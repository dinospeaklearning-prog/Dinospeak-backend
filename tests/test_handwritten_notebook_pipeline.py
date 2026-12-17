from io import BytesIO
from pathlib import Path

from fastapi.testclient import TestClient
import pymupdf as fitz
from sqlalchemy import delete

from app.core.config import get_settings
from app.core.rate_limit import SlidingWindowRateLimiter
from app.core.security import hash_password, verify_password_hash
from app.db.session import SessionLocal
from app.main import app
from app.models.student import Student
from app.models.study import StudyMaterial, Subject
from app.services.pdf_extractor import extract_pdf_with_pymupdf

TEST_PREFIX = "__Pytest_HW_"
TEST_PHONES = ["9666000011", "9666000010", "9666000005"]


def _build_multipage_physics_pdf() -> bytes:
    """Create a multi-page Class 11 Physics PDF with definitions, formulas, and examples."""
    doc = fitz.open()
    page1 = doc.new_page(width=595, height=842)
    page1.insert_text(
        (50, 70),
        "\n".join(
            [
                "Laws of Motion - Class 11 Physics",
                "Inertia is defined as the natural tendency of an object to resist change in state of motion.",
                "Newton's Second Law states that force equals mass multiplied by acceleration.",
                "F = m * a",
                "Momentum is the product of mass and velocity of a moving body.",
                "p = m * v",
                "For example, kicking a heavy stone requires more force than kicking a football.",
            ]
        ),
        fontsize=12,
    )

    page2 = doc.new_page(width=595, height=842)
    page2.insert_text(
        (50, 70),
        "\n".join(
            [
                "Conservation of Linear Momentum & Impulse",
                "Impulse is defined as the product of average force and time interval of action.",
                "J = F * t",
                "When net external force is zero, total linear momentum remains conserved.",
                "For instance, a rocket moves upward by ejecting exhaust gases downward.",
            ]
        ),
        fontsize=12,
    )
    buf = BytesIO()
    doc.save(buf)
    doc.close()
    return buf.getvalue()


def _build_scanned_image_only_pdf() -> bytes:
    """Create a synthetic image-only PDF page with no embedded text layer."""
    pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 240, 120), False)
    pix.clear_with(245)
    img_bytes = pix.tobytes("png")

    doc = fitz.open()
    page = doc.new_page(width=400, height=300)
    page.insert_image(fitz.Rect(20, 20, 260, 140), stream=img_bytes)
    buf = BytesIO()
    doc.save(buf)
    doc.close()
    return buf.getvalue()


def _cleanup_test_data() -> None:
    settings = get_settings()
    upload_dir = Path(settings.UPLOAD_DIR)
    rendered_dir = Path(settings.RENDERED_PAGES_DIR)
    with SessionLocal() as db:
        materials = db.execute(
            StudyMaterial.__table__.select().where(StudyMaterial.title.like(f"{TEST_PREFIX}%"))
        ).all()
        for row in materials:
            pdf_path = upload_dir / row.stored_filename
            if pdf_path.exists():
                pdf_path.unlink(missing_ok=True)
            mat_rendered = rendered_dir / f"material_{row.id}"
            if mat_rendered.exists():
                for item in mat_rendered.iterdir():
                    item.unlink(missing_ok=True)
                mat_rendered.rmdir()
        db.execute(delete(Subject).where(Subject.name.like(f"{TEST_PREFIX}%")))
        db.execute(delete(Student).where(Student.phone_number.in_(TEST_PHONES)))
        db.commit()


def test_pymupdf_extraction_and_scanned_page_rendering() -> None:
    multi_pdf = _build_multipage_physics_pdf()
    parsed = extract_pdf_with_pymupdf(multi_pdf)
    assert parsed.page_count == 2
    assert parsed.is_scanned_pdf is False
    assert "[Page 1]" in parsed.combined_text
    assert "[Page 2]" in parsed.combined_text
    assert any("F = m * a" in f for f in parsed.pages[0].formulas)
    assert any("J = F * t" in f for f in parsed.pages[1].formulas)

    scanned_pdf = _build_scanned_image_only_pdf()
    scanned = extract_pdf_with_pymupdf(scanned_pdf)
    assert scanned.page_count == 1
    assert scanned.is_scanned_pdf is True
    assert scanned.rendered_page_count == 1
    assert scanned.pages[0].is_scanned is True
    assert scanned.pages[0].rendered_png_bytes is not None
    assert scanned.pages[0].rendered_png_bytes.startswith(b"\x89PNG")


def test_security_password_hashing_and_rate_limiter() -> None:
    hashed = hash_password("SecretAdminPass#123")
    assert hashed.startswith("pbkdf2_sha256$")
    assert verify_password_hash("SecretAdminPass#123", hashed) is True
    assert verify_password_hash("wrong-password", hashed) is False

    limiter = SlidingWindowRateLimiter()
    limiter.check("login:127.0.0.1", max_requests=2, window_seconds=60)
    limiter.check("login:127.0.0.1", max_requests=2, window_seconds=60)
    try:
        limiter.check("login:127.0.0.1", max_requests=2, window_seconds=60)
        raise AssertionError("Expected HTTP 429 on 3rd request within window")
    except Exception as exc:
        assert getattr(exc, "status_code", None) == 429


def test_handwritten_pipeline_approval_reject_and_pdf_export() -> None:
    _cleanup_test_data()
    client = TestClient(app)
    settings = get_settings()

    try:
        # 1. Register Class 11 (Senior Hub) and Class 5 (Grades 1-9) students
        res_11 = client.post(
            "/api/v1/students/register",
            json={
                "full_name": "Kavya Senior",
                "phone_number": "9666000011",
                "class_level": 11,
                "location": "Bengaluru",
                "passcode": "Dino1234",
            },
        )
        assert res_11.status_code == 201

        res_5 = client.post(
            "/api/v1/students/register",
            json={
                "full_name": "Arun Junior",
                "phone_number": "9666000005",
                "class_level": 5,
                "location": "Chennai",
                "passcode": "Dino1234",
            },
        )
        assert res_5.status_code == 201

        # 2. Admin login
        login_res = client.post(
            "/api/v1/admin/login",
            json={
                "username": settings.ADMIN_USERNAME,
                "password": settings.ADMIN_PASSWORD,
            },
        )
        assert login_res.status_code == 200
        admin_token = login_res.json()["access_token"]
        admin_headers = {"Authorization": f"Bearer {admin_token}"}

        # 3. Create Class 11 Subject with Education Board + Chapter
        sub_res = client.post(
            "/api/v1/admin/subjects",
            headers=admin_headers,
            json={
                "class_level": 11,
                "name": f"{TEST_PREFIX}Physics",
                "education_board": "CBSE",
            },
        )
        assert sub_res.status_code == 201
        subject_id = sub_res.json()["id"]
        assert sub_res.json()["education_board"] == "CBSE"

        chap_res = client.post(
            "/api/v1/admin/chapters",
            headers=admin_headers,
            json={
                "subject_id": subject_id,
                "chapter_number": 5,
                "title": "Laws of Motion",
            },
        )
        assert chap_res.status_code == 201
        chapter_id = chap_res.json()["id"]

        # 4. Upload multipage PDF with auto_generate=true and bilingual mode
        pdf_bytes = _build_multipage_physics_pdf()
        upload_res = client.post(
            "/api/v1/admin/materials/upload",
            headers=admin_headers,
            data={
                "class_level": "11",
                "subject_id": str(subject_id),
                "chapter_id": str(chapter_id),
                "title": f"{TEST_PREFIX}Laws of Motion PDF",
                "education_board": "CBSE",
                "language": "bilingual",
                "auto_generate": "true",
            },
            files={
                "file": ("laws_of_motion.pdf", pdf_bytes, "application/pdf"),
            },
        )
        assert upload_res.status_code == 201
        mat = upload_res.json()
        material_id = mat["id"]
        assert mat["page_count"] == 2
        assert mat["processing_stage"] == "completed"
        assert mat["education_board"] == "CBSE"
        assert mat["language"] == "bilingual"
        assert mat["notes_count"] >= 4
        assert mat["published_notes_count"] == 0

        # 5. Check processing status endpoint
        status_res = client.get(
            f"/api/v1/admin/materials/{material_id}/status",
            headers=admin_headers,
        )
        assert status_res.status_code == 200
        assert status_res.json()["processing_stage"] == "completed"

        # 6. Fetch admin notes and inspect structured sections
        notes_res = client.get(
            f"/api/v1/admin/notes?material_id={material_id}",
            headers=admin_headers,
        )
        assert notes_res.status_code == 200
        notes = notes_res.json()
        assert len(notes) >= 4
        section_types = {n["section_type"] for n in notes}
        assert "summary" in section_types or "concept" in section_types
        assert any(len(n["formulas"]) >= 1 for n in notes)
        assert any(n["mind_map"] is not None for n in notes)
        assert any(n["diagram_spec"] is not None for n in notes)
        assert all(n["ai_provider"] == "local-extractive-fallback" for n in notes)

        # 7. Export printable A4 PDF from Admin endpoint
        admin_pdf_res = client.get(
            f"/api/v1/admin/materials/{material_id}/export-pdf",
            headers=admin_headers,
        )
        assert admin_pdf_res.status_code == 200
        assert admin_pdf_res.headers["content-type"].startswith("application/pdf")
        assert admin_pdf_res.content.startswith(b"%PDF-")
        exported_doc = fitz.open(stream=admin_pdf_res.content, filetype="pdf")
        assert exported_doc.page_count >= 1
        exported_doc.close()

        # 8. Reject note #1 and approve+publish note #2 and rest
        rejected_id = notes[0]["id"]
        rej_res = client.post(
            f"/api/v1/admin/notes/{rejected_id}/reject",
            headers=admin_headers,
            json={"reason": "Simplify intro before publishing"},
        )
        assert rej_res.status_code == 200
        assert rej_res.json()["approval_status"] == "rejected"
        assert rej_res.json()["is_published"] is False

        approved_id = notes[1]["id"]
        app_res = client.post(
            f"/api/v1/admin/notes/{approved_id}/approve",
            headers=admin_headers,
            json={"publish": True},
        )
        assert app_res.status_code == 200
        assert app_res.json()["approval_status"] == "approved"
        assert app_res.json()["is_published"] is True

        # 9. Verify Class 11 Student sees Senior Hub + only approved/published note (not rejected)
        stu11_tok = client.post(
            "/api/v1/student/access",
            json={"phone_number": "9666000011", "passcode": "Dino1234", "class_level": 11},
        ).json()["access_token"]
        stu11_headers = {"Authorization": f"Bearer {stu11_tok}"}

        feed11 = client.get("/api/v1/student/notes", headers=stu11_headers)
        assert feed11.status_code == 200
        body11 = feed11.json()
        assert body11["is_senior_hub"] is True
        visible_ids = [n["id"] for n in body11["notes"] if n["subject_name"] == f"{TEST_PREFIX}Physics"]
        assert approved_id in visible_ids
        assert rejected_id not in visible_ids

        # Class 11 Student is strictly blocked from original uploaded PDFs (admin-only),
        # while permitted to view published A4 handwritten Smart Notes PDF
        orig_pdf_res = client.get(
            f"/api/v1/student/notes/material/{material_id}/original-pdf",
            headers=stu11_headers,
        )
        assert orig_pdf_res.status_code == 403

        stu_pdf_res = client.get(
            f"/api/v1/student/notes/material/{material_id}/pdf",
            headers=stu11_headers,
        )
        assert stu_pdf_res.status_code == 200
        assert stu_pdf_res.content.startswith(b"%PDF-")

        # 10. Class 5 student cannot see Class 11 notes or download Class 11 PDFs
        stu5_tok = client.post(
            "/api/v1/student/access",
            json={"phone_number": "9666000005", "passcode": "Dino1234", "class_level": 5},
        ).json()["access_token"]
        stu5_headers = {"Authorization": f"Bearer {stu5_tok}"}

        feed5 = client.get("/api/v1/student/notes", headers=stu5_headers)
        assert feed5.status_code == 200
        assert feed5.json()["is_senior_hub"] is False
        assert not any(n["id"] == approved_id for n in feed5.json()["notes"])

        stu5_pdf_res = client.get(
            f"/api/v1/student/notes/material/{material_id}/pdf",
            headers=stu5_headers,
        )
        assert stu5_pdf_res.status_code in (403, 404)
        stu5_orig_res = client.get(
            f"/api/v1/student/notes/material/{material_id}/original-pdf",
            headers=stu5_headers,
        )
        assert stu5_orig_res.status_code == 403

        # 11. Admin logout revokes current session token
        logout_res = client.post("/api/v1/admin/logout", headers=admin_headers)
        assert logout_res.status_code == 200
        me_after_logout = client.get("/api/v1/admin/me", headers=admin_headers)
        assert me_after_logout.status_code == 401
    finally:
        _cleanup_test_data()
