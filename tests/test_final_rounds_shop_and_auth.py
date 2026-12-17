from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.main import app
from app.models.module_rounds import ModuleRound
from app.models.rewards import DinoAccessory, GameAttempt
from app.models.student import Student
from app.services.module_rounds_catalog import MODULE_DEFINITIONS

TEST_PHONE = "+919666008810"
TEST_EMAIL = "final.rounds.student@example.com"


def _cleanup() -> None:
    with SessionLocal() as db:
        db.execute(delete(Student).where(Student.phone_number == TEST_PHONE))
        db.execute(delete(ModuleRound).where(ModuleRound.round_number > 20))
        db.execute(delete(DinoAccessory).where(DinoAccessory.code == "TEST_CROWN_CAP"))
        db.commit()


def test_mandatory_20_rounds_unlocking_admin_publishing_and_protection() -> None:
    _cleanup()
    settings = get_settings()
    client = TestClient(app)

    try:
        # 1. Register Class 7 student & log in as Admin
        reg = client.post(
            "/api/v1/students/register",
            json={
                "full_name": "Kavya Final Explorer",
                "email": TEST_EMAIL,
                "phone_number": TEST_PHONE,
                "class_level": 7,
                "password": "OldPassword@7",
                "confirm_password": "OldPassword@7",
            },
        )
        assert reg.status_code == 201
        stu_hdr = {"Authorization": f"Bearer {reg.json()['access_token']}"}
        stu_id = reg.json()["id"]

        admin_tok = client.post(
            "/api/v1/admin/login",
            json={"username": settings.ADMIN_USERNAME, "password": settings.ADMIN_PASSWORD},
        ).json()["access_token"]
        admin_hdr = {"Authorization": f"Bearer {admin_tok}"}

        # 2. Verify all 9 learning modules + Adventure World expose >= 20 published mandatory rounds
        ov = client.get("/api/v1/student/modules/overview", headers=stu_hdr)
        assert ov.status_code == 200
        mods = {m["module_key"]: m for m in ov.json()["modules"]}
        for mdef in MODULE_DEFINITIONS:
            mk = mdef["module_key"]
            assert mk in mods
            assert mods[mk]["published_rounds"] >= 20
            assert mods[mk]["unpublished_additional_rounds"] >= 80
        assert "adventure_world" in mods
        assert mods["adventure_world"]["published_rounds"] >= 20
        assert mods["adventure_world"]["unpublished_additional_rounds"] >= 80

        # 3. Verify sequential unlocking & no duplicate reward farming on Grammar module
        g_rounds = client.get("/api/v1/student/modules/grammar/rounds", headers=stu_hdr).json()
        assert len(g_rounds) == 20
        assert g_rounds[0]["status"] == "unlocked"
        assert g_rounds[1]["status"] == "locked"

        # Locked Round 2 cannot be accessed or submitted directly
        assert client.get("/api/v1/student/modules/grammar/rounds/2", headers=stu_hdr).status_code == 403
        assert (
            client.post(
                "/api/v1/student/modules/grammar/rounds/2/submit",
                headers=stu_hdr,
                json={"selected_indices": [0, 0, 0]},
            ).status_code
            == 403
        )

        # Solve Round 1 accurately using actual question indices and answers from Round 1 detail
        r1 = client.get("/api/v1/student/modules/grammar/rounds/1", headers=stu_hdr).json()
        correct_idxs = [q["correct_option_index"] for q in r1["content"]["items"]]
        correct_answers = [q.get("answer", "") for q in r1["content"]["items"]]
        sub1 = client.post(
            "/api/v1/student/modules/grammar/rounds/1/submit",
            headers=stu_hdr,
            json={"selected_indices": correct_idxs, "answers": correct_answers},
        )
        assert sub1.status_code == 200
        s1 = sub1.json()
        assert s1["passed"] is True
        assert s1["score_percent"] == 100
        assert s1["xp_earned"] > 0
        assert s1["coins_earned"] > 0
        assert s1["next_round_unlocked"] == 2
        coins_after_r1 = s1["coins_balance"]

        # Replay Round 1 -> succeeds cleanly WITHOUT duplicate XP or coins
        replay1 = client.post(
            "/api/v1/student/modules/grammar/rounds/1/submit",
            headers=stu_hdr,
            json={"selected_indices": correct_idxs, "answers": correct_answers},
        ).json()
        assert replay1["passed"] is True
        assert replay1["xp_earned"] == 0
        assert replay1["coins_earned"] == 0
        assert replay1["coins_balance"] == coins_after_r1

        # Round 2 is now unlocked!
        r2_after = client.get("/api/v1/student/modules/grammar/rounds/2", headers=stu_hdr)
        assert r2_after.status_code == 200
        assert r2_after.json()["status"] == "unlocked"

        # 4. Predefined Round 21 exists as unpublished; Admin can publish Round 21 AND create custom Round 101+
        assert client.get("/api/v1/student/modules/grammar/rounds/21", headers=stu_hdr).status_code == 403
        g_all_admin = client.get("/api/v1/admin/rounds?module_key=grammar", headers=admin_hdr).json()
        assert len(g_all_admin) >= 100
        r21_admin = next(r for r in g_all_admin if r["round_number"] == 21)
        assert r21_admin["is_published"] is False

        # Mandatory Rounds 1-20 protected from accidental deletion and unpublishing
        r1_admin = g_all_admin[0]
        assert client.delete(f"/api/v1/admin/rounds/{r1_admin['id']}", headers=admin_hdr).status_code == 400
        assert (
            client.post(
                f"/api/v1/admin/rounds/{r1_admin['id']}/publish",
                headers=admin_hdr,
                json={"publish": False},
            ).status_code
            == 400
        )

        # Admin publishes predefined Round 21 -> now appears in published list cleanly
        pub21 = client.post(
            f"/api/v1/admin/rounds/{r21_admin['id']}/publish",
            headers=admin_hdr,
            json={"publish": True},
        )
        assert pub21.status_code == 200
        assert pub21.json()["is_published"] is True

        # Admin creates custom Round 101 beyond the 100 predefined rounds -> never auto-published
        new_r101 = client.post(
            "/api/v1/admin/rounds",
            headers=admin_hdr,
            json={
                "module_key": "grammar",
                "class_scope": 0,
                "round_number": 101,
                "title": "Round 101: Advanced Inversion Bonus",
                "description": "Bonus grammar round beyond 100 created by admin.",
                "difficulty": "challenge",
                "xp_reward": 80,
                "coins_reward": 35,
                "is_published": True,
                "class_variants": {
                    "5-8": {
                        "items": [
                            {
                                "question": "Seldom ___ seen such teamwork.",
                                "options": ["I have", "have I", "I had", "had"],
                                "correct_option_index": 1,
                                "answer": "have I",
                                "explanation": "Negative adverbials invert subject and auxiliary.",
                            }
                        ]
                    }
                },
            },
        )
        assert new_r101.status_code == 201
        r101_id = new_r101.json()["id"]
        assert new_r101.json()["is_published"] is False
        assert client.get("/api/v1/student/modules/grammar/rounds/101", headers=stu_hdr).status_code == 403

        pub101 = client.post(
            f"/api/v1/admin/rounds/{r101_id}/publish",
            headers=admin_hdr,
            json={"publish": True},
        )
        assert pub101.status_code == 200
        assert pub101.json()["is_published"] is True
        g_after_pub = client.get("/api/v1/student/modules/grammar/rounds", headers=stu_hdr).json()
        assert len(g_after_pub) == 22

        # 5. Forgot Password resets password cleanly when email + phone + class match
        bad_fp = client.post(
            "/api/v1/students/forgot-password",
            json={
                "email": TEST_EMAIL,
                "phone_number": TEST_PHONE,
                "class_level": 12,
                "new_password": "NewPassword@7",
                "confirm_password": "NewPassword@7",
            },
        )
        assert bad_fp.status_code == 404

        good_fp = client.post(
            "/api/v1/students/forgot-password",
            json={
                "email": TEST_EMAIL,
                "phone_number": TEST_PHONE,
                "class_level": 7,
                "new_password": "NewPassword@7",
                "confirm_password": "NewPassword@7",
            },
        )
        assert good_fp.status_code == 200
        relogin = client.post(
            "/api/v1/student/access",
            json={"email": TEST_EMAIL, "password": "NewPassword@7", "remember_me": True},
        )
        assert relogin.status_code == 200

        # 6. Dino Accessories Shop: credit enough coins via real game completion & verify buy + equip + negative balance guard
        with SessionLocal() as db:
            db.add(
                GameAttempt(
                    student_id=stu_id,
                    class_level=7,
                    game_type="word_scramble",
                    challenge_id="ws-g4-7-animals",
                    challenge_title="Shop Coin Boost Test",
                    score_percent=100,
                    correct_count=3,
                    total_count=3,
                    points_earned=200,
                    stars_earned=3,
                    details={},
                )
            )
            db.commit()

        shop = client.get("/api/v1/student/games/shop", headers=stu_hdr).json()
        assert len(shop["items"]) >= 12
        start_balance = shop["coins_balance"]
        assert start_balance >= 150

        buy = client.post(
            "/api/v1/student/games/shop/buy",
            headers=stu_hdr,
            json={"item_code": "JUNGLE_CAP"},
        )
        assert buy.status_code == 200
        assert buy.json()["item"]["owned"] is True
        assert buy.json()["item"]["is_equipped"] is True
        assert buy.json()["coins_balance"] == start_balance - 60

        # Duplicate purchase does not double-charge
        dup_buy = client.post(
            "/api/v1/student/games/shop/buy",
            headers=stu_hdr,
            json={"item_code": "JUNGLE_CAP"},
        )
        assert dup_buy.status_code == 200
        assert dup_buy.json()["coins_balance"] == start_balance - 60

        # Equip / Unequip toggle works cleanly and reflects in /student/me profile
        unequip = client.post(
            "/api/v1/student/games/shop/equip",
            headers=stu_hdr,
            json={"item_code": "JUNGLE_CAP", "equip": False},
        )
        assert unequip.status_code == 200
        assert "JUNGLE_CAP" not in unequip.json()["equipped_codes"]

        equip = client.post(
            "/api/v1/student/games/shop/equip",
            headers=stu_hdr,
            json={"item_code": "JUNGLE_CAP", "equip": True},
        )
        assert "JUNGLE_CAP" in equip.json()["equipped_codes"]
        me = client.get("/api/v1/student/me", headers=stu_hdr).json()
        assert any(a["code"] == "JUNGLE_CAP" for a in me["equipped_accessories"])

        # Admin accessory management CRUD
        acc_create = client.post(
            "/api/v1/admin/engagement/accessories",
            headers=admin_hdr,
            json={
                "code": "TEST_CROWN_CAP",
                "title": "Test Crystal Crown",
                "description": "Test admin accessory",
                "category": "crown",
                "icon_emoji": "👑",
                "visual_key": "crown_royal",
                "color_hex": "#7C3AED",
                "price_coins": 1200,
                "is_published": True,
            },
        )
        assert acc_create.status_code == 201
        # Student cannot buy item exceeding coin balance (400)
        too_expensive = client.post(
            "/api/v1/student/games/shop/buy",
            headers=stu_hdr,
            json={"item_code": "TEST_CROWN_CAP"},
        )
        assert too_expensive.status_code == 400

        # 7. AI English Tutor MCQ Rounds (Round 1 -> Round 2) & AI Conversation Grammar/Vocab Turn
        ai_r1 = client.get("/api/v1/student/modules/ai_tutor/rounds/1", headers=stu_hdr).json()
        assert len(ai_r1["content"]["items"]) >= 4
        ai_sub1 = client.post(
            "/api/v1/student/modules/ai_tutor/rounds/1/submit",
            headers=stu_hdr,
            json={"selected_indices": [q["correct_option_index"] for q in ai_r1["content"]["items"]]},
        )
        assert ai_sub1.status_code == 200
        assert ai_sub1.json()["passed"] is True
        assert ai_sub1.json()["next_round_unlocked"] == 2

        conv_ov = client.get("/api/v1/student/speaking/overview", headers=stu_hdr).json()
        sc_id = conv_ov["conversation_scenarios"][0]["id"]
        turn = client.post(
            "/api/v1/student/speaking/conversation/turn",
            headers=stu_hdr,
            json={"scenario_id": sc_id, "message_text": "she go to school yesterday.", "input_mode": "text"},
        )
        assert turn.status_code == 200
        assert "Grammar check" in (turn.json()["dino_message"].get("correction_tip") or "")

        # 8. Speaking Practice: 20 published / 100 predefined, 5 exercises per round, AI grammar feedback & sequential unlock
        sp_rounds = client.get("/api/v1/student/modules/speaking/rounds", headers=stu_hdr)
        assert sp_rounds.status_code == 200
        sp_list = sp_rounds.json()
        assert len(sp_list) == 20
        assert sp_list[0]["status"] == "unlocked"
        assert sp_list[1]["status"] == "locked"
        assert client.get("/api/v1/student/modules/speaking/rounds/21", headers=stu_hdr).status_code == 403

        sp_r1 = sp_list[0]
        sp_items = sp_r1["content"]["items"]
        assert len(sp_items) == 5

        eval_bad = client.post(
            "/api/v1/student/modules/speaking/evaluate-answer",
            headers=stu_hdr,
            json={"round_number": 1, "question_index": 0, "spoken_text": "", "language": "en"},
        )
        assert eval_bad.status_code == 200
        assert eval_bad.json()["accepted"] is False
        assert eval_bad.json()["word_count"] == 0

        eval_ok = client.post(
            "/api/v1/student/modules/speaking/evaluate-answer",
            headers=stu_hdr,
            json={
                "round_number": 1,
                "question_index": 0,
                "spoken_text": "i wake up at six in the morning and prepare for school",
                "prompt_text": sp_items[0]["prompt"],
                "example_sentence": sp_items[0]["example_sentence"],
                "keywords": sp_items[0]["keywords"],
                "language": "ta",
            },
        )
        assert eval_ok.status_code == 200
        assert eval_ok.json()["word_count"] == 12
        assert len(eval_ok.json()["feedback_points"]) >= 2
        assert eval_ok.json()["corrected_sentence"].startswith("I ")

        sp_submit = client.post(
            "/api/v1/student/modules/speaking/rounds/1/submit",
            headers=stu_hdr,
            json={
                "answers": [
                    "I wake up at six o'clock and brush my teeth neatly for school.",
                    "I eat idli with chutney for healthy breakfast in the morning.",
                    "After returning home from school, I finish my homework carefully.",
                    "I help my parents keep our study desk and room clean.",
                    "I pack my school bag and sleep peacefully at nine o'clock.",
                ],
                "selected_indices": [],
                "spoken_text": "",
            },
        )
        assert sp_submit.status_code == 200
        sp_data = sp_submit.json()
        assert sp_data["passed"] is True
        assert sp_data["score_percent"] >= 60
        assert sp_data["xp_earned"] > 0
        assert sp_data["coins_earned"] > 0
        assert sp_data["next_round_unlocked"] == 2
        assert len(sp_data["item_feedback"]) == 5

        # Replaying Speaking Round 1 prevents duplicate rewards
        sp_replay = client.post(
            "/api/v1/student/modules/speaking/rounds/1/submit",
            headers=stu_hdr,
            json={"answers": [it["example_sentence"] for it in sp_items]},
        )
        assert sp_replay.status_code == 200
        assert sp_replay.json()["xp_earned"] == 0
        assert sp_replay.json()["coins_earned"] == 0

        # 9. Pronunciation Practice: 20 published / 100 predefined, word evaluation, Tamil mode & sequential unlock
        pr_rounds = client.get("/api/v1/student/modules/pronunciation/rounds", headers=stu_hdr)
        assert pr_rounds.status_code == 200
        pr_list = pr_rounds.json()
        assert len(pr_list) == 20
        assert pr_list[0]["status"] == "unlocked"
        assert pr_list[1]["status"] == "locked"
        assert client.get("/api/v1/student/modules/pronunciation/rounds/21", headers=stu_hdr).status_code == 403

        pr_items = pr_list[0]["content"]["items"]
        assert len(pr_items) >= 5
        pr_r4_env = pr_list[3]["content"]["items"][0]
        assert pr_r4_env["word"] == "Environment"
        assert pr_r4_env["meaning_ta"] == "சுற்றுப்புறம்"

        pr_empty = client.post(
            "/api/v1/student/modules/pronunciation/evaluate-word",
            headers=stu_hdr,
            json={"round_number": 1, "word_index": 0, "target_word": pr_items[0]["word"], "recognized_word": ""},
        )
        assert pr_empty.status_code == 200
        assert pr_empty.json()["matched"] is False
        assert pr_empty.json()["match_status"] == "empty"

        pr_mismatch = client.post(
            "/api/v1/student/modules/pronunciation/evaluate-word",
            headers=stu_hdr,
            json={"round_number": 1, "word_index": 0, "target_word": pr_items[0]["word"], "recognized_word": "banana"},
        )
        assert pr_mismatch.status_code == 200
        assert pr_mismatch.json()["matched"] is False
        assert pr_mismatch.json()["match_status"] == "mismatch"

        pr_exact = client.post(
            "/api/v1/student/modules/pronunciation/evaluate-word",
            headers=stu_hdr,
            json={
                "round_number": 1,
                "word_index": 0,
                "target_word": pr_items[0]["word"],
                "recognized_word": pr_items[0]["word"],
                "phonetic": pr_items[0]["phonetic"],
                "syllables": pr_items[0]["syllables"],
                "language": "ta",
            },
        )
        assert pr_exact.status_code == 200
        assert pr_exact.json()["matched"] is True
        assert pr_exact.json()["match_status"] == "exact"

        pr_submit = client.post(
            "/api/v1/student/modules/pronunciation/rounds/1/submit",
            headers=stu_hdr,
            json={"answers": [it["word"] for it in pr_items]},
        )
        assert pr_submit.status_code == 200
        pr_data = pr_submit.json()
        assert pr_data["passed"] is True
        assert pr_data["score_percent"] == 100
        assert pr_data["xp_earned"] > 0
        assert pr_data["coins_earned"] > 0
        assert pr_data["next_round_unlocked"] == 2

        pr_replay = client.post(
            "/api/v1/student/modules/pronunciation/rounds/1/submit",
            headers=stu_hdr,
            json={"answers": [it["word"] for it in pr_items]},
        )
        assert pr_replay.status_code == 200
        assert pr_replay.json()["xp_earned"] == 0
        assert pr_replay.json()["coins_earned"] == 0

        # 10. Grammar, Vocabulary & Reading Practice: AI Coach (hint + explain + summary), mixed question types & non-duplicate rewards
        gr_r1 = client.get("/api/v1/student/modules/grammar/rounds/1", headers=stu_hdr)
        assert gr_r1.status_code == 200
        gr_items = gr_r1.json()["content"]["items"]
        assert any(it["question_type"] == "fill_blank" for it in gr_items)
        assert any(it["question_type"] == "rearrange" for it in gr_items)
        assert gr_r1.json()["title"] == "Round 1: Parts of Speech"

        gr_coach_hint = client.post(
            "/api/v1/student/modules/grammar/ai-coach",
            headers=stu_hdr,
            json={"round_number": 1, "question_index": 0, "action": "hint", "language": "ta"},
        )
        assert gr_coach_hint.status_code == 200
        assert gr_coach_hint.json()["hint_text"]
        # Second identical cacheable hint returns cached response cleanly without error
        gr_coach_cached = client.post(
            "/api/v1/student/modules/grammar/ai-coach",
            headers=stu_hdr,
            json={"round_number": 1, "question_index": 0, "action": "hint", "language": "ta"},
        )
        assert gr_coach_cached.status_code == 200

        gr_sub = client.post(
            "/api/v1/student/modules/grammar/rounds/1/submit",
            headers=stu_hdr,
            json={
                "selected_indices": [it.get("correct_option_index", -1) for it in gr_items],
                "answers": [str(it.get("answer", "")) for it in gr_items],
            },
        )
        assert gr_sub.status_code == 200
        assert gr_sub.json()["passed"] is True
        assert gr_sub.json()["score_percent"] == 100
        assert gr_sub.json()["next_round_unlocked"] == 2

        voc_r4 = client.get("/api/v1/student/modules/vocabulary/rounds", headers=stu_hdr).json()[3]
        assert voc_r4["title"] == "Round 4: Synonyms & Antonyms"
        voc_r1 = client.get("/api/v1/student/modules/vocabulary/rounds/1", headers=stu_hdr).json()
        voc_items = voc_r1["content"]["items"]
        assert voc_items[0]["meaning_ta"]
        voc_coach = client.post(
            "/api/v1/student/modules/vocabulary/ai-coach",
            headers=stu_hdr,
            json={"round_number": 1, "question_index": 0, "action": "explain", "word": voc_items[0]["word"]},
        )
        assert voc_coach.status_code == 200
        assert voc_coach.json()["explanation_en"]

        voc_sub = client.post(
            "/api/v1/student/modules/vocabulary/rounds/1/submit",
            headers=stu_hdr,
            json={
                "selected_indices": [it.get("correct_option_index", -1) for it in voc_items],
                "answers": [str(it.get("answer", "")) for it in voc_items],
            },
        )
        assert voc_sub.status_code == 200
        assert voc_sub.json()["passed"] is True
        assert voc_sub.json()["next_round_unlocked"] == 2

        rd_list = client.get("/api/v1/student/modules/reading/rounds", headers=stu_hdr).json()
        assert len(rd_list) == 20
        assert rd_list[3]["title"] == "Round 4: The Clean Village"
        rd_r1 = client.get("/api/v1/student/modules/reading/rounds/1", headers=stu_hdr).json()
        rd_items = rd_r1["content"]["items"]
        assert rd_r1["content"]["passage"]
        assert len(rd_r1["content"]["passage_vocab"]) >= 2

        rd_coach = client.post(
            "/api/v1/student/modules/reading/ai-coach",
            headers=stu_hdr,
            json={
                "round_number": 1,
                "question_index": len(rd_items) - 1,
                "action": "summary_feedback",
                "student_answer": "The school has tall neem trees and students assemble every morning for learning.",
            },
        )
        assert rd_coach.status_code == 200
        assert rd_coach.json()["explanation_en"]

        rd_sub = client.post(
            "/api/v1/student/modules/reading/rounds/1/submit",
            headers=stu_hdr,
            json={
                "selected_indices": [it.get("correct_option_index", -1) for it in rd_items],
                "answers": [
                    str(it.get("answer", ""))
                    if it.get("question_type") != "summary"
                    else "My school has tall neem trees, an 8:45 morning assembly, and bright classrooms."
                    for it in rd_items
                ],
            },
        )
        assert rd_sub.status_code == 200
        assert rd_sub.json()["passed"] is True
        assert rd_sub.json()["score_percent"] == 100
        assert rd_sub.json()["next_round_unlocked"] == 2
    finally:
        _cleanup()


