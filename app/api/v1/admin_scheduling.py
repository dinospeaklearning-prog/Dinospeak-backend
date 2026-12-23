"""Admin Class Allotment & Scheduling API (Step 4, Asia/Kolkata timezone, overlap & eligibility checks)."""

from datetime import datetime, timedelta, timezone
import math
from typing import Any
from uuid import uuid4
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.security import require_admin
from app.db.session import get_db
from app.models.academy import (
    AcademyClass,
    AcademyClassEntitlement,
    AcademyXpTransaction,
)
from app.models.rewards import StudentProgress
from app.models.teacher import (
    AcademyClassHistory,
    TeacherAccount,
    TeacherAuditLog,
    TeacherClassAssignment,
)
from app.schemas.scheduling import (
    AdminAssignClassRequest,
    AdminScheduleCancelRequest,
    AdminScheduleDetailOut,
    AdminScheduleUpdateRequest,
    AdminSchedulingKPIsOut,
    AdminSchedulingListOut,
    ScheduledClassHistoryOut,
)
from app.schemas.teacher import TeacherAssignedClassOut
from app.services.study_catalog import EDUCATION_BOARDS

IST_ZONE = ZoneInfo("Asia/Kolkata")
DEFAULT_SUBJECTS = [
    "English",
    "Tamil",
    "Mathematics",
    "Science",
    "Social Science",
    "Environmental Studies (EVS)",
    "Computer Science",
    "Physics",
    "Chemistry",
    "Biology",
    "Hindi",
]

router = APIRouter(prefix="/admin/scheduling", tags=["admin-scheduling"])


def parse_ist_schedule_window(
    date_str: str, start_time_str: str, end_time_str: str
) -> tuple[datetime, datetime, int]:
    """Parse YYYY-MM-DD and HH:MM in Asia/Kolkata and return UTC start, UTC end, and duration minutes."""
    try:
        start_local = datetime.strptime(f"{date_str.strip()} {start_time_str.strip()}", "%Y-%m-%d %H:%M").replace(
            tzinfo=IST_ZONE
        )
        end_local = datetime.strptime(f"{date_str.strip()} {end_time_str.strip()}", "%Y-%m-%d %H:%M").replace(
            tzinfo=IST_ZONE
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Invalid date or time format. Expected YYYY-MM-DD and HH:MM (24h).",
        ) from exc

    if end_local <= start_local:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="End time must be later than start time.",
        )

    duration = int((end_local - start_local).total_seconds() // 60)
    if duration < 10 or duration > 360:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Class duration must be between 10 minutes and 6 hours.",
        )
    return start_local.astimezone(timezone.utc), end_local.astimezone(timezone.utc), duration


def format_ist_times_and_display_status(
    cls: AcademyClass,
) -> tuple[str, str, str, str, bool, datetime | None]:
    """Compute IST date/times and time-based display label without mutating persistent lifecycle status."""
    sched_utc: datetime | None = None
    end_utc: datetime | None = None
    date_ist = ""
    start_ist = ""
    end_ist = ""

    if cls.scheduled_at is not None:
        sched_utc = (
            cls.scheduled_at.replace(tzinfo=timezone.utc)
            if cls.scheduled_at.tzinfo is None
            else cls.scheduled_at.astimezone(timezone.utc)
        )
        end_utc = (
            cls.end_at.replace(tzinfo=timezone.utc)
            if cls.end_at and cls.end_at.tzinfo is None
            else (
                cls.end_at.astimezone(timezone.utc)
                if cls.end_at is not None
                else sched_utc + timedelta(minutes=max(1, cls.duration_minutes or 30))
            )
        )
        s_ist = sched_utc.astimezone(IST_ZONE)
        e_ist = end_utc.astimezone(IST_ZONE)
        date_ist = s_ist.strftime("%Y-%m-%d")
        start_ist = s_ist.strftime("%I:%M %p")
        end_ist = e_ist.strftime("%I:%M %p")

    now_ist = datetime.now(IST_ZONE)
    today_ist = now_ist.date()
    st = (cls.status or "draft").lower()
    is_today = bool(date_ist and sched_utc and sched_utc.astimezone(IST_ZONE).date() == today_ist)

    if st == "draft" or not cls.is_published:
        disp = "Draft"
    elif st == "live":
        disp = "LIVE NOW"
    elif st == "cancelled":
        disp = "Cancelled"
    elif st in {"completed", "ended"}:
        disp = "Completed"
    elif sched_utc is not None:
        s_ist = sched_utc.astimezone(IST_ZONE)
        e_ist = (end_utc or sched_utc + timedelta(minutes=30)).astimezone(IST_ZONE)
        if s_ist.date() == today_ist:
            if (s_ist - timedelta(minutes=15)) <= now_ist <= e_ist:
                disp = "Ready to Start"
            else:
                disp = "Today's Class"
        elif s_ist.date() > today_ist:
            disp = "Upcoming"
        else:
            disp = "Scheduled"
    else:
        disp = "Scheduled"

    return date_ist, start_ist, end_ist, disp, is_today, end_utc


