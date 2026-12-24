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

    stories_res = client.get("/api/v1/student/fun-zone/stories?language=en", headers=hdr_a)
    assert stories_res.status_code == 200
    stories = stories_res.json()
    assert len(stories) >= 10
    first_id = stories[0]["id"]

    detail = client.get(f"/api/v1/student/fun-zone/stories/{first_id}", headers=hdr_a)
    assert detail.status_code == 200
    story_meta = detail.json()["story"]
    assert story_meta["youtube_video_id"]
    assert story_meta["thumbnail_url"] and "i.ytimg.com" in story_meta["thumbnail_url"]
    assert story_meta["language_mode"] == "en"
    assert len(detail.json()["quiz_questions"]) >= 5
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
    assert len(rh_res.json()["rhymes"]) >= 10
    rh0 = rh_res.json()["rhymes"][0]
    assert rh0["youtube_video_id"]
    assert rh0["language"] == "ta"
    assert rh0["thumbnail_url"] and "i.ytimg.com" in rh0["thumbnail_url"]

    wav_resp = client.get("/api/v1/student/fun-zone/media/melody/rhyme_abc_song.wav")
    assert wav_resp.status_code == 200
    assert wav_resp.content[:4] == b"RIFF"

    # Admin Fun Zone endpoints strictly block student tokens
    blk = client.get("/api/v1/admin/fun-zone/stories", headers=hdr_a)
    assert blk.status_code in (401, 403)
    blk_prog = client.get("/api/v1/admin/fun-zone/progress-summary", headers=hdr_a)
    assert blk_prog.status_code in (401, 403)


