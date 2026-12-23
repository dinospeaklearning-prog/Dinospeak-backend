"""Admin-only Teacher Management endpoints (Step 2 — CRUD without permanent deletion, photo upload, audit log)."""

from datetime import datetime, timezone
import logging
import math
from typing import Any
from uuid import uuid4

from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile, status
from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session

from app.core.security import hash_password, require_admin
from app.db.session import get_db
from app.models.academy import AcademyAssignment, AcademyClass, AcademyClassEntitlement
from app.models.teacher import (
    TeacherAccount,
    TeacherAuditLog,
    TeacherClassAssignment,
    TeacherPhotoBlob,
    TeacherSession,
)
from app.schemas.teacher import (
    AdminTeacherAuditItem,
    AdminTeacherCreateRequest,
    AdminTeacherDetailOut,
    AdminTeacherProfileStatsOut,
    AdminTeacherResetPasswordRequest,
    AdminTeachersListOut,
    AdminTeacherSummaryOut,
    AdminTeacherToggleStatusRequest,
    AdminTeacherUpdateRequest,
    TeacherAssignedClassOut,
)
from app.services.study_catalog import EDUCATION_BOARDS

logger = logging.getLogger("dinospeak.admin_teachers")
router = APIRouter(prefix="/admin/teachers", tags=["admin-teachers"])

DEFAULT_TEACHER_SUBJECTS: tuple[str, ...] = (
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
)

_MAX_PHOTO_BYTES = 2 * 1024 * 1024  # 2 MB


def _format_classes_label(classes: list[int]) -> str:
    clean = sorted({int(c) for c in (classes or []) if 1 <= int(c) <= 12})
    if not clean:
        return "Not set"
    return "Class " + ", ".join(str(c) for c in clean)


def _teacher_code(teacher_id: int) -> str:
    return f"TEA{teacher_id:03d}"


def _photo_url(teacher: TeacherAccount) -> str | None:
    if not teacher.photo_filename:
        return None
    return f"/admin/teachers/media/{teacher.photo_filename}"


def _to_summary(teacher: TeacherAccount) -> AdminTeacherSummaryOut:
    eligible = sorted(
        {int(c) for c in (teacher.eligible_classes_json or []) if 1 <= int(c) <= 12}
    )
    label = (
        _format_classes_label(eligible)
        if eligible
        else (teacher.assigned_classes_label or "Flexible (All 1–12)")
    )
    lang = "ta" if teacher.preferred_language == "ta" else "en"
    return AdminTeacherSummaryOut(
        id=teacher.id,
        teacher_code=_teacher_code(teacher.id),
        username=teacher.username,
        email=teacher.email,
        full_name=teacher.full_name,
        subject_specialty=teacher.subject_specialty or "",
        eligible_classes=eligible,
        eligible_classes_label=label,
        board_preference=teacher.board_preference or "",
        phone_number=teacher.phone_number,
        photo_url=_photo_url(teacher),
        preferred_language=lang,  # type: ignore[arg-type]
        is_active=teacher.is_active,
        must_change_password=teacher.must_change_password,
        created_at=teacher.created_at,
        last_login_at=teacher.last_login_at,
    )


def _record_audit(
    db: Session,
    *,
    teacher_id: int,
    admin_username: str,
    action: str,
    detail: str,
) -> None:
    db.add(
        TeacherAuditLog(
            teacher_id=teacher_id,
            admin_username=admin_username,
            action=action,
            detail=detail[:400],
        )
    )


def _revoke_all_teacher_sessions(db: Session, teacher_id: int) -> None:
    now = datetime.now(timezone.utc)
    db.execute(
        update(TeacherSession)
        .where(
            TeacherSession.teacher_id == teacher_id,
            TeacherSession.is_revoked.is_(False),
        )
        .values(is_revoked=True, revoked_at=now)
    )


def _detect_image_content_type(raw: bytes) -> str | None:
    if raw.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if raw.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        return "image/webp"
    return None


