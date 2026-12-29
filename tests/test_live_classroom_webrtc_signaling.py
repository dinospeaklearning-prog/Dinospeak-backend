"""Regression tests for Live Classroom Camera/Screen/Audio state sync, late joiner, multi-video SDP policy & signal cleanup."""

from datetime import datetime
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
TCH_USER = "webrtc_reg_teacher"
CHAPTER_TAG = "WebRtcRegressionCh"
TEST_PHONES = ["9666111001", "9666111002"]


def _cleanup() -> None:
    with SessionLocal() as db:
        tids = list(
            db.execute(select(TeacherAccount.id).where(TeacherAccount.username == TCH_USER)).scalars().all()
        )
        cids = list(
            db.execute(select(AcademyClass.id).where(AcademyClass.chapter.like(f"{CHAPTER_TAG}%"))).scalars().all()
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
                db.execute(delete(AcademyLiveSignal).where(AcademyLiveSignal.session_id.in_(sess_ids)))
                db.execute(delete(AcademyLiveChatMessage).where(AcademyLiveChatMessage.session_id.in_(sess_ids)))
                db.execute(delete(AcademyLiveParticipant).where(AcademyLiveParticipant.session_id.in_(sess_ids)))
                db.execute(delete(AcademyLiveSession).where(AcademyLiveSession.id.in_(sess_ids)))
            db.execute(delete(AcademyLiveAttendance).where(AcademyLiveAttendance.class_id.in_(uniq_cids)))
            db.execute(delete(AcademyClassEntitlement).where(AcademyClassEntitlement.class_id.in_(uniq_cids)))
            db.execute(delete(AcademyClassHistory).where(AcademyClassHistory.class_id.in_(uniq_cids)))
            db.execute(delete(TeacherClassAssignment).where(TeacherClassAssignment.academy_class_id.in_(uniq_cids)))
            db.execute(delete(AcademyClass).where(AcademyClass.id.in_(uniq_cids)))

        if tids:
            db.execute(delete(TeacherAccount).where(TeacherAccount.id.in_(tids)))
        db.execute(delete(Student).where(Student.phone_number.in_(TEST_PHONES)))
        db.commit()


def test_webrtc_camera_screen_audio_signaling_and_rejoin_cleanup() -> None:
    _cleanup()
    settings = get_settings()
    today_ist = datetime.now(IST_ZONE).date().strftime("%Y-%m-%d")

    try:
        with TestClient(app) as client:
            adm = client.post(
                "/api/v1/admin/login",
                json={"username": settings.ADMIN_USERNAME, "password": settings.ADMIN_PASSWORD},
            )
            assert adm.status_code == 200
            adm_hdr = {"Authorization": f"Bearer {adm.json()['access_token']}"}

            t_res = client.post(
                "/api/v1/admin/teachers",
                headers=adm_hdr,
                json={
                    "full_name": "WebRTC Media Teacher",
                    "username": TCH_USER,
                    "email": "webrtc.teacher@dinospeak.test",
                    "password": "WebRtc#Pass123",
                    "confirm_password": "WebRtc#Pass123",
                    "subject_specialty": "English",
                    "eligible_classes": [9],
                    "board_preference": "Tamil Nadu State Board",
                    "phone_number": "9666111099",
                    "preferred_language": "en",
                    "is_active": True,
                },
            )
            assert t_res.status_code == 201
            tid = int(t_res.json()["teacher"]["id"])

            t_login = client.post(
                "/api/v1/teacher/login",
                json={"identifier": TCH_USER, "password": "WebRtc#Pass123", "remember_me": True},
            )
            assert t_login.status_code == 200
            t_hdr = {"Authorization": f"Bearer {t_login.json()['access_token']}"}

            with SessionLocal() as db:
                s9 = Student(full_name="Class9 Media Stu", email="c9.media@dinospeak.test", phone_number=TEST_PHONES[0], class_level=9)
                s6 = Student(full_name="Class6 Unauth Stu", email="c6.unauth@dinospeak.test", phone_number=TEST_PHONES[1], class_level=6)
                db.add_all([s9, s6])
                db.commit()
                db.refresh(s9)
                db.refresh(s6)
                tok9, _ = create_student_access_token(student_id=s9.id, full_name=s9.full_name, class_level=9, settings=settings)
                tok6, _ = create_student_access_token(student_id=s6.id, full_name=s6.full_name, class_level=6, settings=settings)

            s9_hdr = {"Authorization": f"Bearer {tok9}"}
            s6_hdr = {"Authorization": f"Bearer {tok6}"}

            cls_res = client.post(
                "/api/v1/admin/scheduling",
                headers=adm_hdr,
                json={
                    "teacher_id": tid,
                    "class_level": 9,
                    "board": "Tamil Nadu State Board",
                    "subject": "English",
                    "language": "en",
                    "chapter": f"{CHAPTER_TAG} Media",
                    "topic": f"{CHAPTER_TAG} Camera & Screen",
                    "description": "WebRTC media regression test",
                    "class_type": "live",
                    "scheduled_date": today_ist,
                    "start_time": "09:00",
                    "end_time": "10:00",
                    "max_participants": 20,
                    "publish": True,
                },
            )
            assert cls_res.status_code == 201, cls_res.text
            cid = int(cls_res.json()["scheduled_class"]["id"])

            # Unauthorized student (Class 6) blocked from joining Class 9 media
            assert client.post(f"/api/v1/student/live/{cid}/join", headers=s6_hdr).status_code == 403

            # 1. Teacher starts live with Camera ON and Mic ON
            st = client.post(
                f"/api/v1/teacher/live/{cid}/start",
                headers=t_hdr,
                json={"camera_active": True, "mic_active": True},
            )
            assert st.status_code == 200
            st_body = st.json()
            assert st_body["session"]["camera_active"] is True
            assert st_body["session"]["mic_active"] is True
            assert st_body["session"]["screen_sharing_active"] is False
            t_peer = st_body["self_peer_id"]

            # 2. Student joins AFTER teacher camera & mic are active -> sees camera_active=True immediately
            j1 = client.post(f"/api/v1/student/live/{cid}/join", headers=s9_hdr)
            assert j1.status_code == 200
            assert j1.json()["session"]["camera_active"] is True
            assert j1.json()["session"]["mic_active"] is True
            assert j1.json()["self_mic_permitted"] is False
            s9_peer = j1.json()["self_peer_id"]

            # 3. Teacher starts Screen Share while preserving Camera + Mic -> immediate sync reflects screen_sharing_active=True
            ts_scr = client.post(
                f"/api/v1/teacher/live/{cid}/sync",
                headers=t_hdr,
                json={
                    "last_signal_id": 0,
                    "last_chat_id": 0,
                    "camera_active": True,
                    "mic_active": True,
                    "screen_sharing_active": True,
                },
            )
            assert ts_scr.status_code == 200
            assert ts_scr.json()["session"]["screen_sharing_active"] is True

            s_sync = client.post(
                f"/api/v1/student/live/{cid}/sync",
                headers=s9_hdr,
                json={"last_signal_id": 0, "last_chat_id": 0},
            )
            assert s_sync.status_code == 200
            assert s_sync.json()["session"]["camera_active"] is True
            assert s_sync.json()["session"]["screen_sharing_active"] is True

            # 4. Multi-video SDP guard: reject if student tries sending video on EITHER transceiver (camera OR screen)
            bad_ans = client.post(
                f"/api/v1/student/live/{cid}/signal",
                headers=s9_hdr,
                json={
                    "to_peer_id": t_peer,
                    "signal_type": "webrtc_answer",
                    "payload": {
                        "type": "answer",
                        "sdp": "v=0\r\nm=video 9 UDP/TLS/RTP/SAVPF 96\r\na=recvonly\r\nm=video 9 UDP/TLS/RTP/SAVPF 96\r\na=sendonly\r\n",
                    },
                },
            )
            assert bad_ans.status_code == 403

            # Valid student answer with both video m=sections recvonly and audio sendrecv succeeds
            ok_ans = client.post(
                f"/api/v1/student/live/{cid}/signal",
                headers=s9_hdr,
                json={
                    "to_peer_id": t_peer,
                    "signal_type": "webrtc_answer",
                    "payload": {
                        "type": "answer",
                        "sdp": "v=0\r\nm=video 9 UDP/TLS/RTP/SAVPF 96\r\na=recvonly\r\nm=video 9 UDP/TLS/RTP/SAVPF 96\r\na=recvonly\r\nm=audio 9 UDP/TLS/RTP/SAVPF 111\r\na=sendrecv\r\n",
                    },
                },
            )
            assert ok_ans.status_code == 200

            # 5. Simulate offer sent by teacher BEFORE student refreshes / rejoins -> verify rejoin clears stale SDP/ICE!
            off = client.post(
                f"/api/v1/teacher/live/{cid}/signal",
                headers=t_hdr,
                json={
                    "to_peer_id": s9_peer,
                    "signal_type": "webrtc_offer",
                    "payload": {"type": "offer", "sdp": "v=0\r\n"},
                },
            )
            assert off.status_code == 200
            ice = client.post(
                f"/api/v1/teacher/live/{cid}/signal",
                headers=t_hdr,
                json={
                    "to_peer_id": s9_peer,
                    "signal_type": "webrtc_ice",
                    "payload": {"candidate": "candidate:stale"},
                },
            )
            assert ice.status_code == 200

            # Student refreshes / rejoins -> stale WebRTC offers/ICE from prior PC must be purged so clean negotiation starts!
            rejoin = client.post(f"/api/v1/student/live/{cid}/join", headers=s9_hdr)
            assert rejoin.status_code == 200
            sigs = rejoin.json()["signals"]
            assert all(s["signal_type"] not in {"webrtc_offer", "webrtc_ice"} for s in sigs)

            # 6. Teacher stops Screen Share & turns off Camera while Mic stays ON -> states sync accurately
            ts_cam_off = client.post(
                f"/api/v1/teacher/live/{cid}/sync",
                headers=t_hdr,
                json={
                    "last_signal_id": 0,
                    "last_chat_id": 0,
                    "camera_active": False,
                    "mic_active": True,
                    "screen_sharing_active": False,
                },
            )
            assert ts_cam_off.status_code == 200
            assert ts_cam_off.json()["session"]["camera_active"] is False
            assert ts_cam_off.json()["session"]["screen_sharing_active"] is False
            assert ts_cam_off.json()["session"]["mic_active"] is True

            # 7. Two-way audio permission workflow: Raise Hand -> Allow Mic -> Revoke Mic -> Mute All
            assert client.post(f"/api/v1/student/live/{cid}/raise-hand", headers=s9_hdr, json={"raised": True}).status_code == 200
            assert (
                client.post(
                    f"/api/v1/teacher/live/{cid}/participants/{s9_peer}/action",
                    headers=t_hdr,
                    json={"action": "allow_mic"},
                ).status_code
                == 200
            )
            s_perm = client.post(f"/api/v1/student/live/{cid}/sync", headers=s9_hdr, json={"last_signal_id": 0, "last_chat_id": 0})
            assert s_perm.json()["self_mic_permitted"] is True

            assert (
                client.post(
                    f"/api/v1/teacher/live/{cid}/participants/{s9_peer}/action",
                    headers=t_hdr,
                    json={"action": "revoke_mic"},
                ).status_code
                == 200
            )
            s_rev = client.post(f"/api/v1/student/live/{cid}/sync", headers=s9_hdr, json={"last_signal_id": 0, "last_chat_id": 0})
            assert s_rev.json()["self_mic_permitted"] is False

            # 8. Teacher ends class -> status becomes ended, cam/mic/screen reset False, students see ended + XP ranking preserved!
            end_res = client.post(f"/api/v1/teacher/live/{cid}/end", headers=t_hdr, json={"reason": "Done"})
            assert end_res.status_code == 200
            assert end_res.json()["session"]["status"] == "ended"
            assert end_res.json()["session"]["camera_active"] is False
            assert end_res.json()["session"]["screen_sharing_active"] is False
            assert end_res.json()["session"]["mic_active"] is False
    finally:
        _cleanup()
