"""Teacher Portal API routes (strictly role-isolated, read-only against Admin-assigned classes in Step 1)."""

from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.rate_limit import enforce_rate_limit
from app.core.security import (
    create_teacher_session_token,
    hash_password,
    require_teacher,
    revoke_teacher_session,
    verify_password_hash,
    verify_teacher_credentials,
)
from app.db.session import get_db
from app.models.academy import AcademyClass, AcademyClassEntitlement
from app.models.teacher import TeacherAccount, TeacherClassAssignment
from app.schemas.teacher import (
    TeacherAssignedClassOut,
    TeacherClassesListOut,
    TeacherDashboardOut,
    TeacherForgotPasswordRequest,
    TeacherForgotPasswordResponse,
    TeacherLoginRequest,
    TeacherLoginResponse,
    TeacherPasswordChangeRequest,
    TeacherProfileOut,
    TeacherProfileUpdateRequest,
    TeacherStatsOut,
)

router = APIRouter(prefix="/teacher", tags=["teacher"])


def _teacher_to_profile(teacher: TeacherAccount) -> TeacherProfileOut:
    lang = "ta" if teacher.preferred_language == "ta" else "en"
    eligible = sorted(
        {int(c) for c in (teacher.eligible_classes_json or []) if 1 <= int(c) <= 12}
    )
    cls_label = (
        f"Class {', '.join(str(c) for c in eligible)}"
        if eligible
        else (teacher.assigned_classes_label or "")
    )
    photo_url = (
        f"/admin/teachers/media/{teacher.photo_filename}"
        if teacher.photo_filename
        else None
    )
    return TeacherProfileOut(
        id=teacher.id,
        teacher_code=f"TEA{teacher.id:03d}",
        username=teacher.username,
        email=teacher.email,
        full_name=teacher.full_name,
        subject_specialty=teacher.subject_specialty or "",
        eligible_classes=eligible,
        assigned_classes_label=cls_label,
        board_preference=teacher.board_preference or "",
        phone_number=teacher.phone_number,
        photo_url=photo_url,
        bio=teacher.bio or "",
        preferred_language=lang,  # type: ignore[arg-type]
        is_active=teacher.is_active,
        must_change_password=teacher.must_change_password,
        last_login_at=teacher.last_login_at,
        created_at=teacher.created_at,
    )


