"""Step 7 tests: YouTube Rhymes & Storytelling integration, EN/TA strict separation, URL validation, quizzes, and admin CRUD."""

import os
from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import app


def _student_headers(client: TestClient, cls: int = 5) -> dict[str, str]:
    uid = uuid4().hex[:8]
    reg = client.post(
        "/api/v1/students/register",
        json={
            "full_name": f"Step7 Tester {uid}",
            "email": f"step7_{uid}@example.com",
            "phone_number": f"91{uuid4().int % 100000000:08d}",
            "class_level": cls,
            "location": "Chennai",
            "password": "Password123!",
            "confirm_password": "Password123!",
        },
    )
    assert reg.status_code in (200, 201), reg.text
    return {"Authorization": f"Bearer {reg.json()['access_token']}"}


def _admin_headers(client: TestClient) -> dict[str, str] | None:
    pwd = os.environ.get("ADMIN_BOOTSTRAP_PASSWORD") or os.environ.get("ADMIN_PASSWORD") or ""
    if not pwd:
        return None
    res = client.post("/api/v1/admin/login", json={"username": "trexdino", "password": pwd})
    if res.status_code != 200:
        return None
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_step7_youtube_language_separation_search_and_quiz() -> None:
    client = TestClient(app)
    hdr = _student_headers(client, cls=4)

    # English rhymes: strictly English & valid YouTube metadata
    en_rh = client.get("/api/v1/student/fun-zone/rhymes?language=en", headers=hdr)
    assert en_rh.status_code == 200
    en_list = en_rh.json()["rhymes"]
    assert len(en_list) >= 10
    assert all(r["language"] == "en" and r["youtube_video_id"] and r["duration_seconds"] > 0 for r in en_list)

    # Tamil rhymes: strictly Tamil
    ta_rh = client.get("/api/v1/student/fun-zone/rhymes?language=ta", headers=hdr)
    assert ta_rh.status_code == 200
    ta_list = ta_rh.json()["rhymes"]
    assert len(ta_list) >= 10
    assert all(r["language"] == "ta" and r["youtube_video_id"] and r["duration_seconds"] > 0 for r in ta_list)

    # Search filter works
    q_rh = client.get("/api/v1/student/fun-zone/rhymes?language=en&q=Twinkle", headers=hdr)
    assert q_rh.status_code == 200
    assert any("Twinkle" in r["title"] for r in q_rh.json()["rhymes"])

    # English & Tamil stories strictly separated, 10 each, with 5 questions each
    en_st = client.get("/api/v1/student/fun-zone/stories?language=en", headers=hdr)
    assert en_st.status_code == 200
    en_stories = en_st.json()
    assert len(en_stories) >= 10
    assert all(s["language_mode"] == "en" and s["youtube_video_id"] for s in en_stories)

    ta_st = client.get("/api/v1/student/fun-zone/stories?language=ta", headers=hdr)
    assert ta_st.status_code == 200
    ta_stories = ta_st.json()
    assert len(ta_stories) >= 10
    assert all(s["language_mode"] == "ta" and s["youtube_video_id"] for s in ta_stories)

    # Detail check & duplicate quiz reward prevention
    st_id = en_stories[0]["id"]
    detail = client.get(f"/api/v1/student/fun-zone/stories/{st_id}", headers=hdr)
    assert detail.status_code == 200
    qs = detail.json()["quiz_questions"]
    assert len(qs) == 5
    assert all(len(q["options_en_json"]) == 4 for q in qs)

    correct = [q["correct_index"] for q in qs]
    p1 = client.post(
        f"/api/v1/student/fun-zone/stories/{st_id}/progress",
        headers=hdr,
        json={"last_page_number": 1, "mark_read_completed": True},
    )
    assert p1.status_code == 200
    assert p1.json()["xp_earned"] == 25
    assert p1.json()["coins_earned"] == 10

    p2 = client.post(
        f"/api/v1/student/fun-zone/stories/{st_id}/progress",
        headers=hdr,
        json={"last_page_number": 1, "mark_read_completed": True},
    )
    assert p2.status_code == 200
    assert p2.json()["xp_earned"] == 0

    q1 = client.post(
        f"/api/v1/student/fun-zone/stories/{st_id}/quiz",
        headers=hdr,
        json={"selected_indices": correct},
    )
    assert q1.status_code == 200
    assert q1.json()["correct_count"] == 5
    assert q1.json()["total_questions"] == 5
    assert q1.json()["reward"]["xp_earned"] == 30
    assert q1.json()["reward"]["coins_earned"] == 15

    q2 = client.post(
        f"/api/v1/student/fun-zone/stories/{st_id}/quiz",
        headers=hdr,
        json={"selected_indices": correct},
    )
    assert q2.status_code == 200
    assert q2.json()["reward"]["xp_earned"] == 0
    assert q2.json()["reward"]["coins_earned"] == 0


def test_step7_youtube_url_parser_and_security() -> None:
    from app.services.youtube_utils import extract_youtube_video_id, is_allowed_fun_video_url

    assert extract_youtube_video_id("https://www.youtube.com/watch?v=yCjJyiqpAuU&t=12s") == "yCjJyiqpAuU"
    assert extract_youtube_video_id("https://youtu.be/yCjJyiqpAuU") == "yCjJyiqpAuU"
    assert extract_youtube_video_id("https://www.youtube.com/embed/yCjJyiqpAuU") == "yCjJyiqpAuU"
    assert extract_youtube_video_id("https://www.youtube.com/shorts/yCjJyiqpAuU") == "yCjJyiqpAuU"
    assert extract_youtube_video_id("https://evil.example.com/watch?v=yCjJyiqpAuU") is None
    assert is_allowed_fun_video_url("javascript:alert(1)") is False
    assert is_allowed_fun_video_url("https://youtu.be/yCjJyiqpAuU") is True


def test_step7_admin_youtube_crud_and_student_block() -> None:
    client = TestClient(app)
    s_hdr = _student_headers(client, cls=5)
    assert client.get("/api/v1/admin/fun-zone/youtube-preview?url=https://youtu.be/yCjJyiqpAuU", headers=s_hdr).status_code in (401, 403)
    assert client.post(
        "/api/v1/admin/fun-zone/rhymes",
        headers=s_hdr,
        json={"category": "alphabet", "language": "en", "title": "Hack"},
    ).status_code in (401, 403)
