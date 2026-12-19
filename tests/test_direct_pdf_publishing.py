"""End-to-end automated tests for Direct PDF Upload & Publishing (Zero Gemini, strict class auth)."""

from __future__ import annotations

import uuid

from fastapi.testclient import TestClient
import pymupdf as fitz
import pytest

from app.main import app


def _make_sample_pdf_bytes(num_pages: int = 2, label_prefix: str = "DinoDirectPage") -> bytes:
    doc = fitz.open()
    for idx in range(1, num_pages + 1):
        page = doc.new_page(width=595, height=842)
        page.insert_text((72, 100), f"{label_prefix} {idx} of {num_pages}", fontsize=20)
        page.insert_text((72, 150), "Lossless direct PDF study material verification.", fontsize=12)
    raw = doc.tobytes()
    doc.close()
    return raw


def _admin_login(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/v1/admin/login",
        json={"username": "pytest_admin", "password": "PytestOnly@Admin99"},
    )
    assert res.status_code == 200, res.text
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _register_student(
    client: TestClient,
    *,
    class_level: int,
    name: str,
) -> tuple[int, dict[str, str]]:
    unique_tag = uuid.uuid4().hex[:8]
    digits = "".join(str((ord(c) % 9) + 1) for c in unique_tag)[:8]
    phone = f"98{digits}"
    email = f"direct_test_{unique_tag}@example.com"
    res = client.post(
        "/api/v1/students/register",
        json={
            "full_name": name,
            "email": email,
            "phone_number": phone,
            "class_level": class_level,
            "location": "Chennai",
            "password": "StudentPass@123",
            "confirm_password": "StudentPass@123",
        },
    )
    assert res.status_code in (200, 201), res.text
    data = res.json()
    return int(data["id"]), {"Authorization": f"Bearer {data['access_token']}"}


