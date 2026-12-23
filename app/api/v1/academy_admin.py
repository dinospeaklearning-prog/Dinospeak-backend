"""Admin Portal management endpoints for Dino Academy (Live & Recorded Classes, Media Uploads, Homework/Quiz Grading)."""

from datetime import datetime, timezone
from pathlib import Path
from typing import Any
import uuid

from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.security import require_admin
from app.db.session import get_db
from app.models.academy import (
    AcademyAssignment,
    AcademyClass,
    AcademyClassEntitlement,
    AcademyLiveAttendance,
    AcademyLiveDoubt,
    AcademyMediaBlob,
    AcademySubmission,
    AcademyVideoProgress,
    AcademyXpTransaction,
)
from app.models.student import Student
from app.schemas.academy import (
    AcademyAssignmentOut,
    AcademyClassOut,
    AcademyLiveDoubtOut,
    AdminAcademyAssignmentCreateRequest,
    AdminAcademyClassCreateRequest,
    AdminGradeSubmissionRequest,
)
from app.services.academy_service import (
    ACADEMY_MATERIALS_DIR,
    ACADEMY_THUMBS_DIR,
    ACADEMY_VIDEOS_DIR,
    build_assignment_out,
    build_class_out,
    create_video_stream_token,
    refund_cancelled_class_xp,
)
from app.services.academy_ws import academy_live_hub
from app.services.games_service import sync_student_rewards_and_progress

router = APIRouter(prefix="/admin/academy", tags=["admin-academy"])

_ALLOWED_VIDEO = {".mp4", ".webm"}
_ALLOWED_THUMB = {".png", ".jpg", ".jpeg", ".webp", ".svg"}
_ALLOWED_MATERIAL = {".pdf", ".png", ".jpg", ".jpeg", ".webp", ".pptx", ".ppt", ".doc", ".docx", ".txt"}


@router.post("/upload-media")
async def admin_upload_academy_media(
    file: UploadFile = File(...),
    media_type: str = Query(default="thumb", pattern="^(video|thumb|material)$"),
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> dict[str, str]:
    raw_name = Path(file.filename or "upload").name
    ext = Path(raw_name).suffix.lower()

    if media_type == "video":
        allowed, dest_dir, max_bytes, url_prefix = (
            _ALLOWED_VIDEO,
            ACADEMY_VIDEOS_DIR,
            150 * 1024 * 1024,
            "videos",
        )
    elif media_type == "thumb":
        allowed, dest_dir, max_bytes, url_prefix = (
            _ALLOWED_THUMB,
            ACADEMY_THUMBS_DIR,
            5 * 1024 * 1024,
            "/academy/assets/thumbs",
        )
    else:
        allowed, dest_dir, max_bytes, url_prefix = (
            _ALLOWED_MATERIAL,
            ACADEMY_MATERIALS_DIR,
            25 * 1024 * 1024,
            "/academy/assets/materials",
        )

    if ext not in allowed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported {media_type} extension '{ext}'. Allowed: {', '.join(sorted(allowed))}",
        )

    content = await file.read()
    if not content or len(content) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Uploaded file must be non-empty and under {max_bytes // (1024 * 1024)} MB.",
        )

    dest_dir.mkdir(parents=True, exist_ok=True)
    saved_name = f"acad_{media_type}_{uuid.uuid4().hex[:12]}{ext}"
    (dest_dir / saved_name).write_bytes(content)
    if len(content) <= 25 * 1024 * 1024:
        default_mime = (
            "video/webm" if ext == ".webm" else "video/mp4" if ext == ".mp4" else "application/pdf" if ext == ".pdf" else "image/png"
        )
        db.add(
            AcademyMediaBlob(
                storage_key=saved_name,
                mime_type=(file.content_type or default_mime).split(";")[0].strip(),
                content_bytes=content,
                size_bytes=len(content),
            )
        )
        db.commit()
    url = saved_name if media_type == "video" else f"{url_prefix}/{saved_name}"
    size_kb = max(1, round(len(content) / 1024))
    size_label = f"{round(size_kb / 1024, 1)} MB" if size_kb >= 1024 else f"{size_kb} KB"
    return {"url": url, "filename": raw_name, "size_label": size_label}


