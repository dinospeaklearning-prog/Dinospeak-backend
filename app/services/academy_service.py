"""Core business services for Dino Academy: atomic XP unlock, signed video streaming, recommendations."""

import base64
from datetime import datetime, timezone
import hashlib
import hmac
import json
import os
from pathlib import Path
import time
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_runtime_storage_root, get_settings
from app.core.security import get_signing_secret
from app.models.academy import (
    AcademyAssignment,
    AcademyClass,
    AcademyClassEntitlement,
    AcademyLiveAttendance,
    AcademySubmission,
    AcademyVideoProgress,
    AcademyXpTransaction,
)
from app.models.student import Student
from app.schemas.academy import AcademyAssignmentOut, AcademyClassOut
from app.services.academy_ws import academy_live_hub
from app.services.games_service import sync_student_rewards_and_progress

ACADEMY_STORAGE_DIR = Path(
    os.environ.get("ACADEMY_STORAGE_DIR")
    or str(get_runtime_storage_root() / "storage" / "academy")
).resolve()
ACADEMY_VIDEOS_DIR = (ACADEMY_STORAGE_DIR / "videos").resolve()
ACADEMY_THUMBS_DIR = (ACADEMY_STORAGE_DIR / "thumbs").resolve()
ACADEMY_MATERIALS_DIR = (ACADEMY_STORAGE_DIR / "materials").resolve()


def _sign_payload(raw_json: str) -> str:
    secret = get_signing_secret(get_settings()).encode("utf-8")
    sig = hmac.new(secret, raw_json.encode("utf-8"), hashlib.sha256).digest()
    payload_b64 = base64.urlsafe_b64encode(raw_json.encode("utf-8")).decode("ascii").rstrip("=")
    sig_b64 = base64.urlsafe_b64encode(sig).decode("ascii").rstrip("=")
    return f"{payload_b64}.{sig_b64}"


def _verify_payload(token: str) -> dict[str, Any] | None:
    try:
        p_b64, s_b64 = token.split(".", 1)
        pad_p = p_b64 + "=" * (-len(p_b64) % 4)
        raw_json = base64.urlsafe_b64decode(pad_p).decode("utf-8")
        secret = get_signing_secret(get_settings()).encode("utf-8")
        expected_sig = base64.urlsafe_b64encode(
            hmac.new(secret, raw_json.encode("utf-8"), hashlib.sha256).digest()
        ).decode("ascii").rstrip("=")
        if not hmac.compare_digest(s_b64, expected_sig):
            return None
        obj = json.loads(raw_json)
        if int(obj.get("exp", 0)) < int(time.time()):
            return None
        return obj
    except Exception:
        return None


def create_video_stream_token(student_id: int, class_id: int, role: str = "student", ttl_sec: int = 7200) -> str:
    return _sign_payload(
        json.dumps(
            {
                "sid": student_id,
                "cid": class_id,
                "role": role,
                "exp": int(time.time()) + ttl_sec,
            },
            separators=(",", ":"),
        )
    )


def verify_video_stream_token(token: str, class_id: int) -> dict[str, Any] | None:
    data = _verify_payload(token)
    if not data or int(data.get("cid", -1)) != int(class_id):
        return None
    return data


