"""Comprehensive E2E tests for Live Quiz Mastery Stars, Trophy Milestones, Trophy Room & Quiz Journey."""

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from app.core.config import get_settings
from app.core.security import create_student_access_token, create_teacher_session_token, hash_password
from app.db.session import SessionLocal
from app.main import app
from app.models.academy import (
    AcademyAssignment,
    AcademyClass,
    AcademyClassEntitlement,
    AcademyLiveParticipant,
    AcademyLiveQuiz,
    AcademyLiveQuizResponse,
    AcademyLiveSession,
    AcademyXpTransaction,
)
from app.models.courses import Course, CourseBatch
from app.models.mastery import StudentMasteryQuizRecord, StudentTrophyMilestone
from app.models.student import Student
from app.models.teacher import TeacherAccount, TeacherClassAssignment
from app.services.mastery_service import calculate_quiz_mastery_stars, sync_student_trophy_milestones

IST_ZONE = ZoneInfo("Asia/Kolkata")
PREFIX = "MasteryQuizTest"
T_USER = "mastery_quiz_teacher"
PHONES = ["9888800001", "9888800002", "9888800003"]


def _cleanup() -> None:
    with SessionLocal() as db:
        sids = list(db.execute(select(Student.id).where(Student.phone_number.in_(PHONES))).scalars().all())
        if sids:
            db.execute(delete(StudentTrophyMilestone).where(StudentTrophyMilestone.student_id.in_(sids)))
            db.execute(delete(StudentMasteryQuizRecord).where(StudentMasteryQuizRecord.student_id.in_(sids)))
            db.execute(delete(AcademyLiveQuizResponse).where(AcademyLiveQuizResponse.student_id.in_(sids)))
            db.execute(delete(AcademyXpTransaction).where(AcademyXpTransaction.student_id.in_(sids)))

        cids = list(db.execute(select(AcademyClass.id).where(AcademyClass.chapter.like(f"{PREFIX}%"))).scalars().all())
        if cids:
            sess_ids = list(
                db.execute(select(AcademyLiveSession.id).where(AcademyLiveSession.class_id.in_(cids))).scalars().all()
            )
            if sess_ids:
                lq_ids = list(
                    db.execute(select(AcademyLiveQuiz.id).where(AcademyLiveQuiz.live_session_id.in_(sess_ids))).scalars().all()
                )
                if lq_ids:
                    db.execute(delete(AcademyLiveQuizResponse).where(AcademyLiveQuizResponse.live_quiz_id.in_(lq_ids)))
                    db.execute(delete(AcademyLiveQuiz).where(AcademyLiveQuiz.id.in_(lq_ids)))
                db.execute(delete(AcademyLiveParticipant).where(AcademyLiveParticipant.session_id.in_(sess_ids)))
                db.execute(delete(AcademyLiveSession).where(AcademyLiveSession.id.in_(sess_ids)))
            db.execute(delete(AcademyAssignment).where(AcademyAssignment.academy_class_id.in_(cids)))
            db.execute(delete(AcademyClassEntitlement).where(AcademyClassEntitlement.class_id.in_(cids)))
            db.execute(delete(TeacherClassAssignment).where(TeacherClassAssignment.academy_class_id.in_(cids)))
            db.execute(delete(AcademyClass).where(AcademyClass.id.in_(cids)))

        course_ids = list(db.execute(select(Course.id).where(Course.code.like(f"{PREFIX}%"))).scalars().all())
        if course_ids:
            db.execute(delete(CourseBatch).where(CourseBatch.course_id.in_(course_ids)))
            db.execute(delete(Course).where(Course.id.in_(course_ids)))

        t = db.execute(select(TeacherAccount).where(TeacherAccount.username == T_USER)).scalar_one_or_none()
        if t:
            db.execute(delete(AcademyAssignment).where(AcademyAssignment.teacher_id == t.id))
            db.execute(delete(TeacherAccount).where(TeacherAccount.id == t.id))
        if sids:
            db.execute(delete(Student).where(Student.id.in_(sids)))
        db.commit()


