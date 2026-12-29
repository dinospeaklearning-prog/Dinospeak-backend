"""End-to-end automated tests for DinoSpeak Adv Upgrade Step 2: 100-Round Adventure World."""

from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import delete

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.main import app
from app.models.adventure import AdventureRound
from app.models.student import Student
from app.services.adventure_content import grade_band_for_class
from app.services.adventure_service import ensure_adventure_world_seeded

TEST_PHONES = ["9555000201", "9555000202", "9555000203"]


def _cleanup_test_entities() -> None:
    variants = [v for p in TEST_PHONES for v in (p, f"+91 {p}", f"+91{p}")]
    with SessionLocal() as db:
        db.execute(delete(Student).where(Student.phone_number.in_(variants)))
        # Clean up any custom test round > 100 or test edits on Round 21
        db.execute(delete(AdventureRound).where(AdventureRound.round_number > 100))
        rnd21 = db.query(AdventureRound).filter(AdventureRound.round_number == 21).first()
        if rnd21 is not None:
            rnd21.is_published = False
            rnd21.class_variants = {"1-4": [], "5-8": [], "9-12": []}
        db.commit()


def _register_and_token(
    client: TestClient,
    *,
    name: str,
    phone: str,
    class_level: int,
) -> tuple[int, dict[str, str]]:
    reg = client.post(
        "/api/v1/students/register",
        json={
            "full_name": name,
            "phone_number": phone,
            "class_level": class_level,
            "location": "Chennai",
            "passcode": "Dino1234",
        },
    )
    assert reg.status_code == 201, reg.text
    sid = int(reg.json()["id"])

    acc = client.post(
        "/api/v1/student/access",
        json={"phone_number": phone, "passcode": "Dino1234", "class_level": class_level},
    )
    assert acc.status_code == 200, acc.text
    token = acc.json()["access_token"]
    return sid, {"Authorization": f"Bearer {token}"}


def _correct_answers_for_round(round_number: int, class_level: int) -> list[dict[str, str]]:
    band = grade_band_for_class(class_level)
    with SessionLocal() as db:
        ensure_adventure_world_seeded(db)
        rnd = db.query(AdventureRound).filter(AdventureRound.round_number == round_number).one()
        items: list[dict[str, Any]] = rnd.class_variants.get(band) or rnd.class_variants.get("5-8") or []
        return [
            {
                "question_id": str(q["id"]),
                "answer": str(q.get("correct_answer") or q.get("target_sentence") or ""),
            }
            for q in items
        ]


