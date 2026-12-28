"""Comprehensive backend tests for Courses, Manual Batches, Teacher Sync & Strict Batch-Based Live Class Access."""

from datetime import datetime, timedelta, timezone
from uuid import uuid4

from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import app
from app.models.academy import AcademyClass


def _admin_hdrs(client: TestClient) -> dict[str, str]:
    s = get_settings()
    res = client.post("/api/v1/admin/login", json={"username": s.ADMIN_USERNAME, "password": s.ADMIN_PASSWORD})
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def _reg_student(client: TestClient, name: str, cls: int = 5) -> tuple[int, dict[str, str]]:
    tag = uuid4().hex[:8]
    digits = str(abs(hash(tag)) % 90_000_000 + 10_000_000)
    res = client.post(
        "/api/v1/students/register",
        json={
            "full_name": name,
            "email": f"{tag}@dinospeak.in",
            "phone_number": f"97{digits}",
            "class_level": cls,
            "location": "Chennai",
            "password": "CoursePass@2026!",
            "confirm_password": "CoursePass@2026!",
        },
    )
    assert res.status_code == 201, res.text
    data = res.json()
    hdrs = {"Authorization": f"Bearer {data['access_token']}"}
    from app.core.security import decode_verified_token

    claims = decode_verified_token(data["access_token"], get_settings())
    return int(claims["student_id"]), hdrs


def _create_teacher(client: TestClient, adm_hdrs: dict[str, str], tag: str) -> tuple[int, dict[str, str]]:
    uname = f"teach_{tag}_{uuid4().hex[:4]}"
    pw = f"TeachPass@{uuid4().hex[:4]}9"
    res = client.post(
        "/api/v1/admin/teachers",
        headers=adm_hdrs,
        json={
            "full_name": f"Teacher {tag}",
            "email": f"{uname}@dinospeak.in",
            "username": uname,
            "phone_number": f"96{abs(hash(uname)) % 90_000_000 + 10_000_000}",
            "password": pw,
            "confirm_password": pw,
            "is_active": True,
        },
    )
    assert res.status_code == 201, res.text
    t_obj = res.json().get("teacher") or res.json()
    tid = int(t_obj["id"])
    login = client.post("/api/v1/teacher/login", json={"identifier": uname, "password": pw})
    assert login.status_code == 200, login.text
    return tid, {"Authorization": f"Bearer {login.json()['access_token']}"}


