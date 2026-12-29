"""Step 6 Integration Tests: Part A Password Rules, Live Quiz, Leaderboard, Attendance, Completion Results, Recorded Review & Admin Reports."""

from datetime import datetime, timedelta, timezone
import io
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient
from sqlalchemy import delete, select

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
    AcademyMediaBlob,
    AcademySubmission,
)
from app.models.student import Student
from app.models.teacher import AcademyClassHistory, TeacherAccount, TeacherClassAssignment

IST_ZONE = ZoneInfo("Asia/Kolkata")
T1_USER = "step6_teacher_main"
T2_USER = "step6_teacher_other"
TEST_PREFIX = "Step6Lesson"
TEST_PHONES = ["9996660001", "9996660002", "9996660003", "9996660005"]


def _cleanup() -> None:
    with SessionLocal() as db:
        tids = list(
            db.execute(select(TeacherAccount.id).where(TeacherAccount.username.in_([T1_USER, T2_USER]))).scalars().all()
        )
        cids = list(
            db.execute(select(AcademyClass.id).where(AcademyClass.chapter.like(f"{TEST_PREFIX}%"))).scalars().all()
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

        a_ids = list(
            db.execute(
                select(AcademyAssignment.id).where(AcademyAssignment.title.like(f"{TEST_PREFIX}%"))
            ).scalars().all()
        )
        if a_ids:
            db.execute(delete(AcademySubmission).where(AcademySubmission.assignment_id.in_(a_ids)))
            db.execute(delete(AcademyAssignment).where(AcademyAssignment.id.in_(a_ids)))

        if tids:
            db.execute(delete(TeacherAccount).where(TeacherAccount.id.in_(tids)))
        db.execute(delete(Student).where(Student.phone_number.in_(TEST_PHONES)))
        db.execute(delete(AcademyMediaBlob).where(AcademyMediaBlob.storage_key.like("tch_video_%")))
        db.commit()


def test_step6_complete_workflow() -> None:
    _cleanup()
    settings = get_settings()
    today_ist = datetime.now(IST_ZONE).date().strftime("%Y-%m-%d")

    try:
        with TestClient(app) as client:
            # 1. Admin login + create Teachers + Test Students
            adm = client.post(
                "/api/v1/admin/login",
                json={"username": settings.ADMIN_USERNAME, "password": settings.ADMIN_PASSWORD},
            )
            assert adm.status_code == 200, adm.text
            adm_hdr = {"Authorization": f"Bearer {adm.json()['access_token']}"}

            t1_cr = client.post(
                "/api/v1/admin/teachers",
                headers=adm_hdr,
                json={
                    "full_name": "Step 6 Teacher One",
                    "username": T1_USER,
                    "email": "step6.t1@dinospeak.test",
                    "password": "Step6Pass#123",
                    "confirm_password": "Step6Pass#123",
                    "subject_specialty": "Science",
                    "eligible_classes": [10],
                    "board_preference": "Tamil Nadu State Board",
                    "phone_number": "9888877701",
                    "preferred_language": "en",
                    "is_active": True,
                },
            )
            assert t1_cr.status_code == 201, t1_cr.text
            t1_id = t1_cr.json()["teacher"]["id"]
            assert t1_cr.json()["teacher"]["must_change_password"] is False

            t2_cr = client.post(
                "/api/v1/admin/teachers",
                headers=adm_hdr,
                json={
                    "full_name": "Step 6 Teacher Two",
                    "username": T2_USER,
                    "email": "step6.t2@dinospeak.test",
                    "password": "Step6Pass#456",
                    "confirm_password": "Step6Pass#456",
                    "subject_specialty": "Mathematics",
                    "eligible_classes": [5],
                    "board_preference": "Tamil Nadu State Board",
                    "phone_number": "9888877702",
                    "preferred_language": "en",
                    "is_active": True,
                },
            )
            assert t2_cr.status_code == 201, t2_cr.text
            t2_id = t2_cr.json()["teacher"]["id"]

            # Part A checks: Teacher direct login, Forgot Password message, Admin reset
            t1_login = client.post(
                "/api/v1/teacher/login",
                json={"identifier": T1_USER, "password": "Step6Pass#123", "remember_me": True},
            )
            assert t1_login.status_code == 200
            assert t1_login.json()["teacher"]["must_change_password"] is False
            old_t1_hdr = {"Authorization": f"Bearer {t1_login.json()['access_token']}"}

            fp = client.post("/api/v1/teacher/forgot-password", json={"identifier": T1_USER})
            assert fp.status_code == 200
            assert "contact your administrator" in fp.json()["message"].lower()

            cp_disabled = client.post(
                "/api/v1/teacher/change-password",
                headers=old_t1_hdr,
                json={"current_password": "Step6Pass#123", "new_password": "NewPass#999"},
            )
            assert cp_disabled.status_code == 404

            rst = client.post(
                f"/api/v1/admin/teachers/{t1_id}/reset-password",
                headers=adm_hdr,
                json={"new_password": "Step6New#789", "confirm_password": "Step6New#789"},
            )
            assert rst.status_code == 200
            # Old token revoked
            assert client.get("/api/v1/teacher/me", headers=old_t1_hdr).status_code == 401

            t1_login2 = client.post(
                "/api/v1/teacher/login",
                json={"identifier": T1_USER, "password": "Step6New#789", "remember_me": True},
            )
            assert t1_login2.status_code == 200
            t1_hdr = {"Authorization": f"Bearer {t1_login2.json()['access_token']}"}

            t2_login = client.post(
                "/api/v1/teacher/login",
                json={"identifier": T2_USER, "password": "Step6Pass#456", "remember_me": True},
            )
            t2_hdr = {"Authorization": f"Bearer {t2_login.json()['access_token']}"}

            # Create 3 Class 10 students & 1 Class 5 student cleanly in isolated test DB
            students: list[tuple[int, dict[str, str]]] = []
            with SessionLocal() as db:
                st_objs = [
                    Student(full_name="Step6 Alpha", email="step6.stu0@dinospeak.test", phone_number=TEST_PHONES[0], class_level=10),
                    Student(full_name="Step6 Beta", email="step6.stu1@dinospeak.test", phone_number=TEST_PHONES[1], class_level=10),
                    Student(full_name="Step6 Absent", email="step6.stu2@dinospeak.test", phone_number=TEST_PHONES[2], class_level=10),
                    Student(full_name="Step6 Junior", email="step6.stu3@dinospeak.test", phone_number=TEST_PHONES[3], class_level=5),
                ]
                db.add_all(st_objs)
                db.commit()
                for st in st_objs:
                    db.refresh(st)
                    tok, _ = create_student_access_token(
                        student_id=st.id, full_name=st.full_name, class_level=st.class_level, settings=settings
                    )
                    students.append((st.id, {"Authorization": f"Bearer {tok}"}))

            stu1_id, stu1_hdr = students[0]
            stu2_id, stu2_hdr = students[1]
            stu5_id, stu5_hdr = students[3]

            # Record Student 1 XP & Coins baseline
            dash_before = client.get("/api/v1/student/academy/landing", headers=stu1_hdr)
            assert dash_before.status_code == 200, dash_before.text
            xp_before = dash_before.json()["available_xp"]
            coins_before = dash_before.json()["coins_balance"]

            # 2. Admin assigns & publishes Live Class for Teacher 1 (Class 10) and Teacher 2 (Class 5)
            assign_c10 = client.post(
                "/api/v1/admin/scheduling",
                headers=adm_hdr,
                json={
                    "teacher_id": t1_id,
                    "class_level": 10,
                    "board": "Tamil Nadu State Board",
                    "subject": "Science",
                    "language": "en",
                    "chapter": f"{TEST_PREFIX} Chapter 1",
                    "topic": f"{TEST_PREFIX} Live Physics",
                    "description": "Step 6 live quiz & attendance test",
                    "class_type": "live",
                    "scheduled_date": today_ist,
                    "start_time": "11:00",
                    "end_time": "12:00",
                    "max_participants": 30,
                    "publish": True,
                },
            )
            assert assign_c10.status_code == 201, assign_c10.text
            c10_id = assign_c10.json()["scheduled_class"]["id"]

            assign_c5 = client.post(
                "/api/v1/admin/scheduling",
                headers=adm_hdr,
                json={
                    "teacher_id": t2_id,
                    "class_level": 5,
                    "board": "Tamil Nadu State Board",
                    "subject": "Mathematics",
                    "language": "en",
                    "chapter": f"{TEST_PREFIX} Ch 2",
                    "topic": f"{TEST_PREFIX} Live Math C5",
                    "description": "Unassigned to T1",
                    "class_type": "live",
                    "scheduled_date": today_ist,
                    "start_time": "11:00",
                    "end_time": "12:00",
                    "max_participants": 30,
                    "publish": True,
                },
            )
            assert assign_c5.status_code == 201, assign_c5.text
            c5_id = assign_c5.json()["scheduled_class"]["id"]

            # 3. Teacher 1 creates Quiz & Homework (unauthorized Class 5 blocked 403)
            bad_q = client.post(
                "/api/v1/teacher/academy/assignments",
                headers=t1_hdr,
                json={
                    "kind": "quiz",
                    "class_level": 5,
                    "subject": "Science",
                    "title": f"{TEST_PREFIX} Forbidden Quiz",
                    "publish": True,
                    "questions": [
                        {
                            "question_en": "Q?",
                            "options_en": ["A", "B", "C", "D"],
                            "correct_index": 0,
                            "points": 10,
                            "time_limit_sec": 30,
                        }
                    ],
                },
            )
            assert bad_q.status_code == 403

            quiz_res = client.post(
                "/api/v1/teacher/academy/assignments",
                headers=t1_hdr,
                json={
                    "academy_class_id": c10_id,
                    "kind": "quiz",
                    "class_level": 10,
                    "board": "Tamil Nadu State Board",
                    "subject": "Science",
                    "chapter": "Chapter 1",
                    "topic": "Motion",
                    "title": f"{TEST_PREFIX} Motion Quiz",
                    "instructions": "Pick the correct unit!",
                    "points_per_question": 10,
                    "time_limit_sec": 30,
                    "publish": True,
                    "questions": [
                        {
                            "question_en": "SI unit of force?",
                            "options_en": ["Newton", "Joule", "Watt", "Pascal"],
                            "correct_index": 0,
                            "explanation_en": "Force is measured in Newtons (N).",
                            "points": 10,
                            "time_limit_sec": 30,
                        },
                        {
                            "question_en": "Inertia depends on?",
                            "options_en": ["Color", "Mass", "Volume", "Shape"],
                            "correct_index": 1,
                            "explanation_en": "Greater mass means greater inertia.",
                            "points": 15,
                            "time_limit_sec": 30,
                        },
                    ],
                },
            )
            assert quiz_res.status_code == 201, quiz_res.text
            quiz_id = quiz_res.json()["id"]

            hw_res = client.post(
                "/api/v1/teacher/academy/assignments",
                headers=t1_hdr,
                json={
                    "academy_class_id": c10_id,
                    "kind": "homework",
                    "class_level": 10,
                    "subject": "Science",
                    "chapter": "Chapter 1",
                    "topic": "Newton Laws",
                    "title": f"{TEST_PREFIX} Motion Homework",
                    "instructions": "Define Newton's 1st Law.",
                    "max_marks": 20,
                    "publish": True,
                },
            )
            assert hw_res.status_code == 201, hw_res.text
            hw_id = hw_res.json()["id"]

            # 4. Teacher starts Live Class -> Students join -> Live Quiz Launch/Answer/Reveal/Leaderboard
            st_live = client.post(
                f"/api/v1/teacher/live/{c10_id}/start",
                headers=t1_hdr,
                json={"camera_active": True, "mic_active": True},
            )
            assert st_live.status_code == 200, st_live.text

            assert client.post(f"/api/v1/student/live/{c10_id}/join", headers=stu1_hdr).status_code == 200
            assert client.post(f"/api/v1/student/live/{c10_id}/join", headers=stu2_hdr).status_code == 200

            launch = client.post(
                f"/api/v1/teacher/live/{c10_id}/quiz/launch",
                headers=t1_hdr,
                json={"assignment_id": quiz_id, "auto_start_first": True},
            )
            assert launch.status_code == 200, launch.text
            assert launch.json()["question_status"] == "active"

            # Student sync sees active quiz with correct_index hidden
            s1_sync = client.post(
                f"/api/v1/student/live/{c10_id}/sync",
                headers=stu1_hdr,
                json={"last_signal_id": 0, "last_chat_id": 0, "connected_seconds": 12},
            )
            assert s1_sync.status_code == 200
            lq_view = s1_sync.json()["live_quiz"]
            assert lq_view is not None
            assert lq_view["correct_index"] is None
            assert lq_view["explanation"] == ""

            # Student 1 answers Q0 right (idx 0), Student 2 answers Q0 wrong (idx 2)
            sub1 = client.post(
                f"/api/v1/student/live/{c10_id}/quiz/submit",
                headers=stu1_hdr,
                json={"question_index": 0, "selected_index": 0},
            )
            assert sub1.status_code == 200
            assert sub1.json()["self_submitted"] is True
            assert sub1.json()["correct_index"] is None  # Still hidden until revealed!

            # Duplicate submission blocked
            dup1 = client.post(
                f"/api/v1/student/live/{c10_id}/quiz/submit",
                headers=stu1_hdr,
                json={"question_index": 0, "selected_index": 0},
            )
            assert dup1.status_code == 409

            sub2 = client.post(
                f"/api/v1/student/live/{c10_id}/quiz/submit",
                headers=stu2_hdr,
                json={"question_index": 0, "selected_index": 2},
            )
            assert sub2.status_code == 200

            # Teacher reveals answer -> student sees correct_index & explanation & score
            rev = client.post(
                f"/api/v1/teacher/live/{c10_id}/quiz/action",
                headers=t1_hdr,
                json={"action": "reveal_answer"},
            )
            assert rev.status_code == 200
            assert rev.json()["question_status"] == "revealed"

            s1_rev = client.post(
                f"/api/v1/student/live/{c10_id}/sync",
                headers=stu1_hdr,
                json={"last_signal_id": 0, "last_chat_id": 0, "connected_seconds": 25},
            )
            assert s1_rev.json()["live_quiz"]["correct_index"] == 0
            assert s1_rev.json()["live_quiz"]["self_is_correct"] is True
            assert s1_rev.json()["live_quiz"]["self_total_score"] == 10

            # Teacher advances to Q1 -> Student 1 answers Q1 right (+15 = 25 pts) -> End Quiz
            nxt = client.post(
                f"/api/v1/teacher/live/{c10_id}/quiz/action",
                headers=t1_hdr,
                json={"action": "next_question"},
            )
            assert nxt.status_code == 200
            assert nxt.json()["current_question_index"] == 1

            sub1_q1 = client.post(
                f"/api/v1/student/live/{c10_id}/quiz/submit",
                headers=stu1_hdr,
                json={"question_index": 1, "selected_index": 1},
            )
            assert sub1_q1.status_code == 200

            # Simulate Student 2 submitting after deadline expired
            with SessionLocal() as db:
                lq_row = db.execute(select(AcademyLiveQuiz).where(AcademyLiveQuiz.class_id == c10_id)).scalar_one()
                lq_row.question_deadline_at = datetime.now(timezone.utc) - timedelta(seconds=5)
                db.commit()

            late_q1 = client.post(
                f"/api/v1/student/live/{c10_id}/quiz/submit",
                headers=stu2_hdr,
                json={"question_index": 1, "selected_index": 1},
            )
            assert late_q1.status_code == 400

            end_q = client.post(
                f"/api/v1/teacher/live/{c10_id}/quiz/action",
                headers=t1_hdr,
                json={"action": "end_quiz"},
            )
            assert end_q.status_code == 200
            assert end_q.json()["status"] == "completed"
            lb = end_q.json()["leaderboard"]
            assert lb[0]["student_id"] == stu1_id and lb[0]["rank"] == 1 and lb[0]["points_earned"] == 25
            assert lb[1]["student_id"] == stu2_id and lb[1]["rank"] == 2 and lb[1]["points_earned"] == 0

            # Correct live quiz answers award live XP for real-time class ranking, while Coins stay isolated
            dash_after = client.get("/api/v1/student/academy/landing", headers=stu1_hdr)
            assert dash_after.json()["available_xp"] == xp_before + 25
            assert dash_after.json()["coins_balance"] == coins_before

            # 5. End Live Class -> Attendance & Completion Results & Teacher/Admin Reports
            end_cls = client.post(
                f"/api/v1/teacher/live/{c10_id}/end",
                headers=t1_hdr,
                json={"reason": "Lesson finished"},
            )
            assert end_cls.status_code == 200

            comp = client.get(f"/api/v1/student/live/{c10_id}/completion-result", headers=stu1_hdr)
            assert comp.status_code == 200, comp.text
            assert comp.json()["quiz_conducted"] is True
            assert comp.json()["quiz_score"] == 25
            assert comp.json()["quiz_rank"] == 1
            assert comp.json()["attendance_percent"] > 0

            hist_c10 = client.get("/api/v1/student/academy/results", headers=stu1_hdr)
            assert hist_c10.status_code == 200
            assert any(r["class_id"] == c10_id for r in hist_c10.json())

            hist_c5 = client.get("/api/v1/student/academy/results", headers=stu5_hdr)
            assert all(r["class_id"] != c10_id for r in hist_c5.json())

            # Teacher 1 Attendance Dashboard + CSV + 403 on T2's class
            assert client.get(f"/api/v1/teacher/academy/attendance?class_id={c5_id}", headers=t1_hdr).status_code == 403
            att_res = client.get(f"/api/v1/teacher/academy/attendance?class_id={c10_id}", headers=t1_hdr)
            assert att_res.status_code == 200, att_res.text
            statuses = {r["student_id"]: r["attendance_status"] for r in att_res.json()["records"]}
            assert statuses[stu1_id] != "absent"
            assert statuses[students[2][0]] == "absent"

            csv_res = client.get(f"/api/v1/teacher/academy/attendance/export?class_id={c10_id}", headers=t1_hdr)
            assert csv_res.status_code == 200
            assert "text/csv" in csv_res.headers["content-type"]
            assert "Step6 Alpha" in csv_res.text

            # Admin policy + Admin Academy Reports
            pol_put = client.put(
                "/api/v1/admin/academy/attendance-policy",
                headers=adm_hdr,
                json={"present_min_percent": 75, "late_join_grace_minutes": 10, "min_duration_minutes": 5},
            )
            assert pol_put.status_code == 200
            rep = client.get(f"/api/v1/admin/academy/reports?teacher_id={t1_id}", headers=adm_hdr)
            assert rep.status_code == 200
            assert rep.json()["kpis"]["total_conducted_classes"] >= 1
            assert any(q["quiz_title"] == f"{TEST_PREFIX} Motion Quiz" for q in rep.json()["quiz_reports"])

            # 6. Teacher Recorded Video Upload -> Draft/Pending -> Reject -> Resubmit -> Admin Approve -> Student 206 Stream
            fake_mp4 = b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom" + (b"ABCD1234" * 64)
            up_vid = client.post(
                "/api/v1/teacher/academy/upload-media?media_type=video",
                headers=t1_hdr,
                files={"file": ("motion_lesson.mp4", io.BytesIO(fake_mp4), "video/mp4")},
            )
            assert up_vid.status_code == 200, up_vid.text
            vid_key = up_vid.json()["url"]

            rec_cr = client.post(
                "/api/v1/teacher/academy/recorded",
                headers=t1_hdr,
                json={
                    "title": f"{TEST_PREFIX} Recorded Motion",
                    "class_level": 10,
                    "board": "Tamil Nadu State Board",
                    "subject": "Science",
                    "chapter": "Chapter 1",
                    "topic": "Recap",
                    "description": "Recorded lesson",
                    "language": "en",
                    "video_url": vid_key,
                    "duration_minutes": 10,
                    "required_xp": 0,
                    "reward_xp": 20,
                    "submit_for_review": True,
                },
            )
            assert rec_cr.status_code == 201, rec_cr.text
            rec_id = rec_cr.json()["id"]
            assert rec_cr.json()["status"] == "pending_review"
            assert rec_cr.json()["is_published"] is False

            # Pending recording NOT visible to student
            st_land_before = client.get("/api/v1/student/academy/landing", headers=stu1_hdr)
            assert all(c["id"] != rec_id for c in st_land_before.json()["recorded_classes"])

            # Admin Rejects -> Teacher sees rejection -> Resubmits -> Admin Approves
            rej = client.post(
                f"/api/v1/admin/academy/recorded/{rec_id}/review",
                headers=adm_hdr,
                json={"action": "reject", "rejection_reason": "Add clearer chapter summary"},
            )
            assert rej.status_code == 200
            assert rej.json()["status"] == "rejected"
            assert "clearer" in rej.json()["rejection_reason"]

            resub = client.post(f"/api/v1/teacher/academy/recorded/{rec_id}/submit", headers=t1_hdr)
            assert resub.status_code == 200
            assert resub.json()["status"] == "pending_review"

            app_pub = client.post(
                f"/api/v1/admin/academy/recorded/{rec_id}/review",
                headers=adm_hdr,
                json={"action": "approve_publish"},
            )
            assert app_pub.status_code == 200
            assert app_pub.json()["status"] == "published" and app_pub.json()["is_published"] is True

            # Student Class 10 sees recording & streams 206 Partial Content; Class 5 blocked 404
            st_land_after = client.get("/api/v1/student/academy/landing", headers=stu1_hdr)
            assert any(c["id"] == rec_id for c in st_land_after.json()["recorded_classes"])

            assert client.get(f"/api/v1/student/academy/videos/{rec_id}/play-token", headers=stu5_hdr).status_code == 404
            ptok = client.get(f"/api/v1/student/academy/videos/{rec_id}/play-token", headers=stu1_hdr)
            assert ptok.status_code == 200
            stream_res = client.get(f"/api/v1{ptok.json()['stream_url']}", headers={"Range": "bytes=0-63"})
            assert stream_res.status_code == 206
            assert len(stream_res.content) == 64

            # 7. Student Homework submission & Teacher grading
            hw_sub = client.post(
                f"/api/v1/student/academy/assignments/{hw_id}/homework",
                headers=stu1_hdr,
                json={"text_answer": "An object remains at rest unless acted on by external force."},
            )
            assert hw_sub.status_code == 200
            subs = client.get(f"/api/v1/teacher/academy/assignments/{hw_id}/submissions", headers=t1_hdr)
            assert subs.status_code == 200
            assert len(subs.json()) == 1
            sub_id = subs.json()[0]["id"]
            grade = client.post(
                f"/api/v1/teacher/academy/submissions/{sub_id}/grade",
                headers=t1_hdr,
                json={"teacher_marks": 19, "teacher_feedback": "Well explained!"},
            )
            assert grade.status_code == 200
            assert grade.json()["teacher_marks"] == 19 and grade.json()["status"] == "graded"
    finally:
        _cleanup()