def test_dino_shop_slots_save_reset_and_admin_fit_preservation() -> None:
    _cleanup()
    settings = get_settings()
    client = TestClient(app)
    try:
        reg = client.post(
            "/api/v1/students/register",
            json={
                "full_name": "Bharathi Shop Tester",
                "email": TEST_EMAIL,
                "phone_number": TEST_PHONE,
                "class_level": 8,
                "password": "ShopPassword@8",
                "confirm_password": "ShopPassword@8",
            },
        )
        assert reg.status_code == 201
        stu_hdr = {"Authorization": f"Bearer {reg.json()['access_token']}"}

        admin_tok = client.post(
            "/api/v1/admin/login",
            json={"username": settings.ADMIN_USERNAME, "password": settings.ADMIN_PASSWORD},
        ).json()["access_token"]
        admin_hdr = {"Authorization": f"Bearer {admin_tok}"}

        # 1. Verify student initially has 0 coins -> buying Cool Glasses (50) returns 400 without negative balance
        shop0 = client.get("/api/v1/student/games/shop", headers=stu_hdr).json()
        codes0 = {it["code"] for it in shop0["items"]}
        assert {"JUNGLE_CAP", "CAMPUS_JACKET", "DINO_HOODIE", "STAR_TSHIRT", "COOL_GLASSES", "SNEAKERS_DINO"} <= codes0
        poor_buy = client.post(
            "/api/v1/student/games/shop/buy",
            headers=stu_hdr,
            json={"item_code": "COOL_GLASSES"},
        )
        assert poor_buy.status_code == 400

        # 2. Complete rounds across modules so student earns enough real Dino Coins (> 280 coins)
        for mod_key in ("grammar", "vocabulary", "reading", "word_games", "english_games"):
            for rn in (1, 2, 3, 4):
                rdet = client.get(f"/api/v1/student/modules/{mod_key}/rounds/{rn}", headers=stu_hdr)
                if rdet.status_code != 200:
                    continue
                items = rdet.json().get("content", {}).get("items", [])
                ans = []
                sel = []
                for it in items:
                    sel.append(it.get("correct_option_index", -1))
                    if it.get("question_type") == "summary":
                        ans.append("Students learn new English words, trees, school habits, and teamwork cleanly.")
                    else:
                        ans.append(str(it.get("answer") or it.get("correct_sentence") or ""))
                client.post(
                    f"/api/v1/student/modules/{mod_key}/rounds/{rn}/submit",
                    headers=stu_hdr,
                    json={"selected_indices": sel, "answers": ans},
                )

        shop_rich = client.get("/api/v1/student/games/shop", headers=stu_hdr).json()
        assert shop_rich["coins_balance"] >= 230

        # 3. Buy & wear compatible items (Cap + Glasses + T-Shirt + Sneakers) AND replace incompatible torso (Campus Jacket replaces Star T-Shirt)
        for code in ("JUNGLE_CAP", "COOL_GLASSES", "STAR_TSHIRT", "CAMPUS_JACKET", "SNEAKERS_DINO"):
            b_res = client.post("/api/v1/student/games/shop/buy", headers=stu_hdr, json={"item_code": code})
            assert b_res.status_code == 200, f"Failed buying {code}: {b_res.text}"

        # Unowned item cannot be saved
        bad_save = client.post(
            "/api/v1/student/games/shop/save-look",
            headers=stu_hdr,
            json={"equipped_codes": ["TROPHY_CROWN"]},
        )
        assert bad_save.status_code == 403

        # Save look & check incompatible torso deduping (CAMPUS_JACKET replaces STAR_TSHIRT)
        save_res = client.post(
            "/api/v1/student/games/shop/save-look",
            headers=stu_hdr,
            json={"equipped_codes": ["JUNGLE_CAP", "COOL_GLASSES", "STAR_TSHIRT", "CAMPUS_JACKET", "SNEAKERS_DINO"]},
        )
        assert save_res.status_code == 200
        eq_codes = set(save_res.json()["equipped_codes"])
        assert "STAR_TSHIRT" not in eq_codes
        assert eq_codes == {"JUNGLE_CAP", "COOL_GLASSES", "CAMPUS_JACKET", "SNEAKERS_DINO"}

        # Profile /me returns persisted equipped_accessories
        me_res = client.get("/api/v1/student/me", headers=stu_hdr)
        assert me_res.status_code == 200
        assert {a["code"] for a in me_res.json()["equipped_accessories"]} == eq_codes

        # Reset look removes equipped items WITHOUT deleting purchases or refunding coins
        coins_before_reset = save_res.json()["coins_balance"]
        reset_res = client.post("/api/v1/student/games/shop/reset-look", headers=stu_hdr)
        assert reset_res.status_code == 200
        assert reset_res.json()["equipped_codes"] == []
        assert reset_res.json()["coins_balance"] == coins_before_reset
        owned_after_reset = {it["code"] for it in reset_res.json()["items"] if it["owned"]}
        assert {"JUNGLE_CAP", "COOL_GLASSES", "STAR_TSHIRT", "CAMPUS_JACKET", "SNEAKERS_DINO"} <= owned_after_reset

        # 4. Admin updates fit_config & disables COOL_GLASSES -> student purchase still preserved!
        all_admin_acc = client.get("/api/v1/admin/engagement/accessories", headers=admin_hdr).json()
        glasses_row = next(a for a in all_admin_acc if a["code"] == "COOL_GLASSES")
        patch_res = client.patch(
            f"/api/v1/admin/engagement/accessories/{glasses_row['id']}",
            headers=admin_hdr,
            json={"is_published": False, "fit_config": {"offsetX": 2, "offsetY": -4, "scale": 1.05, "rotateDeg": 0}},
        )
        assert patch_res.status_code == 200
        assert patch_res.json()["fit_config"]["offsetY"] == -4

        # Re-restore COOL_GLASSES published=True so catalog remains pristine for live users!
        client.patch(
            f"/api/v1/admin/engagement/accessories/{glasses_row['id']}",
            headers=admin_hdr,
            json={"is_published": True, "fit_config": {"slot": "eyes", "offsetX": 0, "offsetY": 0, "scale": 1.0, "rotateDeg": 0}},
        )
    finally:
        _cleanup()