def test_adventure_world_100_rounds_unlocking_replay_milestones_and_admin() -> None:
    _cleanup_test_entities()
    client = TestClient(app)
    settings = get_settings()

    try:
        # 1. Auth guards on student & admin Adventure World APIs
        assert client.get("/api/v1/student/adventure/map").status_code == 401
        assert client.get("/api/v1/student/adventure/badges").status_code == 401
        assert client.get("/api/v1/admin/adventure/rounds").status_code == 401

        # 2. Register Class 3, Class 7, Class 11 students
        _, hdr_c3 = _register_and_token(
            client, name="Adv Class3", phone=TEST_PHONES[0], class_level=3
        )
        _, hdr_c7 = _register_and_token(
            client, name="Adv Class7", phone=TEST_PHONES[1], class_level=7
        )
        _, hdr_c11 = _register_and_token(
            client, name="Adv Class11", phone=TEST_PHONES[2], class_level=11
        )

        # Student token must be blocked from admin adventure APIs
        assert client.get("/api/v1/admin/adventure/rounds", headers=hdr_c7).status_code == 403

        # 3. Map overview: 100 rounds, 10 worlds, 20 published, 80 unpublished
        map_res = client.get("/api/v1/student/adventure/map", headers=hdr_c7)
        assert map_res.status_code == 200, map_res.text
        m = map_res.json()
        assert m["total_rounds"] == 100
        assert m["published_rounds_count"] == 20
        assert len(m["worlds"]) == 10
        assert len(m["rounds"]) == 100
        assert m["current_round"] == 1
        assert m["highest_completed_round"] == 0
        assert m["rounds"][0]["status"] == "current"
        assert m["rounds"][1]["status"] == "locked"
        assert m["rounds"][20]["status"] == "unpublished"

        # 4. Class adaptation + zero answer leak in student round detail
        r1_c3 = client.get("/api/v1/student/adventure/rounds/1", headers=hdr_c3)
        r1_c7 = client.get("/api/v1/student/adventure/rounds/1", headers=hdr_c7)
        r1_c11 = client.get("/api/v1/student/adventure/rounds/1", headers=hdr_c11)
        assert r1_c3.status_code == 200
        assert r1_c7.status_code == 200
        assert r1_c11.status_code == 200
        assert r1_c3.json()["grade_band"] == "1-4"
        assert r1_c7.json()["grade_band"] == "5-8"
        assert r1_c11.json()["grade_band"] == "9-12"
        prompts = {
            r1_c3.json()["questions"][0]["prompt"],
            r1_c7.json()["questions"][0]["prompt"],
            r1_c11.json()["questions"][0]["prompt"],
        }
        assert len(prompts) == 3
        assert "correct_answer" not in r1_c7.json()["questions"][0]

        # 5. Anti-skip & unpublished enforcement
        assert client.get("/api/v1/student/adventure/rounds/2", headers=hdr_c7).status_code == 403
        assert client.get("/api/v1/student/adventure/rounds/21", headers=hdr_c7).status_code == 403

        # 6. Save & Resume progress checkpoint
        save_res = client.post(
            "/api/v1/student/adventure/rounds/1/save-progress",
            headers=hdr_c7,
            json={"current_index": 1, "answers": {"r1_m1": "wrong"}},
        )
        assert save_res.status_code == 200
        r1_resumed = client.get("/api/v1/student/adventure/rounds/1", headers=hdr_c7).json()
        assert r1_resumed["saved_progress"]["current_index"] == 1
        assert r1_resumed["saved_progress"]["answers"]["r1_m1"] == "wrong"

        # 7. Failing attempt must not unlock Round 2
        wrong_ans = [
            {"question_id": q["question_id"], "answer": "__invalid__"}
            for q in _correct_answers_for_round(1, 7)
        ]
        fail_sub = client.post(
            "/api/v1/student/adventure/rounds/1/submit",
            headers=hdr_c7,
            json={"answers": wrong_ans},
        )
        assert fail_sub.status_code == 200
        assert fail_sub.json()["passed"] is False
        assert client.get("/api/v1/student/adventure/rounds/2", headers=hdr_c7).status_code == 403

        # 8. Passing Round 1 unlocks Round 2, grants XP & Coins & FIRST_ADVENTURE badge
        r1_correct = _correct_answers_for_round(1, 7)
        pass_sub = client.post(
            "/api/v1/student/adventure/rounds/1/submit",
            headers=hdr_c7,
            json={"answers": r1_correct},
        )
        assert pass_sub.status_code == 200, pass_sub.text
        p1 = pass_sub.json()
        assert p1["passed"] is True
        assert p1["is_first_completion"] is True
        assert p1["xp_earned"] > 0
        assert p1["points_earned"] > 0
        assert p1["next_round_unlocked"] is True
        assert p1["next_round_number"] == 2
        xp_after_r1 = p1["total_xp"]
        coins_after_r1 = p1["coins_balance"]

        # Round 2 is now accessible
        assert client.get("/api/v1/student/adventure/rounds/2", headers=hdr_c7).status_code == 200

        # 9. Replaying Round 1 must NOT award duplicate XP/points (anti-farming)
        replay_sub = client.post(
            "/api/v1/student/adventure/rounds/1/submit",
            headers=hdr_c7,
            json={"answers": r1_correct},
        )
        assert replay_sub.status_code == 200
        rep = replay_sub.json()
        assert rep["is_replay"] is True
        assert rep["xp_earned"] == 0
        assert rep["points_earned"] == 0
        assert rep["total_xp"] == xp_after_r1
        assert rep["coins_balance"] == coins_after_r1

        # 10. Progress through Rounds 2–5 -> Round 5 milestone reward unlocked once
        for rn in range(2, 6):
            res = client.post(
                f"/api/v1/student/adventure/rounds/{rn}/submit",
                headers=hdr_c7,
                json={"answers": _correct_answers_for_round(rn, 7)},
            )
            assert res.status_code == 200, res.text
            assert res.json()["passed"] is True
            if rn == 5:
                ms5 = res.json()["milestone_unlocked"]
                assert ms5 is not None
                assert ms5["milestone_round"] == 5
                assert ms5["xp_awarded"] == 40
                assert ms5["points_awarded"] == 20

        # Complete Rounds 6–10 -> World 1 completion + FOREST_CHAMPION badge
        for rn in range(6, 11):
            res = client.post(
                f"/api/v1/student/adventure/rounds/{rn}/submit",
                headers=hdr_c7,
                json={"answers": _correct_answers_for_round(rn, 7)},
            )
            assert res.status_code == 200, res.text
            assert res.json()["passed"] is True
            if rn == 10:
                ms10 = res.json()["milestone_unlocked"]
                assert ms10 is not None
                assert ms10["milestone_round"] == 10
                assert ms10["is_major_world_reward"] is True

        # Check 15-badge showcase
        badges_res = client.get("/api/v1/student/adventure/badges", headers=hdr_c7)
        assert badges_res.status_code == 200
        badges_data = badges_res.json()
        assert badges_data["total_count"] == 15
        assert badges_data["unlocked_count"] >= 2
        badge_map = {b["code"]: b for b in badges_data["badges"]}
        assert badge_map["FIRST_ADVENTURE"]["unlocked"] is True
        assert badge_map["FOREST_CHAMPION"]["unlocked"] is True
        assert badge_map["ULTIMATE_DINO_LEGEND"]["unlocked"] is False

        # Complete Rounds 11–20 -> next round 21 is unpublished
        for rn in range(11, 21):
            res = client.post(
                f"/api/v1/student/adventure/rounds/{rn}/submit",
                headers=hdr_c7,
                json={"answers": _correct_answers_for_round(rn, 7)},
            )
            assert res.status_code == 200, res.text
            assert res.json()["passed"] is True
            if rn == 20:
                assert res.json()["next_round_published"] is False

        # 11. Admin Round Management + dynamic publishing of Round 21 + expansion to Round 101
        adm_login = client.post(
            "/api/v1/admin/login",
            json={"username": settings.ADMIN_USERNAME, "password": settings.ADMIN_PASSWORD},
        )
        assert adm_login.status_code == 200
        adm_hdr = {"Authorization": f"Bearer {adm_login.json()['access_token']}"}

        adm_list = client.get("/api/v1/admin/adventure/rounds", headers=adm_hdr)
        assert adm_list.status_code == 200
        assert len(adm_list.json()) == 100

        # Cannot publish empty Round 21
        empty_pub = client.post(
            "/api/v1/admin/adventure/rounds/21/publish",
            headers=adm_hdr,
            json={"is_published": True},
        )
        assert empty_pub.status_code == 400

        # Add question content to Round 21 and publish
        sample_q = [
            {
                "id": "r21_q1",
                "kind": "choice",
                "prompt": "Which crystal shines brightest inside Crystal Cave?",
                "hint": "Look for the adjective meaning very shiny.",
                "options": ["Radiant", "Quiet", "Heavy", "Slow"],
                "correct_answer": "Radiant",
                "explanation": "'Radiant' means shining brightly!",
                "visual_emoji": "💎",
            }
        ]
        patch_res = client.patch(
            "/api/v1/admin/adventure/rounds/21",
            headers=adm_hdr,
            json={"class_variants": {"1-4": sample_q, "5-8": sample_q, "9-12": sample_q}},
        )
        assert patch_res.status_code == 200

        pub_res = client.post(
            "/api/v1/admin/adventure/rounds/21/publish",
            headers=adm_hdr,
            json={"is_published": True},
        )
        assert pub_res.status_code == 200
        assert pub_res.json()["is_published"] is True

        # Eligible student who finished Round 20 now gets Round 21 automatically unlocked!
        r21_detail = client.get("/api/v1/student/adventure/rounds/21", headers=hdr_c7)
        assert r21_detail.status_code == 200
        assert r21_detail.json()["questions"][0]["id"] == "r21_q1"

        # Expandable architecture beyond Round 100
        r101_res = client.post(
            "/api/v1/admin/adventure/rounds",
            headers=adm_hdr,
            json={
                "round_number": 101,
                "title": "Dino Galaxy Bonus Round",
                "description": "Future bonus round beyond 100.",
                "activity_type": "Mixed English",
                "min_pass_score": 60,
                "xp_reward": 50,
                "points_reward": 25,
                "is_published": False,
                "class_variants": {"1-4": [], "5-8": [], "9-12": []},
            },
        )
        assert r101_res.status_code == 201
        assert r101_res.json()["round_number"] == 101
    finally:
        _cleanup_test_entities()


