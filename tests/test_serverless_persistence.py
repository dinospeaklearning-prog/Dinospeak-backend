"""Tests for serverless shared auth signing key, student session refresh, and DB PDF blobs."""

from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core import security
from app.core.config import Settings, get_settings
from app.db.session import SessionLocal
from app.main import app
from app.models.admin import SystemRuntimeSecret
from app.models.student import Student
from app.models.study import Chapter, StudyMaterial, StudyMaterialBlob, Subject
from app.services.blob_storage import save_material_blob


def _register_student(client: TestClient, *, class_level: int = 10) -> tuple[str, str]:
    email = f"vercel.fix.{uuid4().hex[:8]}@dinospeak.test"
    mobile = f"98{str(int(uuid4().int % 100_000_000)).zfill(8)}"
    res = client.post(
        "/api/v1/students/register",
        json={
            "full_name": "Aarav Test",
            "email": email,
            "phone_number": mobile,
            "class_level": class_level,
            "password": "StrongPass@123",
            "confirm_password": "StrongPass@123",
        },
    )
    assert res.status_code == 201, res.text
    return email, "StrongPass@123"


def test_shared_signing_secret_persists_across_cold_starts_and_refresh_works(monkeypatch) -> None:
    """When AUTH_SECRET_KEY env var is unset, all instances share the DB-backed signing secret."""
    client = TestClient(app)
    email, pw = _register_student(client, class_level=10)

    monkeypatch.setenv("AUTH_SECRET_KEY", "")
    get_settings.cache_clear()
    with security._SECRET_LOCK:
        security._SHARED_SECRET_CACHE = ""
        security._FALLBACK_RUNTIME_SECRET = ""

    login_res = client.post(
        "/api/v1/student/access",
        json={"email": email, "password": pw, "remember_me": True},
    )
    assert login_res.status_code == 200, login_res.text
    login_data = login_res.json()
    token = login_data["access_token"]
    assert login_data["expires_in"] >= 29 * 24 * 3600

    # Simulate a cold start on a completely different Vercel serverless container
    with security._SECRET_LOCK:
        security._SHARED_SECRET_CACHE = ""
        security._FALLBACK_RUNTIME_SECRET = "unrelated-fallback"

    me_res = client.get("/api/v1/student/me", headers={"Authorization": f"Bearer {token}"})
    assert me_res.status_code == 200, me_res.text
    assert me_res.json()["email"] == email

    refresh_res = client.post(
        "/api/v1/student/refresh?remember_me=true",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert refresh_res.status_code == 200, refresh_res.text
    refreshed = refresh_res.json()
    assert refreshed["access_token"] != token
    assert refreshed["expires_in"] >= 29 * 24 * 3600

    # DB secret row must exist
    with SessionLocal() as db:
        row = db.execute(
            select(SystemRuntimeSecret).where(
                SystemRuntimeSecret.secret_key == "auth_signing_secret"
            )
        ).scalar_one_or_none()
        assert row is not None and len(row.secret_value) >= 24

        # Clean up test student
        st = db.execute(select(Student).where(Student.email == email)).scalar_one_or_none()
        if st:
            db.delete(st)
            db.commit()

    monkeypatch.undo()
    get_settings.cache_clear()


def test_published_smart_notes_pdf_served_from_db_blob_when_local_disk_empty() -> None:
    """Published PDF viewer must work on stateless serverless containers with empty local disk."""
    from app.models.study import AIStudyNote

    client = TestClient(app)
    email, pw = _register_student(client, class_level=10)
    login_res = client.post("/api/v1/student/access", json={"email": email, "password": pw})
    assert login_res.status_code == 200
    token = login_res.json()["access_token"]

    settings: Settings = get_settings()
    pub_dir = Path(settings.PUBLISHED_PDF_DIR)

    with SessionLocal() as db:
        subj = Subject(class_level=10, education_board="TN State Board", name=f"BlobTest_{uuid4().hex[:6]}")
        db.add(subj)
        db.flush()
        ch = Chapter(subject_id=subj.id, chapter_number=1, title="Laws of Motion")
        db.add(ch)
        db.flush()

        # Render a real valid 2-page PDF via PyMuPDF for test isolation
        import pymupdf as fitz

        doc = fitz.open()
        for idx in (1, 2):
            page = doc.new_page()
            page.insert_text((72, 72), f"DinoSpeak Serverless Blob Page {idx}")
        sample_pdf = doc.tobytes()
        doc.close()

        pub_name = f"mat_blob_test_{uuid4().hex[:6]}.pdf"
        mat = StudyMaterial(
            class_level=10,
            subject_id=subj.id,
            chapter_id=ch.id,
            title="Serverless Blob Test Notes",
            original_filename="test.pdf",
            stored_filename=f"orig_{uuid4().hex[:6]}.pdf",
            file_size_bytes=len(sample_pdf),
            page_count=2,
            file_sha256="0" * 64,
            extracted_text="Laws of Motion",
            published_pdf_filename=pub_name,
            published_page_count=2,
            published_version=1,
            is_published=True,
            uploaded_by="pytest",
        )
        db.add(mat)
        db.flush()

        note = AIStudyNote(
            material_id=mat.id,
            class_level=10,
            subject_id=subj.id,
            chapter_id=ch.id,
            note_order=1,
            title="Inertia",
            summary="Body resists change in motion.",
            keywords=["inertia"],
            definitions=["Inertia is resistance to motion change."],
            examples=["Passenger leans forward when bus stops."],
            color_theme="dino_green",
            is_published=True,
            approval_status="approved",
        )
        db.add(note)
        save_material_blob(
            db,
            material_id=mat.id,
            blob_kind="published_pdf",
            filename=pub_name,
            file_bytes=sample_pdf,
            local_dir=pub_dir,
        )
        db.commit()
        mat_id = mat.id
        subj_id = subj.id
        blob_file = pub_dir / pub_name
        blob_file.unlink(missing_ok=True)
        assert not blob_file.exists()

    info_res = client.get(
        f"/api/v1/student/notes/material/{mat_id}/viewer-info",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert info_res.status_code == 200, info_res.text
    assert info_res.json()["page_count"] == 2

    page2_res = client.get(
        f"/api/v1/student/notes/material/{mat_id}/viewer-page/2?kind=handwritten",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert page2_res.status_code == 200, page2_res.text
    assert page2_res.content[:4] == b"%PDF" or page2_res.content[:8] == b"\x89PNG\r\n\x1a\n"

    # Cleanup
    with SessionLocal() as db:
        db.query(StudyMaterialBlob).filter(StudyMaterialBlob.material_id == mat_id).delete()
        s_row = db.get(Subject, subj_id)
        if s_row:
            db.delete(s_row)
        st = db.execute(select(Student).where(Student.email == email)).scalar_one_or_none()
        if st:
            db.delete(st)
        db.commit()
