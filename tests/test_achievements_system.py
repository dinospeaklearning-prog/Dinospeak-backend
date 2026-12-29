"""Backend integration tests for all 9 DinoSpeak Achievement Categories & Privacy/Deduplication guarantees."""

from datetime import datetime, timedelta, timezone
import uuid

from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.security import create_student_access_token
from app.db.session import SessionLocal
from app.main import app
from app.models.academy import (
    AcademyClass,
    AcademyLiveQuiz,
    AcademyLiveQuizResponse,
    AcademyLiveSession,
)
from app.models.achievements import StudentAchievement
from app.models.adventure import StudentAdventureMilestone, StudentAdventureRoundRecord
from app.models.courses import BatchStudentMembership, Course, CourseBatch, CourseRegistration
from app.models.module_rounds import ModuleRound, StudentModuleRoundRecord
from app.models.rewards import GameAttempt
from app.models.student import Student
from app.services.adventure_service import WORLD_DEFINITIONS

client = TestClient(app)


def test_all_nine_achievement_categories_eligibility_dedup_and_privacy():
    db = SessionLocal()
    tag = uuid.uuid4().hex[:6]
    created_student_ids: list[int] = []
    created_course_ids: list[int] = []
    created_batch_ids: list[int] = []
    created_class_ids: list[int] = []

    try:
        # 1. Isolated test students
        s1 = Student(
            full_name=f"Ananya Krishnan {tag}",
            email=f"ananya_{tag}@test.local",
            phone_number=f"99{int(tag, 16) % 100000000:08d}",
            class_level=5,
            account_status="active",
        )
        s2 = Student(
            full_name=f"Vikram Ravi {tag}",
            email=f"vikram_{tag}@test.local",
            phone_number=f"98{int(tag, 16) % 100000000:08d}",
            class_level=5,
            account_status="active",
        )
        s3 = Student(
            full_name=f"Meera Balu {tag}",
            email=f"meera_{tag}@test.local",
            phone_number=f"97{int(tag, 16) % 100000000:08d}",
            class_level=5,
            account_status="active",
        )
        db.add_all([s1, s2, s3])
        db.flush()
        created_student_ids.extend([s1.id, s2.id, s3.id])

        # 2. Courses & Batches:
        #    - course_completed: verified completed batch with ended class -> SHOULD unlock Category H
        #    - course_pending: registered/active batch -> MUST NOT unlock Category H
        course_done = Course(
            code=f"ABACUS_T_{tag}",
            name=f"Abacus Mastery {tag}",
            tamil_name=f"அபாகஸ் {tag}",
            illustration_key="abacus",
            is_active=True,
        )
        course_active = Course(
            code=f"CHESS_T_{tag}",
            name=f"Chess Club {tag}",
            tamil_name=f"சதுரங்கம் {tag}",
            illustration_key="chess",
            is_active=True,
        )
        db.add_all([course_done, course_active])
        db.flush()
        created_course_ids.extend([course_done.id, course_active.id])

        batch_done = CourseBatch(
            course_id=course_done.id,
            batch_code=f"BD_{tag}",
            batch_name="Abacus Gold Batch",
            status="completed",
        )
        batch_active = CourseBatch(
            course_id=course_active.id,
            batch_code=f"BA_{tag}",
            batch_name="Chess Active Batch",
            status="active",
        )
        db.add_all([batch_done, batch_active])
        db.flush()
        created_batch_ids.extend([batch_done.id, batch_active.id])

        reg_done = CourseRegistration(
            student_id=s1.id,
            course_id=course_done.id,
            batch_id=batch_done.id,
            status="enrolled",
            authorized_by_admin=True,
            payment_verified=True,
            payment_status="paid",
        )
        reg_active = CourseRegistration(
            student_id=s1.id,
            course_id=course_active.id,
            batch_id=batch_active.id,
            status="enrolled",
            authorized_by_admin=True,
            payment_verified=True,
            payment_status="paid",
        )
        db.add_all([reg_done, reg_active])
        db.flush()
        db.add_all(
            [
                BatchStudentMembership(
                    batch_id=batch_done.id,
                    course_id=course_done.id,
                    student_id=s1.id,
                    registration_id=reg_done.id,
                    is_active=True,
                ),
                BatchStudentMembership(
                    batch_id=batch_active.id,
                    course_id=course_active.id,
                    student_id=s1.id,
                    registration_id=reg_active.id,
                    is_active=True,
                ),
            ]
        )

        # 3. Live Classes & Quizzes (one completed + one still active!)
        cls_done = AcademyClass(
            code=f"cls_done_{tag}",
            class_type="live",
            class_level=5,
            subject="Abacus Mastery",
            topic="Mental Sums Finale",
            title=f"Abacus Finale {tag}",
            teacher_name="Divya",
            course_id=course_done.id,
            batch_id=batch_done.id,
            is_course_batch_class=True,
            status="ended",
            is_published=True,
        )
        cls_active = AcademyClass(
            code=f"cls_act_{tag}",
            class_type="live",
            class_level=5,
            subject="Chess Club",
            topic="Openings",
            title=f"Chess Openings {tag}",
            teacher_name="Vino",
            course_id=course_active.id,
            batch_id=batch_active.id,
            is_course_batch_class=True,
            status="live",
            is_published=True,
        )
        db.add_all([cls_done, cls_active])
        db.flush()
        created_class_ids.extend([cls_done.id, cls_active.id])

        sess_done = AcademyLiveSession(
            class_id=cls_done.id,
            teacher_name="Divya",
            teacher_peer_id=f"t_{tag}",
            status="ended",
        )
        sess_active = AcademyLiveSession(
            class_id=cls_active.id,
            teacher_name="Vino",
            teacher_peer_id=f"t2_{tag}",
            status="live",
        )
        db.add_all([sess_done, sess_active])
        db.flush()

        # Finalized live quiz (3 Qs): s1 = 3/3 (Rank 1 + Full Marks), s2 = 2/3 (Rank 2), s3 = 1/3 (Rank 3)
        lq_done = AcademyLiveQuiz(
            live_session_id=sess_done.id,
            class_id=cls_done.id,
            title="Mental Sums Quiz",
            status="completed",
            question_status="revealed",
            questions_snapshot_json=[
                {"question_en": "Q1", "options_en": ["1", "2", "3", "4"], "correct_index": 0, "points": 20},
                {"question_en": "Q2", "options_en": ["1", "2", "3", "4"], "correct_index": 1, "points": 20},
                {"question_en": "Q3", "options_en": ["1", "2", "3", "4"], "correct_index": 2, "points": 20},
            ],
            ended_at=datetime.now(timezone.utc),
        )
        # Active live quiz: s1 = 1/1 so far -> MUST NOT generate permanent full marks/ranking card while active!
        lq_active = AcademyLiveQuiz(
            live_session_id=sess_active.id,
            class_id=cls_active.id,
            title="Ongoing Quiz",
            status="active",
            question_status="revealed",
            questions_snapshot_json=[
                {"question_en": "Q1", "options_en": ["a", "b", "c", "d"], "correct_index": 0, "points": 15},
            ],
        )
        db.add_all([lq_done, lq_active])
        db.flush()

        db.add_all(
            [
                AcademyLiveQuizResponse(
                    live_quiz_id=lq_done.id, class_id=cls_done.id, question_index=0,
                    student_id=s1.id, student_name=s1.full_name, selected_index=0,
                    is_correct=True, points_earned=20, response_ms=1000,
                ),
                AcademyLiveQuizResponse(
                    live_quiz_id=lq_done.id, class_id=cls_done.id, question_index=1,
                    student_id=s1.id, student_name=s1.full_name, selected_index=1,
                    is_correct=True, points_earned=20, response_ms=1200,
                ),
                AcademyLiveQuizResponse(
                    live_quiz_id=lq_done.id, class_id=cls_done.id, question_index=2,
                    student_id=s1.id, student_name=s1.full_name, selected_index=2,
                    is_correct=True, points_earned=20, response_ms=1100,
                ),
                AcademyLiveQuizResponse(
                    live_quiz_id=lq_done.id, class_id=cls_done.id, question_index=0,
                    student_id=s2.id, student_name=s2.full_name, selected_index=0,
                    is_correct=True, points_earned=20, response_ms=1500,
                ),
                AcademyLiveQuizResponse(
                    live_quiz_id=lq_done.id, class_id=cls_done.id, question_index=1,
                    student_id=s2.id, student_name=s2.full_name, selected_index=1,
                    is_correct=True, points_earned=20, response_ms=1800,
                ),
                AcademyLiveQuizResponse(
                    live_quiz_id=lq_done.id, class_id=cls_done.id, question_index=0,
                    student_id=s3.id, student_name=s3.full_name, selected_index=0,
                    is_correct=True, points_earned=20, response_ms=2500,
                ),
                # Active quiz submission
                AcademyLiveQuizResponse(
                    live_quiz_id=lq_active.id, class_id=cls_active.id, question_index=0,
                    student_id=s1.id, student_name=s1.full_name, selected_index=0,
                    is_correct=True, points_earned=15, response_ms=900,
                ),
            ]
        )

        # 4. Streak milestones (8 consecutive days -> triggers 7-day milestone ONLY, not 30/100)
        #    Plus game attempts also feed Special Badge unlock + XP >= 500 -> Level Milestone 5!
        today = datetime.now(timezone.utc)
        for d in range(8):
            db.add(
                GameAttempt(
                    student_id=s1.id,
                    class_level=5,
                    game_type="word_scramble",
                    challenge_id=f"c_{tag}_{d}",
                    challenge_title="Word Game",
                    score_percent=100 if d == 0 else 85,
                    correct_count=5,
                    total_count=5,
                    points_earned=70,  # 8 * 70 = 560 XP -> Level 6 (crosses Level 5 milestone, NOT Level 6 shareable!)
                    stars_earned=3,
                    details={},
                    created_at=today - timedelta(days=d),
                )
            )

        # 5. Adventure World completion: complete all 100 rounds -> triggers all 10 Individual Worlds (E) + Ultimate Dino Champion (F)
        for rn in range(1, 101):
            db.add(
                StudentAdventureRoundRecord(
                    student_id=s1.id,
                    round_number=rn,
                    status="completed",
                    best_score_percent=95,
                    latest_score_percent=95,
                    accuracy_percent=95,
                    attempts_count=1,
                    best_stars=3,
                    xp_awarded=50,
                    points_awarded=20,
                    first_completed_at=today,
                    last_attempted_at=today,
                )
            )
        db.add(
            StudentAdventureMilestone(
                student_id=s1.id,
                milestone_round=100,
                is_major_world_reward=True,
                xp_awarded=500,
                points_awarded=250,
                stars_awarded=10,
                badge_code="ULTIMATE_DINO_LEGEND",
            )
        )

        # 6. Complete all published rounds of "reading" module -> Category G (Module Master)
        # Ensure module catalog has published rounds or read existing ones cleanly
        from app.services.module_rounds_service import ensure_module_rounds_seeded
        ensure_module_rounds_seeded(db)
        pub_reading = list(
            db.execute(
                select_pub := (
                    __import__("sqlalchemy").select(ModuleRound.round_number).where(
                        ModuleRound.module_key == "reading",
                        ModuleRound.class_scope == 0,
                        ModuleRound.is_published.is_(True),
                    )
                )
            ).scalars().all()
        )
        for rn in pub_reading:
            db.add(
                StudentModuleRoundRecord(
                    student_id=s1.id,
                    module_key="reading",
                    class_scope=0,
                    round_number=rn,
                    status="completed",
                    best_score_percent=90,
                    latest_score_percent=90,
                    attempts_count=1,
                    stars_earned=3,
                    xp_awarded=30,
                    coins_awarded=10,
                    first_completed_at=today,
                    last_attempted_at=today,
                )
            )

        db.commit()

        # Sync existing rewards/badges for s1 via /student/games/hub (grants WORD_WIZARD, PERFECT_SCORE, etc.)
        settings = get_settings()
        tok1, _ = create_student_access_token(
            student_id=s1.id, class_level=s1.class_level, full_name=s1.full_name, settings=settings
        )
        tok2, _ = create_student_access_token(
            student_id=s2.id, class_level=s2.class_level, full_name=s2.full_name, settings=settings
        )
        tok3, _ = create_student_access_token(
            student_id=s3.id, class_level=s3.class_level, full_name=s3.full_name, settings=settings
        )

        hub_res = client.get("/api/v1/student/games/hub", headers={"Authorization": f"Bearer {tok1}"})
        assert hub_res.status_code == 200

        # Fetch student 1 achievements
        res1 = client.get("/api/v1/student/achievements", headers={"Authorization": f"Bearer {tok1}"})
        assert res1.status_code == 200, res1.text
        data1 = res1.json()
        assert data1["privacy_default_name"] == "Ananya"
        assert data1["privacy_first_name"] == "Ananya"

        by_key = {a["achievement_key"]: a for a in data1["achievements"]}
        categories = {a["category"] for a in data1["achievements"]}

        # Verify ALL 9 categories exist for Student 1!
        expected_categories = {
            "live_quiz_full_marks",
            "live_quiz_top_three",
            "special_badge",
            "streak_milestone",
            "world_complete",
            "ultimate_adventure",
            "module_master",
            "course_complete",
            "level_milestone",
        }
        assert expected_categories.issubset(categories), f"Missing categories: {expected_categories - categories}"

        # Verify active quiz did NOT generate achievement
        assert f"live_quiz_full:{lq_active.id}" not in by_key
        assert f"live_quiz_rank:{lq_active.id}" not in by_key
        assert f"live_quiz_full:{lq_done.id}" in by_key
        assert by_key[f"live_quiz_rank:{lq_done.id}"]["template_key"] == "quiz_rank_1"
        assert by_key[f"live_quiz_rank:{lq_done.id}"]["coins_earned"] == 0

        # Verify Streak 7 exists, Streak 30 does NOT, Level 5 exists, Level 6 does NOT (ordinary level omitted!)
        assert "streak:7" in by_key
        assert "streak:30" not in by_key
        assert by_key["streak:7"]["xp_earned"] == 0
        assert by_key["streak:7"]["coins_earned"] == 0
        assert "level_milestone:5" in by_key
        assert "level_milestone:6" not in by_key

        # Verify Course Achiever & Reading Master & Ultimate Champion
        assert f"course_complete:{course_done.id}:{batch_done.id}" in by_key
        assert f"course_complete:{course_active.id}:{batch_active.id}" not in by_key
        assert by_key[f"course_complete:{course_done.id}:{batch_done.id}"]["template_key"] == "course_abacus"
        assert "Abacus Mastery" in by_key[f"course_complete:{course_done.id}:{batch_done.id}"]["title_en"]

        assert by_key["module_master:reading"]["template_key"] == "module_reading"
        assert "Reading Practice" in by_key["module_master:reading"]["title_en"]

        # Verify distinct Dino illustrations across badges (NEVER all Royal Crown!)
        assert by_key["badge:WORD_WIZARD"]["template_key"] == "badge_word_wizard"
        assert by_key["badge:WORD_WIZARD"]["title_en"] == "Word Wizard"
        assert by_key["badge:PERFECT_SCORE"]["template_key"] == "badge_perfect_trophy"
        assert by_key["level_milestone:5"]["template_key"] == "level_legend"

        # Verify passive GET never dumps a multi-popup cascade (at most 1 queued popup)
        assert len(data1["uncelebrated_queue"]) <= 1

        # Verify Ultimate Dino Champion (10 worlds, 100 rounds)
        assert by_key["ultimate_adventure:100"]["template_key"] == "ultimate_champion"
        assert by_key["ultimate_adventure:100"]["rounds_completed"] == 100

        # Verify Student 2 got Rank 2 Silver and Student 3 got Rank 3 Bronze (and neither got Full Marks)
        res2 = client.get("/api/v1/student/achievements", headers={"Authorization": f"Bearer {tok2}"}).json()
        res3 = client.get("/api/v1/student/achievements", headers={"Authorization": f"Bearer {tok3}"}).json()
        s2_keys = {a["achievement_key"]: a for a in res2["achievements"]}
        s3_keys = {a["achievement_key"]: a for a in res3["achievements"]}
        assert s2_keys[f"live_quiz_rank:{lq_done.id}"]["template_key"] == "quiz_rank_2"
        assert f"live_quiz_full:{lq_done.id}" not in s2_keys
        assert s3_keys[f"live_quiz_rank:{lq_done.id}"]["template_key"] == "quiz_rank_3"

        # Verify deduplication on re-sync + Celebrate clears queue + Sharing never creates extra XP/coins
        xp_before = client.get("/api/v1/student/games/hub", headers={"Authorization": f"Bearer {tok1}"}).json()["progress"]["total_xp"]
        sync2 = client.post("/api/v1/student/achievements/sync", headers={"Authorization": f"Bearer {tok1}"}).json()
        assert sync2["newly_unlocked_count"] == 0
        assert sync2["total_count"] == data1["total_count"]

        first_ach_id = data1["achievements"][0]["id"]
        cel_res = client.post(
            f"/api/v1/student/achievements/{first_ach_id}/celebrate",
            headers={"Authorization": f"Bearer {tok1}"},
        )
        assert cel_res.status_code == 200
        assert cel_res.json()["achievement"]["celebrated_at"] is not None

        sh_res = client.post(
            f"/api/v1/student/achievements/{first_ach_id}/shared",
            json={"platform": "whatsapp", "name_mode": "first_name"},
            headers={"Authorization": f"Bearer {tok1}"},
        )
        assert sh_res.status_code == 200
        assert sh_res.json()["achievement"]["shared_count"] == 1

        # Cross-student authorization check: Student 2 cannot celebrate or share Student 1's achievement!
        forbidden = client.post(
            f"/api/v1/student/achievements/{first_ach_id}/celebrate",
            headers={"Authorization": f"Bearer {tok2}"},
        )
        assert forbidden.status_code == 404

        xp_after = client.get("/api/v1/student/games/hub", headers={"Authorization": f"Bearer {tok1}"}).json()["progress"]["total_xp"]
        assert xp_after == xp_before

    finally:
        # Clean up ONLY the isolated test entities created during this test
        for cid in created_class_ids:
            obj = db.get(AcademyClass, cid)
            if obj:
                db.delete(obj)
        db.flush()
        for coid in created_course_ids:
            obj = db.get(Course, coid)
            if obj:
                db.delete(obj)
        db.flush()
        for sid in created_student_ids:
            obj = db.get(Student, sid)
            if obj:
                db.delete(obj)
        db.commit()
        db.close()