@router.get("", response_model=AdminTeachersListOut)
def list_admin_teachers(
    search: str = Query(default="", max_length=120),
    subject: str = Query(default="all", max_length=80),
    class_level: int | None = Query(default=None, ge=1, le=12),
    board: str = Query(default="all", max_length=80),
    status_filter: str = Query(default="all", alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=50),
    db: Session = Depends(get_db),
    _admin: dict[str, Any] = Depends(require_admin),
) -> AdminTeachersListOut:
    all_rows = list(
        db.execute(
            select(TeacherAccount).order_by(
                TeacherAccount.created_at.desc(), TeacherAccount.id.desc()
            )
        ).scalars().all()
    )

    total_teachers = len(all_rows)
    active_teachers = sum(1 for t in all_rows if t.is_active)
    inactive_teachers = total_teachers - active_teachers
    subjects_in_db = sorted(
        {t.subject_specialty.strip() for t in all_rows if (t.subject_specialty or "").strip()}
    )
    available_subjects = sorted(set(DEFAULT_TEACHER_SUBJECTS).union(subjects_in_db))

    clean_search = " ".join(search.strip().lower().split())
    clean_subject = subject.strip().lower()
    clean_board = board.strip().lower()
    clean_status = status_filter.strip().lower()

    filtered: list[TeacherAccount] = []
    for t in all_rows:
        if clean_search:
            hay = f"{t.full_name} {t.email} {t.username} {_teacher_code(t.id)}".lower()
            if clean_search not in hay:
                continue
        if clean_subject and clean_subject != "all":
            if (t.subject_specialty or "").strip().lower() != clean_subject:
                continue
        if clean_board and clean_board != "all":
            if (t.board_preference or "").strip().lower() != clean_board:
                continue
        if clean_status == "active" and not t.is_active:
            continue
        if clean_status == "inactive" and t.is_active:
            continue
        if class_level is not None:
            eligible = {int(c) for c in (t.eligible_classes_json or []) if 1 <= int(c) <= 12}
            if class_level not in eligible:
                continue
        filtered.append(t)

    filtered_count = len(filtered)
    total_pages = max(1, math.ceil(filtered_count / page_size))
    safe_page = min(page, total_pages)
    start = (safe_page - 1) * page_size
    page_items = filtered[start : start + page_size]

    return AdminTeachersListOut(
        total_teachers=total_teachers,
        active_teachers=active_teachers,
        inactive_teachers=inactive_teachers,
        total_subjects=len(subjects_in_db),
        filtered_count=filtered_count,
        page=safe_page,
        page_size=page_size,
        total_pages=total_pages,
        available_subjects=available_subjects,
        available_boards=list(EDUCATION_BOARDS),
        items=[_to_summary(t) for t in page_items],
    )


