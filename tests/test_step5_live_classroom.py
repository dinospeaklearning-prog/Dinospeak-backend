"""Step 5 E2E tests: Admin-Teacher-Student Live Classroom, Serverless WebRTC Signaling, Chat, Raise-Hand, Moderation & Security."""

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from app.core.config import get_settings
from app.core.security import create_student_access_token
from app.db.session import SessionLocal
from app.main import app
from app.models.academy import (
    AcademyClass,
    AcademyClassEntitlement,
    AcademyLiveAttendance,
    AcademyLiveChatMessage,
    AcademyLiveParticipant,
    AcademyLiveSession,
    AcademyLiveSignal,
)
from app.models.student import Student
from app.models.teacher import AcademyClassHistory, TeacherAccount, TeacherClassAssignment

IST_ZONE = ZoneInfo("Asia/Kolkata")
T1_USER = "step5_live_teacher_1"
T2_USER = "step5_live_teacher_2"
TEST_PREFIX = "Step5LiveLesson"


def _cleanup() -> None:
    with SessionLocal() as db:
        tids = list(
            db.execute(
                select(TeacherAccount.id).where(TeacherAccount.username.in_([T1_USER, T2_USER]))
            ).scalars().all()
        )
        cids: list[int] = []
        if tids:
            cids.extend(
                db.execute(
                    select(TeacherClassAssignment.academy_class_id).where(
                        TeacherClassAssignment.teacher_id.in_(tids)
                    )
                ).scalars().all()
            )
        cids.extend(
            db.execute(
                select(AcademyClass.id).where(AcademyClass.chapter.like(f"{TEST_PREFIX}%"))
            ).scalars().all()
        )
        uniq_cids = list(set(cids))
        if uniq_cids:
            db.execute(delete(AcademyLiveSignal).where(AcademyLiveSignal.session_id.in_(
                select(AcademyLiveSession.id).where(AcademyLiveSession.class_id.in_(uniq_cids))
            )))
            db.execute(delete(AcademyLiveChatMessage).where(AcademyLiveChatMessage.class_id.in_(uniq_cids)))
            db.execute(delete(AcademyLiveParticipant).where(AcademyLiveParticipant.class_id.in_(uniq_cids)))
            db.execute(delete(AcademyLiveSession).where(AcademyLiveSession.class_id.in_(uniq_cids)))
            db.execute(delete(AcademyLiveAttendance).where(AcademyLiveAttendance.class_id.in_(uniq_cids)))
            db.execute(delete(AcademyClassEntitlement).where(AcademyClassEntitlement.class_id.in_(uniq_cids)))
            db.execute(delete(AcademyClassHistory).where(AcademyClassHistory.class_id.in_(uniq_cids)))
            db.execute(delete(TeacherClassAssignment).where(TeacherClassAssignment.academy_class_id.in_(uniq_cids)))
            db.execute(delete(AcademyClass).where(AcademyClass.id.in_(uniq_cids)))
        if tids:
            db.execute(delete(TeacherAccount).where(TeacherAccount.id.in_(tids)))
        db.execute(delete(Student).where(Student.phone_number.in_(["9995550011", "9995550012", "9995550099"])))
        db.commit()