def test_mastery_star_thresholds_unit() -> None:
    assert calculate_quiz_mastery_stars(5, 5) == 3
    assert calculate_quiz_mastery_stars(4, 5) == 2
    assert calculate_quiz_mastery_stars(3, 5) == 1
    assert calculate_quiz_mastery_stars(2, 5) == 0
    assert calculate_quiz_mastery_stars(1, 5) == 0
    assert calculate_quiz_mastery_stars(0, 5) == 0
    assert calculate_quiz_mastery_stars(0, 0) == 0
    assert calculate_quiz_mastery_stars(10, 10) == 3
    assert calculate_quiz_mastery_stars(8, 10) == 2
    assert calculate_quiz_mastery_stars(6, 10) == 1
    assert calculate_quiz_mastery_stars(5, 10) == 0


def test_live_quiz_mastery_and_trophy_room_e2e() -> None:
    _cleanup()
    settings = get_settings()
    client = TestClient(app)

    try:
        with SessionLocal() as db:
            teacher = TeacherAccount(
                username=T_USER,
                email="mastery_teacher@example.com",
                full_name="Mastery Teacher",
                password_hash=hash_password("Teacher@2026!"),
                is_active=True,
                must_change_password=False,
            )
            db.add(teacher)
            db.flush()

            stu1 = Student(
                full_name="Aarav Tester",
                phone_number=PHONES[0],
                class_level=5,
            )
            stu2 = Student(
                full_name="Diya Learner",
                phone_number=PHONES[1],
                class_level=5,
            )
            stu_other = Student(
                full_name="Wrong Grade Student",
                phone_number=PHONES[2],
                class_level=8,
            )
            db.add_all([stu1, stu2, stu_other])
            db.flush()

            now = datetime.now(timezone.utc)
            cls = AcademyClass(
                code=f"{PREFIX}-C5",
                title="Speed Multiplication Live",
                class_type="live",
                class_level=5,
                board="CBSE",
                subject="Maths",
                chapter=f"{PREFIX} Ch1",
                topic="Speed Multiplication",
                teacher_id=teacher.id,
                teacher_name=teacher.full_name,
                scheduled_at=now,
                end_at=now + timedelta(minutes=45),
                duration_minutes=45,
                status="scheduled",
                is_published=True,
            )
            db.add(cls)
            db.flush()

            db.add(TeacherClassAssignment(academy_class_id=cls.id, teacher_id=teacher.id, assigned_by_admin="pytest"))
            db.add_all(
                [
                    AcademyClassEntitlement(class_id=cls.id, student_id=stu1.id, xp_paid=0, status="active"),
                    AcademyClassEntitlement(class_id=cls.id, student_id=stu2.id, xp_paid=0, status="active"),
                ]
            )
            db.commit()

            t_tok, _ = create_teacher_session_token(db, teacher, settings, remember_me=True)
            s1_tok, _ = create_student_access_token(
                student_id=stu1.id, class_level=stu1.class_level, full_name=stu1.full_name, settings=settings
            )
            s2_tok, _ = create_student_access_token(
                student_id=stu2.id, class_level=stu2.class_level, full_name=stu2.full_name, settings=settings
            )
            other_tok, _ = create_student_access_token(
                student_id=stu_other.id,
                class_level=stu_other.class_level,
                full_name=stu_other.full_name,
                settings=settings,
            )
            cls_id = cls.id
            s1_id = stu1.id
            s2_id = stu2.id

        t_hdr = {"Authorization": f"Bearer {t_tok}"}
        s1_hdr = {"Authorization": f"Bearer {s1_tok}"}
        s2_hdr = {"Authorization": f"Bearer {s2_tok}"}
        other_hdr = {"Authorization": f"Bearer {other_tok}"}

        # 1. Class initially shows Not Created in Teacher My Classes
        r_cls = client.get("/api/v1/teacher/classes", headers=t_hdr)
        assert r_cls.status_code == 200
        my_cls = next(c for c in r_cls.json()["assigned_classes"] if c["id"] == cls_id)
        assert my_cls["quiz_status_label"] == "Not Created"
        assert my_cls["quiz_count"] == 0

        # 2. Save Draft quiz -> cannot launch live while Draft
        qs_payload = [
            {
                "question_en": f"Question {i+1}: What is {i+2} x 10?",
                "options_en": [str((i + 2) * 10), "11", "22", "33"],
                "correct_index": 0,
                "explanation_en": f"{i+2} times 10 is {(i+2)*10}",
                "points": 10,
                "time_limit_sec": 30,
            }
            for i in range(5)
        ]
        r_draft = client.post(
            "/api/v1/teacher/academy/assignments",
            headers=t_hdr,
            json={
                "academy_class_id": cls_id,
                "kind": "quiz",
                "class_level": 5,
                "board": "CBSE",
                "subject": "Maths",
                "chapter": "Ch 1",
                "topic": "Speed Multiplication",
                "title": "Speed Multiplication Quiz",
                "points_per_question": 10,
                "time_limit_sec": 30,
                "publish": False,
                "questions": qs_payload,
            },
        )
        assert r_draft.status_code == 201
        quiz_id = r_draft.json()["id"]
        assert r_draft.json()["status"] == "draft"

        # Class card now shows Draft status
        r_cls2 = client.get("/api/v1/teacher/classes", headers=t_hdr)
        my_cls2 = next(c for c in r_cls2.json()["assigned_classes"] if c["id"] == cls_id)
        assert my_cls2["quiz_status_label"] == "Draft"
        assert my_cls2["draft_quiz_count"] == 1

        # Start live session
        r_start = client.post(
            f"/api/v1/teacher/live/{cls_id}/start",
            headers=t_hdr,
            json={"camera_active": False, "mic_active": True},
        )
        assert r_start.status_code == 200

        # Draft quiz must NOT be available or launchable
        r_avail_draft = client.get(f"/api/v1/teacher/live/{cls_id}/quiz/available", headers=t_hdr)
        assert all(q["id"] != quiz_id for q in r_avail_draft.json())
        r_launch_draft = client.post(
            f"/api/v1/teacher/live/{cls_id}/quiz/launch",
            headers=t_hdr,
            json={"assignment_id": quiz_id, "auto_start_first": True},
        )
        assert r_launch_draft.status_code == 400

        # 3. Publish Quiz as Ready + reorder Q1 & Q2
        reordered = [qs_payload[1], qs_payload[0], qs_payload[2], qs_payload[3], qs_payload[4]]
        r_pub = client.put(
            f"/api/v1/teacher/academy/assignments/{quiz_id}",
            headers=t_hdr,
            json={
                "academy_class_id": cls_id,
                "kind": "quiz",
                "class_level": 5,
                "board": "CBSE",
                "subject": "Maths",
                "chapter": "Ch 1",
                "topic": "Speed Multiplication",
                "title": "Speed Multiplication Quiz",
                "points_per_question": 10,
                "time_limit_sec": 30,
                "publish": True,
                "questions": reordered,
            },
        )
        assert r_pub.status_code == 200
        assert r_pub.json()["status"] == "published"

        # Class card now shows Ready status
        r_cls3 = client.get("/api/v1/teacher/classes", headers=t_hdr)
        my_cls3 = next(c for c in r_cls3.json()["assigned_classes"] if c["id"] == cls_id)
        assert my_cls3["quiz_status_label"] == "Ready"
        assert my_cls3["ready_quiz_count"] == 1

        # Students join live classroom
        assert client.post(f"/api/v1/student/live/{cls_id}/join", headers=s1_hdr).status_code == 200
        assert client.post(f"/api/v1/student/live/{cls_id}/join", headers=s2_hdr).status_code == 200
        # Unauthorized student cannot join live quiz
        assert client.post(f"/api/v1/student/live/{cls_id}/quiz/join", headers=other_hdr).status_code == 403

        # 4. Launch Quiz Live + check duplicate launch prevention (409)
        r_launch = client.post(
            f"/api/v1/teacher/live/{cls_id}/quiz/launch",
            headers=t_hdr,
            json={"assignment_id": quiz_id, "auto_start_first": True},
        )
        assert r_launch.status_code == 200
        lq_state = r_launch.json()
        lq_id = lq_state["live_quiz_id"]
        assert lq_state["total_questions"] == 5

        r_dup = client.post(
            f"/api/v1/teacher/live/{cls_id}/quiz/launch",
            headers=t_hdr,
            json={"assignment_id": quiz_id, "auto_start_first": True},
        )
        assert r_dup.status_code == 409

        # Students click Join Quiz
        rj1 = client.post(f"/api/v1/student/live/{cls_id}/quiz/join", headers=s1_hdr)
        assert rj1.status_code == 200 and rj1.json()["self_joined"] is True
        rj2 = client.post(f"/api/v1/student/live/{cls_id}/quiz/join", headers=s2_hdr)
        assert rj2.status_code == 200 and rj2.json()["joined_count"] == 2

        # 5. Play all 5 questions: Stu1 answers 5/5 right (3 stars), Stu2 answers 1 right, 1 wrong, 3 unanswered (0 stars)
        for q_idx in range(5):
            r_sub1 = client.post(
                f"/api/v1/student/live/{cls_id}/quiz/submit",
                headers=s1_hdr,
                json={"question_index": q_idx, "selected_index": 0},
            )
            assert r_sub1.status_code == 200
            # Duplicate submit blocked
            assert (
                client.post(
                    f"/api/v1/student/live/{cls_id}/quiz/submit",
                    headers=s1_hdr,
                    json={"question_index": q_idx, "selected_index": 0},
                ).status_code
                == 409
            )
            if q_idx == 0:
                assert (
                    client.post(
                        f"/api/v1/student/live/{cls_id}/quiz/submit",
                        headers=s2_hdr,
                        json={"question_index": 0, "selected_index": 0},
                    ).status_code
                    == 200
                )
            elif q_idx == 1:
                assert (
                    client.post(
                        f"/api/v1/student/live/{cls_id}/quiz/submit",
                        headers=s2_hdr,
                        json={"question_index": 1, "selected_index": 2},
                    ).status_code
                    == 200
                )

            r_next = client.post(
                f"/api/v1/teacher/live/{cls_id}/quiz/action",
                headers=t_hdr,
                json={"action": "next_question"},
            )
            assert r_next.status_code == 200

        # Finalize verification: Stu1 got 5/5 -> 3 Mastery Stars; Stu2 got 1/5 -> 0 Mastery Stars
        res1 = client.get(f"/api/v1/student/academy/mastery/quizzes/{lq_id}/result", headers=s1_hdr)
        assert res1.status_code == 200
        d1 = res1.json()
        assert d1["correct_answers"] == 5
        assert d1["accuracy_percent"] == 100
        assert d1["stars_earned"] == 3
        assert d1["today_stars"] == 3
        assert d1["total_mastery_stars"] == 3
        assert d1["next_trophy"]["code"] == "BRONZE_MASTER"
        assert d1["next_trophy"]["stars_remaining"] == 27
        assert all(it["status"] == "correct" for it in d1["answer_review"])

        # Re-fetching must remain idempotent (still 3 stars total, zero duplicates)
        res1_again = client.get(f"/api/v1/student/academy/mastery/quizzes/{lq_id}/result", headers=s1_hdr)
        assert res1_again.status_code == 200
        assert res1_again.json()["total_mastery_stars"] == 3

        res2 = client.get(f"/api/v1/student/academy/mastery/quizzes/{lq_id}/result", headers=s2_hdr)
        assert res2.status_code == 200
        d2 = res2.json()
        assert d2["stars_earned"] == 0
        assert "Keep going" in d2["encouraging_message_en"]
        statuses = [it["status"] for it in d2["answer_review"]]
        assert statuses == ["correct", "incorrect", "unanswered", "unanswered", "unanswered"]

        # Unauthorized student cannot read Stu1's quiz result
        assert client.get(f"/api/v1/student/academy/mastery/quizzes/{lq_id}/result", headers=other_hdr).status_code == 404

        # 6. Trophy Room & Cumulative Milestone Progression (30 / 60 / 120 / 180 / 270)
        with SessionLocal() as db:
            # Add synthetic past quiz mastery records for Stu1 summing to 120 stars (unlocks 30, 60, 120!)
            # Need 117 more stars across extra quizzes? Instead add helper records directly on additional dummy completed quizzes
            extra_stars = [3] * 39  # 39 * 3 = 117 + 3 = 120 stars!
            for idx_e, st_cnt in enumerate(extra_stars):
                dummy_lq = AcademyLiveQuiz(
                    live_session_id=lq_state.get("live_session_id") or db.execute(select(AcademyLiveQuiz.live_session_id).where(AcademyLiveQuiz.id == lq_id)).scalar_one(),
                    class_id=cls_id,
                    title=f"Practice Live Quiz {idx_e}",
                    status="completed",
                    questions_snapshot_json=[],
                )
                db.add(dummy_lq)
                db.flush()
                db.add(
                    StudentMasteryQuizRecord(
                        student_id=s1_id,
                        live_quiz_id=dummy_lq.id,
                        class_id=cls_id,
                        quiz_title=f"Practice Live Quiz {idx_e}",
                        topic="Multiplication",
                        correct_answers=5,
                        total_questions=5,
                        accuracy_percent=100,
                        stars_earned=st_cnt,
                        xp_earned=50,
                    )
                )
            sync_student_trophy_milestones(db, s1_id)
            db.commit()

        r_room = client.get("/api/v1/student/academy/mastery/trophy-room", headers=s1_hdr)
        assert r_room.status_code == 200
        room = r_room.json()
        assert room["total_mastery_stars"] == 120
        assert room["unlocked_count"] == 3
        unlocked_codes = [t["code"] for t in room["trophies"] if t["unlocked"]]
        assert unlocked_codes == ["BRONZE_MASTER", "SILVER_MASTER", "GOLDEN_MASTER"]
        assert room["next_trophy"]["code"] == "DIAMOND_MASTER"
        assert room["next_trophy"]["stars_remaining"] == 60

        # Acknowledge celebration idempotently
        r_cel = client.post("/api/v1/student/academy/mastery/trophies/BRONZE_MASTER/celebrate", headers=s1_hdr)
        assert r_cel.status_code == 200 and r_cel.json()["ok"] is True

        # Quiz Journey 3 sections data check
        r_jour = client.get("/api/v1/student/academy/mastery/quiz-journey", headers=s1_hdr)
        assert r_jour.status_code == 200
        jour = r_jour.json()
        assert jour["total_mastery_stars"] == 120
        assert jour["quizzes_completed"] == 40
        assert len(jour["daily_star_history"]) == 14
        assert len(jour["milestones"]) == 5

        # Unlock remaining Diamond (180) and Legendary (270) milestones cleanly
        with SessionLocal() as db:
            base_sess_id = lq_state.get("live_session_id") or db.execute(
                select(AcademyLiveQuiz.live_session_id).where(AcademyLiveQuiz.id == lq_id)
            ).scalar_one()
            for idx_e in range(50):  # 50 * 3 = 150 -> total 270 stars!
                dummy_lq = AcademyLiveQuiz(
                    live_session_id=base_sess_id,
                    class_id=cls_id,
                    title=f"Master Quiz {idx_e}",
                    status="completed",
                    questions_snapshot_json=[],
                )
                db.add(dummy_lq)
                db.flush()
                db.add(
                    StudentMasteryQuizRecord(
                        student_id=s1_id,
                        live_quiz_id=dummy_lq.id,
                        class_id=cls_id,
                        quiz_title=f"Master Quiz {idx_e}",
                        topic="Division",
                        correct_answers=5,
                        total_questions=5,
                        accuracy_percent=100,
                        stars_earned=3,
                        xp_earned=50,
                    )
                )
            sync_student_trophy_milestones(db, s1_id)
            db.commit()

        r_room2 = client.get("/api/v1/student/academy/mastery/trophy-room", headers=s1_hdr)
        assert r_room2.status_code == 200
        room2 = r_room2.json()
        assert room2["total_mastery_stars"] == 270
        assert room2["unlocked_count"] == 5
        assert room2["next_trophy"]["all_unlocked"] is True

        # Preserve existing XP ranking check for connected live class roster
        r_roster = client.get(f"/api/v1/teacher/live/{cls_id}/roster", headers=t_hdr)
        assert r_roster.status_code == 200
        test_roster = [e for e in r_roster.json()["roster"] if e["student_id"] in (s1_id, s2_id)]
        xp_vals = [entry["total_xp"] for entry in test_roster]
        assert xp_vals == sorted(xp_vals, reverse=True)
        assert xp_vals == [50, 10]
    finally:
        _cleanup()


