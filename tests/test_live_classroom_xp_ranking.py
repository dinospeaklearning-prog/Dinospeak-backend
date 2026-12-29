"""Integration tests for Live Classroom Real-Time Student XP Ranking and Live Quiz XP awarding."""

from datetime import datetime
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient
from sqlalchemy import delete, func, select

from app.core.config import get_settings
from app.core.security import create_student_access_token
from app.db.session import SessionLocal
from app.main import app
from app.models.academy import (
    AcademyAssignment,
    AcademyClass,
    AcademyClassEntitlement,
    AcademyLiveAttendance,
    AcademyLiveChatMessage,
    AcademyLiveParticipant,
    AcademyLiveQuiz,
    AcademyLiveQuizResponse,
    AcademyLiveSession,
    AcademyLiveSignal,
    AcademySubmission,
    AcademyXpTransaction,
)
from app.models.student import Student
from app.models.teacher import AcademyClassHistory, TeacherAccount, TeacherClassAssignment

IST_ZONE = ZoneInfo("Asia/Kolkata")
TEACHER_USER = "live_xp_rank_teacher"
CHAPTER_PREFIX = "LiveXpRankTest"
TEST_PHONES = ["9887766101", "9887766102", "9887766103"]


def _cleanup() -> None:
    with SessionLocal() as db:
        tids = list(
            db.execute(select(TeacherAccount.id).where(TeacherAccount.username == TEACHER_USER)).scalars().all()
        )
        cids = list(
            db.execute(select(AcademyClass.id).where(AcademyClass.chapter.like(f"{CHAPTER_PREFIX}%"))).scalars().all()
        )
        if tids:
            cids.extend(
                db.execute(
                    select(TeacherClassAssignment.academy_class_id).where(TeacherClassAssignment.teacher_id.in_(tids))
                ).scalars().all()
            )
            cids.extend(db.execute(select(AcademyClass.id).where(AcademyClass.teacher_id.in_(tids))).scalars().all())
        uniq_cids = list(set(cids))
        if uniq_cids:
            sess_ids = list(
                db.execute(select(AcademyLiveSession.id).where(AcademyLiveSession.class_id.in_(uniq_cids))).scalars().all()
            )
            if sess_ids:
                lq_ids = list(
                    db.execute(select(AcademyLiveQuiz.id).where(AcademyLiveQuiz.live_session_id.in_(sess_ids))).scalars().all()
                )
                if lq_ids:
                    db.execute(delete(AcademyLiveQuizResponse).where(AcademyLiveQuizResponse.live_quiz_id.in_(lq_ids)))
                    db.execute(delete(AcademyLiveQuiz).where(AcademyLiveQuiz.id.in_(lq_ids)))
                db.execute(delete(AcademyLiveSignal).where(AcademyLiveSignal.session_id.in_(sess_ids)))
                db.execute(delete(AcademyLiveChatMessage).where(AcademyLiveChatMessage.session_id.in_(sess_ids)))
                db.execute(delete(AcademyLiveParticipant).where(AcademyLiveParticipant.session_id.in_(sess_ids)))
                db.execute(delete(AcademyLiveSession).where(AcademyLiveSession.id.in_(sess_ids)))
            db.execute(delete(AcademyLiveAttendance).where(AcademyLiveAttendance.class_id.in_(uniq_cids)))
            db.execute(delete(AcademyClassEntitlement).where(AcademyClassEntitlement.class_id.in_(uniq_cids)))
            db.execute(delete(AcademyClassHistory).where(AcademyClassHistory.class_id.in_(uniq_cids)))
            db.execute(delete(TeacherClassAssignment).where(TeacherClassAssignment.academy_class_id.in_(uniq_cids)))
            db.execute(delete(AcademyClass).where(AcademyClass.id.in_(uniq_cids)))

        sids = list(
            db.execute(select(Student.id).where(Student.phone_number.in_(TEST_PHONES))).scalars().all()
        )
        if sids:
            db.execute(delete(AcademyXpTransaction).where(AcademyXpTransaction.student_id.in_(sids)))

        a_ids = list(
            db.execute(select(AcademyAssignment.id).where(AcademyAssignment.title.like(f"{CHAPTER_PREFIX}%"))).scalars().all()
        )
        if a_ids:
            db.execute(delete(AcademySubmission).where(AcademySubmission.assignment_id.in_(a_ids)))
            db.execute(delete(AcademyAssignment).where(AcademyAssignment.id.in_(a_ids)))

        if tids:
            db.execute(delete(TeacherAccount).where(TeacherAccount.id.in_(tids)))
        db.execute(delete(Student).where(Student.phone_number.in_(TEST_PHONES)))
        db.commit()