@router.post("", response_model=AdminTeacherDetailOut, status_code=status.HTTP_201_CREATED)
def create_admin_teacher(
    payload: AdminTeacherCreateRequest,
    db: Session = Depends(get_db),
    admin: dict[str, Any] = Depends(require_admin),
) -> AdminTeacherDetailOut:
    existing = db.execute(
        select(TeacherAccount).where(
            or_(
                func.lower(TeacherAccount.email) == payload.email,
                func.lower(TeacherAccount.username) == payload.username,
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        if existing.email.lower() == payload.email:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A teacher account with this email already exists.",
            )
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This username is already assigned to another teacher.",
        )

    admin_user = str(admin.get("sub", "admin"))
    clean_name = " ".join(payload.full_name.strip().split())
    classes_label = _format_classes_label(payload.eligible_classes) if payload.eligible_classes else ""

    teacher = TeacherAccount(
        username=payload.username,
        email=payload.email,
        full_name=clean_name,
        password_hash=hash_password(payload.password),
        subject_specialty=" ".join(payload.subject_specialty.strip().split()),
        eligible_classes_json=payload.eligible_classes,
        assigned_classes_label=classes_label,
        board_preference=payload.board_preference.strip(),
        phone_number=payload.phone_number.strip(),
        bio=payload.bio.strip(),
        preferred_language=payload.preferred_language,
        is_active=payload.is_active,
        must_change_password=False,
        created_by_admin=admin_user,
    )
    db.add(teacher)
    db.flush()

    _record_audit(
        db,
        teacher_id=teacher.id,
        admin_username=admin_user,
        action="created",
        detail=f"Created teacher account {clean_name} (@{teacher.username}).",
    )
    db.commit()
    db.refresh(teacher)
    return _build_teacher_detail(db, teacher)


def _build_teacher_detail(db: Session, teacher: TeacherAccount) -> AdminTeacherDetailOut:
    from app.api.v1.admin_scheduling import serialize_scheduled_class

    assigned_rows = list(
        db.execute(
            select(AcademyClass)
            .join(
                TeacherClassAssignment,
                TeacherClassAssignment.academy_class_id == AcademyClass.id,
            )
            .where(TeacherClassAssignment.teacher_id == teacher.id)
            .order_by(AcademyClass.scheduled_at.desc().nullslast(), AcademyClass.id.desc())
        ).scalars().all()
    )

    class_ids = [c.id for c in assigned_rows]
    ent_counts: dict[int, int] = {}
    unique_students = 0
    quizzes_count = 0
    if class_ids:
        ent_counts = {
            int(cid): int(cnt)
            for cid, cnt in db.execute(
                select(
                    AcademyClassEntitlement.class_id,
                    func.count(AcademyClassEntitlement.id),
                )
                .where(
                    AcademyClassEntitlement.class_id.in_(class_ids),
                    AcademyClassEntitlement.status == "active",
                )
                .group_by(AcademyClassEntitlement.class_id)
            ).all()
        }
        unique_students = int(
            db.execute(
                select(func.count(func.distinct(AcademyClassEntitlement.student_id))).where(
                    AcademyClassEntitlement.class_id.in_(class_ids),
                    AcademyClassEntitlement.status == "active",
                )
            ).scalar_one()
        )
        quizzes_count = int(
            db.execute(
                select(func.count(AcademyAssignment.id)).where(
                    AcademyAssignment.academy_class_id.in_(class_ids),
                    AcademyAssignment.kind == "quiz",
                )
            ).scalar_one()
        )

    assigned_dtos = [
        serialize_scheduled_class(
            c,
            teacher=teacher,
            student_count=int(ent_counts.get(c.id, 0)),
        )
        for c in assigned_rows
    ]

    todays_cnt = sum(
        1 for d in assigned_dtos if d.is_today and (d.status or "").lower() not in {"cancelled", "draft"}
    )
    upcoming_cnt = sum(
        1 for d in assigned_dtos if d.display_status == "Upcoming" and (d.status or "").lower() not in {"cancelled", "draft"}
    )
    conducted = sum(1 for d in assigned_dtos if (d.status or "").lower() in {"ended", "completed"})
    cancelled_cnt = sum(1 for d in assigned_dtos if (d.status or "").lower() == "cancelled")

    audit_rows = list(
        db.execute(
            select(TeacherAuditLog)
            .where(TeacherAuditLog.teacher_id == teacher.id)
            .order_by(TeacherAuditLog.created_at.desc(), TeacherAuditLog.id.desc())
            .limit(25)
        ).scalars().all()
    )

    return AdminTeacherDetailOut(
        teacher=_to_summary(teacher),
        bio=teacher.bio or "",
        stats=AdminTeacherProfileStatsOut(
            assigned_classes_count=len(assigned_dtos),
            todays_classes_count=todays_cnt,
            upcoming_classes_count=upcoming_cnt,
            completed_classes_count=conducted,
            cancelled_classes_count=cancelled_cnt,
            total_students_count=unique_students,
            attendance_avg_percent=None,
            classes_conducted_count=conducted,
            quizzes_created_count=quizzes_count,
        ),
        assigned_classes=assigned_dtos,
        recent_activity=[
            AdminTeacherAuditItem(
                id=a.id,
                action=a.action,
                admin_username=a.admin_username,
                detail=a.detail,
                created_at=a.created_at,
            )
            for a in audit_rows
        ],
    )


@router.get("/media/{filename}")
def get_teacher_photo_media(
    filename: str,
    db: Session = Depends(get_db),
) -> Response:
    blob = db.execute(
        select(TeacherPhotoBlob).where(TeacherPhotoBlob.filename == filename)
    ).scalar_one_or_none()
    if blob is None:
        raise HTTPException(status_code=404, detail="Profile image not found.")
    return Response(
        content=blob.data,
        media_type=blob.content_type,
        headers={"Cache-Control": "private, max-age=3600"},
    )


@router.get("/{teacher_id}", response_model=AdminTeacherDetailOut)
def get_admin_teacher_detail(
    teacher_id: int,
    db: Session = Depends(get_db),
    _admin: dict[str, Any] = Depends(require_admin),
) -> AdminTeacherDetailOut:
    teacher = db.get(TeacherAccount, teacher_id)
    if teacher is None:
        raise HTTPException(status_code=404, detail="Teacher account not found.")
    return _build_teacher_detail(db, teacher)


@router.patch("/{teacher_id}", response_model=AdminTeacherDetailOut)
def update_admin_teacher(
    teacher_id: int,
    payload: AdminTeacherUpdateRequest,
    db: Session = Depends(get_db),
    admin: dict[str, Any] = Depends(require_admin),
) -> AdminTeacherDetailOut:
    teacher = db.get(TeacherAccount, teacher_id)
    if teacher is None:
        raise HTTPException(status_code=404, detail="Teacher account not found.")

    if payload.email is not None and payload.email != teacher.email.lower():
        dup = db.execute(
            select(TeacherAccount.id).where(
                func.lower(TeacherAccount.email) == payload.email,
                TeacherAccount.id != teacher.id,
            )
        ).scalar_one_or_none()
        if dup is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Another teacher already uses this email address.",
            )
        teacher.email = payload.email

    if payload.username is not None and payload.username != teacher.username.lower():
        dup_u = db.execute(
            select(TeacherAccount.id).where(
                func.lower(TeacherAccount.username) == payload.username,
                TeacherAccount.id != teacher.id,
            )
        ).scalar_one_or_none()
        if dup_u is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Another teacher already uses this username.",
            )
        teacher.username = payload.username

    if payload.full_name is not None:
        teacher.full_name = " ".join(payload.full_name.strip().split())
    if payload.phone_number is not None:
        teacher.phone_number = payload.phone_number.strip()
    if payload.subject_specialty is not None:
        teacher.subject_specialty = " ".join(payload.subject_specialty.strip().split())
    if payload.eligible_classes is not None:
        teacher.eligible_classes_json = payload.eligible_classes
        teacher.assigned_classes_label = _format_classes_label(payload.eligible_classes)
    if payload.board_preference is not None:
        teacher.board_preference = payload.board_preference.strip()
    if payload.preferred_language is not None:
        teacher.preferred_language = payload.preferred_language
    if payload.bio is not None:
        teacher.bio = payload.bio.strip()
    if payload.is_active is not None:
        teacher.is_active = payload.is_active
        if not payload.is_active:
            _revoke_all_teacher_sessions(db, teacher.id)

    _record_audit(
        db,
        teacher_id=teacher.id,
        admin_username=str(admin.get("sub", "admin")),
        action="updated",
        detail=f"Updated profile details for {teacher.full_name}.",
    )
    db.commit()
    db.refresh(teacher)
    return _build_teacher_detail(db, teacher)


