import json
from pathlib import Path

from fastapi.testclient import TestClient
import httpx2
from sqlalchemy import delete

from app.core.config import Settings, get_settings
from app.db.session import SessionLocal
from app.main import app
from app.models.student import Student
from app.models.study import StudyMaterial, Subject
from app.services.ai_notes import generate_sticky_notes

TEST_STUDENT_PHONES = ["9777000011", "9777000003"]
TEST_SUBJECT_PREFIX = "__Pytest_Phase2_"


def build_valid_pdf_bytes(lines: list[str]) -> bytes:
    """Construct a valid single-page PDF 1.4 document with extractable text."""
    escaped_lines = [
        line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        for line in lines
    ]
    stream_cmds = ["BT", "/F1 12 Tf", "50 740 Td", "16 TL"]
    for idx, line in enumerate(escaped_lines):
        if idx == 0:
            stream_cmds.append(f"({line}) Tj")
        else:
            stream_cmds.append(f"T* ({line}) Tj")
    stream_cmds.append("ET")
    stream_data = "\n".join(stream_cmds).encode("latin-1")

    objects = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n",
        (
            f"4 0 obj\n<< /Length {len(stream_data)} >>\nstream\n".encode("ascii")
            + stream_data
            + b"\nendstream\nendobj\n"
        ),
        b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
    ]

    pdf = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(len(pdf))
        pdf.extend(obj)

    xref_pos = len(pdf)
    pdf.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    pdf.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        pdf.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    pdf.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode(
            "ascii"
        )
    )
    return bytes(pdf)


def _cleanup_phase2_test_data() -> None:
    settings = get_settings()
    upload_dir = Path(settings.UPLOAD_DIR)
    with SessionLocal() as db:
        materials = db.execute(
            StudyMaterial.__table__.select().where(
                StudyMaterial.title.like(f"{TEST_SUBJECT_PREFIX}%")
            )
        ).all()
        for row in materials:
            path = upload_dir / row.stored_filename
            if path.exists():
                path.unlink(missing_ok=True)
        db.execute(delete(Subject).where(Subject.name.like(f"{TEST_SUBJECT_PREFIX}%")))
        db.execute(delete(Student).where(Student.phone_number.in_(TEST_STUDENT_PHONES)))
        db.commit()


