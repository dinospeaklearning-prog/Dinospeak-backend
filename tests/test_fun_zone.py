"""Functional & security tests for Dino Fun Zone backend APIs."""

import uuid

from fastapi.testclient import TestClient

from app.main import app


def _register_test_student(client: TestClient, cls: int = 3) -> dict:
    tag = uuid.uuid4().hex[:8]
    digits = str(abs(hash(tag)) % 90_000_000 + 10_000_000)
    res = client.post(
        "/api/v1/students/register",
        json={
            "full_name": f"Fun Student {tag}",
            "email": f"fun.{tag}@dinospeak.in",
            "phone_number": f"98{digits}",
            "class_level": cls,
            "location": "Chennai",
            "password": "FunZonePass@2026!",
            "confirm_password": "FunZonePass@2026!",
        },
    )
    assert res.status_code == 201, res.text
    return res.json()


def test_fun_zone_overview_and_seed_catalog() -> None:
    client = TestClient(app)
    st_a = _register_test_student(client, cls=2)
    hdr_a = {"Authorization": f"Bearer {st_a['access_token']}"}

    ov = client.get("/api/v1/student/fun-zone/overview", headers=hdr_a)
    assert ov.status_code == 200
    body = ov.json()
    assert body["drawing_templates_count"] >= 30
    assert body["drawing_lessons_count"] >= 10
    assert body["tracing_total_count"] >= 195
    assert body["stories_total_count"] >= 20
    assert body["rhymes_total_count"] >= 20


def test_drawing_artwork_privacy_and_gallery_persistence() -> None:
    client = TestClient(app)
    st_a = _register_test_student(client, cls=3)
    st_b = _register_test_student(client, cls=4)
    hdr_a = {"Authorization": f"Bearer {st_a['access_token']}"}
    hdr_b = {"Authorization": f"Bearer {st_b['access_token']}"}

    save_res = client.post(
        "/api/v1/student/fun-zone/drawing/artworks",
        headers=hdr_a,
        json={
            "title": "A Happy Green Dino",
            "mode": "free",
            "canvas_data": "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAAB",
            "thumbnail_url": "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAAB",
        },
    )
    assert save_res.status_code == 200
    art_id = save_res.json()["artwork"]["id"]
    assert save_res.json()["reward"]["xp_earned"] == 15

    # Student B must NOT see or delete Student A's private artwork
    cat_b = client.get("/api/v1/student/fun-zone/drawing/catalog", headers=hdr_b)
    assert cat_b.status_code == 200
    assert all(a["id"] != art_id for a in cat_b.json()["artworks"])

    del_b = client.delete(f"/api/v1/student/fun-zone/drawing/artworks/{art_id}", headers=hdr_b)
    assert del_b.status_code == 404

    del_a = client.delete(f"/api/v1/student/fun-zone/drawing/artworks/{art_id}", headers=hdr_a)
    assert del_a.status_code == 204


def test_tracing_validation_and_duplicate_reward_prevention() -> None:
    client = TestClient(app)
    st_a = _register_test_student(client, cls=1)
    hdr_a = {"Authorization": f"Bearer {st_a['access_token']}"}

    # Fake low-coverage attempt must be rejected cleanly
    low = client.post(
        "/api/v1/student/fun-zone/tracing/complete",
        headers=hdr_a,
        json={"item_code": "trace_upper_a", "coverage_percent": 15, "points_drawn": 3},
    )
    assert low.status_code == 200
    assert low.json()["accepted"] is False
    assert low.json()["reward"]["xp_earned"] == 0

    # Real trace earns XP once; repeat earns 0 extra XP
    ok1 = client.post(
        "/api/v1/student/fun-zone/tracing/complete",
        headers=hdr_a,
        json={"item_code": "trace_upper_a", "coverage_percent": 76, "points_drawn": 42},
    )
    assert ok1.status_code == 200
    assert ok1.json()["accepted"] is True
    assert ok1.json()["reward"]["xp_earned"] == 15

    ok2 = client.post(
        "/api/v1/student/fun-zone/tracing/complete",
        headers=hdr_a,
        json={"item_code": "trace_upper_a", "coverage_percent": 90, "points_drawn": 55},
    )
    assert ok2.status_code == 200
    assert ok2.json()["reward"]["xp_earned"] == 0


def test_stories_quiz_rhymes_melody_and_admin_auth() -> None:
    client = TestClient(app)
    st_a = _register_test_student(client, cls=5)
    hdr_a = {"Authorization": f"Bearer {st_a['access_token']}"}

    stories_res = client.get("/api/v1/student/fun-zone/stories", headers=hdr_a)
    assert stories_res.status_code == 200
    stories = stories_res.json()
    assert len(stories) >= 20
    first_id = stories[0]["id"]

    detail = client.get(f"/api/v1/student/fun-zone/stories/{first_id}", headers=hdr_a)
    assert detail.status_code == 200
    assert len(detail.json()["pages"]) >= 4
    story_meta = detail.json()["story"]
    assert story_meta["video_url"] and "story_cartoon" in story_meta["video_url"]
    assert story_meta["subtitles_vtt"] and "WEBVTT" in story_meta["subtitles_vtt"]
    story_range = client.get(f"/api/v1{story_meta['video_url']}", headers={"Range": "bytes=0-1023"})
    assert story_range.status_code == 206
    assert len(story_range.content) == 1024
    assert b"ftyp" in story_range.content[:32]
    correct_indices = [q["correct_index"] for q in detail.json()["quiz_questions"]]

    qres = client.post(
        f"/api/v1/student/fun-zone/stories/{first_id}/quiz",
        headers=hdr_a,
        json={"selected_indices": correct_indices},
    )
    assert qres.status_code == 200
    assert qres.json()["passed"] is True
    assert qres.json()["reward"]["xp_earned"] == 30

    rh_res = client.get("/api/v1/student/fun-zone/rhymes?language=ta", headers=hdr_a)
    assert rh_res.status_code == 200
    assert len(rh_res.json()["rhymes"]) >= 6
    rh0 = rh_res.json()["rhymes"][0]
    assert rh0["has_vocal_track"] is False
    assert rh0["video_url"] and "rhyme_cartoon" in rh0["video_url"]
    rhyme_range = client.get(f"/api/v1{rh0['video_url']}", headers={"Range": "bytes=0-1023"})
    assert rhyme_range.status_code == 206
    assert b"ftyp" in rhyme_range.content[:32]
    wav_url = rh0["audio_url"]
    wav_resp = client.get(f"/api/v1{wav_url}")
    assert wav_resp.status_code == 200
    assert wav_resp.content[:4] == b"RIFF"

    # Admin Fun Zone endpoints strictly block student tokens
    blk = client.get("/api/v1/admin/fun-zone/stories", headers=hdr_a)
    assert blk.status_code in (401, 403)
