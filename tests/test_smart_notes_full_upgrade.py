import json
from pathlib import Path

from fastapi.testclient import TestClient
import pymupdf as fitz
from sqlalchemy import delete

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.main import app
from app.models.student import Student
from app.models.study import Subject
from app.services import ai_notes

UPG_PREFIX = "__Pytest_SNUpgrade_"
STU_C12_PHONE = "+919666009912"
STU_C12_EMAIL = "snupgrade.c12@example.com"
STU_C11_PHONE = "+919666009911"
STU_C11_EMAIL = "snupgrade.c11@example.com"


def _cleanup() -> None:
    with SessionLocal() as db:
        db.execute(delete(Subject).where(Subject.name.like(f"{UPG_PREFIX}%")))
        db.execute(
            delete(Student).where(
                Student.phone_number.in_([STU_C12_PHONE, STU_C11_PHONE])
            )
        )
        db.commit()


def _make_multipage_physics_pdf(total_pages: int = 12) -> bytes:
    """Create a 12-page multi-heading textbook PDF so chunking spans multiple chunks."""
    doc = fitz.open()
    for p in range(1, total_pages + 1):
        page = doc.new_page()
        heading = f"{p}. Electrostatic Concept Part {p}"
        body_lines = [
            heading,
            f"Definition {p}: Electric flux through surface part {p} is proportional to enclosed charge Q_{p}.",
            f"Phi_{p} = E_{p} * A * cos(theta)",
            f"For example, at distance r = {p * 2} m, field intensity drops inversely with distance squared.",
            "Gauss's Law states the closed integral of electric field equals Q_enclosed / epsilon_0. "
            * 16,
        ]
        page.insert_textbox(fitz.Rect(36, 36, 560, 800), "\n".join(body_lines), fontsize=11)
    data = doc.tobytes()
    doc.close()
    return data