def serialize_scheduled_class(
    cls: AcademyClass,
    *,
    teacher: TeacherAccount | None,
    student_count: int = 0,
) -> TeacherAssignedClassOut:
    from app.api.v1.live_classroom import is_teacher_start_window_open

    date_ist, start_ist, end_ist, disp, is_today, end_utc = format_ist_times_and_display_status(cls)
    can_start, start_note = is_teacher_start_window_open(cls)
    t_code = f"TEA{teacher.id:03d}" if teacher else ""
    photo_url = (
        f"/admin/teachers/media/{teacher.photo_filename}"
        if teacher and teacher.photo_filename
        else None
    )
    return TeacherAssignedClassOut(
        id=cls.id,
        code=cls.code,
        title=cls.title,
        tamil_title=cls.tamil_title or "",
        class_level=cls.class_level,
        class_label=f"Class {cls.class_level}",
        subject=cls.subject,
        chapter=cls.chapter or "",
        topic=cls.topic or "",
        description=cls.description or "",
        board=cls.board or "",
        language=cls.language or "en",
        class_type=cls.class_type or "live",
        status=cls.status,
        display_status=disp,
        is_today=is_today,
        is_published=cls.is_published,
        scheduled_at=cls.scheduled_at,
        end_at=end_utc,
        scheduled_date_ist=date_ist,
        start_time_ist=start_ist,
        end_time_ist=end_ist,
        duration_minutes=cls.duration_minutes,
        max_participants=getattr(cls, "max_participants", 40) or 40,
        student_count=student_count,
        teacher_id=teacher.id if teacher else None,
        teacher_code=t_code,
        teacher_name=teacher.full_name if teacher else cls.teacher_name,
        teacher_photo_url=photo_url,
        cancel_reason=getattr(cls, "cancel_reason", None),
        live_classroom_available=can_start,
        live_classroom_note=start_note,
    )


def _check_teacher_eligibility_and_overlap(
    db: Session,
    *,
    teacher: TeacherAccount,
    class_level: int,
    subject: str,
    board: str,
    start_utc: datetime,
    end_utc: datetime,
    exclude_class_id: int | None = None,
) -> None:
    if not teacher.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only active teachers can receive class assignments.",
        )

    eligible = [int(c) for c in (teacher.eligible_classes_json or []) if 1 <= int(c) <= 12]
    if eligible and class_level not in eligible:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"{teacher.full_name} is approved for Classes {', '.join(map(str, sorted(eligible)))}, not Class {class_level}.",
        )

    if (teacher.subject_specialty or "").strip():
        if teacher.subject_specialty.strip().lower() != subject.strip().lower():
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"{teacher.full_name}'s approved subject is {teacher.subject_specialty}, not {subject}.",
            )

    if (teacher.board_preference or "").strip():
        if teacher.board_preference.strip().lower() != board.strip().lower():
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"{teacher.full_name}'s assigned board is {teacher.board_preference}, not {board}.",
            )

    existing = list(
        db.execute(
            select(AcademyClass)
            .join(
                TeacherClassAssignment,
                TeacherClassAssignment.academy_class_id == AcademyClass.id,
            )
            .where(TeacherClassAssignment.teacher_id == teacher.id)
        ).scalars().all()
    )

    for row in existing:
        if exclude_class_id is not None and row.id == exclude_class_id:
            continue
        if (row.status or "").lower() in {"cancelled", "completed", "ended", "archived"}:
            continue
        if row.scheduled_at is None:
            continue
        r_start = (
            row.scheduled_at.replace(tzinfo=timezone.utc)
            if row.scheduled_at.tzinfo is None
            else row.scheduled_at.astimezone(timezone.utc)
        )
        r_end = (
            row.end_at.replace(tzinfo=timezone.utc)
            if row.end_at and row.end_at.tzinfo is None
            else (
                row.end_at.astimezone(timezone.utc)
                if row.end_at is not None
                else r_start + timedelta(minutes=max(1, row.duration_minutes or 30))
            )
        )
        if row.class_level == class_level and row.subject.lower() == subject.lower() and r_start == start_utc:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Duplicate class assignment detected for this teacher, class, subject, and time.",
            )
        if r_start < end_utc and r_end > start_utc:
            s_lbl = r_start.astimezone(IST_ZONE).strftime("%Y-%m-%d %I:%M %p")
            e_lbl = r_end.astimezone(IST_ZONE).strftime("%I:%M %p")
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Schedule conflict: {teacher.full_name} already has {row.subject} (Class {row.class_level}) from {s_lbl} to {e_lbl} IST.",
            )