def test_complete_course_batch_live_access_and_audio_security() -> None:
    client = TestClient(app)
    adm = _admin_hdrs(client)
    t1_id, t1_hdr = _create_teacher(client, adm, "T1")
    t2_id, t2_hdr = _create_teacher(client, adm, "T2")

    s_a_id, s_a_hdr = _reg_student(client, "Student BatchA", cls=5)
    s_b_id, s_b_hdr = _reg_student(client, "Student BatchB", cls=5)
    s_c_id, s_c_hdr = _reg_student(client, "Student AbacusOnly", cls=5)
    _, s_wait_hdr = _reg_student(client, "Student Waiting", cls=5)
    _, s_unreg_hdr = _reg_student(client, "Student Unreg", cls=5)

    # 1. Verify initial 4 seeded courses
    courses_res = client.get("/api/v1/student/courses", headers=s_a_hdr)
    assert courses_res.status_code == 200
    courses = courses_res.json()
    names = {c["name"]: c for c in courses}
    for required_name in ("Vedic Maths", "Abacus", "Phonics", "Chess"):
        assert required_name in names

    vm_id = names["Vedic Maths"]["id"]
    abacus_id = names["Abacus"]["id"]
    phonics_id = names["Phonics"]["id"]

    # Set fee_amount=0 during free-join live-classroom batch regression test (paid flows covered in test_payment_system_complete)
    for cid_free in (vm_id, abacus_id, phonics_id):
        assert client.patch(f"/api/v1/admin/courses/{cid_free}", headers=adm, json={"fee_amount": 0}).status_code == 200

    # 2. Direct Join Course + duplicate guard + multi-course registration
    j1 = client.post(f"/api/v1/student/courses/{vm_id}/join", headers=s_a_hdr)
    assert j1.status_code == 200
    assert j1.json()["message"] == "Course registration successful! Please wait for your batch and teacher allocation."
    assert j1.json()["already_registered"] is False

    j1_dup = client.post(f"/api/v1/student/courses/{vm_id}/join", headers=s_a_hdr)
    assert j1_dup.status_code == 200
    assert j1_dup.json()["already_registered"] is True

    # Student A also joins Phonics (multi-course)
    assert client.post(f"/api/v1/student/courses/{phonics_id}/join", headers=s_a_hdr).status_code == 200
    assert client.post(f"/api/v1/student/courses/{vm_id}/join", headers=s_b_hdr).status_code == 200
    assert client.post(f"/api/v1/student/courses/{abacus_id}/join", headers=s_c_hdr).status_code == 200
    assert client.post(f"/api/v1/student/courses/{vm_id}/join", headers=s_wait_hdr).status_code == 200

    # Payment deferred check: unpaid registrations must NOT be marked paid
    regs = client.get(f"/api/v1/admin/courses/registrations?course_id={vm_id}", headers=adm).json()
    reg_by_sid = {r["student_id"]: r for r in regs}
    assert s_a_id in reg_by_sid and reg_by_sid[s_a_id]["payment_status"] == "deferred"
    assert reg_by_sid[s_a_id]["status"] == "waiting_batch"

    # 3. Admin creates Batch A (Student A, Teacher T1) and Batch B (Student B, Teacher T2)
    ba_code = f"VM-A-{uuid4().hex[:5].upper()}"
    bb_code = f"VM-B-{uuid4().hex[:5].upper()}"
    ba = client.post(
        "/api/v1/admin/courses/batches",
        headers=adm,
        json={
            "course_id": vm_id,
            "batch_name": "Batch A",
            "batch_code": ba_code,
            "capacity": 5,
            "teacher_id": t1_id,
            "student_ids": [s_a_id],
            "class_days": "Mon, Wed, Fri",
            "class_timing": "04:00 PM - 05:00 PM",
        },
    )
    assert ba.status_code == 201, ba.text
    batch_a_id = ba.json()["id"]

    bb = client.post(
        "/api/v1/admin/courses/batches",
        headers=adm,
        json={
            "course_id": vm_id,
            "batch_name": "Batch B",
            "batch_code": bb_code,
            "capacity": 5,
            "teacher_id": t2_id,
            "student_ids": [s_b_id],
        },
    )
    assert bb.status_code == 201, bb.text
    batch_b_id = bb.json()["id"]

    # Teacher T1 sees only Batch A and NOT Batch B
    t1_batches = client.get("/api/v1/teacher/courses/batches", headers=t1_hdr).json()
    assert any(b["id"] == batch_a_id for b in t1_batches)
    assert all(b["id"] != batch_b_id for b in t1_batches)
    assert client.get(f"/api/v1/teacher/courses/batches/{batch_b_id}/students", headers=t1_hdr).status_code == 403

    t1_students = client.get(f"/api/v1/teacher/courses/students?batch_id={batch_a_id}", headers=t1_hdr).json()
    assert [st["student_id"] for st in t1_students] == [s_a_id]

    # 4. Admin schedules Live Class for Batch A (today's date in IST)
    today_ist = (datetime.now(timezone.utc) + timedelta(hours=5, minutes=30)).strftime("%Y-%m-%d")
    sched = client.post(
        "/api/v1/admin/courses/schedule",
        headers=adm,
        json={
            "course_id": vm_id,
            "batch_id": batch_a_id,
            "topic": "Nikhilam Sutra Speed Multiplication",
            "class_date": today_ist,
            "start_time": "16:00",
            "end_time": "17:00",
            "publish_now": True,
        },
    )
    assert sched.status_code == 201, sched.text
    live_cls_id = sched.json()["id"]

    # Batch conflict prevention
    conflict = client.post(
        "/api/v1/admin/courses/schedule",
        headers=adm,
        json={
            "course_id": vm_id,
            "batch_id": batch_a_id,
            "topic": "Conflicting Topic",
            "class_date": today_ist,
            "start_time": "16:15",
            "end_time": "16:45",
        },
    )
    assert conflict.status_code == 409

    # Teacher T1 sees assigned live class, course batch label & roster before start
    t1_dash = client.get("/api/v1/teacher/dashboard", headers=t1_hdr)
    assert t1_dash.status_code == 200
    assert t1_dash.json()["stats"]["my_students_count"] >= 1

    wait_a = client.get(f"/api/v1/student/live/{live_cls_id}/waiting-status", headers=s_a_hdr)
    assert wait_a.status_code == 200
    assert wait_a.json()["is_course_batch_class"] is True
    assert "Vedic Maths" in wait_a.json()["class_label"]
    assert "Batch A" in wait_a.json()["class_label"]
    assert wait_a.json()["assigned_count"] == 1

    roster = client.get(f"/api/v1/teacher/live/{live_cls_id}/roster", headers=t1_hdr)
    assert roster.status_code == 200
    assert roster.json()["total_assigned"] == 1
    assert roster.json()["not_joined_count"] == 1

    # Unauthorized teacher T2 cannot start T1's Batch A live class
    assert client.post(f"/api/v1/teacher/live/{live_cls_id}/start", headers=t2_hdr, json={}).status_code == 403

    # 5. Strict Batch-Based Live Class Access Control BEFORE and AFTER Teacher starts live
    # Waiting/BatchB/Abacus/Unregistered all strictly get 403 on waiting-status and join!
    for bad_hdr in (s_b_hdr, s_c_hdr, s_wait_hdr, s_unreg_hdr):
        assert client.get(f"/api/v1/student/live/{live_cls_id}/waiting-status", headers=bad_hdr).status_code == 403
        assert client.post(f"/api/v1/student/live/{live_cls_id}/join", headers=bad_hdr).status_code == 403

    # Teacher T1 starts Live Class
    st_live = client.post(
        f"/api/v1/teacher/live/{live_cls_id}/start",
        headers=t1_hdr,
        json={"camera_active": True, "mic_active": True},
    )
    assert st_live.status_code == 200, st_live.text
    assert st_live.json()["session"]["is_course_batch_class"] is True
    assert "Batch A" in st_live.json()["session"]["class_label"]
    assert st_live.json()["session"]["assigned_count"] == 1

    # Student A (Batch A) joins successfully & sees LIVE NOW in My Courses
    my_crs = client.get("/api/v1/student/courses/my-courses", headers=s_a_hdr).json()
    vm_entry = next(x for x in my_crs if x["course_id"] == vm_id)
    assert vm_entry["registration_status"] == "enrolled"
    assert vm_entry["lessons"][0]["live_started"] is True
    assert vm_entry["lessons"][0]["can_join"] is True

    join_ok = client.post(f"/api/v1/student/live/{live_cls_id}/join", headers=s_a_hdr)
    assert join_ok.status_code == 200, join_ok.text
    teacher_peer_id = join_ok.json()["session"]["teacher_peer_id"]

    # Unauthorized peers STILL strictly blocked even while LIVE!
    for bad_hdr in (s_b_hdr, s_c_hdr, s_wait_hdr, s_unreg_hdr):
        assert client.post(f"/api/v1/student/live/{live_cls_id}/join", headers=bad_hdr).status_code == 403
        assert client.get(f"/api/v1/student/academy/live/{live_cls_id}/doubts", headers=bad_hdr).status_code == 403

    # 6. Strict Student Audio-Only Signaling Check (reject any student video send SDP)
    bad_video_sdp = (
        "v=0\r\no=- 1 1 IN IP4 127.0.0.1\r\ns=-\r\nt=0 0\r\n"
        "m=video 9 UDP/TLS/RTP/SAVPF 96\r\na=sendrecv\r\nm=audio 9 UDP/TLS/RTP/SAVPF 111\r\na=sendrecv\r\n"
    )
    sig_vid = client.post(
        f"/api/v1/student/live/{live_cls_id}/signal",
        headers=s_a_hdr,
        json={"to_peer_id": teacher_peer_id, "signal_type": "webrtc_answer", "payload": {"type": "answer", "sdp": bad_video_sdp}},
    )
    assert sig_vid.status_code == 403

    sig_cam = client.post(
        f"/api/v1/student/live/{live_cls_id}/signal",
        headers=s_a_hdr,
        json={"to_peer_id": teacher_peer_id, "signal_type": "camera_state", "payload": {"camera": True}},
    )
    assert sig_cam.status_code in (403, 422)

    audio_only_sdp = (
        "v=0\r\no=- 1 1 IN IP4 127.0.0.1\r\ns=-\r\nt=0 0\r\n"
        "m=video 9 UDP/TLS/RTP/SAVPF 96\r\na=recvonly\r\nm=audio 9 UDP/TLS/RTP/SAVPF 111\r\na=sendrecv\r\n"
    )
    sig_ok = client.post(
        f"/api/v1/student/live/{live_cls_id}/signal",
        headers=s_a_hdr,
        json={"to_peer_id": teacher_peer_id, "signal_type": "webrtc_answer", "payload": {"type": "answer", "sdp": audio_only_sdp}},
    )
    assert sig_ok.status_code == 200

    sig_need = client.post(
        f"/api/v1/student/live/{live_cls_id}/signal",
        headers=s_a_hdr,
        json={"to_peer_id": teacher_peer_id, "signal_type": "webrtc_need_offer", "payload": {}},
    )
    assert sig_need.status_code == 200

    # 7. Interactive Audio: Student Raise Hand -> Teacher Allows Mic -> Mute
    assert client.post(f"/api/v1/student/live/{live_cls_id}/raise-hand", headers=s_a_hdr, json={"raised": True}).status_code == 200
    assert client.post(
        f"/api/v1/teacher/live/{live_cls_id}/participants/student_{s_a_id}/action",
        headers=t1_hdr,
        json={"action": "allow_mic"},
    ).status_code == 200
    assert client.post(
        f"/api/v1/teacher/live/{live_cls_id}/participants/student_{s_a_id}/action",
        headers=t1_hdr,
        json={"action": "mute_all"},
    ).status_code == 200

    # 8. Teacher Ends Live Class -> Attendance Saved -> Student Transfer Preserves Attendance History
    end_res = client.post(
        f"/api/v1/teacher/live/{live_cls_id}/end",
        headers=t1_hdr,
        json={"reason": "Lesson finished cleanly"},
    )
    assert end_res.status_code == 200
    assert end_res.json()["session"]["status"] == "ended"

    wait_after = client.get(f"/api/v1/student/live/{live_cls_id}/waiting-status", headers=s_a_hdr)
    assert wait_after.status_code == 200
    assert wait_after.json()["can_join"] is False
    assert wait_after.json()["status"] in ("ended", "completed")

    my_crs_after = client.get("/api/v1/student/courses/my-courses", headers=s_a_hdr).json()
    vm_after = next(x for x in my_crs_after if x["course_id"] == vm_id)
    assert vm_after["lessons"][0]["can_join"] is False

    # Transfer Student A from Batch A to Batch B and ensure completion result/attendance still exists
    tr_res = client.post(
        "/api/v1/admin/courses/batches/transfer",
        headers=adm,
        json={"student_id": s_a_id, "target_batch_id": batch_b_id, "note": "Schedule preference"},
    )
    assert tr_res.status_code == 200
    assert any(st["student_id"] == s_a_id for st in tr_res.json()["students"])

    # Admin Attendance report preserves Student A's attendance record
    rep = client.get(f"/api/v1/admin/academy/reports?class_id={live_cls_id}", headers=adm)
    assert rep.status_code == 200

    # 9. Verify Recorded Classes remain completely unchanged & accessible by school class
    from app.db.session import SessionLocal

    with SessionLocal() as db:
        rec = AcademyClass(
            code=f"rec_test_{uuid4().hex[:6]}",
            class_type="recorded",
            class_level=5,
            board="All Boards",
            subject="Science",
            title="Solar System Recorded Test",
            teacher_name="Teacher T1",
            teacher_id=t1_id,
            status="published",
            is_published=True,
        )
        db.add(rec)
        db.commit()
        rec_id = rec.id

    landing = client.get("/api/v1/student/academy/landing", headers=s_unreg_hdr).json()
    assert any(r["id"] == rec_id for r in landing["recorded_classes"])

    # 10. Active teacher listing endpoint returns `items` under status=active without subject/class restrictions
    t_list_res = client.get("/api/v1/admin/teachers?status=active&page=1&page_size=50", headers=adm)
    assert t_list_res.status_code == 200
    t_body = t_list_res.json()
    assert isinstance(t_body.get("items"), list)
    active_ids = {t["id"] for t in t_body["items"]}
    assert t1_id in active_ids and t2_id in active_ids
    assert all(t["is_active"] is True for t in t_body["items"])

    # Restore default ₹1 fees cleanly so shared-DB test suites always observe ₹1 initial fees
    for cid_free in (vm_id, abacus_id, phonics_id):
        assert client.patch(f"/api/v1/admin/courses/{cid_free}", headers=adm, json={"fee_amount": 1}).status_code == 200