def test_step5_complete_live_classroom_workflow() -> None:
    _cleanup()
    settings = get_settings()
    today_ist = datetime.now(IST_ZONE).date()
    today_str = today_ist.strftime("%Y-%m-%d")
    next_week_str = (today_ist + timedelta(days=7)).strftime("%Y-%m-%d")

    try:
        with TestClient(app) as client:
            # 1. Admin authenticates & creates Teacher 1, Teacher 2, and Students (Class 10 & Class 5)
            adm = client.post(
                "/api/v1/admin/login",
                json={"username": settings.ADMIN_USERNAME, "password": settings.ADMIN_PASSWORD},
            )
            assert adm.status_code == 200
            ahdr = {"Authorization": f"Bearer {adm.json()['access_token']}"}

            t1 = client.post(
                "/api/v1/admin/teachers",
                headers=ahdr,
                json={
                    "full_name": "Step5 Live Teacher",
                    "email": "step5.t1@dinospeak.test",
                    "username": T1_USER,
                    "phone_number": "9876511001",
                    "password": "Step5Pass123",
                    "confirm_password": "Step5Pass123",
                    "subject_specialty": "English",
                    "eligible_classes": [9, 10],
                    "board_preference": "Tamil Nadu State Board",
                    "preferred_language": "en",
                    "is_active": True,
                },
            ).json()["teacher"]

            t2 = client.post(
                "/api/v1/admin/teachers",
                headers=ahdr,
                json={
                    "full_name": "Step5 Other Teacher",
                    "email": "step5.t2@dinospeak.test",
                    "username": T2_USER,
                    "phone_number": "9876511002",
                    "password": "Step5Pass123",
                    "confirm_password": "Step5Pass123",
                    "subject_specialty": "English",
                    "eligible_classes": [10],
                    "board_preference": "Tamil Nadu State Board",
                    "preferred_language": "en",
                    "is_active": True,
                },
            ).json()["teacher"]

            with SessionLocal() as db:
                s10a = Student(full_name="Step5 Student Alpha", email="s5a@test.local", phone_number="9995550011", class_level=10)
                s10b = Student(full_name="Step5 Student Beta", email="s5b@test.local", phone_number="9995550012", class_level=10)
                s5 = Student(full_name="Step5 Junior Class5", email="s5c@test.local", phone_number="9995550099", class_level=5)
                db.add_all([s10a, s10b, s5])
                db.commit()
                db.refresh(s10a)
                db.refresh(s10b)
                db.refresh(s5)
                s10a_id, s10b_id, s5_id = s10a.id, s10b.id, s5.id

            s10a_tok, _ = create_student_access_token(student_id=s10a_id, full_name="Step5 Student Alpha", class_level=10, settings=settings)
            s10b_tok, _ = create_student_access_token(student_id=s10b_id, full_name="Step5 Student Beta", class_level=10, settings=settings)
            s5_tok, _ = create_student_access_token(student_id=s5_id, full_name="Step5 Junior Class5", class_level=5, settings=settings)
            s10a_hdr = {"Authorization": f"Bearer {s10a_tok}"}
            s10b_hdr = {"Authorization": f"Bearer {s10b_tok}"}
            s5_hdr = {"Authorization": f"Bearer {s5_tok}"}

            t1_tok = client.post("/api/v1/teacher/login", json={"identifier": T1_USER, "password": "Step5Pass123"}).json()["access_token"]
            t1_hdr = {"Authorization": f"Bearer {t1_tok}"}
            t2_tok = client.post("/api/v1/teacher/login", json={"identifier": T2_USER, "password": "Step5Pass123"}).json()["access_token"]
            t2_hdr = {"Authorization": f"Bearer {t2_tok}"}

            # 2. Admin assigns Today's class + Next Week's class + Backup Emergency class
            c_today = client.post(
                "/api/v1/admin/scheduling",
                headers=ahdr,
                json={
                    "teacher_id": t1["id"],
                    "class_level": 10,
                    "subject": "English",
                    "board": "Tamil Nadu State Board",
                    "language": "en",
                    "chapter": f"{TEST_PREFIX} Today",
                    "topic": "Live Reading & Grammar",
                    "description": "Live interactive session.",
                    "class_type": "live",
                    "scheduled_date": today_str,
                    "start_time": "16:00",
                    "end_time": "17:00",
                    "max_participants": 30,
                    "publish": True,
                },
            )
            assert c_today.status_code == 201
            cid = c_today.json()["scheduled_class"]["id"]
            assert c_today.json()["scheduled_class"]["live_classroom_available"] is True

            c_future = client.post(
                "/api/v1/admin/scheduling",
                headers=ahdr,
                json={
                    "teacher_id": t1["id"],
                    "class_level": 10,
                    "subject": "English",
                    "board": "Tamil Nadu State Board",
                    "language": "en",
                    "chapter": f"{TEST_PREFIX} Future",
                    "topic": "Next Week Lesson",
                    "description": "Scheduled next week.",
                    "class_type": "live",
                    "scheduled_date": next_week_str,
                    "start_time": "16:00",
                    "end_time": "17:00",
                    "max_participants": 30,
                    "publish": True,
                },
            )
            assert c_future.status_code == 201
            future_cid = c_future.json()["scheduled_class"]["id"]
            assert c_future.json()["scheduled_class"]["live_classroom_available"] is False

            c_second_today = client.post(
                "/api/v1/admin/scheduling",
                headers=ahdr,
                json={
                    "teacher_id": t1["id"],
                    "class_level": 9,
                    "subject": "English",
                    "board": "Tamil Nadu State Board",
                    "language": "en",
                    "chapter": f"{TEST_PREFIX} Backup",
                    "topic": "Second Today Class",
                    "description": "Tests duplicate live prevention & Admin emergency end.",
                    "class_type": "live",
                    "scheduled_date": today_str,
                    "start_time": "18:00",
                    "end_time": "19:00",
                    "max_participants": 25,
                    "publish": True,
                },
            )
            assert c_second_today.status_code == 201
            cid2 = c_second_today.json()["scheduled_class"]["id"]

            # 3. Student sees class in Dino Academy Landing & Waiting Room
            land = client.get("/api/v1/student/academy/landing", headers=s10a_hdr)
            assert land.status_code == 200
            assert any(item["id"] == cid and item["status"] == "scheduled" for item in land.json()["live_classes"])

            wait_before = client.get(f"/api/v1/student/live/{cid}/waiting-status", headers=s10a_hdr)
            assert wait_before.status_code == 200
            assert wait_before.json()["live_started"] is False
            assert wait_before.json()["can_join"] is False

            # Student cannot join before Teacher starts (409) & wrong class student gets 403
            assert client.post(f"/api/v1/student/live/{cid}/join", headers=s10a_hdr).status_code == 409
            assert client.get(f"/api/v1/student/live/{cid}/waiting-status", headers=s5_hdr).status_code == 403
            assert client.post(f"/api/v1/student/live/{cid}/join", headers=s5_hdr).status_code == 403

            # Teacher 2 cannot start Teacher 1's class (403); Student cannot start (403/401)
            assert client.post(f"/api/v1/teacher/live/{cid}/start", headers=t2_hdr, json={}).status_code == 403
            assert client.post(f"/api/v1/teacher/live/{cid}/start", headers=s10a_hdr, json={}).status_code == 403
            # Future class outside starting window cannot be started yet (400)
            assert client.post(f"/api/v1/teacher/live/{future_cid}/start", headers=t1_hdr, json={}).status_code == 400

            # 4. Teacher 1 Starts Live Classroom
            start_res = client.post(
                f"/api/v1/teacher/live/{cid}/start",
                headers=t1_hdr,
                json={"camera_active": True, "mic_active": True},
            )
            assert start_res.status_code == 200
            start_body = start_res.json()
            assert start_body["session"]["status"] == "live"
            assert start_body["session"]["participant_count"] == 0
            assert start_body["session"]["camera_active"] is True
            teacher_peer = start_body["self_peer_id"]

            # Duplicate live session across ANOTHER class blocked (409)
            assert client.post(f"/api/v1/teacher/live/{cid2}/start", headers=t1_hdr, json={}).status_code == 409

            # 5. Student receives LIVE NOW & joins
            wait_live = client.get(f"/api/v1/student/live/{cid}/waiting-status", headers=s10a_hdr)
            assert wait_live.status_code == 200
            assert wait_live.json()["live_started"] is True
            assert wait_live.json()["can_join"] is True

            join_a = client.post(f"/api/v1/student/live/{cid}/join", headers=s10a_hdr)
            assert join_a.status_code == 200
            assert join_a.json()["session"]["participant_count"] == 1
            student_a_peer = join_a.json()["self_peer_id"]

            # Rejoin does not duplicate participant count
            rejoin_a = client.post(f"/api/v1/student/live/{cid}/join", headers=s10a_hdr)
            assert rejoin_a.status_code == 200
            assert rejoin_a.json()["session"]["participant_count"] == 1

            # Second eligible student joins -> count == 2; private email/phone never returned
            join_b = client.post(f"/api/v1/student/live/{cid}/join", headers=s10b_hdr)
            assert join_b.status_code == 200
            assert join_b.json()["session"]["participant_count"] == 2
            assert "9995550011" not in join_b.text and "s5a@test.local" not in join_b.text

            # 6. WebRTC Signaling (Offer -> Answer -> ICE)
            sig_offer = client.post(
                f"/api/v1/teacher/live/{cid}/signal",
                headers=t1_hdr,
                json={"to_peer_id": student_a_peer, "signal_type": "webrtc_offer", "payload": {"type": "offer", "sdp": "v=0-mock"}},
            )
            assert sig_offer.status_code == 200

            sync_a = client.post(f"/api/v1/student/live/{cid}/sync", headers=s10a_hdr, json={"last_signal_id": 0, "last_chat_id": 0})
            assert sync_a.status_code == 200
            assert any(s["signal_type"] == "webrtc_offer" for s in sync_a.json()["signals"])

            sig_ans = client.post(
                f"/api/v1/student/live/{cid}/signal",
                headers=s10a_hdr,
                json={"to_peer_id": teacher_peer, "signal_type": "webrtc_answer", "payload": {"type": "answer", "sdp": "v=0-ans"}},
            )
            assert sig_ans.status_code == 200

            # Student cannot send signals to another student (only teacher)
            assert (
                client.post(
                    f"/api/v1/student/live/{cid}/signal",
                    headers=s10a_hdr,
                    json={"to_peer_id": join_b.json()["self_peer_id"], "signal_type": "webrtc_ice", "payload": {}},
                ).status_code
                == 403
            )

            # 7. Real-time Chat + Sanitization + Moderation + Raise Hand + Mic Permission + Remove
            msg_s = client.post(
                f"/api/v1/student/live/{cid}/chat",
                headers=s10a_hdr,
                json={"message_text": "Hello ma'am <script>bad</script>"},
            )
            assert msg_s.status_code == 200
            assert "<" not in msg_s.json()["message_text"]

            msg_t = client.post(
                f"/api/v1/teacher/live/{cid}/chat",
                headers=t1_hdr,
                json={"message_text": "Welcome class! Open page 4."},
            )
            assert msg_t.status_code == 200

            rh = client.post(f"/api/v1/student/live/{cid}/raise-hand", headers=s10a_hdr, json={"raised": True})
            assert rh.status_code == 200 and rh.json()["hand_raised"] is True

            sync_t = client.post(
                f"/api/v1/teacher/live/{cid}/sync",
                headers=t1_hdr,
                json={"last_signal_id": 0, "last_chat_id": 0, "screen_sharing_active": True},
            )
            assert sync_t.status_code == 200
            assert any(p["peer_id"] == student_a_peer and p["hand_raised"] is True for p in sync_t.json()["participants"])
            assert any(s["signal_type"] == "webrtc_answer" for s in sync_t.json()["signals"])

            # Teacher acknowledges hand, grants mic, then mutes all, then removes Student B
            assert client.post(f"/api/v1/teacher/live/{cid}/participants/{student_a_peer}/action", headers=t1_hdr, json={"action": "acknowledge_hand"}).status_code == 200
            assert client.post(f"/api/v1/teacher/live/{cid}/participants/{student_a_peer}/action", headers=t1_hdr, json={"action": "allow_mic"}).status_code == 200
            assert client.post(f"/api/v1/teacher/live/{cid}/participants/all/action", headers=t1_hdr, json={"action": "mute_all"}).status_code == 200

            student_b_peer = join_b.json()["self_peer_id"]
            assert client.post(f"/api/v1/teacher/live/{cid}/participants/{student_b_peer}/action", headers=t1_hdr, json={"action": "remove"}).status_code == 200
            assert client.post(f"/api/v1/student/live/{cid}/join", headers=s10b_hdr).status_code == 403

            # 8. Admin Monitoring View
            adm_ov = client.get("/api/v1/admin/live/overview", headers=ahdr)
            assert adm_ov.status_code == 200
            assert any(x["class_id"] == cid and x["participant_count"] == 1 for x in adm_ov.json()["live_now"])

            adm_mon = client.get(f"/api/v1/admin/live/{cid}/monitor", headers=ahdr)
            assert adm_mon.status_code == 200
            assert len(adm_mon.json()["recent_messages"]) >= 2

            # 9. Teacher Ends Live Classroom -> Student Sync sees ended & Join Blocked
            end_res = client.post(f"/api/v1/teacher/live/{cid}/end", headers=t1_hdr, json={"reason": "Class finished cleanly"})
            assert end_res.status_code == 200
            assert end_res.json()["session"]["status"] == "ended"
            assert end_res.json()["session"]["actual_ended_at"] is not None

            sync_a_after = client.post(f"/api/v1/student/live/{cid}/sync", headers=s10a_hdr, json={"last_signal_id": 0, "last_chat_id": 0})
            assert sync_a_after.status_code == 200
            assert sync_a_after.json()["session"]["status"] == "ended"
            assert any(s["signal_type"] == "class_ended" for s in sync_a_after.json()["signals"])

            # 10. Teacher starts cid2 & Admin executes Emergency End
            assert client.post(f"/api/v1/teacher/live/{cid2}/start", headers=t1_hdr, json={}).status_code == 200
            em_end = client.post(f"/api/v1/admin/live/{cid2}/emergency-end", headers=ahdr, json={"reason": "Network maintenance"})
            assert em_end.status_code == 200 and em_end.json()["status"] == "ended"
    finally:
        _cleanup()