def test_phase2_pdf_upload_ai_notes_publishing_and_class_isolation() -> None:
    _cleanup_phase2_test_data()
    client = TestClient(app)
    settings = get_settings()

    try:
        # Register test students in Class 11 and Class 3
        assert (
            client.post(
                "/api/v1/students/register",
                json={
                    "full_name": "Pytest Class11 Student",
                    "phone_number": "9777000011",
                    "class_level": 11,
                    "location": "Bengaluru",
                    "passcode": "Dino1234",
                },
            ).status_code
            == 201
        )
        assert (
            client.post(
                "/api/v1/students/register",
                json={
                    "full_name": "Pytest Class3 Student",
                    "phone_number": "9777000003",
                    "class_level": 3,
                    "location": "Chennai",
                    "passcode": "Dino1234",
                },
            ).status_code
            == 201
        )

        # Admin login
        login_res = client.post(
            "/api/v1/admin/login",
            json={
                "username": settings.ADMIN_USERNAME,
                "password": settings.ADMIN_PASSWORD,
            },
        )
        assert login_res.status_code == 200
        admin_headers = {"Authorization": f"Bearer {login_res.json()['access_token']}"}

        # Create Subject & Chapter for Class 11
        subj_res = client.post(
            "/api/v1/admin/subjects",
            json={"class_level": 11, "name": f"{TEST_SUBJECT_PREFIX}Biology"},
            headers=admin_headers,
        )
        assert subj_res.status_code == 201
        subject_id = subj_res.json()["id"]

        chap_res = client.post(
            "/api/v1/admin/chapters",
            json={
                "subject_id": subject_id,
                "chapter_number": 1,
                "title": "Photosynthesis Basics",
            },
            headers=admin_headers,
        )
        assert chap_res.status_code == 201
        chapter_id = chap_res.json()["id"]

        # Reject non-PDF upload
        bad_upload = client.post(
            "/api/v1/admin/materials/upload",
            data={
                "class_level": "11",
                "subject_id": str(subject_id),
                "chapter_id": str(chapter_id),
                "title": f"{TEST_SUBJECT_PREFIX}BadFile",
            },
            files={"file": ("notes.txt", b"Not a PDF", "text/plain")},
            headers=admin_headers,
        )
        assert bad_upload.status_code == 400

        # Upload real valid PDF
        pdf_bytes = build_valid_pdf_bytes(
            [
                "Photosynthesis Overview",
                "Photosynthesis is the process by which green plants make food using sunlight.",
                "Chlorophyll refers to the green pigment inside leaf chloroplasts.",
                "For example, spinach leaves capture sunlight to produce glucose and oxygen.",
                "Cellular Respiration",
                "Respiration means breaking down glucose to release usable energy in cells.",
            ]
        )
        upload_res = client.post(
            "/api/v1/admin/materials/upload",
            data={
                "class_level": "11",
                "subject_id": str(subject_id),
                "chapter_id": str(chapter_id),
                "title": f"{TEST_SUBJECT_PREFIX}BioCh1",
            },
            files={"file": ("photosynthesis.pdf", pdf_bytes, "application/pdf")},
            headers=admin_headers,
        )
        assert upload_res.status_code == 201
        material = upload_res.json()
        material_id = material["id"]
        assert material["page_count"] == 1
        assert "Photosynthesis" in material["extracted_text_preview"]

        # Generate AI sticky notes (drafts only)
        gen_res = client.post(
            f"/api/v1/admin/materials/{material_id}/generate-notes",
            headers=admin_headers,
        )
        assert gen_res.status_code == 200
        gen_body = gen_res.json()
        assert gen_body["generated_count"] >= 1
        notes = gen_body["notes"]
        assert all(n["is_published"] is False for n in notes)
        assert any("Photosynthesis" in n["title"] or "Photosynthesis" in n["summary"] for n in notes)

        first_note_id = notes[0]["id"]

        # Student access tokens for Class 11 and Class 3
        s11_token = client.post(
            "/api/v1/student/access",
            json={"phone_number": "9777000011", "passcode": "Dino1234", "class_level": 11},
        ).json()["access_token"]
        s11_headers = {"Authorization": f"Bearer {s11_token}"}

        s3_token = client.post(
            "/api/v1/student/access",
            json={"phone_number": "9777000003", "passcode": "Dino1234", "class_level": 3},
        ).json()["access_token"]
        s3_headers = {"Authorization": f"Bearer {s3_token}"}

        # Wrong class in student access must fail
        assert (
            client.post(
                "/api/v1/student/access",
                json={"phone_number": "9777000011", "passcode": "Dino1234", "class_level": 3},
            ).status_code
            == 401
        )

        # Unpublished notes must NEVER be visible to Class 11 student
        s11_before = client.get("/api/v1/student/notes", headers=s11_headers)
        assert s11_before.status_code == 200
        assert not any(n["id"] == first_note_id for n in s11_before.json()["notes"])

        # Student cannot call admin upload/edit/publish routes
        assert (
            client.get("/api/v1/admin/materials", headers=s11_headers).status_code
            == 403
        )
        assert (
            client.patch(
                f"/api/v1/admin/notes/{first_note_id}",
                json={"title": "Hacked"},
                headers=s11_headers,
            ).status_code
            == 403
        )

        # Admin edits note before publishing
        edit_res = client.patch(
            f"/api/v1/admin/notes/{first_note_id}",
            json={
                "title": "How Plants Make Food",
                "color_theme": "dino_green",
                "keywords": ["Photosynthesis", "Chlorophyll", "Sunlight"],
            },
            headers=admin_headers,
        )
        assert edit_res.status_code == 200
        assert edit_res.json()["title"] == "How Plants Make Food"
        assert edit_res.json()["color_theme"] == "dino_green"
        assert edit_res.json()["is_published"] is False

        # Admin publishes first note
        pub_res = client.post(
            f"/api/v1/admin/notes/{first_note_id}/publish",
            json={"publish": True},
            headers=admin_headers,
        )
        assert pub_res.status_code == 200
        assert pub_res.json()["is_published"] is True

        # Class 11 student now sees ONLY the published note (and NOT unpublished ones)
        s11_after = client.get("/api/v1/student/notes", headers=s11_headers)
        assert s11_after.status_code == 200
        visible_ids = [n["id"] for n in s11_after.json()["notes"]]
        assert first_note_id in visible_ids
        if len(notes) > 1:
            assert notes[1]["id"] not in visible_ids

        # Class 3 student cannot see Class 11 notes and gets 403 if requesting class_level=11
        s3_notes = client.get("/api/v1/student/notes", headers=s3_headers)
        assert s3_notes.status_code == 200
        assert first_note_id not in [n["id"] for n in s3_notes.json()["notes"]]
        assert (
            client.get(
                "/api/v1/student/notes",
                params={"class_level": 11},
                headers=s3_headers,
            ).status_code
            == 403
        )
    finally:
        _cleanup_phase2_test_data()