def test_smart_notes_full_upgrade_workflow_quota_pause_resume_and_strict_security(
    monkeypatch,
) -> None:
    _cleanup()
    settings = get_settings()
    client = TestClient(app)

    try:
        # 1. Register Class 12 and Class 11 students
        s12_res = client.post(
            "/api/v1/students/register",
            json={
                "full_name": "Upgrade Senior Twelve",
                "email": STU_C12_EMAIL,
                "phone_number": STU_C12_PHONE,
                "class_level": 12,
                "password": "StudentPass@12",
                "confirm_password": "StudentPass@12",
            },
        )
        assert s12_res.status_code == 201
        s12_hdr = {"Authorization": f"Bearer {s12_res.json()['access_token']}"}

        s11_res = client.post(
            "/api/v1/students/register",
            json={
                "full_name": "Upgrade Junior Eleven",
                "email": STU_C11_EMAIL,
                "phone_number": STU_C11_PHONE,
                "class_level": 11,
                "password": "StudentPass@11",
                "confirm_password": "StudentPass@11",
            },
        )
        assert s11_res.status_code == 201
        s11_hdr = {"Authorization": f"Bearer {s11_res.json()['access_token']}"}

        # 2. Admin login + verify Class + Board Subject uniqueness & seeding
        admin_tok = client.post(
            "/api/v1/admin/login",
            json={"username": settings.ADMIN_USERNAME, "password": settings.ADMIN_PASSWORD},
        ).json()["access_token"]
        admin_hdr = {"Authorization": f"Bearer {admin_tok}"}

        seeded_tn = client.get(
            "/api/v1/admin/subjects?class_level=12&education_board=Tamil Nadu State Board&seed_defaults=true",
            headers=admin_hdr,
        )
        assert seeded_tn.status_code == 200
        assert len(seeded_tn.json()) >= 5

        subj_tn = client.post(
            "/api/v1/admin/subjects",
            headers=admin_hdr,
            json={
                "class_level": 12,
                "education_board": "Tamil Nadu State Board",
                "name": f"{UPG_PREFIX}Physics",
            },
        )
        assert subj_tn.status_code == 201

        # Same subject name permitted under CBSE (Class + Board uniqueness)
        subj_cbse = client.post(
            "/api/v1/admin/subjects",
            headers=admin_hdr,
            json={
                "class_level": 12,
                "education_board": "CBSE",
                "name": f"{UPG_PREFIX}Physics",
            },
        )
        assert subj_cbse.status_code == 201
        subj_id = subj_tn.json()["id"]

        chap_res = client.post(
            "/api/v1/admin/chapters",
            headers=admin_hdr,
            json={
                "subject_id": subj_id,
                "chapter_number": 1,
                "title": "Electrostatics",
            },
        )
        assert chap_res.status_code == 201
        chap_id = chap_res.json()["id"]

        # 3. Upload 12-page PDF privately without auto_generate
        pdf_bytes = _make_multipage_physics_pdf(12)
        up_res = client.post(
            "/api/v1/admin/materials/upload",
            headers=admin_hdr,
            data={
                "class_level": "12",
                "subject_id": str(subj_id),
                "chapter_id": str(chap_id),
                "title": "Electrostatics Master PDF",
                "education_board": "Tamil Nadu State Board",
                "language": "english",
                "auto_generate": "false",
            },
            files={"file": ("Secret_TN_Physics_Ch1.pdf", pdf_bytes, "application/pdf")},
        )
        assert up_res.status_code == 201
        up_json = up_res.json()
        mat_id = up_json["id"]
        assert up_json["page_count"] == 12
        assert up_json["total_headings_count"] >= 6

        # 4. Simulate chunked Gemini Free-Tier hitting 429 Quota Pause after chunk 1
        call_counter = {"count": 0}
        monkeypatch.setenv("GEMINI_API_KEY", "AIzaSyPytestFakeKeyForMock123456789")
        monkeypatch.setenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
        get_settings.cache_clear()

        class FakeGeminiResponse:
            def __init__(self, ok: bool, text: str = "", error_code: str = "", message: str = ""):
                self.ok = ok
                self.text = text
                self.error_code = error_code
                self.message = message
                self.model_used = "gemini-3.5-flash-lite"

        def mock_gemini_generate_content(*, api_key, model, max_rpm, payload, timeout=55.0):
            call_counter["count"] += 1
            prompt = str(payload["contents"][0]["parts"][0]["text"])
            # First chunk succeeds; second chunk raises quota_exceeded unless resumed later
            if call_counter["count"] == 2 and "chunk 2 of" in prompt.lower():
                return FakeGeminiResponse(
                    False,
                    error_code="quota_exceeded",
                    message="429 Free-Tier RPM paused",
                )
            cards = [
                {
                    "title": f"Electrostatic Concept Batch {call_counter['count']}",
                    "summary": "• Key concept point grounded in textbook\n• Covers Gauss Law & Flux",
                    "section_type": "concept",
                    "keywords": ["Electrostatics", "Gauss Law", "Electric Flux"],
                    "definitions": ["Electric flux equals field dot area vector."],
                    "examples": ["Charged spherical shell field"],
                    "color_theme": "sky_blue",
                    "source_pages": [1, 2, 3, 4],
                    "formulas": [
                        {
                            "name": "Gauss Law",
                            "expression": "Phi = Q / epsilon_0",
                            "meaning": "Net electric flux",
                            "page_ref": 1,
                        }
                    ],
                    "exam_qas": [
                        {
                            "question": "State Gauss's Law.",
                            "answer": "Net flux equals enclosed charge over epsilon_0.",
                            "marks": 2,
                            "page_ref": 1,
                        }
                    ],
                    "mind_map": {
                        "center": "Electrostatics",
                        "branches": [{"topic": "Gauss Law", "subpoints": ["Flux", "Charge"]}],
                    },
                    "diagram_spec": None,
                }
            ]
            return FakeGeminiResponse(True, text=json.dumps(cards))

        monkeypatch.setattr(ai_notes, "call_gemini_generate_content", mock_gemini_generate_content)

        paused_res = client.post(
            f"/api/v1/admin/materials/{mat_id}/generate-notes",
            headers=admin_hdr,
            json={
                "language": "english",
                "education_board": "Tamil Nadu State Board",
                "background": False,
                "resume": False,
                "allow_fallback": False,
            },
        )
        assert paused_res.status_code == 200
        assert paused_res.json()["generation_status"] == "paused_quota"

        # Publish MUST be strictly blocked while paused_quota
        blocked_pub = client.post(
            f"/api/v1/admin/materials/{mat_id}/publish-all",
            headers=admin_hdr,
        )
        assert blocked_pub.status_code == 400

        # 5. Resume generation -> succeeds cleanly using cached Chunk 1 + finishes remaining chunks!
        resumed_res = client.post(
            f"/api/v1/admin/materials/{mat_id}/generate-notes",
            headers=admin_hdr,
            json={"background": False, "resume": True, "allow_fallback": True},
        )
        assert resumed_res.status_code == 200
        rj = resumed_res.json()
        assert rj["generation_status"] == "ready"
        assert rj["generation_method_label"] == "Gemini AI (Free Tier)"
        assert rj["processed_page_count"] == 12
        assert rj["generated_page_count"] >= 1
        assert rj["generated_count"] >= 1

        # Verify generated PDF exists on disk in GENERATED_PDF_DIR and is valid PDF
        exp_res = client.get(
            f"/api/v1/admin/materials/{mat_id}/export-pdf",
            headers=admin_hdr,
        )
        assert exp_res.status_code == 200
        assert exp_res.content.startswith(b"%PDF-")

        # 6. Admin edits a note -> Generated PDF refreshes automatically
        first_note_id = rj["notes"][0]["id"]
        patch_res = client.patch(
            f"/api/v1/admin/notes/{first_note_id}",
            headers=admin_hdr,
            json={"title": "Edited Electrostatics Concept 1"},
        )
        assert patch_res.status_code == 200
        assert patch_res.json()["title"] == "Edited Electrostatics Concept 1"

        # Still hidden from Class 12 student before publish!
        pre_feed = client.get("/api/v1/student/notes", headers=s12_hdr)
        assert pre_feed.status_code == 200
        assert not any(n["material_id"] == mat_id for n in pre_feed.json()["notes"])

        # 7. Admin publishes -> creates frozen PUBLISHED_PDF_DIR snapshot & exposes all pages to Class 12 only
        pub_res = client.post(
            f"/api/v1/admin/materials/{mat_id}/publish-all",
            headers=admin_hdr,
        )
        assert pub_res.status_code == 200
        assert all(n["is_published"] is True for n in pub_res.json())

        # Check material stats reflect ready + published
        mats_after = client.get(
            f"/api/v1/admin/materials?class_level=12&subject_id={subj_id}",
            headers=admin_hdr,
        ).json()
        target_mat = next(m for m in mats_after if m["id"] == mat_id)
        assert target_mat["is_published"] is True
        assert target_mat["published_version"] == 1
        assert target_mat["published_page_count"] >= 1

        # 8. Student feed must NOT expose original filename/size & Original PDF endpoints MUST return 403!
        s12_feed = client.get("/api/v1/student/notes", headers=s12_hdr).json()
        mat_ref = next(m for m in s12_feed["materials"] if m["id"] == mat_id)
        assert "original_filename" not in mat_ref
        assert mat_ref["smart_notes_page_count"] == target_mat["published_page_count"]

        assert (
            client.get(
                f"/api/v1/student/notes/material/{mat_id}/original-pdf",
                headers=s12_hdr,
            ).status_code
            == 403
        )
        assert (
            client.get(
                f"/api/v1/student/notes/material/{mat_id}/viewer-page/1?kind=original",
                headers=s12_hdr,
            ).status_code
            == 403
        )

        # Student multi-page viewer renders ALL published pages
        v_info = client.get(
            f"/api/v1/student/notes/material/{mat_id}/viewer-info",
            headers=s12_hdr,
        )
        assert v_info.status_code == 200
        vi = v_info.json()
        assert vi["has_original_pdf"] is False
        assert vi["page_count"] == target_mat["published_page_count"]
        for p in range(1, vi["page_count"] + 1):
            p_res = client.get(
                f"/api/v1/student/notes/material/{mat_id}/viewer-page/{p}?kind=handwritten",
                headers=s12_hdr,
            )
            assert p_res.status_code == 200
            assert p_res.content.startswith(b"\x89PNG\r\n\x1a\n")

        # Class 11 Student blocked completely
        assert (
            client.get(
                f"/api/v1/student/notes/material/{mat_id}/viewer-info",
                headers=s11_hdr,
            ).status_code
            == 403
        )
        # Student cannot hit admin endpoints
        assert (
            client.get(
                f"/api/v1/admin/materials/{mat_id}/export-pdf",
                headers=s12_hdr,
            ).status_code
            == 403
        )
    finally:
        monkeypatch.setenv("GEMINI_API_KEY", "")
        get_settings.cache_clear()
        _cleanup()