@router.post("/{teacher_id}/toggle-status", response_model=AdminTeacherDetailOut)
def toggle_admin_teacher_status(
    teacher_id: int,
    payload: AdminTeacherToggleStatusRequest,
    db: Session = Depends(get_db),
    admin: dict[str, Any] = Depends(require_admin),
) -> AdminTeacherDetailOut:
    teacher = db.get(TeacherAccount, teacher_id)
    if teacher is None:
        raise HTTPException(status_code=404, detail="Teacher account not found.")

    teacher.is_active = bool(payload.is_active)
    if not teacher.is_active:
        _revoke_all_teacher_sessions(db, teacher.id)

    action = "activated" if teacher.is_active else "deactivated"
    _record_audit(
        db,
        teacher_id=teacher.id,
        admin_username=str(admin.get("sub", "admin")),
        action=action,
        detail=f"Account {action} by administrator.",
    )
    db.commit()
    db.refresh(teacher)
    return _build_teacher_detail(db, teacher)


@router.post("/{teacher_id}/reset-password")
def reset_admin_teacher_password(
    teacher_id: int,
    payload: AdminTeacherResetPasswordRequest,
    db: Session = Depends(get_db),
    admin: dict[str, Any] = Depends(require_admin),
) -> dict[str, Any]:
    teacher = db.get(TeacherAccount, teacher_id)
    if teacher is None:
        raise HTTPException(status_code=404, detail="Teacher account not found.")

    teacher.password_hash = hash_password(payload.new_password)
    teacher.must_change_password = False
    _revoke_all_teacher_sessions(db, teacher.id)

    _record_audit(
        db,
        teacher_id=teacher.id,
        admin_username=str(admin.get("sub", "admin")),
        action="password_reset",
        detail="Password reset by administrator; active sessions revoked.",
    )
    db.commit()
    return {
        "status": "password_reset",
        "must_change_password": False,
        "message": "Password reset successfully and prior sessions revoked.",
    }