@router.get("/overview")
def get_admin_academy_overview(
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> dict[str, Any]:
    total_classes = int(db.execute(select(func.count(AcademyClass.id))).scalar_one())
    live_classes = int(
        db.execute(select(func.count(AcademyClass.id)).where(AcademyClass.class_type == "live")).scalar_one()
    )
    recorded_classes = int(
        db.execute(select(func.count(AcademyClass.id)).where(AcademyClass.class_type == "recorded")).scalar_one()
    )
    published_classes = int(
        db.execute(select(func.count(AcademyClass.id)).where(AcademyClass.is_published.is_(True))).scalar_one()
    )
    active_enrollments = int(
        db.execute(
            select(func.count(AcademyClassEntitlement.id)).where(AcademyClassEntitlement.status == "active")
        ).scalar_one()
    )
    live_attendance_count = int(db.execute(select(func.count(AcademyLiveAttendance.id))).scalar_one())
    assignments_count = int(db.execute(select(func.count(AcademyAssignment.id))).scalar_one())
    pending_grading_count = int(
        db.execute(
            select(func.count(AcademySubmission.id)).where(AcademySubmission.status == "submitted")
        ).scalar_one()
    )
    total_xp_spent = abs(
        int(
            db.execute(
                select(func.coalesce(func.sum(AcademyXpTransaction.amount), 0)).where(
                    AcademyXpTransaction.tx_type == "unlock"
                )
            ).scalar_one()
        )
    )
    recent_txs = db.execute(
        select(AcademyXpTransaction, Student.full_name)
        .join(Student, AcademyXpTransaction.student_id == Student.id)
        .order_by(AcademyXpTransaction.created_at.desc())
        .limit(20)
    ).all()

    return {
        "total_classes": total_classes,
        "live_classes": live_classes,
        "recorded_classes": recorded_classes,
        "published_classes": published_classes,
        "active_enrollments": active_enrollments,
        "live_attendance_count": live_attendance_count,
        "assignments_count": assignments_count,
        "pending_grading_count": pending_grading_count,
        "total_xp_spent": total_xp_spent,
        "recent_xp_transactions": [
            {
                "id": tx.id,
                "student_id": tx.student_id,
                "student_name": st_name,
                "tx_type": tx.tx_type,
                "amount": tx.amount,
                "description": tx.description,
                "created_at": tx.created_at.isoformat(),
            }
            for tx, st_name in recent_txs
        ],
    }


@router.get("/classes", response_model=list[AcademyClassOut])
def admin_list_academy_classes(
    class_type: str | None = None,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> list[AcademyClassOut]:
    q = select(AcademyClass)
    if class_type in ("live", "recorded"):
        q = q.where(AcademyClass.class_type == class_type)
    rows = db.execute(q.order_by(AcademyClass.created_at.desc())).scalars().all()
    return [build_class_out(c) for c in rows]


@router.post("/classes", response_model=AcademyClassOut, status_code=status.HTTP_201_CREATED)
def admin_create_academy_class(
    payload: AdminAcademyClassCreateRequest,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> AcademyClassOut:
    init_status = (
        ("scheduled" if payload.class_type == "live" else "published")
        if payload.is_published
        else "draft"
    )
    row = AcademyClass(
        code=f"acad_{uuid.uuid4().hex[:10]}",
        class_type=payload.class_type,
        class_level=payload.class_level,
        board=payload.board.strip() or "All Boards",
        subject=payload.subject.strip(),
        chapter=payload.chapter.strip(),
        topic=payload.topic.strip(),
        title=payload.title.strip(),
        tamil_title=payload.tamil_title.strip(),
        description=payload.description.strip(),
        tamil_description=payload.tamil_description.strip(),
        teacher_name=payload.teacher_name.strip(),
        language=payload.language,
        thumbnail_url=payload.thumbnail_url,
        video_url=payload.video_url,
        materials_json=payload.materials_json,
        scheduled_at=payload.scheduled_at,
        duration_minutes=payload.duration_minutes,
        required_xp=payload.required_xp,
        reward_xp=payload.reward_xp,
        status=init_status,
        is_published=payload.is_published,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return build_class_out(row)


@router.patch("/classes/{class_id}", response_model=AcademyClassOut)
def admin_update_academy_class(
    class_id: int,
    payload: dict[str, Any],
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> AcademyClassOut:
    row = db.get(AcademyClass, class_id)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Class not found.")

    for field in (
        "title",
        "tamil_title",
        "description",
        "tamil_description",
        "subject",
        "board",
        "chapter",
        "topic",
        "teacher_name",
        "language",
        "thumbnail_url",
        "video_url",
    ):
        if field in payload and payload[field] is not None:
            setattr(row, field, str(payload[field]).strip() if isinstance(payload[field], str) else payload[field])

    for int_field in ("class_level", "duration_minutes", "required_xp", "reward_xp"):
        if int_field in payload and payload[int_field] is not None:
            setattr(row, int_field, int(payload[int_field]))

    if "materials_json" in payload and isinstance(payload["materials_json"], list):
        row.materials_json = payload["materials_json"]

    if "scheduled_at" in payload:
        raw_dt = payload["scheduled_at"]
        row.scheduled_at = datetime.fromisoformat(raw_dt.replace("Z", "+00:00")) if raw_dt else None

    if "is_published" in payload and payload["is_published"] is not None:
        pub = bool(payload["is_published"])
        row.is_published = pub
        if pub and row.status == "draft":
            row.status = "scheduled" if row.class_type == "live" else "published"
        elif not pub and row.status in ("scheduled", "published"):
            row.status = "draft"

    if "status" in payload and payload["status"] in ("draft", "scheduled", "published", "archived"):
        row.status = payload["status"]
        if row.status in ("draft", "archived"):
            row.is_published = False

    db.commit()
    db.refresh(row)
    return build_class_out(row)


@router.post("/classes/{class_id}/start-live", response_model=AcademyClassOut)
async def admin_start_live_class(
    class_id: int,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> AcademyClassOut:
    row = db.get(AcademyClass, class_id)
    if row is None or row.class_type != "live":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Live class not found.")
    row.is_published = True
    row.status = "live"
    db.commit()
    db.refresh(row)
    await academy_live_hub.broadcast(class_id, {"type": "class_status", "status": "live"})
    return build_class_out(row)


@router.post("/classes/{class_id}/end-live", response_model=AcademyClassOut)
async def admin_end_live_class(
    class_id: int,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> AcademyClassOut:
    row = db.get(AcademyClass, class_id)
    if row is None or row.class_type != "live":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Live class not found.")
    row.status = "ended"
    db.commit()
    db.refresh(row)
    await academy_live_hub.broadcast(class_id, {"type": "class_status", "status": "ended"})
    return build_class_out(row)


@router.post("/classes/{class_id}/cancel")
async def admin_cancel_live_class(
    class_id: int,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> dict[str, Any]:
    row = db.get(AcademyClass, class_id)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Class not found.")
    was_undelivered = row.status in ("draft", "scheduled", "published")
    refunded_cnt = refund_cancelled_class_xp(db, row) if was_undelivered else 0
    row.status = "cancelled"
    row.is_published = False
    db.commit()
    await academy_live_hub.broadcast(class_id, {"type": "class_status", "status": "cancelled"})
    return {"cancelled": True, "refunded_students_count": refunded_cnt}


@router.delete("/classes/{class_id}")
async def admin_delete_academy_class(
    class_id: int,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> dict[str, Any]:
    row = db.get(AcademyClass, class_id)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Class not found.")
    refunded_cnt = refund_cancelled_class_xp(db, row)
    db.delete(row)
    db.commit()
    return {"deleted": True, "refunded_students_count": refunded_cnt}


@router.get("/classes/{class_id}/preview-token")
def admin_preview_video_token(
    class_id: int,
    db: Session = Depends(get_db),
    admin: dict[str, Any] = Depends(require_admin),
) -> dict[str, str]:
    row = db.get(AcademyClass, class_id)
    if row is None or not row.video_url:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Video not found.")
    if row.video_url.startswith(("http://", "https://")):
        return {"stream_url": row.video_url}
    tok = create_video_stream_token(int(admin.get("admin_id", 1)), class_id, role="admin")
    return {"stream_url": f"/academy/media/video/{class_id}/stream?token={tok}"}


@router.get("/classes/{class_id}/doubts", response_model=list[AcademyLiveDoubtOut])
def admin_list_live_doubts(
    class_id: int,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> list[AcademyLiveDoubtOut]:
    rows = db.execute(
        select(AcademyLiveDoubt)
        .where(AcademyLiveDoubt.class_id == class_id)
        .order_by(AcademyLiveDoubt.created_at.desc())
    ).scalars().all()
    return [
        AcademyLiveDoubtOut(
            id=d.id,
            class_id=d.class_id,
            student_id=d.student_id,
            student_name=d.student_name,
            question_text=d.question_text,
            status=d.status,
            teacher_reply=d.teacher_reply,
            created_at=d.created_at,
        )
        for d in rows
    ]


@router.patch("/doubts/{doubt_id}", response_model=AcademyLiveDoubtOut)
async def admin_moderate_doubt(
    doubt_id: int,
    payload: dict[str, Any],
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> AcademyLiveDoubtOut:
    d = db.get(AcademyLiveDoubt, doubt_id)
    if d is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Doubt not found.")
    if payload.get("status") in ("pending", "approved", "answered", "dismissed"):
        d.status = str(payload["status"])
    if "teacher_reply" in payload and payload["teacher_reply"] is not None:
        d.teacher_reply = str(payload["teacher_reply"]).strip()
    db.commit()
    db.refresh(d)
    await academy_live_hub.broadcast(d.class_id, {"type": "doubts_refresh"})
    return AcademyLiveDoubtOut(
        id=d.id,
        class_id=d.class_id,
        student_id=d.student_id,
        student_name=d.student_name,
        question_text=d.question_text,
        status=d.status,
        teacher_reply=d.teacher_reply,
        created_at=d.created_at,
    )


# ── HOMEWORK, QUIZZES & SUBJECTIVE REVIEW ────────────────────────────────────


@router.get("/assignments", response_model=list[AcademyAssignmentOut])
def admin_list_assignments(
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> list[AcademyAssignmentOut]:
    rows = db.execute(select(AcademyAssignment).order_by(AcademyAssignment.created_at.desc())).scalars().all()
    return [build_assignment_out(a) for a in rows]


@router.post("/assignments", response_model=AcademyAssignmentOut, status_code=status.HTTP_201_CREATED)
def admin_create_assignment(
    payload: AdminAcademyAssignmentCreateRequest,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> AcademyAssignmentOut:
    row = AcademyAssignment(
        academy_class_id=payload.academy_class_id,
        kind=payload.kind,
        class_level=payload.class_level,
        subject=payload.subject.strip(),
        chapter=payload.chapter.strip(),
        title=payload.title.strip(),
        tamil_title=payload.tamil_title.strip(),
        instructions=payload.instructions.strip(),
        due_date=payload.due_date,
        max_marks=payload.max_marks,
        xp_reward=payload.xp_reward,
        attachment_url=payload.attachment_url,
        questions_json=payload.questions_json,
        is_published=payload.is_published,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return build_assignment_out(row)


@router.patch("/assignments/{assignment_id}", response_model=AcademyAssignmentOut)
def admin_update_assignment(
    assignment_id: int,
    payload: dict[str, Any],
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> AcademyAssignmentOut:
    row = db.get(AcademyAssignment, assignment_id)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assignment not found.")
    if "is_published" in payload and payload["is_published"] is not None:
        row.is_published = bool(payload["is_published"])
    if "title" in payload and payload["title"] is not None:
        row.title = str(payload["title"]).strip()
    db.commit()
    db.refresh(row)
    return build_assignment_out(row)


@router.get("/submissions")
def admin_list_submissions(
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> list[dict[str, Any]]:
    rows = db.execute(
        select(AcademySubmission, AcademyAssignment, Student)
        .join(AcademyAssignment, AcademySubmission.assignment_id == AcademyAssignment.id)
        .join(Student, AcademySubmission.student_id == Student.id)
        .order_by(AcademySubmission.submitted_at.desc())
    ).all()
    return [
        {
            "id": sub.id,
            "assignment_id": assign.id,
            "assignment_title": assign.title,
            "kind": assign.kind,
            "subject": assign.subject,
            "max_marks": assign.max_marks,
            "xp_reward": assign.xp_reward,
            "student_id": st.id,
            "student_name": st.full_name,
            "class_level": st.class_level,
            "text_answer": sub.text_answer,
            "answers_json": sub.answers_json,
            "attachment_url": sub.attachment_url,
            "auto_score": sub.auto_score,
            "teacher_marks": sub.teacher_marks,
            "teacher_feedback": sub.teacher_feedback,
            "status": sub.status,
            "xp_awarded": sub.xp_awarded,
            "submitted_at": sub.submitted_at.isoformat(),
        }
        for sub, assign, st in rows
    ]


@router.post("/submissions/{submission_id}/grade")
def admin_grade_submission(
    submission_id: int,
    payload: AdminGradeSubmissionRequest,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> dict[str, Any]:
    sub = db.get(AcademySubmission, submission_id)
    if sub is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Submission not found.")
    assign = db.get(AcademyAssignment, sub.assignment_id)
    st = db.get(Student, sub.student_id)
    if assign is None or st is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Linked assignment/student missing.")

    sub.teacher_marks = min(assign.max_marks, payload.teacher_marks)
    sub.teacher_feedback = payload.teacher_feedback.strip()
    sub.status = "graded"
    sub.graded_at = datetime.now(timezone.utc)

    xp_delta = 0
    if payload.award_xp and assign.xp_reward > sub.xp_awarded:
        xp_delta = assign.xp_reward - sub.xp_awarded
        sub.xp_awarded += xp_delta
        db.add(
            AcademyXpTransaction(
                student_id=st.id,
                class_id=assign.academy_class_id,
                tx_type="reward",
                amount=xp_delta,
                description=f"Teacher graded '{assign.title}'",
            )
        )

    sync_student_rewards_and_progress(db, st.id, st.class_level)
    db.commit()
    return {
        "graded": True,
        "teacher_marks": sub.teacher_marks,
        "xp_awarded_delta": xp_delta,
    }


@router.get("/enrollments")
def admin_list_enrollments_and_progress(
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> list[dict[str, Any]]:
    rows = db.execute(
        select(AcademyClassEntitlement, AcademyClass, Student)
        .join(AcademyClass, AcademyClassEntitlement.class_id == AcademyClass.id)
        .join(Student, AcademyClassEntitlement.student_id == Student.id)
        .order_by(AcademyClassEntitlement.unlocked_at.desc())
    ).all()
    progs = {
        (p.student_id, p.class_id): p
        for p in db.execute(select(AcademyVideoProgress)).scalars().all()
    }
    atts = {
        (a.student_id, a.class_id): a
        for a in db.execute(select(AcademyLiveAttendance)).scalars().all()
    }
    out = []
    for ent, cls_obj, st in rows:
        vp = progs.get((st.id, cls_obj.id))
        att = atts.get((st.id, cls_obj.id))
        out.append({
            "entitlement_id": ent.id,
            "student_id": st.id,
            "student_name": st.full_name,
            "class_level": st.class_level,
            "class_id": cls_obj.id,
            "class_title": cls_obj.title,
            "class_type": cls_obj.class_type,
            "xp_paid": ent.xp_paid,
            "status": ent.status,
            "watch_progress_percent": vp.progress_percent if vp else 0,
            "attended": att is not None,
            "attended_minutes": att.attended_minutes if att else 0,
            "unlocked_at": ent.unlocked_at.isoformat(),
        })
    return out


@router.get("/classes/{class_id}/enrollments")
def admin_class_enrolled_students(
    class_id: int,
    search: str = Query(default=""),
    status_filter: str = Query(default="all"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> dict[str, Any]:
    """Per-class enrolled students breakdown with access timestamps, watch duration, completion & homework/quiz status."""
    cls_obj = db.get(AcademyClass, class_id)
    if cls_obj is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Class not found.")

    rows = db.execute(
        select(AcademyClassEntitlement, Student)
        .join(Student, AcademyClassEntitlement.student_id == Student.id)
        .where(
            AcademyClassEntitlement.class_id == class_id,
            AcademyClassEntitlement.status == "active",
        )
        .order_by(AcademyClassEntitlement.unlocked_at.desc())
    ).all()

    progs = {
        p.student_id: p
        for p in db.execute(
            select(AcademyVideoProgress).where(AcademyVideoProgress.class_id == class_id)
        ).scalars().all()
    }
    atts = {
        a.student_id: a
        for a in db.execute(
            select(AcademyLiveAttendance).where(AcademyLiveAttendance.class_id == class_id)
        ).scalars().all()
    }
    reward_txs = {
        tx.student_id: tx
        for tx in db.execute(
            select(AcademyXpTransaction).where(
                AcademyXpTransaction.class_id == class_id,
                AcademyXpTransaction.tx_type == "reward",
            )
        ).scalars().all()
    }
    assigns = db.execute(
        select(AcademyAssignment).where(
            AcademyAssignment.is_published.is_(True),
            (AcademyAssignment.academy_class_id == class_id)
            | (
                (AcademyAssignment.class_level == cls_obj.class_level)
                & (func.lower(AcademyAssignment.subject) == cls_obj.subject.lower())
            ),
        )
    ).scalars().all()
    assign_ids = [a.id for a in assigns]
    subs_by_stu: dict[int, dict[str, str]] = {}
    if assign_ids:
        for sub, assign in db.execute(
            select(AcademySubmission, AcademyAssignment)
            .join(AcademyAssignment, AcademySubmission.assignment_id == AcademyAssignment.id)
            .where(AcademyAssignment.id.in_(assign_ids))
        ).all():
            bucket = subs_by_stu.setdefault(sub.student_id, {})
            bucket[assign.kind] = sub.status

    has_hw_assign = any(a.kind == "homework" for a in assigns)
    has_qz_assign = any(a.kind == "quiz" for a in assigns)

    all_items: list[dict[str, Any]] = []
    watching_cnt = 0
    completed_cnt = 0
    for ent, st in rows:
        vp = progs.get(st.id)
        att = atts.get(st.id)
        rtx = reward_txs.get(st.id)
        pct = vp.progress_percent if vp else 0
        done = bool((vp and vp.completed) or (att and cls_obj.status == "completed"))
        if done:
            completed_cnt += 1
            c_status = "completed"
        elif vp and vp.progress_percent > 0:
            watching_cnt += 1
            c_status = "watching"
        else:
            c_status = "not_started"

        stu_subs = subs_by_stu.get(st.id, {})
        hw_status = stu_subs.get("homework", "pending" if has_hw_assign else "n/a")
        qz_status = stu_subs.get("quiz", "pending" if has_qz_assign else "n/a")

        all_items.append(
            {
                "student_id": st.id,
                "student_name": st.full_name,
                "email": st.email,
                "class_level": st.class_level,
                "board": cls_obj.board,
                "enrolled_at": ent.unlocked_at.isoformat(),
                "xp_paid": ent.xp_paid,
                "first_accessed_at": (
                    vp.first_accessed_at.isoformat()
                    if vp and vp.first_accessed_at
                    else (att.joined_at.isoformat() if att else None)
                ),
                "last_accessed_at": (
                    vp.updated_at.isoformat()
                    if vp
                    else (att.left_at.isoformat() if att and att.left_at else (att.joined_at.isoformat() if att else None))
                ),
                "watch_duration_sec": round(vp.last_position_sec, 1) if vp else 0.0,
                "watch_progress_percent": pct,
                "completed": done,
                "completion_status": c_status,
                "reward_xp_awarded": rtx.amount if rtx else 0,
                "reward_xp_status": "awarded" if rtx else ("pending" if cls_obj.reward_xp > 0 else "none"),
                "homework_status": hw_status,
                "quiz_status": qz_status,
            }
        )

    q_low = search.strip().lower()
    filtered = [
        it
        for it in all_items
        if (not q_low or q_low in it["student_name"].lower() or q_low in str(it["student_id"]) or q_low in (it["email"] or "").lower())
        and (status_filter == "all" or it["completion_status"] == status_filter)
    ]
    total_filtered = len(filtered)
    start_idx = (page - 1) * page_size
    paged = filtered[start_idx : start_idx + page_size]

    return {
        "class_info": build_class_out(cls_obj).model_dump(mode="json"),
        "summary": {
            "total_enrolled": len(all_items),
            "currently_watching": watching_cnt,
            "completed_count": completed_cnt,
        },
        "total": total_filtered,
        "page": page,
        "page_size": page_size,
        "total_pages": max(1, (total_filtered + page_size - 1) // page_size),
        "students": paged,
    }


@router.get("/classes/{class_id}/attendance")
def admin_live_class_attendance(
    class_id: int,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> dict[str, Any]:
    """Real-time participants and saved PostgreSQL attendance ledger for a live class."""
    cls_obj = db.get(AcademyClass, class_id)
    if cls_obj is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Class not found.")

    ents = db.execute(
        select(AcademyClassEntitlement, Student)
        .join(Student, AcademyClassEntitlement.student_id == Student.id)
        .where(
            AcademyClassEntitlement.class_id == class_id,
            AcademyClassEntitlement.status == "active",
        )
    ).all()
    atts = {
        a.student_id: a
        for a in db.execute(
            select(AcademyLiveAttendance).where(AcademyLiveAttendance.class_id == class_id)
        ).scalars().all()
    }
    online_ids = set(academy_live_hub.online_student_ids(class_id)) if hasattr(academy_live_hub, "online_student_ids") else set()
    class_duration_sec = max(60, cls_obj.duration_minutes * 60)

    participants: list[dict[str, Any]] = []
    present_cnt = 0
    for ent, st in ents:
        att = atts.get(st.id)
        is_online = st.id in online_ids
        if att is None:
            att_state = "absent"
            conn_sec = 0
            pct = 0
        else:
            present_cnt += 1
            conn_sec = int(att.connected_seconds or (att.attended_minutes * 60))
            pct = min(100, round((conn_sec / class_duration_sec) * 100))
            att_state = "present" if is_online or att.left_at is None else "left"

        participants.append(
            {
                "student_id": st.id,
                "student_name": st.full_name,
                "class_level": st.class_level,
                "enrollment_status": ent.status,
                "joined_status": is_online,
                "attendance_status": att_state,
                "joined_at": att.joined_at.isoformat() if att else None,
                "left_at": att.left_at.isoformat() if att and att.left_at else None,
                "rejoin_count": int(att.rejoin_count or 0) if att else 0,
                "connected_seconds": conn_sec,
                "attended_minutes": att.attended_minutes if att else 0,
                "attendance_percent": pct,
                "hand_raised": bool(att and att.hand_raised),
            }
        )

    return {
        "class_id": cls_obj.id,
        "class_title": cls_obj.title,
        "class_status": cls_obj.status,
        "total_enrolled": len(ents),
        "present_or_joined_count": present_cnt,
        "live_participant_count": academy_live_hub.participant_count(class_id),
        "participants": participants,
    }


@router.get("/classes/{class_id}/report.csv")
def admin_export_class_report_csv(
    class_id: int,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> Response:
    """Authorized CSV report export combining enrollments, watch progress, completion & attendance."""
    import csv
    import io

    data = admin_class_enrolled_students(
        class_id=class_id, search="", status_filter="all", page=1, page_size=100, db=db
    )
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "Student ID",
            "Student Name",
            "Class",
            "Board",
            "Enrolled At",
            "XP Paid",
            "First Accessed",
            "Last Accessed",
            "Watch Duration (s)",
            "Completion %",
            "Completion Status",
            "Reward XP",
            "Homework",
            "Quiz",
        ]
    )
    for row in data["students"]:
        writer.writerow(
            [
                row["student_id"],
                row["student_name"],
                row["class_level"],
                row["board"],
                row["enrolled_at"],
                row["xp_paid"],
                row["first_accessed_at"] or "",
                row["last_accessed_at"] or "",
                row["watch_duration_sec"],
                row["watch_progress_percent"],
                row["completion_status"],
                row["reward_xp_awarded"],
                row["homework_status"],
                row["quiz_status"],
            ]
        )
    return Response(
        content=buf.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="academy_class_{class_id}_report.csv"'},
    )


@router.get("/students/{student_id}/history")
def admin_student_academy_history(
    student_id: int,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> dict[str, Any]:
    """Student-wise Academy learning history for Admin Portal."""
    st = db.get(Student, student_id)
    if st is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found.")

    ents = db.execute(
        select(AcademyClassEntitlement, AcademyClass)
        .join(AcademyClass, AcademyClassEntitlement.class_id == AcademyClass.id)
        .where(AcademyClassEntitlement.student_id == student_id)
        .order_by(AcademyClassEntitlement.unlocked_at.desc())
    ).all()
    progs = {
        p.class_id: p
        for p in db.execute(select(AcademyVideoProgress).where(AcademyVideoProgress.student_id == student_id)).scalars().all()
    }
    atts = {
        a.class_id: a
        for a in db.execute(select(AcademyLiveAttendance).where(AcademyLiveAttendance.student_id == student_id)).scalars().all()
    }
    txs = db.execute(
        select(AcademyXpTransaction)
        .where(AcademyXpTransaction.student_id == student_id)
        .order_by(AcademyXpTransaction.created_at.desc())
    ).scalars().all()

    return {
        "student": {
            "id": st.id,
            "full_name": st.full_name,
            "email": st.email,
            "class_level": st.class_level,
        },
        "classes": [
            {
                "class_id": cls_obj.id,
                "title": cls_obj.title,
                "class_type": cls_obj.class_type,
                "xp_paid": ent.xp_paid,
                "status": ent.status,
                "enrolled_at": ent.unlocked_at.isoformat(),
                "watch_progress_percent": progs[cls_obj.id].progress_percent if cls_obj.id in progs else 0,
                "completed": progs[cls_obj.id].completed if cls_obj.id in progs else False,
                "attended_minutes": atts[cls_obj.id].attended_minutes if cls_obj.id in atts else 0,
            }
            for ent, cls_obj in ents
        ],
        "xp_transactions": [
            {
                "id": t.id,
                "tx_type": t.tx_type,
                "amount": t.amount,
                "description": t.description,
                "created_at": t.created_at.isoformat(),
            }
            for t in txs
        ],
    }


@router.get("/analytics")
def admin_academy_analytics(
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> list[dict[str, Any]]:
    """Per-class Academy analytics (enrollments, completions, average progress, live attendance, XP)."""
    classes = db.execute(select(AcademyClass).order_by(AcademyClass.created_at.desc())).scalars().all()
    ents = db.execute(select(AcademyClassEntitlement).where(AcademyClassEntitlement.status == "active")).scalars().all()
    progs = db.execute(select(AcademyVideoProgress)).scalars().all()
    atts = db.execute(select(AcademyLiveAttendance)).scalars().all()

    out = []
    for cls_obj in classes:
        c_ents = [e for e in ents if e.class_id == cls_obj.id]
        c_progs = [p for p in progs if p.class_id == cls_obj.id]
        c_atts = [a for a in atts if a.class_id == cls_obj.id]
        avg_prog = round(sum(p.progress_percent for p in c_progs) / len(c_progs)) if c_progs else 0
        comp_cnt = sum(1 for p in c_progs if p.completed)
        out.append(
            {
                "class_id": cls_obj.id,
                "title": cls_obj.title,
                "class_type": cls_obj.class_type,
                "class_level": cls_obj.class_level,
                "board": cls_obj.board,
                "status": cls_obj.status,
                "enrolled_count": len(c_ents),
                "completed_count": comp_cnt,
                "avg_progress_percent": avg_prog,
                "attendance_count": len(c_atts),
                "xp_spent": sum(e.xp_paid for e in c_ents),
            }
        )
    return out