def build_class_out(
    cls_obj: AcademyClass,
    *,
    ent: AcademyClassEntitlement | None = None,
    vprog: AcademyVideoProgress | None = None,
    att: AcademyLiveAttendance | None = None,
    teacher_photo_url: str | None = None,
    live_participants_count: int | None = None,
    actual_started_at: datetime | None = None,
    actual_ended_at: datetime | None = None,
) -> AcademyClassOut:
    from datetime import timedelta
    from zoneinfo import ZoneInfo

    ist = ZoneInfo("Asia/Kolkata")
    date_ist, start_ist, end_ist = "", "", ""
    if cls_obj.scheduled_at is not None:
        s_utc = (
            cls_obj.scheduled_at.replace(tzinfo=timezone.utc)
            if cls_obj.scheduled_at.tzinfo is None
            else cls_obj.scheduled_at.astimezone(timezone.utc)
        )
        e_utc = (
            cls_obj.end_at.replace(tzinfo=timezone.utc)
            if getattr(cls_obj, "end_at", None) is not None and cls_obj.end_at.tzinfo is None
            else (
                cls_obj.end_at.astimezone(timezone.utc)
                if getattr(cls_obj, "end_at", None) is not None
                else s_utc + timedelta(minutes=max(10, cls_obj.duration_minutes or 45))
            )
        )
        date_ist = s_utc.astimezone(ist).strftime("%d %b %Y")
        start_ist = s_utc.astimezone(ist).strftime("%I:%M %p")
        end_ist = e_utc.astimezone(ist).strftime("%I:%M %p")

    unlocked = bool((ent is not None and ent.status == "active") or cls_obj.required_xp == 0)
    resolved_live_count = (
        live_participants_count
        if live_participants_count is not None
        else academy_live_hub.participant_count(cls_obj.id)
    )
    return AcademyClassOut(
        id=cls_obj.id,
        code=cls_obj.code,
        class_type=cls_obj.class_type,
        class_level=cls_obj.class_level,
        board=cls_obj.board,
        subject=cls_obj.subject,
        chapter=cls_obj.chapter,
        topic=cls_obj.topic,
        title=cls_obj.title,
        tamil_title=cls_obj.tamil_title,
        description=cls_obj.description,
        tamil_description=cls_obj.tamil_description,
        teacher_name=cls_obj.teacher_name,
        language=cls_obj.language,
        thumbnail_url=cls_obj.thumbnail_url,
        materials_json=list(cls_obj.materials_json or []),
        scheduled_at=cls_obj.scheduled_at,
        duration_minutes=cls_obj.duration_minutes,
        required_xp=cls_obj.required_xp,
        reward_xp=cls_obj.reward_xp,
        status=cls_obj.status,
        is_published=cls_obj.is_published,
        teacher_photo_url=teacher_photo_url,
        scheduled_date_ist=date_ist,
        start_time_ist=start_ist,
        end_time_ist=end_ist,
        max_participants=getattr(cls_obj, "max_participants", 40) or 40,
        actual_started_at=actual_started_at,
        actual_ended_at=actual_ended_at,
        is_unlocked=unlocked,
        xp_paid=ent.xp_paid if ent and ent.status == "active" else 0,
        watch_position_sec=vprog.last_position_sec if vprog else 0.0,
        watch_duration_sec=vprog.duration_sec if vprog else float(cls_obj.duration_minutes * 60),
        watch_progress_percent=vprog.progress_percent if vprog else 0,
        watch_completed=vprog.completed if vprog else False,
        attended=att is not None,
        live_participants_count=resolved_live_count,
    )


def build_assignment_out(
    assign: AcademyAssignment,
    sub: AcademySubmission | None = None,
) -> AcademyAssignmentOut:
    return AcademyAssignmentOut(
        id=assign.id,
        academy_class_id=assign.academy_class_id,
        kind=assign.kind,
        class_level=assign.class_level,
        subject=assign.subject,
        chapter=assign.chapter,
        title=assign.title,
        tamil_title=assign.tamil_title,
        instructions=assign.instructions,
        due_date=assign.due_date,
        max_marks=assign.max_marks,
        xp_reward=assign.xp_reward,
        attachment_url=assign.attachment_url,
        questions_json=list(assign.questions_json or []),
        is_published=assign.is_published,
        submission_status=sub.status if sub else "pending",
        auto_score=sub.auto_score if sub else None,
        teacher_marks=sub.teacher_marks if sub else None,
        teacher_feedback=sub.teacher_feedback if sub else "",
        xp_awarded=sub.xp_awarded if sub else 0,
        submitted_at=sub.submitted_at if sub else None,
        text_answer=sub.text_answer if sub else "",
        answers_json=list(sub.answers_json or []) if sub else [],
    )