def test_direct_pdf_full_lifecycle_security_and_isolation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def _forbid_gemini(*_args, **_kwargs):
        raise AssertionError("Gemini API must NEVER be invoked during Direct PDF workflow!")

    monkeypatch.setattr(
        "app.services.gemini_client.call_gemini_generate_content",
        _forbid_gemini,
        raising=False,
    )

    with TestClient(app) as client:
        admin_headers = _admin_login(client)
        _, class7_headers = _register_student(
            client, class_level=7, name="Class Seven Tester"
        )
        _, class9_headers = _register_student(
            client, class_level=9, name="Class Nine Tester"
        )

        # 1. Seed Subject & Chapter for Class 7
        subj_res = client.post(
            "/api/v1/admin/subjects",
            headers=admin_headers,
            json={
                "class_level": 7,
                "education_board": "CBSE",
                "name": f"DirectSci_{uuid.uuid4().hex[:5]}",
            },
        )
        assert subj_res.status_code in (200, 201), subj_res.text
        subject_id = int(subj_res.json()["id"])

        chap_res = client.post(
            "/api/v1/admin/chapters",
            headers=admin_headers,
            json={"subject_id": subject_id, "chapter_number": 1, "title": "Nutrition in Plants"},
        )
        assert chap_res.status_code in (200, 201), chap_res.text
        chapter_id = int(chap_res.json()["id"])

        # 2. Student cannot hit admin direct-pdf endpoints
        forbidden_upload = client.get("/api/v1/admin/direct-pdfs", headers=class7_headers)
        assert forbidden_upload.status_code == 403

        # 3. Invalid non-PDF & corrupted PDF rejection
        bad_ext = client.post(
            "/api/v1/admin/direct-pdfs/upload",
            headers=admin_headers,
            data={
                "class_level": "7",
                "education_board": "CBSE",
                "subject_id": str(subject_id),
                "chapter_id": str(chapter_id),
                "title": "Invalid File",
                "language": "english",
                "publish_immediately": "false",
            },
            files={"file": ("notes.txt", b"not a pdf", "text/plain")},
        )
        assert bad_ext.status_code == 400

        bad_pdf = client.post(
            "/api/v1/admin/direct-pdfs/upload",
            headers=admin_headers,
            data={
                "class_level": "7",
                "education_board": "CBSE",
                "subject_id": str(subject_id),
                "chapter_id": str(chapter_id),
                "title": "Corrupt PDF",
                "language": "english",
                "publish_immediately": "false",
            },
            files={"file": ("broken.pdf", b"%PDF-1.4 broken binary garbage", "application/pdf")},
        )
        assert bad_pdf.status_code == 400

        # 4. Also create an AI StudyMaterial on the same chapter to verify strict isolation
        original_ai_bytes = _make_sample_pdf_bytes(1, "AIOriginal")
        ai_mat_res = client.post(
            "/api/v1/admin/materials/upload",
            headers=admin_headers,
            data={
                "class_level": "7",
                "subject_id": str(subject_id),
                "chapter_id": str(chapter_id),
                "title": "AI Reference Chapter",
                "education_board": "CBSE",
                "language": "english",
                "auto_generate": "false",
            },
            files={"file": ("ai_source.pdf", original_ai_bytes, "application/pdf")},
        )
        assert ai_mat_res.status_code in (200, 201), ai_mat_res.text
        ai_material_id = int(ai_mat_res.json()["id"])

        # 5. Upload Direct PDF as Draft (2 pages, exact byte fidelity check)
        direct_v1_bytes = _make_sample_pdf_bytes(2, "DirectLessonV1")
        up_res = client.post(
            "/api/v1/admin/direct-pdfs/upload",
            headers=admin_headers,
            data={
                "class_level": "7",
                "education_board": "CBSE",
                "subject_id": str(subject_id),
                "chapter_id": str(chapter_id),
                "title": "Plants Complete Handout",
                "language": "bilingual",
                "description": "Direct teacher handout with zero AI changes.",
                "publish_immediately": "false",
            },
            files={"file": ("plants_v1.pdf", direct_v1_bytes, "application/pdf")},
        )
        assert up_res.status_code == 201, up_res.text
        direct_item = up_res.json()
        direct_id = int(direct_item["id"])
        assert direct_item["status"] == "draft"
        assert direct_item["is_published"] is False
        assert direct_item["page_count"] == 2
        assert direct_item["language"] == "bilingual"

        # Byte-for-byte fidelity check on admin raw PDF endpoint
        raw_res = client.get(f"/api/v1/admin/direct-pdfs/{direct_id}/pdf", headers=admin_headers)
        assert raw_res.status_code == 200
        assert raw_res.content == direct_v1_bytes

        # Admin multi-page preview check
        adm_info = client.get(
            f"/api/v1/admin/direct-pdfs/{direct_id}/viewer-info", headers=admin_headers
        )
        assert adm_info.status_code == 200
        assert adm_info.json()["page_count"] == 2
        adm_p2 = client.get(
            f"/api/v1/admin/direct-pdfs/{direct_id}/viewer-page/2", headers=admin_headers
        )
        assert adm_p2.status_code == 200
        assert adm_p2.headers["content-type"].startswith("image/png")

        # 6. Draft Direct PDF MUST be hidden from Class 7 students
        feed_draft = client.get("/api/v1/student/notes", headers=class7_headers)
        assert feed_draft.status_code == 200
        assert not any(
            m["id"] == direct_id and m.get("material_type") == "direct_pdf"
            for m in feed_draft.json()["materials"]
        )
        draft_viewer_attempt = client.get(
            f"/api/v1/student/notes/direct-pdf/{direct_id}/viewer-info",
            headers=class7_headers,
        )
        assert draft_viewer_attempt.status_code == 404

        # 7. Publish Direct PDF -> visible ONLY to Class 7, blocked for Class 9
        pub_res = client.post(
            f"/api/v1/admin/direct-pdfs/{direct_id}/publish",
            headers=admin_headers,
            json={"publish": True},
        )
        assert pub_res.status_code == 200
        assert pub_res.json()["is_published"] is True
        assert pub_res.json()["status"] == "published"

        feed_c7 = client.get("/api/v1/student/notes", headers=class7_headers)
        assert feed_c7.status_code == 200
        c7_data = feed_c7.json()
        assert any(
            m["id"] == direct_id
            and m.get("material_type") == "direct_pdf"
            and m["smart_notes_page_count"] == 2
            for m in c7_data["materials"]
        )
        assert any(s["id"] == subject_id for s in c7_data["subjects"])

        # Eligible student viewer works across all pages
        st_info = client.get(
            f"/api/v1/student/notes/direct-pdf/{direct_id}/viewer-info",
            headers=class7_headers,
        )
        assert st_info.status_code == 200
        assert st_info.json()["page_count"] == 2
        for page_num in (1, 2):
            pg = client.get(
                f"/api/v1/student/notes/direct-pdf/{direct_id}/viewer-page/{page_num}",
                headers=class7_headers,
            )
            assert pg.status_code == 200
            assert pg.headers["content-type"].startswith("image/png")

        # Class 9 student is strictly blocked
        feed_c9 = client.get("/api/v1/student/notes", headers=class9_headers)
        assert feed_c9.status_code == 200
        assert not any(
            m["id"] == direct_id and m.get("material_type") == "direct_pdf"
            for m in feed_c9.json()["materials"]
        )
        c9_viewer = client.get(
            f"/api/v1/student/notes/direct-pdf/{direct_id}/viewer-info",
            headers=class9_headers,
        )
        assert c9_viewer.status_code == 403
        c9_page = client.get(
            f"/api/v1/student/notes/direct-pdf/{direct_id}/viewer-page/1",
            headers=class9_headers,
        )
        assert c9_page.status_code == 403

        # Existing AI original-pdf block remains intact
        ai_orig_block = client.get(
            f"/api/v1/student/notes/material/{ai_material_id}/original-pdf",
            headers=class7_headers,
        )
        assert ai_orig_block.status_code == 403

        # 8. Edit metadata + Replace PDF cleanly
        edit_res = client.patch(
            f"/api/v1/admin/direct-pdfs/{direct_id}",
            headers=admin_headers,
            json={"title": "Plants Updated Edition", "language": "english"},
        )
        assert edit_res.status_code == 200
        assert edit_res.json()["title"] == "Plants Updated Edition"

        direct_v2_bytes = _make_sample_pdf_bytes(3, "DirectLessonV2")
        rep_res = client.post(
            f"/api/v1/admin/direct-pdfs/{direct_id}/replace-file",
            headers=admin_headers,
            files={"file": ("plants_v2.pdf", direct_v2_bytes, "application/pdf")},
        )
        assert rep_res.status_code == 200
        assert rep_res.json()["page_count"] == 3
        assert rep_res.json()["is_published"] is True

        raw_v2 = client.get(f"/api/v1/admin/direct-pdfs/{direct_id}/pdf", headers=admin_headers)
        assert raw_v2.status_code == 200
        assert raw_v2.content == direct_v2_bytes

        st_v2_info = client.get(
            f"/api/v1/student/notes/direct-pdf/{direct_id}/viewer-info",
            headers=class7_headers,
        )
        assert st_v2_info.status_code == 200
        assert st_v2_info.json()["page_count"] == 3
        assert st_v2_info.json()["title"] == "Plants Updated Edition"

        # 9. Unpublish -> hidden from Class 7 students again
        unpub_res = client.post(
            f"/api/v1/admin/direct-pdfs/{direct_id}/publish",
            headers=admin_headers,
            json={"publish": False},
        )
        assert unpub_res.status_code == 200
        assert unpub_res.json()["is_published"] is False
        assert unpub_res.json()["status"] == "unpublished"

        feed_after_unpub = client.get("/api/v1/student/notes", headers=class7_headers)
        assert not any(
            m["id"] == direct_id and m.get("material_type") == "direct_pdf"
            for m in feed_after_unpub.json()["materials"]
        )

        # 10. Delete Direct PDF -> AI StudyMaterial remains 100% intact
        del_res = client.delete(f"/api/v1/admin/direct-pdfs/{direct_id}", headers=admin_headers)
        assert del_res.status_code == 200

        ai_mats_list = client.get(
            f"/api/v1/admin/materials?subject_id={subject_id}&chapter_id={chapter_id}",
            headers=admin_headers,
        )
        assert ai_mats_list.status_code == 200
        assert any(m["id"] == ai_material_id for m in ai_mats_list.json())
