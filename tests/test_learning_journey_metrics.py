from datetime import datetime, timezone

from fastapi.testclient import TestClient
from sqlalchemy import delete

from app.db.session import SessionLocal
from app.main import app
from app.models.student import Student
from app.services.games_service import CHALLENGES_BY_ID

TEST_PHONE = "9555000099"


def _cleanup_test_student() -> None:
    variants = [TEST_PHONE, f"+91 {TEST_PHONE}", f"+91{TEST_PHONE}"]
    with SessionLocal() as db:
        db.execute(delete(Student).where(Student.phone_number.in_(variants)))
        db.commit()


def test_learning_journey_genuine_metrics_accuracy_and_weekly_activity() -> None:
    _cleanup_test_student()
    client = TestClient(app)

    try:
        reg = client.post(
            "/api/v1/students/register",
            json={
                "full_name": "Journey Metrics Tester",
                "phone_number": TEST_PHONE,
                "class_level": 5,
                "location": "Chennai",
                "passcode": "Dino1234",
            },
        )
        assert reg.status_code == 201

        tok = client.post(
            "/api/v1/student/access",
            json={"phone_number": TEST_PHONE, "passcode": "Dino1234", "class_level": 5},
        ).json()["access_token"]
        hdr = {"Authorization": f"Bearer {tok}"}

        # 1. Fresh account: zero accuracy, zero assessed attempts, zero today goal, 7 real dates
        initial_hub = client.get("/api/v1/student/games/hub", headers=hdr)
        assert initial_hub.status_code == 200
        p0 = initial_hub.json()["progress"]
        assert p0["accuracy_percent"] == 0
        assert p0["assessed_count"] == 0
        assert p0["daily_goal_completed"] == 0
        assert p0["daily_goal_target"] == 5
        assert p0["streak_days"] == 0
        assert p0["lessons_completed"] <= p0["lessons_total"]
        assert len(p0["weekly_activity"]) == 7
        today_iso = datetime.now(timezone.utc).date().isoformat()
        assert p0["weekly_activity"][-1]["date"] == today_iso
        assert all(day["count"] == 0 for day in p0["weekly_activity"])

        # 2. Submit one 100% Word Scramble game and one partially correct Vocab Match game
        ws_def = CHALLENGES_BY_ID["ws-g4-6-quest"]
        ws_res = client.post(
            "/api/v1/student/games/word_scramble/submit",
            headers=hdr,
            json={
                "challenge_id": ws_def.id,
                "answers": [
                    {"item_id": item.id, "answer": item.answer.lower()}
                    for item in ws_def.scramble_items
                ],
            },
        )
        assert ws_res.status_code == 200
        ws_score = ws_res.json()["attempt"]["score_percent"]
        assert ws_score == 100

        vm_def = CHALLENGES_BY_ID["vm-g4-6-power"]
        half = max(1, len(vm_def.vocab_items) // 2)
        vm_res = client.post(
            "/api/v1/student/games/vocab_match/submit",
            headers=hdr,
            json={
                "challenge_id": vm_def.id,
                "answers": [
                    {
                        "item_id": item.id,
                        "answer": item.meaning if idx < half else "__wrong_meaning__",
                    }
                    for idx, item in enumerate(vm_def.vocab_items)
                ],
            },
        )
        assert vm_res.status_code == 200
        vm_score = vm_res.json()["attempt"]["score_percent"]
        expected_avg = round((ws_score + vm_score) / 2)

        # 3. Verify updated genuine metrics and non-fabricated weekly series
        after_hub = client.get("/api/v1/student/games/hub", headers=hdr)
        assert after_hub.status_code == 200
        p1 = after_hub.json()["progress"]
        assert p1["assessed_count"] == 2
        assert p1["accuracy_percent"] == expected_avg
        assert p1["daily_goal_completed"] == 2
        assert p1["streak_days"] >= 1
        assert p1["weekly_activity"][-1]["date"] == today_iso
        assert p1["weekly_activity"][-1]["count"] == 2
        assert all(day["count"] == 0 for day in p1["weekly_activity"][:-1])

        # 4. Module overview endpoint returns positive published rounds and valid progress bounds
        ov_res = client.get("/api/v1/student/modules/overview", headers=hdr)
        assert ov_res.status_code == 200
        ov = ov_res.json()
        assert ov["total_published_rounds"] > 0
        assert 0 <= ov["total_completed_rounds"] <= ov["total_published_rounds"]
    finally:
        _cleanup_test_student()