def test_course_batch_quiz_save_and_ice_servers_e2e() -> None:
    """Verify Course+Batch quiz Save & Ready never 500s on Course.name and /live/ice-servers works."""
    _cleanup()
    settings = get_settings()
    client = TestClient(app)
    try:
        with SessionLocal() as db:
            teacher = TeacherAccount(
                username=T_USER,
                email="mastery_teacher@example.com",
                full_name="Mastery Teacher",
                password_hash=hash_password("Teacher@2026!"),
                is_active=True,
                must_change_password=False,
            )
            db.add(teacher)
            db.flush()

            stu = Student(full_name="Course Batch Tester", phone_number=PHONES[0], class_level=6)
            db.add(stu)
            db.flush()

            course = Course(
                code=f"{PREFIX}-VEDIC",
                name="Vedic Maths Regression",
                tamil_name="வேத கணிதம்",
                is_active=True,
            )
            db.add(course)
            db.flush()

            batch = CourseBatch(
                course_id=course.id,
                batch_code=f"{PREFIX}-BATCH-A",
                batch_name="Batch Alpha",
                teacher_id=teacher.id,
                capacity=25,
                status="active",
            )
            db.add(batch)
            db.flush()

            now = datetime.now(timezone.utc)
            cls = AcademyClass(
                code=f"{PREFIX}-CB-1",
                title="Vedic Speed Session",
                class_type="live",
                class_level=6,
                board="Course Batch",
                subject="Vedic Maths Regression",
                chapter=f"{PREFIX} CBCh1",
                topic="Base 100 Multiply",
                course_id=course.id,
                batch_id=batch.id,
                teacher_id=teacher.id,
                teacher_name=teacher.full_name,
                scheduled_at=now,
                end_at=now + timedelta(minutes=45),
                duration_minutes=45,
                status="scheduled",
                is_published=True,
            )
            db.add(cls)
            db.flush()
            db.add(TeacherClassAssignment(academy_class_id=cls.id, teacher_id=teacher.id, assigned_by_admin="pytest"))
            db.commit()

            t_tok, _ = create_teacher_session_token(db, teacher, settings, remember_me=True)
            s_tok, _ = create_student_access_token(
                student_id=stu.id, class_level=stu.class_level, full_name=stu.full_name, settings=settings
            )
            cls_id = cls.id

        t_hdr = {"Authorization": f"Bearer {t_tok}"}
        s_hdr = {"Authorization": f"Bearer {s_tok}"}

        # 1. Verify /api/v1/live/ice-servers requires auth & returns safe STUN/TURN config
        assert client.get("/api/v1/live/ice-servers").status_code == 401
        r_ice_t = client.get("/api/v1/live/ice-servers", headers=t_hdr)
        assert r_ice_t.status_code == 200
        ice_body = r_ice_t.json()
        assert len(ice_body["iceServers"]) >= 1
        assert "has_turn" in ice_body
        r_ice_s = client.get("/api/v1/live/ice-servers", headers=s_hdr)
        assert r_ice_s.status_code == 200

        # 2. Save & Ready quiz on Course+Batch class (regression check for Course.name vs Course.course_name)
        r_create = client.post(
            "/api/v1/teacher/academy/assignments",
            headers=t_hdr,
            json={
                "academy_class_id": cls_id,
                "kind": "quiz",
                "class_level": 6,
                "board": "Course Batch",
                "subject": "Vedic Maths Regression",
                "topic": "Base 100 Multiply",
                "title": "CB Speed Quiz",
                "points_per_question": 10,
                "time_limit_sec": 30,
                "publish": True,
                "questions": [
                    {
                        "question_en": "98 x 97 = ?",
                        "options_en": ["9506", "9406", "9606", "9306"],
                        "correct_index": 0,
                        "points": 10,
                        "time_limit_sec": 30,
                    }
                ],
            },
        )
        assert r_create.status_code == 201
        created = r_create.json()
        assert created["is_published"] is True
        assert created["course_name"] == "Vedic Maths Regression"
        assert created["batch_name"] == "Batch Alpha"

        r_list = client.get("/api/v1/teacher/academy/assignments?kind=quiz", headers=t_hdr)
        assert r_list.status_code == 200
        assert any(it["id"] == created["id"] and it["course_name"] == "Vedic Maths Regression" for it in r_list.json())

        r_avail = client.get(f"/api/v1/teacher/live/{cls_id}/quiz/available", headers=t_hdr)
        assert r_avail.status_code == 200
        avail = r_avail.json()
        assert len(avail) == 1
        assert avail[0]["id"] == created["id"]

        # 3. Teacher starts live class & successfully launches the saved quiz
        r_start = client.post(
            f"/api/v1/teacher/live/{cls_id}/start",
            headers=t_hdr,
            json={"camera_active": False, "mic_active": True},
        )
        assert r_start.status_code == 200
        r_launch = client.post(
            f"/api/v1/teacher/live/{cls_id}/quiz/launch",
            headers=t_hdr,
            json={"assignment_id": created["id"], "auto_start_first": True},
        )
        assert r_launch.status_code == 200
        assert r_launch.json()["status"] == "active"
    finally:
        _cleanup()