@router.get("", response_model=AdminSchedulingListOut)
def list_admin_scheduled_classes(
    date_range: str = Query(default="all"),
    teacher_id: int | None = Query(default=None, ge=1),
    class_level: int | None = Query(default=None, ge=1, le=12),
    subject: str = Query(default="all"),
    board: str = Query(default="all"),
    status_filter: str = Query(default="all", alias="status"),
    search: str = Query(default="", max_length=120),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=50),
    db: Session = Depends(get_db),
    _admin: dict[str, Any] = Depends(require_admin),
) -> AdminSchedulingListOut:
    from app.api.v1.admin_teachers import _to_summary

    assignments = list(db.execute(select(TeacherClassAssignment)).scalars().all())
    assign_by_class: dict[int, int] = {a.academy_class_id: a.teacher_id for a in assignments}

    teachers_list = list(
        db.execute(select(TeacherAccount).order_by(TeacherAccount.full_name.asc())).scalars().all()
    )
    teachers_map = {t.id: t for t in teachers_list}

    # Include Academy classes linked to teachers OR created via scheduling
    classes_rows = list(
        db.execute(
            select(AcademyClass).order_by(AcademyClass.scheduled_at.desc().nullslast(), AcademyClass.id.desc())
        ).scalars().all()
    )

    ent_counts: dict[int, int] = {}
    if classes_rows:
        cids = [c.id for c in classes_rows]
        ent_counts = {
            int(cid): int(cnt)
            for cid, cnt in db.execute(
                select(AcademyClassEntitlement.class_id, func.count(AcademyClassEntitlement.id))
                .where(AcademyClassEntitlement.class_id.in_(cids), AcademyClassEntitlement.status == "active")
                .group_by(AcademyClassEntitlement.class_id)
            ).all()
        }

    # Filter strictly to teacher-allotted classes for Teacher Scheduling view (plus any live/scheduled classes)
    scheduled_items: list[TeacherAssignedClassOut] = []
    for cls in classes_rows:
        tid = assign_by_class.get(cls.id)
        if tid is None and cls.status == "draft" and cls.scheduled_at is None:
            continue
        dto = serialize_scheduled_class(
            cls,
            teacher=teachers_map.get(tid) if tid is not None else None,
            student_count=ent_counts.get(cls.id, 0),
        )
        scheduled_items.append(dto)

    now_ist = datetime.now(IST_ZONE)
    today_ist = now_ist.date()

    kpis = AdminSchedulingKPIsOut(
        total_scheduled=sum(1 for i in scheduled_items if i.status != "cancelled"),
        todays_classes=sum(1 for i in scheduled_items if i.is_today and i.status not in {"cancelled", "draft"}),
        upcoming_classes=sum(
            1 for i in scheduled_items if i.display_status == "Upcoming" and i.status not in {"cancelled", "draft"}
        ),
        completed_classes=sum(1 for i in scheduled_items if i.status in {"completed", "ended"}),
        cancelled_classes=sum(1 for i in scheduled_items if i.status == "cancelled"),
        draft_classes=sum(1 for i in scheduled_items if i.status == "draft" or not i.is_published),
    )

    clean_search = " ".join(search.strip().lower().split())
    clean_subj = subject.strip().lower()
    clean_board = board.strip().lower()
    clean_stat = status_filter.strip().lower()
    clean_range = date_range.strip().lower()

    filtered: list[TeacherAssignedClassOut] = []
    for it in scheduled_items:
        if teacher_id is not None and it.teacher_id != teacher_id:
            continue
        if class_level is not None and it.class_level != class_level:
            continue
        if clean_subj and clean_subj != "all" and it.subject.lower() != clean_subj:
            continue
        if clean_board and clean_board != "all" and it.board.lower() != clean_board:
            continue
        if clean_stat and clean_stat != "all":
            if clean_stat == "draft" and it.status != "draft" and it.is_published:
                continue
            elif clean_stat == "upcoming" and it.display_status != "Upcoming":
                continue
            elif clean_stat == "today" and not it.is_today:
                continue
            elif clean_stat == "ready_to_start" and it.display_status != "Ready to Start":
                continue
            elif clean_stat in {"scheduled", "completed", "cancelled"} and it.status.lower() != clean_stat:
                continue
        if clean_range in {"today", "week", "month"}:
            if not it.scheduled_date_ist:
                continue
            d_obj = datetime.strptime(it.scheduled_date_ist, "%Y-%m-%d").date()
            if clean_range == "today" and d_obj != today_ist:
                continue
            if clean_range == "week" and not (today_ist <= d_obj <= today_ist + timedelta(days=7)):
                continue
            if clean_range == "month" and (d_obj.year != today_ist.year or d_obj.month != today_ist.month):
                continue
        if clean_search:
            hay = f"{it.teacher_name} {it.subject} {it.chapter} {it.topic} {it.title} {it.board} {it.class_label}".lower()
            if clean_search not in hay:
                continue
        filtered.append(it)

    total_pages = max(1, math.ceil(len(filtered) / page_size))
    safe_page = min(page, total_pages)
    start = (safe_page - 1) * page_size

    subjects_set = sorted(set(DEFAULT_SUBJECTS).union({i.subject for i in scheduled_items if i.subject}))
    return AdminSchedulingListOut(
        kpis=kpis,
        filtered_count=len(filtered),
        page=safe_page,
        page_size=page_size,
        total_pages=total_pages,
        teachers=[_to_summary(t) for t in teachers_list],
        available_subjects=subjects_set,
        available_boards=list(EDUCATION_BOARDS),
        items=filtered[start : start + page_size],
        calendar_items=filtered,
    )