@router.post("/{teacher_id}/photo", response_model=AdminTeacherDetailOut)
async def upload_admin_teacher_photo(
    teacher_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    admin: dict[str, Any] = Depends(require_admin),
) -> AdminTeacherDetailOut:
    teacher = db.get(TeacherAccount, teacher_id)
    if teacher is None:
        raise HTTPException(status_code=404, detail="Teacher account not found.")

    raw = await file.read()
    if not raw:
        raise HTTPException(status_code=400, detail="Uploaded image file is empty.")
    if len(raw) > _MAX_PHOTO_BYTES:
        raise HTTPException(
            status_code=413, detail="Profile photograph must be 2 MB or smaller."
        )

    content_type = _detect_image_content_type(raw)
    if content_type is None:
        raise HTTPException(
            status_code=400,
            detail="Only valid JPG, PNG, or WEBP images are supported.",
        )

    ext = "jpg" if content_type == "image/jpeg" else ("png" if content_type == "image/png" else "webp")
    filename = f"teacher_{teacher.id}_{uuid4().hex[:16]}.{ext}"

    existing_blob = db.execute(
        select(TeacherPhotoBlob).where(TeacherPhotoBlob.teacher_id == teacher.id)
    ).scalar_one_or_none()
    if existing_blob is not None:
        existing_blob.filename = filename
        existing_blob.content_type = content_type
        existing_blob.file_size_bytes = len(raw)
        existing_blob.data = raw
    else:
        db.add(
            TeacherPhotoBlob(
                teacher_id=teacher.id,
                filename=filename,
                content_type=content_type,
                file_size_bytes=len(raw),
                data=raw,
            )
        )
    teacher.photo_filename = filename

    _record_audit(
        db,
        teacher_id=teacher.id,
        admin_username=str(admin.get("sub", "admin")),
        action="photo_updated",
        detail="Profile photograph uploaded by administrator.",
    )
    db.commit()
    db.refresh(teacher)
    return _build_teacher_detail(db, teacher)
