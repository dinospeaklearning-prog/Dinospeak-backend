from fastapi.testclient import TestClient
from sqlalchemy import delete

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.main import app
from app.models.student import Student
from app.services.games_service import CHALLENGES_BY_ID

TEST_PHONE = "9555000006"


def _cleanup_test_student() -> None:
    variants = [TEST_PHONE, f"+91 {TEST_PHONE}", f"+91{TEST_PHONE}"]
    with SessionLocal() as db:
        db.execute(delete(Student).where(Student.phone_number.in_(variants)))
        db.commit()


def test_phase5_games_rewards_badges_and_admin_analytics() -> None:
    _cleanup_test_student()
    client = TestClient(app)
    settings = get_settings()

    try:
        # 1. Protected routes reject anonymous callers
        assert client.get("/api/v1/student/games/hub").status_code == 401
        assert client.get("/api/v1/admin/engagement/summary").status_code == 401

        # 2. Register and authenticate temporary Class 5 student
        reg = client.post(
            "/api/v1/students/register",
            json={
                "full_name": "Pytest Gamer",
                "phone_number": TEST_PHONE,
                "class_level": 5,
                "location": "Chennai",
                "passcode": "Dino1234",
            },
        )
        assert reg.status_code == 201
        student_id = reg.json()["id"]

        tok = client.post(
            "/api/v1/student/access",
            json={"phone_number": TEST_PHONE, "passcode": "Dino1234", "class_level": 5},
        ).json()["access_token"]
        hdr = {"Authorization": f"Bearer {tok}"}

        # Student token must not access admin engagement endpoint
        assert client.get("/api/v1/admin/engagement/summary", headers=hdr).status_code == 403

        # 3. Initial hub state
        hub_res = client.get("/api/v1/student/games/hub", headers=hdr)
        assert hub_res.status_code == 200
        hub = hub_res.json()
        assert hub["class_level"] == 5
        assert len(hub["challenges"]) == 4
        assert {c["game_type"] for c in hub["challenges"]} == {
            "word_scramble",
            "vocab_match",
            "sentence_builder",
            "grammar_quest",
        }
        badge_codes = {b["code"] for b in hub["badges"]}
        assert len(hub["badges"]) >= 9
        assert {
            "FIRST_GAME",
            "WORD_WIZARD",
            "VOCAB_CHAMP",
            "SENTENCE_ARCHITECT",
            "GRAMMAR_GUARDIAN",
            "QUIZ_EXPLORER",
            "VOICE_EXPLORER",
            "DINO_ALL_ROUNDER",
            "PERFECT_SCORE",
        }.issubset(badge_codes)
        assert hub["progress"]["game_attempts_count"] == 0
        assert hub["progress"]["unlocked_badges_count"] == 0

        # 4. Play Word Scramble with 100% score -> unlocks FIRST_GAME, WORD_WIZARD, PERFECT_SCORE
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
        ws_data = ws_res.json()
        assert ws_data["attempt"]["score_percent"] == 100
        assert ws_data["attempt"]["stars_earned"] == 3
        unlocked_codes = {b["code"] for b in ws_data["newly_unlocked_badges"]}
        assert {"FIRST_GAME", "WORD_WIZARD", "PERFECT_SCORE"}.issubset(unlocked_codes)

        # 5. Play Vocabulary Match (100% -> unlocks VOCAB_CHAMP)
        vm_def = CHALLENGES_BY_ID["vm-g4-6-power"]
        vm_res = client.post(
            "/api/v1/student/games/vocab_match/submit",
            headers=hdr,
            json={
                "challenge_id": vm_def.id,
                "answers": [
                    {"item_id": item.id, "answer": item.meaning}
                    for item in vm_def.vocab_items
                ],
            },
        )
        assert vm_res.status_code == 200
        assert vm_res.json()["attempt"]["score_percent"] == 100
        assert "VOCAB_CHAMP" in {
            b["code"] for b in vm_res.json()["newly_unlocked_badges"]
        }

        # 6. Play Sentence Builder (100% -> unlocks SENTENCE_ARCHITECT)
        sb_def = CHALLENGES_BY_ID["sb-g4-6-clauses"]
        sb_res = client.post(
            "/api/v1/student/games/sentence_builder/submit",
            headers=hdr,
            json={
                "challenge_id": sb_def.id,
                "answers": [
                    {"item_id": item.id, "answer": item.correct_sentence}
                    for item in sb_def.sentence_items
                ],
            },
        )
        assert sb_res.status_code == 200
        assert sb_res.json()["attempt"]["score_percent"] == 100
        assert "SENTENCE_ARCHITECT" in {
            b["code"] for b in sb_res.json()["newly_unlocked_badges"]
        }

        # 7. Play Grammar Quest (partial score: 2/3 = 67%, does not unlock 80% badge yet)
        gq_def = CHALLENGES_BY_ID["gq-g4-6-tenses"]
        gq_partial = client.post(
            "/api/v1/student/games/grammar_quest/submit",
            headers=hdr,
            json={
                "challenge_id": gq_def.id,
                "answers": [
                    {"item_id": gq_def.grammar_items[0].id, "answer": gq_def.grammar_items[0].correct_option},
                    {"item_id": gq_def.grammar_items[1].id, "answer": gq_def.grammar_items[1].correct_option},
                    {"item_id": gq_def.grammar_items[2].id, "answer": "wrong_choice"},
                ],
            },
        )
        assert gq_partial.status_code == 200
        assert gq_partial.json()["attempt"]["correct_count"] == 2
        assert gq_partial.json()["attempt"]["score_percent"] == 67
        assert "GRAMMAR_GUARDIAN" not in {
            b["code"] for b in gq_partial.json()["newly_unlocked_badges"]
        }

        # Replay Grammar Quest with 100% -> unlocks GRAMMAR_GUARDIAN
        gq_full = client.post(
            "/api/v1/student/games/grammar_quest/submit",
            headers=hdr,
            json={
                "challenge_id": gq_def.id,
                "answers": [
                    {"item_id": item.id, "answer": item.correct_option}
                    for item in gq_def.grammar_items
                ],
            },
        )
        assert gq_full.status_code == 200
        assert "GRAMMAR_GUARDIAN" in {
            b["code"] for b in gq_full.json()["newly_unlocked_badges"]
        }

        # Invalid game/challenge mismatch returns 404
        mismatch = client.post(
            "/api/v1/student/games/word_scramble/submit",
            headers=hdr,
            json={
                "challenge_id": gq_def.id,
                "answers": [{"item_id": "x", "answer": "y"}],
            },
        )
        assert mismatch.status_code == 404

        # 8. Cross-phase integration: complete 1 speaking evaluation -> unlocks VOICE_EXPLORER
        ov = client.get("/api/v1/student/speaking/overview", headers=hdr).json()
        sp_prompt = ov["pronunciation_prompts"][0]
        sp_res = client.post(
            "/api/v1/student/speaking/pronunciation/evaluate",
            headers=hdr,
            json={
                "prompt_id": sp_prompt["id"],
                "spoken_text": sp_prompt["target_text"],
                "input_mode": "text",
            },
        )
        assert sp_res.status_code == 200

        hub_after = client.get("/api/v1/student/games/hub", headers=hdr).json()
        assert hub_after["progress"]["speaking_attempts_count"] == 1
        assert hub_after["progress"]["game_attempts_count"] == 5
        assert hub_after["progress"]["level"] >= 2
        assert hub_after["progress"]["coins_balance"] == hub_after["progress"]["total_xp"]
        unlocked_map = {b["code"]: b["unlocked"] for b in hub_after["badges"]}
        assert unlocked_map["VOICE_EXPLORER"] is True

        # Buy an item from Dino Shop with earned Coins
        shop_res = client.post(
            "/api/v1/student/games/shop/buy",
            headers=hdr,
            json={"item_code": "JUNGLE_CAP"},
        )
        assert shop_res.status_code == 200
        assert shop_res.json()["item"]["owned"] is True
        assert shop_res.json()["coins_balance"] == hub_after["progress"]["total_xp"] - 60

        # 9. Admin engagement analytics summary includes live student metrics
        admin_tok = client.post(
            "/api/v1/admin/login",
            json={
                "username": settings.ADMIN_USERNAME,
                "password": settings.ADMIN_PASSWORD,
            },
        ).json()["access_token"]
        admin_hdr = {"Authorization": f"Bearer {admin_tok}"}

        eng_res = client.get("/api/v1/admin/engagement/summary", headers=admin_hdr)
        assert eng_res.status_code == 200
        eng = eng_res.json()
        assert eng["total_game_attempts"] >= 5
        assert eng["total_badges_unlocked"] >= 7
        assert any(row["student_id"] == student_id for row in eng["top_learners"])
    finally:
        _cleanup_test_student()