def _load_assigned_classes(db: Session, teacher_id: int) -> list[TeacherAssignedClassOut]:
    rows = db.execute(
        select(AcademyClass)
        .join(
            TeacherClassAssignment,
            TeacherClassAssignment.academy_class_id == AcademyClass.id,
        )
        .where(TeacherClassAssignment.teacher_id == teacher_id)
        .order_by(AcademyClass.scheduled_at.asc().nullslast(), AcademyClass.id.asc())
    ).scalars().all()

    if not rows:
        return []

    class_ids = [c.id for c in rows]
    ent_counts = dict(
        db.execute(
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
    )

    out: list[TeacherAssignedClassOut] = []
    for c in rows:
        out.append(
            TeacherAssignedClassOut(
                id=c.id,
                code=c.code,
                title=c.title,
                tamil_title=c.tamil_title or "",
                class_level=c.class_level,
                class_label=f"Class {c.class_level}",
                subject=c.subject,
                topic=c.topic or c.chapter or "",
                board=c.board or "",
                class_type=c.class_type,
                status=c.status,
                scheduled_at=c.scheduled_at,
                duration_minutes=c.duration_minutes,
                student_count=int(ent_counts.get(c.id, 0)),
            )
        )
    return out


@router.post(
    "/login",
    response_model=TeacherLoginResponse,
    dependencies=[Depends(enforce_rate_limit("teacher_login", 20))],
    summary="Authenticate an authorized Teacher Portal user (no public self-registration)",
)
def teacher_login(
    payload: TeacherLoginRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> TeacherLoginResponse:
    teacher = verify_teacher_credentials(db, payload.identifier, payload.password)
    if teacher is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email/username or password. Please check your Teacher Portal credentials.",
        )

    token, expires_in = create_teacher_session_token(
        db, teacher, settings, remember_me=payload.remember_me
    )
    return TeacherLoginResponse(
        access_token=token,
        token_type="bearer",
        expires_in=expires_in,
        remember_me=payload.remember_me,
        teacher=_teacher_to_profile(teacher),
    )


@router.post(
    "/forgot-password",
    response_model=TeacherForgotPasswordResponse,
    dependencies=[Depends(enforce_rate_limit("teacher_forgot", 10))],
)
def teacher_forgot_password(
    _payload: TeacherForgotPasswordRequest,
) -> TeacherForgotPasswordResponse:
    return TeacherForgotPasswordResponse(
        status="contact_admin",
        message="Teacher passwords are managed securely by your school Administrator. Please contact the DinoSpeak Admin to reset your password.",
        tamil_message="ஆசிரியர் கடவுச்சொல்லை உங்கள் DinoSpeak நிர்வாகி மட்டுமே மீட்டமைக்க முடியும். தயவுசெய்து நிர்வாகியைத் தொடர்பு கொள்ளவும்.",
    )


@router.get("/me", response_model=TeacherProfileOut)
def get_teacher_me(
    teacher_claims: dict[str, Any] = Depends(require_teacher),
    db: Session = Depends(get_db),
) -> TeacherProfileOut:
    teacher = db.get(TeacherAccount, int(teacher_claims["teacher_id"]))
    if teacher is None or not teacher.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Teacher account not found.")
    return _teacher_to_profile(teacher)


@router.post("/refresh", response_model=TeacherLoginResponse)
def refresh_teacher_session(
    remember_me: bool = Query(default=True),
    teacher_claims: dict[str, Any] = Depends(require_teacher),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> TeacherLoginResponse:
    teacher = db.get(TeacherAccount, int(teacher_claims["teacher_id"]))
    if teacher is None or not teacher.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Teacher account not found.")
    revoke_teacher_session(db, teacher_claims.get("jti"))
    token, expires_in = create_teacher_session_token(
        db, teacher, settings, remember_me=remember_me
    )
    return TeacherLoginResponse(
        access_token=token,
        token_type="bearer",
        expires_in=expires_in,
        remember_me=remember_me,
        teacher=_teacher_to_profile(teacher),
    )


@router.post("/logout")
def logout_teacher(
    teacher_claims: dict[str, Any] = Depends(require_teacher),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    revoke_teacher_session(db, teacher_claims.get("jti"))
    return {"status": "logged_out"}


@router.get("/dashboard", response_model=TeacherDashboardOut)
def get_teacher_dashboard(
    teacher_claims: dict[str, Any] = Depends(require_teacher),
    db: Session = Depends(get_db),
) -> TeacherDashboardOut:
    teacher = db.get(TeacherAccount, int(teacher_claims["teacher_id"]))
    if teacher is None or not teacher.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Teacher account not found.")

    all_assigned = _load_assigned_classes(db, teacher.id)
    now_utc = datetime.now(timezone.utc)
    today_date = now_utc.date()

    todays_classes: list[TeacherAssignedClassOut] = []
    upcoming_classes: list[TeacherAssignedClassOut] = []
    completed_classes: list[TeacherAssignedClassOut] = []

    for item in all_assigned:
        st = (item.status or "").lower()
        if st in {"ended", "completed"}:
            completed_classes.append(item)
            continue
        if st in {"cancelled", "archived"}:
            continue
        sched = item.scheduled_at
        if sched is not None:
            sched_utc = sched.replace(tzinfo=timezone.utc) if sched.tzinfo is None else sched.astimezone(timezone.utc)
            if sched_utc.date() == today_date or st == "live":
                todays_classes.append(item)
            elif sched_utc.date() > today_date:
                upcoming_classes.append(item)
        elif st == "live":
            todays_classes.append(item)

    unique_student_ids: set[int] = set()
    if all_assigned:
        cids = [c.id for c in all_assigned]
        sids = db.execute(
            select(AcademyClassEntitlement.student_id)
            .where(
                AcademyClassEntitlement.class_id.in_(cids),
                AcademyClassEntitlement.status == "active",
            )
            .distinct()
        ).scalars().all()
        unique_student_ids.update(int(s) for s in sids)

    return TeacherDashboardOut(
        teacher=_teacher_to_profile(teacher),
        stats=TeacherStatsOut(
            todays_classes_count=len(todays_classes),
            upcoming_classes_count=len(upcoming_classes),
            completed_classes_count=len(completed_classes),
            assigned_classes_count=len(all_assigned) - len(completed_classes),
            my_students_count=len(unique_student_ids),
            attendance_percent=None,
        ),
        todays_classes=todays_classes,
        upcoming_classes=upcoming_classes,
        completed_classes=completed_classes,
        notifications=[],
    )


@router.get("/classes", response_model=TeacherClassesListOut)
def get_teacher_classes(
    teacher_claims: dict[str, Any] = Depends(require_teacher),
    db: Session = Depends(get_db),
) -> TeacherClassesListOut:
    teacher_id = int(teacher_claims["teacher_id"])
    all_assigned = _load_assigned_classes(db, teacher_id)
    assigned: list[TeacherAssignedClassOut] = []
    completed: list[TeacherAssignedClassOut] = []
    for item in all_assigned:
        if (item.status or "").lower() in {"ended", "completed"}:
            completed.append(item)
        elif (item.status or "").lower() not in {"cancelled", "archived"}:
            assigned.append(item)
    return TeacherClassesListOut(assigned_classes=assigned, completed_classes=completed)


@router.patch("/profile", response_model=TeacherProfileOut)
def update_teacher_self_profile(
    payload: TeacherProfileUpdateRequest,
    teacher_claims: dict[str, Any] = Depends(require_teacher),
    db: Session = Depends(get_db),
) -> TeacherProfileOut:
    teacher = db.get(TeacherAccount, int(teacher_claims["teacher_id"]))
    if teacher is None or not teacher.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Teacher account not found.")

    if payload.full_name is not None:
        clean_name = " ".join(payload.full_name.strip().split())
        if len(clean_name) < 2:
            raise HTTPException(status_code=400, detail="Full name must be at least 2 characters.")
        teacher.full_name = clean_name
    if payload.phone_number is not None:
        teacher.phone_number = payload.phone_number.strip() or None
    if payload.bio is not None:
        teacher.bio = payload.bio.strip()
    if payload.preferred_language is not None:
        teacher.preferred_language = payload.preferred_language

    db.commit()
    db.refresh(teacher)
    return _teacher_to_profile(teacher)


@router.post("/change-password")
def change_teacher_password(
    payload: TeacherPasswordChangeRequest,
    teacher_claims: dict[str, Any] = Depends(require_teacher),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    teacher = db.get(TeacherAccount, int(teacher_claims["teacher_id"]))
    if teacher is None or not teacher.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Teacher account not found.")
    if not verify_password_hash(payload.current_password, teacher.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect.",
        )
    teacher.password_hash = hash_password(payload.new_password)
    teacher.must_change_password = False
    db.commit()
    return {"status": "password_updated"}
