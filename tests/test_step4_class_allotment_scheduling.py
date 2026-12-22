"""Step 4 end-to-end tests: Admin Class Allotment, Asia/Kolkata Scheduling, Conflicts, Filters & Teacher Sync."""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.main import app
from app.models.academy import AcademyClass
from app.models.teacher import AcademyClassHistory, TeacherAccount, TeacherClassAssignment

IST_ZONE = ZoneInfo("Asia/Kolkata")
T1_USER = "step4_sched_teacher_1"
T2_USER = "step4_sched_teacher_2"
TEST_PREFIX = "Step4TestChapter"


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
            db.execute(delete(AcademyClassHistory).where(AcademyClassHistory.class_id.in_(uniq_cids)))
            db.execute(
                delete(TeacherClassAssignment).where(
                    TeacherClassAssignment.academy_class_id.in_(uniq_cids)
                )
            )
            db.execute(delete(AcademyClass).where(AcademyClass.id.in_(uniq_cids)))
        if tids:
            db.execute(delete(TeacherAccount).where(TeacherAccount.id.in_(tids)))
        db.commit()


def test_step4_class_allotment_scheduling_and_teacher_sync() -> None:
    _cleanup()
    settings = get_settings()
    today_ist = datetime.now(IST_ZONE).date()
    today_str = today_ist.strftime("%Y-%m-%d")
    tomorrow_str = (today_ist + timedelta(days=1)).strftime("%Y-%m-%d")

    try:
        with TestClient(app) as client:
            adm = client.post(
                "/api/v1/admin/login",
                json={"username": settings.ADMIN_USERNAME, "password": settings.ADMIN_PASSWORD},
            )
            assert adm.status_code == 200
            ahdr = {"Authorization": f"Bearer {adm.json()['access_token']}"}

            # Create Teacher 1 (English, Classes 8-10, Tamil Nadu State Board)
            r1 = client.post(
                "/api/v1/admin/teachers",
                headers=ahdr,
                json={
                    "full_name": "Step4 Primary Educator",
                    "email": "step4.t1@dinospeak.test",
                    "username": T1_USER,
                    "phone_number": "9876541111",
                    "password": "Step4Pass123",
                    "confirm_password": "Step4Pass123",
                    "subject_specialty": "English",
                    "eligible_classes": [8, 9, 10],
                    "board_preference": "Tamil Nadu State Board",
                    "preferred_language": "en",
                    "is_active": True,
                },
            )
            assert r1.status_code == 201
            t1_id = r1.json()["teacher"]["id"]

            # Create Teacher 2 (Mathematics, Classes 6-7)
            r2 = client.post(
                "/api/v1/admin/teachers",
                headers=ahdr,
                json={
                    "full_name": "Step4 Second Educator",
                    "email": "step4.t2@dinospeak.test",
                    "username": T2_USER,
                    "phone_number": "9876542222",
                    "password": "Step4Pass123",
                    "confirm_password": "Step4Pass123",
                    "subject_specialty": "Mathematics",
                    "eligible_classes": [6, 7],
                    "board_preference": "CBSE",
                    "preferred_language": "en",
                    "is_active": True,
                },
            )
            assert r2.status_code == 201
            t2_id = r2.json()["teacher"]["id"]

            # Log in Teacher 1 & clear temp password requirement for portal queries
            lt1 = client.post(
                "/api/v1/teacher/login",
                json={"identifier": T1_USER, "password": "Step4Pass123", "remember_me": True},
            )
            assert lt1.status_code == 200
            t1_hdr = {"Authorization": f"Bearer {lt1.json()['access_token']}"}

            lt2 = client.post(
                "/api/v1/teacher/login",
                json={"identifier": T2_USER, "password": "Step4Pass123", "remember_me": False},
            )
            assert lt2.status_code == 200
            t2_hdr = {"Authorization": f"Bearer {lt2.json()['access_token']}"}

            # Teacher role cannot call Admin scheduling endpoints
            assert client.get("/api/v1/admin/scheduling", headers=t1_hdr).status_code == 403

            # 1. Assign & Publish Class 1 (Today IST, 16:00 - 17:00)
            c1 = client.post(
                "/api/v1/admin/scheduling",
                headers=ahdr,
                json={
                    "teacher_id": t1_id,
                    "class_level": 10,
                    "subject": "English",
                    "board": "Tamil Nadu State Board",
                    "language": "en",
                    "chapter": f"{TEST_PREFIX} Prose One",
                    "topic": "The Old Man and the Sea",
                    "description": "Guided reading and grammar focus.",
                    "class_type": "live",
                    "scheduled_date": today_str,
                    "start_time": "16:00",
                    "end_time": "17:00",
                    "max_participants": 45,
                    "publish": True,
                },
            )
            assert c1.status_code == 201, c1.text
            cls1 = c1.json()["scheduled_class"]
            cls1_id = cls1["id"]
            assert cls1["duration_minutes"] == 60
            assert cls1["is_published"] is True
            assert cls1["is_today"] is True
            assert cls1["scheduled_date_ist"] == today_str
            assert cls1["start_time_ist"] == "04:00 PM"
            assert cls1["end_time_ist"] == "05:00 PM"
            assert cls1["live_classroom_available"] is False

            # 2. Save Draft Class 2 (Tomorrow IST, 10:00 - 10:45, publish=False)
            c2 = client.post(
                "/api/v1/admin/scheduling",
                headers=ahdr,
                json={
                    "teacher_id": t1_id,
                    "class_level": 9,
                    "subject": "English",
                    "board": "Tamil Nadu State Board",
                    "language": "en",
                    "chapter": f"{TEST_PREFIX} Grammar Draft",
                    "topic": "Active and Passive Voice",
                    "description": "Draft session not yet published.",
                    "class_type": "live",
                    "scheduled_date": tomorrow_str,
                    "start_time": "10:00",
                    "end_time": "10:45",
                    "max_participants": 40,
                    "publish": False,
                },
            )
            assert c2.status_code == 201
            cls2_id = c2.json()["scheduled_class"]["id"]
            assert c2.json()["scheduled_class"]["status"] == "draft"

            # 3. Eligibility & Time Validation Checks
            # Ineligible class level (Class 5 not in [8, 9, 10])
            bad_lvl = client.post(
                "/api/v1/admin/scheduling",
                headers=ahdr,
                json={
                    "teacher_id": t1_id,
                    "class_level": 5,
                    "subject": "English",
                    "board": "Tamil Nadu State Board",
                    "language": "en",
                    "chapter": f"{TEST_PREFIX} Bad",
                    "topic": "Invalid Class",
                    "description": "Should fail eligibility check.",
                    "class_type": "live",
                    "scheduled_date": tomorrow_str,
                    "start_time": "12:00",
                    "end_time": "12:45",
                    "max_participants": 30,
                    "publish": True,
                },
            )
            assert bad_lvl.status_code == 422

            # Mismatched subject
            bad_subj = client.post(
                "/api/v1/admin/scheduling",
                headers=ahdr,
                json={
                    "teacher_id": t1_id,
                    "class_level": 8,
                    "subject": "Mathematics",
                    "board": "Tamil Nadu State Board",
                    "language": "en",
                    "chapter": f"{TEST_PREFIX} BadSubj",
                    "topic": "Wrong Subject",
                    "description": "Should fail subject check.",
                    "class_type": "live",
                    "scheduled_date": tomorrow_str,
                    "start_time": "12:00",
                    "end_time": "12:45",
                    "max_participants": 30,
                    "publish": True,
                },
            )
            assert bad_subj.status_code == 422

            # Invalid end <= start
            bad_time = client.post(
                "/api/v1/admin/scheduling",
                headers=ahdr,
                json={
                    "teacher_id": t1_id,
                    "class_level": 8,
                    "subject": "English",
                    "board": "Tamil Nadu State Board",
                    "language": "en",
                    "chapter": f"{TEST_PREFIX} BadTime",
                    "topic": "Reverse Time",
                    "description": "End time before start time.",
                    "class_type": "live",
                    "scheduled_date": tomorrow_str,
                    "start_time": "15:00",
                    "end_time": "14:00",
                    "max_participants": 30,
                    "publish": True,
                },
            )
            assert bad_time.status_code == 422

            # 4. Overlap & Duplicate Conflict Prevention (16:30 - 17:30 overlaps 16:00 - 17:00)
            overlap_res = client.post(
                "/api/v1/admin/scheduling",
                headers=ahdr,
                json={
                    "teacher_id": t1_id,
                    "class_level": 8,
                    "subject": "English",
                    "board": "Tamil Nadu State Board",
                    "language": "en",
                    "chapter": f"{TEST_PREFIX} Overlap",
                    "topic": "Conflicting Slot",
                    "description": "Overlaps existing class.",
                    "class_type": "live",
                    "scheduled_date": today_str,
                    "start_time": "16:30",
                    "end_time": "17:30",
                    "max_participants": 35,
                    "publish": True,
                },
            )
            assert overlap_res.status_code == 409

            # Deactivate Teacher 1 -> assignment blocked (400), then reactivate
            deact_res = client.post(
                f"/api/v1/admin/teachers/{t1_id}/toggle-status",
                headers=ahdr,
                json={"is_active": False},
            )
            assert deact_res.status_code == 200
            inactive_res = client.post(
                "/api/v1/admin/scheduling",
                headers=ahdr,
                json={
                    "teacher_id": t1_id,
                    "class_level": 8,
                    "subject": "English",
                    "board": "Tamil Nadu State Board",
                    "language": "en",
                    "chapter": f"{TEST_PREFIX} Inactive",
                    "topic": "Inactive Teacher",
                    "description": "Should reject inactive teacher.",
                    "class_type": "live",
                    "scheduled_date": tomorrow_str,
                    "start_time": "18:00",
                    "end_time": "18:45",
                    "max_participants": 30,
                    "publish": True,
                },
            )
            assert inactive_res.status_code == 400
            react_res = client.post(
                f"/api/v1/admin/teachers/{t1_id}/toggle-status",
                headers=ahdr,
                json={"is_active": True},
            )
            assert react_res.status_code == 200

            # Re-authenticate Teacher 1 since deactivation revokes active sessions (Step 3 security)
            lt1_fresh = client.post(
                "/api/v1/teacher/login",
                json={"identifier": T1_USER, "password": "Step4Pass123", "remember_me": True},
            )
            assert lt1_fresh.status_code == 200
            t1_hdr = {"Authorization": f"Bearer {lt1_fresh.json()['access_token']}"}

            # 5. Teacher Portal sees ONLY published classes assigned to themselves
            td1 = client.get("/api/v1/teacher/classes", headers=t1_hdr)
            assert td1.status_code == 200
            ids_t1 = [c["id"] for c in td1.json()["assigned_classes"]]
            assert cls1_id in ids_t1
            assert cls2_id not in ids_t1  # Draft must NOT be visible to teacher

            td2 = client.get("/api/v1/teacher/classes", headers=t2_hdr)
            assert td2.status_code == 200
            assert td2.json()["assigned_classes"] == []

            # 6. Admin Profile Detail reflects updated teacher stats & assigned_classes
            prof1 = client.get(f"/api/v1/admin/teachers/{t1_id}", headers=ahdr)
            assert prof1.status_code == 200
            assert prof1.json()["stats"]["todays_classes_count"] >= 1
            assert len(prof1.json()["assigned_classes"]) == 2

            # 7. Admin Edits / Reschedules Class 1 + verifies Sync & History
            upd = client.patch(
                f"/api/v1/admin/scheduling/{cls1_id}",
                headers=ahdr,
                json={
                    "topic": "The Old Man and the Sea (Revised)",
                    "scheduled_date": tomorrow_str,
                    "start_time": "14:00",
                    "end_time": "14:45",
                },
            )
            assert upd.status_code == 200
            assert upd.json()["scheduled_class"]["duration_minutes"] == 45
            assert upd.json()["scheduled_class"]["scheduled_date_ist"] == tomorrow_str
            actions = [h["action"] for h in upd.json()["history"]]
            assert "published" in actions and "rescheduled" in actions

            # Teacher 1 sees updated time/topic immediately
            td1_after = client.get(
                f"/api/v1/teacher/classes?search={TEST_PREFIX}", headers=t1_hdr
            )
            assert td1_after.status_code == 200
            matched = [c for c in td1_after.json()["assigned_classes"] if c["id"] == cls1_id]
            assert len(matched) == 1
            assert matched[0]["start_time_ist"] == "02:00 PM"

            # 8. Admin Scheduling filters & Calendar items
            sched_list = client.get(
                f"/api/v1/admin/scheduling?teacher_id={t1_id}&date_range=week&search={TEST_PREFIX}",
                headers=ahdr,
            )
            assert sched_list.status_code == 200
            assert sched_list.json()["filtered_count"] == 2
            assert len(sched_list.json()["calendar_items"]) == 2

            # 9. Admin Cancels Class 1 -> preserves history, frees slot, disables edit, syncs to teacher
            can = client.post(
                f"/api/v1/admin/scheduling/{cls1_id}/cancel",
                headers=ahdr,
                json={"reason": "School assembly reschedule"},
            )
            assert can.status_code == 200
            assert can.json()["scheduled_class"]["status"] == "cancelled"
            assert can.json()["scheduled_class"]["cancel_reason"] == "School assembly reschedule"
            assert "cancelled" in [h["action"] for h in can.json()["history"]]

            # Cancelled class cannot be edited/rescheduled
            edit_cancelled = client.patch(
                f"/api/v1/admin/scheduling/{cls1_id}",
                headers=ahdr,
                json={"topic": "Attempt edit after cancel"},
            )
            assert edit_cancelled.status_code == 400

            # Cancelled status filter check in Teacher Portal
            td1_cancelled = client.get(
                "/api/v1/teacher/classes?status=cancelled", headers=t1_hdr
            )
            assert td1_cancelled.status_code == 200
            assert any(c["id"] == cls1_id for c in td1_cancelled.json()["assigned_classes"])

            # Freed slot allows new booking for Teacher 1 at tomorrow 14:00 - 14:45
            rebook = client.post(
                "/api/v1/admin/scheduling",
                headers=ahdr,
                json={
                    "teacher_id": t1_id,
                    "class_level": 8,
                    "subject": "English",
                    "board": "Tamil Nadu State Board",
                    "language": "en",
                    "chapter": f"{TEST_PREFIX} Rebooked",
                    "topic": "Tenses Practice",
                    "description": "Booked cleanly after previous class cancelled.",
                    "class_type": "live",
                    "scheduled_date": tomorrow_str,
                    "start_time": "14:00",
                    "end_time": "14:45",
                    "max_participants": 35,
                    "publish": True,
                },
            )
            assert rebook.status_code == 201
            rebooked_id = rebook.json()["scheduled_class"]["id"]

            # 10. Completed class immutability & no auto-completion check
            with SessionLocal() as db:
                row = db.get(AcademyClass, rebooked_id)
                assert row is not None
                row.status = "completed"
                db.commit()

            assert (
                client.patch(
                    f"/api/v1/admin/scheduling/{rebooked_id}",
                    headers=ahdr,
                    json={"topic": "Cannot edit completed"},
                ).status_code
                == 400
            )
            assert (
                client.post(
                    f"/api/v1/admin/scheduling/{rebooked_id}/cancel",
                    headers=ahdr,
                    json={"reason": "Cannot cancel completed"},
                ).status_code
                == 400
            )
            assert t2_id > 0
    finally:
        _cleanup()