def test_drawing_round_progression_scoring_and_admin_summary() -> None:
    from app.core.config import get_settings

    client = TestClient(app)
    st_a = _register_test_student(client, cls=4)
    hdr_a = {"Authorization": f"Bearer {st_a['access_token']}"}
    student_id = st_a["id"]

    # Initially Round 1 is unlocked and Round 2 is locked
    cat1 = client.get("/api/v1/student/fun-zone/drawing/catalog", headers=hdr_a)
    assert cat1.status_code == 200
    tpls = cat1.json()["templates"]
    assert len(tpls) >= 30
    assert tpls[0]["round_number"] == 1 and tpls[0]["unlocked"] is True and tpls[0]["completed"] is False
    assert tpls[1]["round_number"] == 2 and tpls[1]["unlocked"] is False
    r1_code = tpls[0]["code"]
    r2_code = tpls[1]["code"]

    # Blank / sparse canvas rejected with 0 XP/Coins
    blank_res = client.post(
        f"/api/v1/student/fun-zone/drawing/rounds/{r1_code}/complete",
        headers=hdr_a,
        json={
            "canvas_data": "data:image/jpeg;base64,/9j/4AAQ",
            "thumbnail_url": "data:image/jpeg;base64,/9j/4AAQ",
            "score": 90,
            "interior_coverage_pct": 5.0,
            "outside_spill_ratio": 0.0,
            "distinct_colors_count": 1,
            "colored_pixels_count": 40,
        },
    )
    assert blank_res.status_code == 200
    assert blank_res.json()["accepted"] is False
    assert blank_res.json()["reward"]["xp_earned"] == 0
    assert blank_res.json()["reward"]["coins_earned"] == 0

    # Excess outside scribbling rejected
    messy_res = client.post(
        f"/api/v1/student/fun-zone/drawing/rounds/{r1_code}/complete",
        headers=hdr_a,
        json={
            "canvas_data": "data:image/jpeg;base64,/9j/4AAQ",
            "thumbnail_url": "data:image/jpeg;base64,/9j/4AAQ",
            "score": 80,
            "interior_coverage_pct": 55.0,
            "outside_spill_ratio": 0.78,
            "distinct_colors_count": 3,
            "colored_pixels_count": 18000,
        },
    )
    assert messy_res.status_code == 200
    assert messy_res.json()["accepted"] is False

    # Valid neat colouring saves artwork, awards once-only XP/Coins, and unlocks Round 2
    ok1 = client.post(
        f"/api/v1/student/fun-zone/drawing/rounds/{r1_code}/complete",
        headers=hdr_a,
        json={
            "canvas_data": "data:image/jpeg;base64,/9j/4AAQSkZJRgABAQAAAQABAAD",
            "thumbnail_url": "data:image/jpeg;base64,/9j/4AAQSkZJRgABAQAAAQABAAD",
            "score": 92,
            "interior_coverage_pct": 78.0,
            "outside_spill_ratio": 0.04,
            "distinct_colors_count": 4,
            "colored_pixels_count": 42000,
        },
    )
    assert ok1.status_code == 200
    body1 = ok1.json()
    assert body1["accepted"] is True
    assert body1["completed"] is True
    assert body1["score"] == 92
    assert body1["next_round_code"] == r2_code
    assert body1["artwork"] is not None
    assert body1["reward"]["xp_earned"] > 0
    assert body1["reward"]["coins_earned"] > 0

    # Repeat attempt on Round 1 updates score cleanly without duplicate reward
    ok2 = client.post(
        f"/api/v1/student/fun-zone/drawing/rounds/{r1_code}/complete",
        headers=hdr_a,
        json={
            "canvas_data": "data:image/jpeg;base64,/9j/4AAQSkZJRgABAQAAAQABAAD",
            "thumbnail_url": "data:image/jpeg;base64,/9j/4AAQSkZJRgABAQAAAQABAAD",
            "score": 96,
            "interior_coverage_pct": 85.0,
            "outside_spill_ratio": 0.02,
            "distinct_colors_count": 5,
            "colored_pixels_count": 46000,
        },
    )
    assert ok2.status_code == 200
    assert ok2.json()["accepted"] is True
    assert ok2.json()["best_score"] == 96
    assert ok2.json()["reward"]["xp_earned"] == 0
    assert ok2.json()["reward"]["coins_earned"] == 0

    # Catalog confirms Round 1 completed & Round 2 unlocked
    cat2 = client.get("/api/v1/student/fun-zone/drawing/catalog", headers=hdr_a)
    tpls2 = cat2.json()["templates"]
    assert tpls2[0]["completed"] is True and tpls2[0]["best_score"] == 96
    assert tpls2[1]["unlocked"] is True

    # Language-scoped overview separates EN vs TA counts
    ov_en = client.get("/api/v1/student/fun-zone/overview?language=en", headers=hdr_a)
    ov_ta = client.get("/api/v1/student/fun-zone/overview?language=ta", headers=hdr_a)
    assert ov_en.status_code == 200 and ov_ta.status_code == 200
    assert ov_en.json()["drawing_completed_count"] == 1
    assert ov_en.json()["stories_total_count"] >= 10
    assert ov_ta.json()["stories_total_count"] >= 10

    # Admin Fun Zone progress summary exposes drawing rounds & average score
    settings = get_settings()
    adm_login = client.post(
        "/api/v1/admin/login",
        json={"username": settings.ADMIN_USERNAME, "password": settings.ADMIN_PASSWORD},
    )
    assert adm_login.status_code == 200
    adm_hdr = {"Authorization": f"Bearer {adm_login.json()['access_token']}"}
    summary = client.get("/api/v1/admin/fun-zone/progress-summary", headers=adm_hdr)
    assert summary.status_code == 200
    rows = [r for r in summary.json() if r["student_id"] == student_id]
    assert len(rows) == 1
    assert rows[0]["drawing_completed"] == 1
    assert rows[0]["drawing_avg_score"] == 96


def test_tamil_tracing_vectors_and_scribble_rejection() -> None:
    client = TestClient(app)
    st_a = _register_test_student(client, cls=2)
    hdr_a = {"Authorization": f"Bearer {st_a['access_token']}"}

    ta_cat = client.get("/api/v1/student/fun-zone/tracing/catalog?category=tamil", headers=hdr_a)
    assert ta_cat.status_code == 200
    items = ta_cat.json()["items"]
    assert len(items) == 18
    for item in items:
        guides = item["stroke_guides_json"]
        assert guides.get("use_glyph_mask") is False
        assert len(guides.get("strokes", [])) >= 1

    # Random scribble (high off_path_ratio / low accuracy) rejected cleanly
    bad_trace = client.post(
        "/api/v1/student/fun-zone/tracing/complete",
        headers=hdr_a,
        json={
            "item_code": items[0]["code"],
            "coverage_percent": 82,
            "points_drawn": 95,
            "accuracy_percent": 22,
            "off_path_ratio": 0.78,
        },
    )
    assert bad_trace.status_code == 200
    assert bad_trace.json()["accepted"] is False
    assert bad_trace.json()["reward"]["xp_earned"] == 0