@router.post("", response_model=AdminScheduleDetailOut, status_code=status.HTTP_201_CREATED)
def assign_and_schedule_class(
    payload: AdminAssignClassRequest,
    db: Session = Depends(get_db),
    admin: dict[str, Any] = Depends(require_admin),
) -> AdminScheduleDetailOut:
    teacher = db.get(TeacherAccount, payload.teacher_id)
    if teacher is None:
        raise HTTPException(status_code=404, detail="Selected teacher not found.")

    start_utc, end_utc, duration = parse_ist_schedule_window(
        payload.scheduled_date, payload.start_time, payload.end_time
    )
    _check_teacher_eligibility_and_overlap(
        db,
        teacher=teacher,
        class_level=payload.class_level,
        subject=payload.subject,
        board=payload.board,
        start_utc=start_utc,
        end_utc=end_utc,
    )

    admin_user = str(admin.get("sub", "admin"))
    lifecycle = "scheduled" if payload.publish else "draft"
    cls = AcademyClass(
        code=f"cls_{payload.class_level}_{uuid4().hex[:8]}",
        class_type=payload.class_type,
        class_level=payload.class_level,
        board=payload.board,
        subject=payload.subject,
        chapter=payload.chapter,
        topic=payload.topic,
        title=f"{payload.chapter} — {payload.topic}"[:175],
        description=payload.description,
        teacher_name=teacher.full_name,
        language=payload.language,
        scheduled_at=start_utc,
        end_at=end_utc,
        duration_minutes=duration,
        max_participants=payload.max_participants,
        timezone_name="Asia/Kolkata",
        required_xp=0,
        reward_xp=40,
        status=lifecycle,
        is_published=bool(payload.publish),
    )
    db.add(cls)
    db.flush()

    db.add(
        TeacherClassAssignment(
            teacher_id=teacher.id,
            academy_class_id=cls.id,
            role_label="primary",
            assigned_by_admin=admin_user,
        )
    )
    action_name = "published" if payload.publish else "created_draft"
    db.add(
        AcademyClassHistory(
            class_id=cls.id,
            teacher_id=teacher.id,
            admin_username=admin_user,
            action=action_name,
            detail=f"Assigned Class {cls.class_level} {cls.subject} ({cls.topic}) to {teacher.full_name} on {payload.scheduled_date} {payload.start_time}-{payload.end_time} IST.",
        )
    )
    db.add(
        TeacherAuditLog(
            teacher_id=teacher.id,
            admin_username=admin_user,
            action="class_assigned",
            detail=f"Assigned Class {cls.class_level} {cls.subject} ({cls.topic}) [{lifecycle}].",
        )
    )
    db.commit()
    db.refresh(cls)

    hist = list(
        db.execute(
            select(AcademyClassHistory)
            .where(AcademyClassHistory.class_id == cls.id)
            .order_by(AcademyClassHistory.created_at.desc())
        ).scalars().all()
    )
    return AdminScheduleDetailOut(
        scheduled_class=serialize_scheduled_class(cls, teacher=teacher, student_count=0),
        history=[
            ScheduledClassHistoryOut(
                id=h.id, action=h.action, admin_username=h.admin_username, detail=h.detail, created_at=h.created_at
            )
            for h in hist
        ],
    )