def test_gemini_string_page_ref_sanitization_and_control_char_heading_filter() -> None:
    """Regression test: Gemini string page_ref ('3, 4'), list summaries, and \\x07 headers never crash."""
    from app.services.pdf_extractor import extract_pdf_with_pymupdf

    sanitized = ai_notes._sanitize_gemini_note_dict(
        {
            "title": "1.4\u2002\x07NEWTON'S LAWS OF MOTION",
            "summary": ["Force causes motion", "Inertia resists change in state"],
            "section_type": "concept_explanation",
            "color_theme": "yellow",
            "source_pages": "3, 4",
            "formulas": [
                {
                    "name": "Force Law",
                    "expression": "F = m * a",
                    "meaning": "Newton's Second Law",
                    "page_ref": "3, 4",
                }
            ],
            "exam_qas": [
                {
                    "question": "State Newton's First Law.",
                    "answer": "Bodies remain at rest or uniform motion unless acted on by external force.",
                    "marks": "2 marks",
                    "page_ref": "3, 4",
                }
            ],
        },
        language="english",
        default_pages=[3, 4],
    )
    assert sanitized is not None
    validated = ai_notes.StickyNoteDraft.model_validate(sanitized)
    assert validated.source_pages == [3, 4]
    assert validated.formulas[0].page_ref == 3
    assert validated.exam_qas[0].page_ref == 3
    assert validated.exam_qas[0].marks == 2
    assert "\x07" not in validated.title

    # Synthetic multi-page PDF with repeating running headers + prose sentences + numbered section
    doc = fitz.open()
    for p in range(1, 5):
        pg = doc.new_page()
        pg.insert_textbox(
            fitz.Rect(36, 36, 560, 760),
            (
                "10th Standard Science\n"
                f"{p}\n"
                f"1.{p} GENUINE SECTION {p}\n"
                "Human beings are so curious about things around them in daily life\n"
                "This law states that every body continues in rest\n"
                "g = G * M / R^2\n"
            ),
            fontsize=11,
        )
    pdf_data = doc.tobytes()
    doc.close()

    ext = extract_pdf_with_pymupdf(pdf_data)
    headings_only = [h["heading"] for h in ext.heading_inventory]
    assert "10th Standard Science" not in headings_only
    assert not any("curious about things" in h.lower() for h in headings_only)
    assert not any("continues in rest" in h.lower() for h in headings_only)
    assert any("GENUINE SECTION 1" in h for h in headings_only)