def test_gemini_api_integration_when_configured(monkeypatch) -> None:
    from types import SimpleNamespace
    from google import genai

    captured: dict = {}

    payload = [
        {
            "title": "Sunlight Powers Photosynthesis",
            "summary": "Plants use sunlight, water, and air to make food in their leaves.",
            "keywords": ["Photosynthesis", "Chlorophyll", "Sunlight"],
            "definitions": ["Chlorophyll is the green pigment that absorbs light."],
            "examples": ["Spinach leaves make glucose using sunlight."],
            "color_theme": "dino_green",
        }
    ]

    class FakeClient:
        def __init__(self, *, api_key: str, http_options=None):
            captured["api_key"] = api_key
            self.models = SimpleNamespace(generate_content=self._gen)

        def _gen(self, *, model: str, contents=None, config=None):
            captured["model"] = model
            captured["config"] = config
            return SimpleNamespace(
                text=json.dumps(payload),
                candidates=[
                    SimpleNamespace(
                        finish_reason="STOP",
                        content=SimpleNamespace(parts=[SimpleNamespace(thought=False, text=json.dumps(payload))]),
                    )
                ],
                prompt_feedback=None,
            )

    monkeypatch.setattr(genai, "Client", FakeClient)
    cfg = Settings(GEMINI_API_KEY="test-gemini-key", GEMINI_MODEL="gemini-3.8-flash")

    notes, engine = generate_sticky_notes(
        extracted_text="Photosynthesis uses chlorophyll and sunlight to make glucose.",
        subject_name="Science",
        chapter_title="Plant Nutrition",
        class_level=7,
        settings=cfg,
    )

    assert engine == "gemini:gemini-3.8-flash"
    assert len(notes) == 1
    assert notes[0].title == "Sunlight Powers Photosynthesis"
    assert notes[0].color_theme == "dino_green"
    assert captured["api_key"] == "test-gemini-key"
    assert captured["model"] == "gemini-3.8-flash"
    assert getattr(captured["config"], "response_mime_type", None) == "application/json"


def test_builtin_fallback_when_gemini_unavailable(monkeypatch) -> None:
    from types import SimpleNamespace
    from google import genai
    from google.genai import errors as genai_errors
    from app.services import gemini_client

    monkeypatch.setattr(gemini_client.time, "sleep", lambda _s: None)
    sample_text = (
        "Photosynthesis Overview\n"
        "Photosynthesis is the process by which green plants make food.\n"
        "For example, green leaves absorb sunlight to produce glucose."
    )

    class ErrorClient:
        def __init__(self, *, api_key: str, http_options=None):
            self.models = SimpleNamespace(
                generate_content=lambda **kw: (_ for _ in ()).throw(
                    genai_errors.APIError(
                        503,
                        {"error": {"code": 503, "message": "Unavailable", "status": "UNAVAILABLE"}},
                    )
                )
            )

    monkeypatch.setattr(genai, "Client", ErrorClient)
    cfg_http_err = Settings(GEMINI_API_KEY="test-gemini-key", GEMINI_MODEL="gemini-3.8-flash")
    notes_503, engine_503 = generate_sticky_notes(
        extracted_text=sample_text,
        subject_name="Science",
        chapter_title="Plant Nutrition",
        class_level=7,
        settings=cfg_http_err,
    )
    assert engine_503 == "local-extractive-fallback"
    assert len(notes_503) >= 1
    assert any("Photosynthesis" in n.summary or "Photosynthesis" in n.title for n in notes_503)

    class TimeoutClient:
        def __init__(self, *, api_key: str, http_options=None):
            self.models = SimpleNamespace(
                generate_content=lambda **kw: (_ for _ in ()).throw(TimeoutError("Request timed out"))
            )

    monkeypatch.setattr(genai, "Client", TimeoutClient)
    notes_timeout, engine_timeout = generate_sticky_notes(
        extracted_text=sample_text,
        subject_name="Science",
        chapter_title="Plant Nutrition",
        class_level=7,
        settings=cfg_http_err,
    )
    assert engine_timeout == "local-extractive-fallback"
    assert len(notes_timeout) >= 1

    cfg_unconfigured = Settings(GEMINI_API_KEY="")
    notes_local, engine_local = generate_sticky_notes(
        extracted_text=sample_text,
        subject_name="Science",
        chapter_title="Plant Nutrition",
        class_level=7,
        settings=cfg_unconfigured,
    )
    assert engine_local == "local-extractive-fallback"
    assert len(notes_local) >= 1