def test_adventure_map_scope_initial_and_fast_xp_parity() -> None:
    """Verify scope=initial fast boot payload and exact XP/Coins parity with full reward sync."""
    from app.services.games_service import (
        get_student_fast_adventure_totals,
        sync_student_rewards_and_progress,
    )

    _cleanup_test_entities()
    client = TestClient(app)
    try:
        sid, hdr = _register_and_token(
            client, name="Adv Fast Scope", phone=TEST_PHONES[0], class_level=6
        )

        # Complete Round 1 so the student has XP and coins to check parity
        ans_r1 = _correct_answers_for_round(1, 6)
        sub_r1 = client.post(
            "/api/v1/student/adventure/rounds/1/submit",
            headers=hdr,
            json={"answers": ans_r1, "time_spent_seconds": 12},
        )
        assert sub_r1.status_code == 200, sub_r1.text

        res_init = client.get("/api/v1/student/adventure/map?scope=initial", headers=hdr)
        assert res_init.status_code == 200, res_init.text
        body_init = res_init.json()
        assert len(body_init["worlds"]) == 10
        assert 1 <= len(body_init["rounds"]) <= 20
        assert all(1 <= int(r["world_number"]) <= 2 for r in body_init["rounds"])
        assert body_init["milestones"] == []
        assert body_init["badges"] == []

        res_full = client.get("/api/v1/student/adventure/map?scope=full", headers=hdr)
        assert res_full.status_code == 200, res_full.text
        body_full = res_full.json()
        assert len(body_full["worlds"]) == 10
        assert len(body_full["rounds"]) == 100
        assert len(body_full["milestones"]) > 0
        assert len(body_full["badges"]) > 0
        assert body_init["total_xp"] == body_full["total_xp"]
        assert body_init["coins_balance"] == body_full["coins_balance"]
        assert body_init["completed_rounds_count"] == body_full["completed_rounds_count"]

        with SessionLocal() as db:
            fast_stats = get_student_fast_adventure_totals(db, sid)
            summary, _, _ = sync_student_rewards_and_progress(db, sid, 6)
            assert fast_stats["total_xp"] == summary.total_xp
            assert fast_stats["coins_balance"] == summary.coins_balance
    finally:
        _cleanup_test_entities()