def test_verifier_math_ambiguity_fallback_and_publish_gate(monkeypatch) -> None:
    """
    Verify pure-Python math validation, textbook ambiguity flags,
    never marking Local Fallback as PASS, edit invalidation, and publish blocking.
    """
    from app.services.notes_verifier import verify_numerical_equations_in_text

    # 1. Pure-Python arithmetic verifier catches wrong math and accepts right math
    assert verify_numerical_equations_in_text("Calculation: 40 * 0.9 = 36") == []
    bad_math = verify_numerical_equations_in_text("Calculation: 40 * 0.9 = 45")
    assert len(bad_math) == 1
    assert bad_math[0]["expected"] == 36.0

    _cleanup()
    monkeypatch.setenv("GEMINI_API_KEY", "")
    get_settings.cache_clear()
    settings = get_settings()
    client = TestClient(app)
    try:
        admin_tok = client.post(
            "/api/v1/admin/login",
            json={"username": settings.ADMIN_USERNAME, "password": settings.ADMIN_PASSWORD},
        ).json()["access_token"]
        admin_hdr = {"Authorization": f"Bearer {admin_tok}"}
        subj_res = client.post(
            "/api/v1/admin/subjects",
            headers=admin_hdr,
            json={
                "class_level": 12,
                "name": f"{UPG_PREFIX}VerifierPhysics",
                "education_board": "Tamil Nadu State Board",
                "description": "Isolated verifier test subject",
            },
        )
        assert subj_res.status_code == 201
        subj_id = subj_res.json()["id"]

        chap_res = client.post(
            "/api/v1/admin/chapters",
            headers=admin_hdr,
            json={
                "subject_id": subj_id,
                "chapter_number": 9,
                "title": "Laws & Ratios",
            },
        )
        assert chap_res.status_code == 201
        chap_id = chap_res.json()["id"]

        pdf_bytes = _make_multipage_physics_pdf(3)
        up_res = client.post(
            "/api/v1/admin/materials/upload",
            headers=admin_hdr,
            data={
                "class_level": "12",
                "subject_id": str(subj_id),
                "chapter_id": str(chap_id),
                "title": "Verifier Test Material",
                "education_board": "Tamil Nadu State Board",
                "language": "english",
                "auto_generate": "false",
            },
            files={"file": ("Verifier_Test.pdf", pdf_bytes, "application/pdf")},
        )
        assert up_res.status_code == 201
        mat_id = up_res.json()["id"]

        # 2. Local Fallback generation MUST NEVER get verification_status == "pass"
        gen_res = client.post(
            f"/api/v1/admin/materials/{mat_id}/generate-notes",
            headers=admin_hdr,
            json={"background": False, "resume": False, "allow_fallback": True},
        )
        assert gen_res.status_code == 200
        gj = gen_res.json()
        assert gj["is_fallback_only"] is True
        assert gj["verification_status"] == "warning"
        assert gj["quality_report"]["is_fallback_only"] is True

        # 3. Editing a note with an incorrect calculation triggers FAIL and blocks Publish (400)
        note_id = gj["notes"][0]["id"]
        bad_patch = client.patch(
            f"/api/v1/admin/notes/{note_id}",
            headers=admin_hdr,
            json={
                "examples": ["Given: F=40 N, d=0.9 m. Calculation: 40 * 0.9 = 99 N m."],
                "exam_qas": [
                    {
                        "question": "Plotting momentum along X-axis and time along Y-axis, slope equals?",
                        "answer": "c) Force",
                        "marks": 1,
                        "page_ref": 1,
                        "question_type": "mcq",
                        "options": ["a) Acceleration", "b) Torque", "c) Force", "d) Work"],
                        "source_label": "Textbook Exercise",
                    }
                ],
            },
        )
        assert bad_patch.status_code == 200

        st_fail = client.get(f"/api/v1/admin/materials/{mat_id}/status", headers=admin_hdr).json()
        assert st_fail["verification_status"] == "fail"
        assert st_fail["quality_report"]["fail_count"] >= 1
        assert any("expected" in iss["message"].lower() for iss in st_fail["quality_report"]["issues"])

        pub_blocked = client.post(f"/api/v1/admin/materials/{mat_id}/publish-all", headers=admin_hdr)
        assert pub_blocked.status_code == 400

        # 4. Fix math mistake & run fix-issues -> appends Source Check Note for swapped graph axis and restores publishable state
        client.patch(
            f"/api/v1/admin/notes/{note_id}",
            headers=admin_hdr,
            json={"examples": ["Given: F=40 N, d=0.9 m. Calculation: 40 * 0.9 = 36 N m."]},
        )
        fix_res = client.post(f"/api/v1/admin/materials/{mat_id}/fix-issues", headers=admin_hdr)
        assert fix_res.status_code == 200
        fj = fix_res.json()
        assert fj["verification_status"] in {"warning", "pass"}
        assert "Textbook Note" in fj["notes"][0]["exam_qas"][0]["answer"]

        # 5. Editing raw extracted text invalidates verification -> "pending" and blocks publish
        edit_txt = client.patch(
            f"/api/v1/admin/materials/{mat_id}/extracted-text",
            headers=admin_hdr,
            json={"extracted_text": "[Page 1]\n1.1 Electrostatics updated text without regenerating notes yet."},
        )
        assert edit_txt.status_code == 200
        assert edit_txt.json()["verification_status"] == "pending"
        assert client.post(f"/api/v1/admin/materials/{mat_id}/publish-all", headers=admin_hdr).status_code == 400

        # Verify Again refreshes verification
        ver_again = client.post(f"/api/v1/admin/materials/{mat_id}/verify", headers=admin_hdr)
        assert ver_again.status_code == 200
        assert ver_again.json()["verification_status"] == "warning"
    finally:
        monkeypatch.setenv("GEMINI_API_KEY", "")
        get_settings.cache_clear()
        _cleanup()