@router.get("/{class_id}", response_model=AdminScheduleDetailOut)
def get_scheduled_class_detail(
    class_id: int,
    db: Session = Depends(get_db),
    _admin: dict[str, Any] = Depends(require_admin),
) -> AdminScheduleDetailOut:
    cls = db.get(AcademyClass, class_id)
    if cls is None:
        raise HTTPException(status_code=404, detail="Scheduled class not found.")
    assign = db.execute(
        select(TeacherClassAssignment).where(TeacherClassAssignment.academy_class_id == cls.id)
    ).scalar_one_or_none()
    teacher = db.get(TeacherAccount, assign.teacher_id) if assign else None
    hist = list(
        db.execute(
            select(AcademyClassHistory)
            .where(AcademyClassHistory.class_id == cls.id)
            .order_by(AcademyClassHistory.created_at.desc())
        ).scalars().all()
    )
    return AdminScheduleDetailOut(
        scheduled_class=serialize_scheduled_class(cls, teacher=teacher),
        history=[
            ScheduledClassHistoryOut(
                id=h.id, action=h.action, admin_username=h.admin_username, detail=h.detail, created_at=h.created_at
            )
            for h in hist
        ],
    )


@router.patch("/{class_id}", response_model=AdminScheduleDetailOut)
def update_or_reschedule_class(
    class_id: int,
    payload: AdminScheduleUpdateRequest,
    db: Session = Depends(get_db),
    admin: dict[str, Any] = Depends(require_admin),
) -> AdminScheduleDetailOut:
    cls = db.get(AcademyClass, class_id)
    if cls is None:
        raise HTTPException(status_code=404, detail="Scheduled class not found.")
    if (cls.status or "").lower() in {"completed", "ended", "cancelled"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot edit or reschedule a {cls.status} class.",
        )

    assign = db.execute(
        select(TeacherClassAssignment).where(TeacherClassAssignment.academy_class_id == cls.id)
    ).scalar_one_or_none()
    target_tid = payload.teacher_id or (assign.teacher_id if assign else None)
    if target_tid is None:
        raise HTTPException(status_code=400, detail="Teacher assignment missing.")
    teacher = db.get(TeacherAccount, target_tid)
    if teacher is None:
        raise HTTPException(status_code=404, detail="Selected teacher not found.")

    # Resolve schedule window in Asia/Kolkata
    cur_start_ist = (
        cls.scheduled_at.astimezone(IST_ZONE)
        if cls.scheduled_at is not None
        else datetime.now(IST_ZONE) + timedelta(hours=1)
    )
    cur_end_ist = (
        cls.end_at.astimezone(IST_ZONE)
        if cls.end_at is not None
        else cur_start_ist + timedelta(minutes=max(10, cls.duration_minutes or 30))
    )
    d_str = payload.scheduled_date or cur_start_ist.strftime("%Y-%m-%d")
    s_str = payload.start_time or cur_start_ist.strftime("%H:%M")
    e_str = payload.end_time or cur_end_ist.strftime("%H:%M")
    start_utc, end_utc, duration = parse_ist_schedule_window(d_str, s_str, e_str)

    next_level = payload.class_level if payload.class_level is not None else cls.class_level
    next_subj = payload.subject if payload.subject is not None else cls.subject
    next_board = payload.board if payload.board is not None else cls.board

    _check_teacher_eligibility_and_overlap(
        db,
        teacher=teacher,
        class_level=next_level,
        subject=next_subj,
        board=next_board,
        start_utc=start_utc,
        end_utc=end_utc,
        exclude_class_id=cls.id,
    )

    admin_user = str(admin.get("sub", "admin"))
    cls.class_level = next_level
    cls.subject = next_subj
    cls.board = next_board
    if payload.language is not None:
        cls.language = payload.language
    if payload.chapter is not None:
        cls.chapter = payload.chapter
    if payload.topic is not None:
        cls.topic = payload.topic
    if payload.description is not None:
        cls.description = payload.description
    if payload.class_type is not None:
        cls.class_type = payload.class_type
    if payload.max_participants is not None:
        cls.max_participants = payload.max_participants
    cls.title = f"{cls.chapter} — {cls.topic}"[:175]
    cls.teacher_name = teacher.full_name
    cls.scheduled_at = start_utc
    cls.end_at = end_utc
    cls.duration_minutes = duration

    if payload.publish is not None:
        cls.is_published = bool(payload.publish)
        cls.status = "scheduled" if cls.is_published else "draft"

    if assign is not None:
        assign.teacher_id = teacher.id
    else:
        db.add(
            TeacherClassAssignment(
                teacher_id=teacher.id,
                academy_class_id=cls.id,
                role_label="primary",
                assigned_by_admin=admin_user,
            )
        )

    is_resched = bool(payload.scheduled_date or payload.start_time or payload.end_time)
    action_label = "rescheduled" if is_resched else "edited"
    db.add(
        AcademyClassHistory(
            class_id=cls.id,
            teacher_id=teacher.id,
            admin_username=admin_user,
            action=action_label,
            detail=f"Updated schedule to {d_str} {s_str}-{e_str} IST ({cls.status}).",
        )
    )
    db.commit()
    db.refresh(cls)
    return get_scheduled_class_detail(cls.id, db=db, _admin=admin)


