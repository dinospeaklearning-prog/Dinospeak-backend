"""End-to-end backend tests for Dino Academy (Admin & Student REST, XP Economy, Range Video, Security)."""

from datetime import datetime, timedelta, timezone
import uuid

from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import app


def _admin_headers(client: TestClient) -> dict[str, str]:
    settings = get_settings()
    res = client.post(
        "/api/v1/admin/login",
        json={"username": settings.ADMIN_USERNAME, "password": settings.ADMIN_PASSWORD},
    )
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def _register_student(client: TestClient, cls: int = 5) -> dict:
    tag = uuid.uuid4().hex[:8]
    digits = str(abs(hash(tag)) % 90_000_000 + 10_000_000)
    res = client.post(
        "/api/v1/students/register",
        json={
            "full_name": f"Academy Student {tag}",
            "email": f"acad.{tag}@dinospeak.in",
            "phone_number": f"97{digits}",
            "class_level": cls,
            "location": "Chennai",
            "password": "AcademyPass@2026!",
            "confirm_password": "AcademyPass@2026!",
        },
    )
    assert res.status_code == 201, res.text
    return res.json()


def test_academy_xp_unlock_refund_and_protected_range_stream() -> None:
    client = TestClient(app)
    adm = _admin_headers(client)

    # 1. Admin uploads tiny valid WebM payload + PDF material
    fake_webm = b"\x1a\x45\xdf\xa3" + (b"DINOSPEAK_VIDEO_FRAME" * 20)
    up_v = client.post(
        "/api/v1/admin/academy/upload-media?media_type=video",
        headers=adm,
        files={"file": ("lesson_demo.webm", fake_webm, "video/webm")},
    )
    assert up_v.status_code == 200, up_v.text
    video_url = up_v.json()["url"]

    up_m = client.post(
        "/api/v1/admin/academy/upload-media?media_type=material",
        headers=adm,
        files={"file": ("tenses_notes.pdf", b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF", "application/pdf")},
    )
    assert up_m.status_code == 200, up_m.text
    mat_url = up_m.json()["url"]

    # 2. Create Paid Recorded Class (cost 60 XP) & Live Class (cost 80 XP) for Class 5
    rec_res = client.post(
        "/api/v1/admin/academy/classes",
        headers=adm,
        json={
            "class_type": "recorded",
            "class_level": 5,
            "subject": "English",
            "chapter": "Chapter 3",
            "topic": "Types of Tenses",
            "title": "English - Tenses",
            "tamil_title": "ஆங்கிலம் - காலங்கள்",
            "teacher_name": "Ms. Kavitha",
            "teacher_title": "English Teacher",
            "language": "en",
            "description": "Learn Present, Past and Future tenses.",
            "video_url": video_url,
            "duration_minutes": 5,
            "required_xp": 60,
            "reward_xp": 40,
            "materials_json": [{"title": "Tenses - Class Notes.pdf", "file_type": "pdf", "size_label": "0.1 MB", "file_url": mat_url}],
            "is_published": True,
        },
    )
    assert rec_res.status_code == 201, rec_res.text
    rec_id = rec_res.json()["id"]

    live_start = (datetime.now(timezone.utc) + timedelta(hours=2)).isoformat()
    live_res = client.post(
        "/api/v1/admin/academy/classes",
        headers=adm,
        json={
            "class_type": "live",
            "class_level": 5,
            "subject": "Mathematics",
            "chapter": "Chapter 4",
            "topic": "Fractions",
            "title": "Mathematics - Fractions",
            "teacher_name": "Ms. Kavitha",
            "language": "en",
            "scheduled_at": live_start,
            "duration_minutes": 60,
            "required_xp": 80,
            "reward_xp": 50,
            "is_published": True,
        },
    )
    assert live_res.status_code == 201, live_res.text
    live_id = live_res.json()["id"]

    # 3. Create Quiz (awards 120 XP) & Homework (requires subjective grading) for Class 5
    quiz_res = client.post(
        "/api/v1/admin/academy/assignments",
        headers=adm,
        json={
            "academy_class_id": rec_id,
            "class_level": 5,
            "subject": "English",
            "chapter": "Chapter 3",
            "kind": "quiz",
            "title": "English - Tenses Quiz",
            "instructions": "Select the correct tense.",
            "max_marks": 10,
            "xp_reward": 120,
            "is_published": True,
            "questions_json": [
                {
                    "question_order": 1,
                    "question_type": "mcq",
                    "question_en": "She ___ to school every day.",
                    "options_en": ["go", "goes", "went", "gone"],
                    "correct_index": 1,
                    "marks": 5,
                },
                {
                    "question_order": 2,
                    "question_type": "true_false",
                    "question_en": "Yesterday indicates past tense.",
                    "options_en": ["True", "False"],
                    "correct_index": 0,
                    "marks": 5,
                },
            ],
        },
    )
    assert quiz_res.status_code == 201, quiz_res.text
    quiz_id = quiz_res.json()["id"]

    hw_res = client.post(
        "/api/v1/admin/academy/assignments",
        headers=adm,
        json={
            "academy_class_id": rec_id,
            "class_level": 5,
            "subject": "English",
            "chapter": "Chapter 3",
            "kind": "homework",
            "title": "English - My Hobby",
            "instructions": "Write 5 lines about your hobby.",
            "max_marks": 10,
            "xp_reward": 50,
            "is_published": True,
        },
    )
    assert hw_res.status_code == 201, hw_res.text
    hw_id = hw_res.json()["id"]

    # 4. Student Class 8 cannot see/unlock Class 5 class
    st8 = _register_student(client, cls=8)
    h8 = {"Authorization": f"Bearer {st8['access_token']}"}
    land8 = client.get("/api/v1/student/academy/landing", headers=h8).json()
    assert all(c["id"] != rec_id for c in land8["recorded_classes"])
    un8 = client.post(f"/api/v1/student/academy/classes/{rec_id}/unlock", headers=h8)
    assert un8.status_code == 200
    assert un8.json()["unlocked"] is False

    # 5. Student Class 5 starts with 0 XP -> unlock 60 XP fails cleanly without deduction
    st5 = _register_student(client, cls=5)
    h5 = {"Authorization": f"Bearer {st5['access_token']}"}
    fail_unlock = client.post(f"/api/v1/student/academy/classes/{rec_id}/unlock", headers=h5)
    assert fail_unlock.status_code == 200
    assert fail_unlock.json()["unlocked"] is False
    assert fail_unlock.json()["xp_deducted"] == 0

    # Video token blocked before unlock
    assert client.get(f"/api/v1/student/academy/videos/{rec_id}/play-token", headers=h5).status_code == 403

    # 6. Complete Quiz -> earns 120 XP (both total_earned_xp & available_xp = 120)
    q_sub = client.post(
        f"/api/v1/student/academy/assignments/{quiz_id}/quiz",
        headers=h5,
        json={"answers": [1, 0]},
    )
    assert q_sub.status_code == 200, q_sub.text
    q_body = q_sub.json()
    assert q_body["auto_score"] == 10
    assert q_body["xp_earned"] == 120
    assert q_body["available_xp"] >= 120
    earned_before_spend = q_body["total_earned_xp"]

    # Duplicate quiz attempt does not double-award XP
    q_dup = client.post(
        f"/api/v1/student/academy/assignments/{quiz_id}/quiz",
        headers=h5,
        json={"answers": [1, 0]},
    )
    assert q_dup.status_code == 200
    assert q_dup.json()["xp_earned"] == 0

    # 7. Unlock 60 XP Recorded Class -> available_xp drops by 60, total_earned_xp stays UNCHANGED!
    u_rec = client.post(f"/api/v1/student/academy/classes/{rec_id}/unlock", headers=h5)
    assert u_rec.status_code == 200, u_rec.text
    u_json = u_rec.json()
    assert u_json["unlocked"] is True
    assert u_json["xp_deducted"] == 60
    assert u_json["total_earned_xp"] == earned_before_spend
    assert u_json["available_xp"] == earned_before_spend - 60

    # Re-unlock does NOT double charge
    u_again = client.post(f"/api/v1/student/academy/classes/{rec_id}/unlock", headers=h5)
    assert u_again.status_code == 200
    assert u_again.json()["already_unlocked"] is True
    assert u_again.json()["xp_deducted"] == 0

    # 8. Protected Video Streaming + HTTP 206 Partial Content
    tok_res = client.get(f"/api/v1/student/academy/videos/{rec_id}/play-token", headers=h5)
    assert tok_res.status_code == 200, tok_res.text
    stream_url = tok_res.json()["stream_url"]
    stream_206 = client.get(f"/api/v1{stream_url}", headers={"Range": "bytes=0-31"})
    assert stream_206.status_code == 206, stream_206.text
    assert stream_206.headers.get("accept-ranges") == "bytes"
    assert len(stream_206.content) == 32

    # Forged stream token rejected
    forged = client.get(f"/api/v1/academy/media/video/{rec_id}/stream?token=forged.badtoken")
    assert forged.status_code in (401, 403)

    # Update video progress to completion -> earns 40 XP once
    p1 = client.post(
        f"/api/v1/student/academy/videos/{rec_id}/progress",
        headers=h5,
        json={"position_sec": 115, "duration_sec": 120},
    )
    assert p1.status_code == 200
    assert p1.json()["completed"] is True
    assert p1.json()["xp_earned"] == 40

    # 9. Unlock 80 XP Live Class, then Admin cancels -> atomic XP refund!
    u_live = client.post(f"/api/v1/student/academy/classes/{live_id}/unlock", headers=h5)
    assert u_live.status_code == 200, u_live.text
    avail_after_live = u_live.json()["available_xp"]

    cancel_res = client.post(f"/api/v1/admin/academy/classes/{live_id}/cancel", headers=adm)
    assert cancel_res.status_code == 200
    assert cancel_res.json()["refunded_students_count"] == 1

    land5 = client.get("/api/v1/student/academy/landing", headers=h5).json()
    assert land5["available_xp"] == avail_after_live + 80

    # 10. Student uploads worksheet & submits homework, Admin grades with marks + feedback
    ws_up = client.post(
        "/api/v1/student/academy/upload-worksheet",
        headers=h5,
        files={"file": ("my_hobby.txt", b"I love reading books with Dino.", "text/plain")},
    )
    assert ws_up.status_code == 200, ws_up.text

    hw_sub = client.post(
        f"/api/v1/student/academy/assignments/{hw_id}/homework",
        headers=h5,
        json={"text_answer": "Reading English stories is my hobby.", "attachment_url": ws_up.json()["url"]},
    )
    assert hw_sub.status_code == 200, hw_sub.text

    subs = client.get("/api/v1/admin/academy/submissions", headers=adm).json()
    target_sub = next(s for s in subs if s["assignment_id"] == hw_id)
    graded = client.post(
        f"/api/v1/admin/academy/submissions/{target_sub['id']}/grade",
        headers=adm,
        json={"teacher_marks": 9, "teacher_feedback": "Very good writing! Keep it up!", "award_xp": True},
    )
    assert graded.status_code == 200, graded.text

    # Student sees graded homework + feedback
    st_hw = client.get("/api/v1/student/academy/assignments?kind=homework&subject=English", headers=h5)
    assert st_hw.status_code == 200
    hw_item = next(a for a in st_hw.json() if a["id"] == hw_id)
    assert hw_item["submission_status"] == "graded"
    assert hw_item["teacher_marks"] == 9
    assert "Very good writing" in (hw_item["teacher_feedback"] or "")