def test_live_classroom_xp_ranking_and_live_quiz_xp_award() -> None:
    _cleanup()
    settings = get_settings()
    today_ist = datetime.now(IST_ZONE).date().strftime("%Y-%m-%d")

    try:
        with TestClient(app) as client:
            adm = client.post(
                "/api/v1/admin/login",
                json={"username": settings.ADMIN_USERNAME, "password": settings.ADMIN_PASSWORD},
            )
            assert adm.status_code == 200, adm.text
            adm_hdr = {"Authorization": f"Bearer {adm.json()['access_token']}"}

            t_res = client.post(
                "/api/v1/admin/teachers",
                headers=adm_hdr,
                json={
                    "full_name": "Live XP Teacher",
                    "username": TEACHER_USER,
                    "email": "livexp.teacher@dinospeak.test",
                    "password": "LiveXp#Pass123",
                    "confirm_password": "LiveXp#Pass123",
                    "subject_specialty": "English",
                    "eligible_classes": [8],
                    "board_preference": "Tamil Nadu State Board",
                    "phone_number": "9887766000",
                    "preferred_language": "en",
                    "is_active": True,
                },
            )
            assert t_res.status_code == 201, t_res.text
            teacher_id = int(t_res.json()["teacher"]["id"])

            t_login = client.post(
                "/api/v1/teacher/login",
                json={"identifier": TEACHER_USER, "password": "LiveXp#Pass123", "remember_me": True},
            )
            assert t_login.status_code == 200, t_login.text
            t_hdr = {"Authorization": f"Bearer {t_login.json()['access_token']}"}

            # Create 3 Class 8 students with starting XP: Charlie (50), Bella (20), Aarav (0)
            student_rows: list[tuple[int, dict[str, str], str]] = []
            with SessionLocal() as db:
                objs = [
                    Student(full_name="Aarav Rank", email="aarav.rank@dinospeak.test", phone_number=TEST_PHONES[0], class_level=8),
                    Student(full_name="Bella Rank", email="bella.rank@dinospeak.test", phone_number=TEST_PHONES[1], class_level=8),
                    Student(full_name="Charlie Rank", email="charlie.rank@dinospeak.test", phone_number=TEST_PHONES[2], class_level=8),
                ]
                db.add_all(objs)
                db.commit()
                for st in objs:
                    db.refresh(st)
                # Seed baseline XP transactions for Bella (+20) and Charlie (+50)
                db.add_all(
                    [
                        AcademyXpTransaction(
                            student_id=objs[1].id,
                            tx_type="reward",
                            amount=20,
                            description="Baseline seed_bella XP",
                        ),
                        AcademyXpTransaction(
                            student_id=objs[2].id,
                            tx_type="reward",
                            amount=50,
                            description="Baseline seed_charlie XP",
                        ),
                    ]
                )
                db.commit()
                for st in objs:
                    tok, _ = create_student_access_token(
                        student_id=st.id,
                        full_name=st.full_name,
                        class_level=st.class_level,
                        settings=settings,
                    )
                    student_rows.append((st.id, {"Authorization": f"Bearer {tok}"}, st.full_name))

            aarav_id, aarav_hdr, _ = student_rows[0]
            bella_id, bella_hdr, _ = student_rows[1]
            charlie_id, charlie_hdr, _ = student_rows[2]

            # Schedule Class 8 Live Class assigned to teacher
            cls_res = client.post(
                "/api/v1/admin/scheduling",
                headers=adm_hdr,
                json={
                    "teacher_id": teacher_id,
                    "class_level": 8,
                    "board": "Tamil Nadu State Board",
                    "subject": "English",
                    "language": "en",
                    "chapter": f"{CHAPTER_PREFIX} Grammar",
                    "topic": f"{CHAPTER_PREFIX} XP Arena",
                    "description": "Test XP ranking",
                    "class_type": "live",
                    "scheduled_date": today_ist,
                    "start_time": "10:00",
                    "end_time": "11:00",
                    "max_participants": 25,
                    "publish": True,
                },
            )
            assert cls_res.status_code == 201, cls_res.text
            class_id = int(cls_res.json()["scheduled_class"]["id"])

            # Create 2-question Live Quiz
            quiz_res = client.post(
                "/api/v1/teacher/academy/assignments",
                headers=t_hdr,
                json={
                    "academy_class_id": class_id,
                    "kind": "quiz",
                    "class_level": 8,
                    "board": "Tamil Nadu State Board",
                    "subject": "English",
                    "chapter": "Grammar",
                    "topic": "Tenses",
                    "title": f"{CHAPTER_PREFIX} Live Quiz",
                    "publish": True,
                    "questions": [
                        {
                            "question_en": "Past tense of go?",
                            "options_en": ["went", "goed", "gone", "going"],
                            "correct_index": 0,
                            "explanation_en": "'went' is the past tense of go.",
                            "points": 35,
                            "time_limit_sec": 45,
                        },
                        {
                            "question_en": "Plural of child?",
                            "options_en": ["childs", "children", "childrens", "child"],
                            "correct_index": 1,
                            "explanation_en": "'children' is the irregular plural.",
                            "points": 40,
                            "time_limit_sec": 45,
                        },
                    ],
                },
            )
            assert quiz_res.status_code == 201, quiz_res.text
            quiz_id = int(quiz_res.json()["id"])

            # Teacher starts class -> Students join
            assert (
                client.post(
                    f"/api/v1/teacher/live/{class_id}/start",
                    headers=t_hdr,
                    json={"camera_active": True, "mic_active": True},
                ).status_code
                == 200
            )
            assert client.post(f"/api/v1/student/live/{class_id}/join", headers=aarav_hdr).status_code == 200
            assert client.post(f"/api/v1/student/live/{class_id}/join", headers=bella_hdr).status_code == 200
            assert client.post(f"/api/v1/student/live/{class_id}/join", headers=charlie_hdr).status_code == 200

            # Verify initial rank order on Student & Teacher sync and Teacher roster: Charlie (50, #1), Bella (20, #2), Aarav (0, #3)
            sync_init = client.post(
                f"/api/v1/student/live/{class_id}/sync",
                headers=aarav_hdr,
                json={"last_signal_id": 0, "last_chat_id": 0, "connected_seconds": 5},
            )
            assert sync_init.status_code == 200
            p_init = sync_init.json()["participants"]
            assert [(p["display_name"], p["total_xp"], p["rank"]) for p in p_init] == [
                ("Charlie Rank", 50, 1),
                ("Bella Rank", 20, 2),
                ("Aarav Rank", 0, 3),
            ]
            assert all(p["role"] == "student" for p in p_init)

            roster_init = client.get(f"/api/v1/teacher/live/{class_id}/roster", headers=t_hdr)
            assert roster_init.status_code == 200
            r_init = [r for r in roster_init.json()["roster"] if r["status"] == "connected"]
            assert [(r["student_name"], r["total_xp"], r["rank"]) for r in r_init] == [
                ("Charlie Rank", 50, 1),
                ("Bella Rank", 20, 2),
                ("Aarav Rank", 0, 3),
            ]

            # Launch quiz: Aarav answers Q0 right (+35 XP), Bella answers Q0 wrong (+0 XP)
            launch = client.post(
                f"/api/v1/teacher/live/{class_id}/quiz/launch",
                headers=t_hdr,
                json={"assignment_id": quiz_id, "auto_start_first": True},
            )
            assert launch.status_code == 200

            sub_a0 = client.post(
                f"/api/v1/student/live/{class_id}/quiz/submit",
                headers=aarav_hdr,
                json={"question_index": 0, "selected_index": 0},
            )
            assert sub_a0.status_code == 200

            # Duplicate submit rejected (409) and awards zero extra XP
            dup_a0 = client.post(
                f"/api/v1/student/live/{class_id}/quiz/submit",
                headers=aarav_hdr,
                json={"question_index": 0, "selected_index": 0},
            )
            assert dup_a0.status_code == 409

            sub_b0 = client.post(
                f"/api/v1/student/live/{class_id}/quiz/submit",
                headers=bella_hdr,
                json={"question_index": 0, "selected_index": 3},
            )
            assert sub_b0.status_code == 200

            # Check immediate re-ranking in sync: Charlie (50, #1), Aarav (35, #2), Bella (20, #3)
            sync_mid = client.post(
                f"/api/v1/teacher/live/{class_id}/sync",
                headers=t_hdr,
                json={"last_signal_id": 0, "last_chat_id": 0, "camera_active": True, "mic_active": True, "screen_sharing_active": False},
            )
            assert sync_mid.status_code == 200
            p_mid = sync_mid.json()["participants"]
            assert [(p["display_name"], p["total_xp"], p["rank"]) for p in p_mid] == [
                ("Charlie Rank", 50, 1),
                ("Aarav Rank", 35, 2),
                ("Bella Rank", 20, 3),
            ]

            # Next question Q1 (+40 XP): Aarav answers right -> reaches 75 XP and becomes #1!
            assert (
                client.post(
                    f"/api/v1/teacher/live/{class_id}/quiz/action",
                    headers=t_hdr,
                    json={"action": "next_question"},
                ).status_code
                == 200
            )
            assert (
                client.post(
                    f"/api/v1/student/live/{class_id}/quiz/submit",
                    headers=aarav_hdr,
                    json={"question_index": 1, "selected_index": 1},
                ).status_code
                == 200
            )

            sync_end = client.post(
                f"/api/v1/student/live/{class_id}/sync",
                headers=charlie_hdr,
                json={"last_signal_id": 0, "last_chat_id": 0, "connected_seconds": 15},
            )
            assert sync_end.status_code == 200
            p_end = sync_end.json()["participants"]
            assert [(p["display_name"], p["total_xp"], p["rank"]) for p in p_end] == [
                ("Aarav Rank", 75, 1),
                ("Charlie Rank", 50, 2),
                ("Bella Rank", 20, 3),
            ]

            # Verify tie-break order when Bella gains +55 XP (reaching 75 XP tied with Aarav -> Aarav first alphabetically)
            with SessionLocal() as db:
                db.add(
                    AcademyXpTransaction(
                        student_id=bella_id,
                        tx_type="reward",
                        amount=55,
                        description="Tie break check seed_bella_tie",
                    )
                )
                db.commit()
                # Also verify Aarav received exactly 2 quiz XP transactions (no duplicate)
                tx_cnt = db.execute(
                    select(func.count(AcademyXpTransaction.id)).where(
                        AcademyXpTransaction.student_id == aarav_id,
                        AcademyXpTransaction.description.like("Live quiz #%"),
                    )
                ).scalar_one()
                assert tx_cnt == 2

            roster_tie = client.get(f"/api/v1/teacher/live/{class_id}/roster", headers=t_hdr)
            assert roster_tie.status_code == 200
            r_tie = [r for r in roster_tie.json()["roster"] if r["status"] == "connected"]
            assert [(r["student_name"], r["total_xp"], r["rank"]) for r in r_tie] == [
                ("Aarav Rank", 75, 1),
                ("Bella Rank", 75, 2),
                ("Charlie Rank", 50, 3),
            ]
    finally:
        _cleanup()