def atomic_unlock_academy_class(
    db: Session,
    *,
    student_id: int,
    class_level: int,
    class_id: int,
) -> tuple[bool, bool, int, int, int, str]:
    """
    Atomically verify class eligibility, check available XP, lock student row against race conditions,
    deduct XP once via AcademyXpTransaction, and create AcademyClassEntitlement.
    Returns: (ok, already_unlocked, xp_deducted, available_xp, total_earned_xp, message)
    """
    # Lock the student row in Postgres to prevent concurrent double-spend unlocks
    db.execute(select(Student).where(Student.id == student_id).with_for_update()).scalar_one()

    cls_obj = db.get(AcademyClass, class_id)
    if cls_obj is None or not cls_obj.is_published or cls_obj.class_level != class_level:
        summary, _, _ = sync_student_rewards_and_progress(db, student_id, class_level)
        return False, False, 0, summary.available_xp, summary.total_xp, "Class is unavailable for your grade."

    if cls_obj.status in ("cancelled", "archived"):
        summary, _, _ = sync_student_rewards_and_progress(db, student_id, class_level)
        return False, False, 0, summary.available_xp, summary.total_xp, "This class was cancelled or archived."

    existing = db.execute(
        select(AcademyClassEntitlement).where(
            AcademyClassEntitlement.student_id == student_id,
            AcademyClassEntitlement.class_id == class_id,
        )
    ).scalar_one_or_none()

    if existing and existing.status == "active":
        summary, _, _ = sync_student_rewards_and_progress(db, student_id, class_level)
        return True, True, 0, summary.available_xp, summary.total_xp, f"'{cls_obj.title}' is already unlocked!"

    summary, _, _ = sync_student_rewards_and_progress(db, student_id, class_level)
    req_xp = max(0, cls_obj.required_xp)

    if req_xp > summary.available_xp:
        return (
            False,
            False,
            0,
            summary.available_xp,
            summary.total_xp,
            f"You need {req_xp} Available XP to unlock '{cls_obj.title}' (current Available XP: {summary.available_xp}). Complete lessons, quizzes, or Fun Zone to earn more XP!",
        )

    if existing is None:
        existing = AcademyClassEntitlement(
            student_id=student_id,
            class_id=class_id,
            xp_paid=req_xp,
            status="active",
        )
        db.add(existing)
    else:
        existing.xp_paid = req_xp
        existing.status = "active"
        existing.unlocked_at = datetime.now(timezone.utc)

    if req_xp > 0:
        db.add(
            AcademyXpTransaction(
                student_id=student_id,
                class_id=class_id,
                tx_type="unlock",
                amount=-req_xp,
                description=f"Unlocked Academy class: {cls_obj.title}",
            )
        )

    db.flush()
    new_summary, _, _ = sync_student_rewards_and_progress(db, student_id, class_level)
    db.commit()

    return (
        True,
        False,
        req_xp,
        new_summary.available_xp,
        new_summary.total_xp,
        f"Unlocked '{cls_obj.title}' cleanly!"
        + (f" (-{req_xp} Available XP; Lifetime Level & Total XP preserved)" if req_xp > 0 else " (Free class!)"),
    )


def refund_cancelled_class_xp(db: Session, cls_obj: AcademyClass) -> int:
    """Refund Available XP atomically to all students with active paid entitlements on cancellation."""
    active_ents = db.execute(
        select(AcademyClassEntitlement).where(
            AcademyClassEntitlement.class_id == cls_obj.id,
            AcademyClassEntitlement.status == "active",
        )
    ).scalars().all()

    refunded_count = 0
    for ent in active_ents:
        ent.status = "refunded"
        if ent.xp_paid > 0:
            db.add(
                AcademyXpTransaction(
                    student_id=ent.student_id,
                    class_id=cls_obj.id,
                    tx_type="refund",
                    amount=ent.xp_paid,
                    description=f"Refund for cancelled live class: {cls_obj.title}",
                )
            )
            refunded_count += 1
    return refunded_count


def recommend_academy_classes(
    all_out: list[AcademyClassOut],
    *,
    limit: int = 5,
) -> list[AcademyClassOut]:
    """
    Deterministic rule-based recommendation ranking using student progress:
    prioritize active/upcoming unlocked or affordable uncompleted classes, then weak/unstarted subjects.
    """
    completed_subjects = {c.subject for c in all_out if c.watch_completed or c.attended}

    def score(c: AcademyClassOut) -> tuple[int, int, int]:
        if c.status in ("cancelled", "archived"):
            return (-99, 0, -c.id)
        if c.watch_completed and c.class_type == "recorded":
            return (1, 0, c.id)
        pts = 0
        if c.status == "live":
            pts += 40
        elif c.class_type == "live" and c.status in ("scheduled", "published"):
            pts += 25
        if 0 < c.watch_progress_percent < 100:
            pts += 35
        if c.subject not in completed_subjects:
            pts += 20
        if c.required_xp == 0 or c.is_unlocked:
            pts += 10
        return (pts, -c.required_xp, c.id)

    eligible = [c for c in all_out if c.status not in ("cancelled", "archived")]
    eligible.sort(key=score, reverse=True)
    return eligible[:limit]