@router.post("/{class_id}/cancel", response_model=AdminScheduleDetailOut)
def cancel_scheduled_class(
    class_id: int,
    payload: AdminScheduleCancelRequest,
    db: Session = Depends(get_db),
    admin: dict[str, Any] = Depends(require_admin),
) -> AdminScheduleDetailOut:
    cls = db.get(AcademyClass, class_id)
    if cls is None:
        raise HTTPException(status_code=404, detail="Scheduled class not found.")
    if (cls.status or "").lower() in {"completed", "ended"}:
        raise HTTPException(status_code=400, detail="Completed classes cannot be cancelled.")
    if (cls.status or "").lower() == "cancelled":
        raise HTTPException(status_code=400, detail="Class is already cancelled.")

    now_utc = datetime.now(timezone.utc)
    cls.status = "cancelled"
    cls.cancel_reason = payload.reason.strip()
    cls.cancelled_at = now_utc

    # Preserve historical record & refund any XP entitlements cleanly if present
    ents = list(
        db.execute(
            select(AcademyClassEntitlement).where(
                AcademyClassEntitlement.class_id == cls.id,
                AcademyClassEntitlement.status == "active",
            )
        ).scalars().all()
    )
    for ent in ents:
        ent.status = "refunded"
        if ent.xp_paid > 0:
            prog = db.execute(
                select(StudentProgress).where(StudentProgress.student_id == ent.student_id)
            ).scalar_one_or_none()
            if prog is not None:
                prog.total_xp = int(prog.total_xp) + int(ent.xp_paid)
            db.add(
                AcademyXpTransaction(
                    student_id=ent.student_id,
                    class_id=cls.id,
                    tx_type="refund",
                    amount=int(ent.xp_paid),
                    description=f"Refunded cancelled scheduled class: {cls.title}",
                )
            )

    assign = db.execute(
        select(TeacherClassAssignment).where(TeacherClassAssignment.academy_class_id == cls.id)
    ).scalar_one_or_none()
    admin_user = str(admin.get("sub", "admin"))
    db.add(
        AcademyClassHistory(
            class_id=cls.id,
            teacher_id=assign.teacher_id if assign else None,
            admin_username=admin_user,
            action="cancelled",
            detail=f"Cancelled class: {cls.cancel_reason}",
        )
    )
    db.commit()
    return get_scheduled_class_detail(cls.id, db=db, _admin=admin)
