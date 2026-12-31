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
    require_teacher,
    revoke_teacher_session,
    verify_teacher_credentials,
)
from app.db.session import get_db
from app.models.academy import AcademyAssignment, AcademyClass, AcademyClassEntitlement
from app.models.courses import BatchStudentMembership, CourseBatch
from app.models.teacher import TeacherAccount, TeacherClassAssignment
from app.schemas.teacher import (
    TeacherAssignedClassOut,
    TeacherClassesListOut,
    TeacherDashboardOut,
    TeacherForgotPasswordRequest,
    TeacherForgotPasswordResponse,
    TeacherLoginRequest,
    TeacherLoginResponse,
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
        must_change_password=False,
        last_login_at=teacher.last_login_at,
        created_at=teacher.created_at,
    )


def _load_assigned_classes(db: Session, teacher: TeacherAccount) -> list[TeacherAssignedClassOut]:
    from app.api.v1.admin_scheduling import serialize_scheduled_class

    # Only published (is_published == True) and non-draft classes appear in the Teacher Portal
    rows = db.execute(
        select(AcademyClass)
        .join(
            TeacherClassAssignment,
            TeacherClassAssignment.academy_class_id == AcademyClass.id,
        )
        .where(
            TeacherClassAssignment.teacher_id == teacher.id,
            AcademyClass.is_published.is_(True),
            AcademyClass.status != "draft",
        )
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

    batch_ids = [c.batch_id for c in rows if getattr(c, "batch_id", None)]
    batch_counts = (
        dict(
            db.execute(
                select(
                    BatchStudentMembership.batch_id,
                    func.count(BatchStudentMembership.id),
                )
                .where(
                    BatchStudentMembership.batch_id.in_(batch_ids),
                    BatchStudentMembership.is_active.is_(True),
                )
                .group_by(BatchStudentMembership.batch_id)
            ).all()
        )
        if batch_ids
        else {}
    )

    out: list[TeacherAssignedClassOut] = []
    quiz_rows = list(
        db.execute(
            select(AcademyAssignment)
            .where(
                AcademyAssignment.kind == "quiz",
                AcademyAssignment.academy_class_id.in_(class_ids),
            )
            .order_by(AcademyAssignment.created_at.desc(), AcademyAssignment.id.desc())
        )
        .scalars()
        .all()
    )
    quiz_stats: dict[int, dict[str, Any]] = {}
    for qz in quiz_rows:
        cid_val = int(qz.academy_class_id or 0)
        if not cid_val:
            continue
        st_entry = quiz_stats.setdefault(
            cid_val, {"total": 0, "ready": 0, "draft": 0, "latest_id": qz.id}
        )
        st_entry["total"] += 1
        if bool(qz.is_published) and (qz.status or "").lower() == "published":
            st_entry["ready"] += 1
        else:
            st_entry["draft"] += 1

    for c in rows:
        item = serialize_scheduled_class(
            c,
            teacher=teacher,
            student_count=(
                int(batch_counts.get(c.batch_id, 0))
                if getattr(c, "batch_id", None)
                else int(ent_counts.get(c.id, 0))
            ),
        )
        q_st = quiz_stats.get(c.id)
        if q_st:
            item.quiz_count = q_st["total"]
            item.ready_quiz_count = q_st["ready"]
            item.draft_quiz_count = q_st["draft"]
            item.latest_quiz_id = q_st["latest_id"]
            item.quiz_status_label = "Ready" if q_st["ready"] > 0 else "Draft"
        out.append(item)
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
        message="Please contact your administrator to reset your password.",
        tamil_message="உங்கள் கடவுச்சொல்லை மீட்டமைக்க உங்கள் நிர்வாகியைத் தொடர்பு கொள்ளவும்.",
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

    all_assigned = _load_assigned_classes(db, teacher)

    todays_classes: list[TeacherAssignedClassOut] = []
    upcoming_classes: list[TeacherAssignedClassOut] = []
    completed_classes: list[TeacherAssignedClassOut] = []
    cancelled_classes: list[TeacherAssignedClassOut] = []

    for item in all_assigned:
        st = (item.status or "").lower()
        if st in {"ended", "completed"}:
            completed_classes.append(item)
            continue
        if st == "cancelled":
            cancelled_classes.append(item)
            continue
        if st == "archived":
            continue
        if item.is_today:
            todays_classes.append(item)
        elif item.display_status == "Upcoming":
            upcoming_classes.append(item)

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

    teacher_batch_ids = list(
        db.execute(
            select(CourseBatch.id).where(CourseBatch.teacher_id == teacher.id)
        ).scalars().all()
    )
    for c in all_assigned:
        if getattr(c, "batch_id", None) and c.batch_id not in teacher_batch_ids:
            teacher_batch_ids.append(int(c.batch_id))
    if teacher_batch_ids:
        batch_sids = db.execute(
            select(BatchStudentMembership.student_id)
            .where(
                BatchStudentMembership.batch_id.in_(teacher_batch_ids),
                BatchStudentMembership.is_active.is_(True),
            )
            .distinct()
        ).scalars().all()
        unique_student_ids.update(int(s) for s in batch_sids)

    return TeacherDashboardOut(
        teacher=_teacher_to_profile(teacher),
        stats=TeacherStatsOut(
            total_assigned_classes=len(all_assigned),
            todays_classes_count=len(todays_classes),
            upcoming_classes_count=len(upcoming_classes),
            completed_classes_count=len(completed_classes),
            cancelled_classes_count=len(cancelled_classes),
            assigned_classes_count=len(all_assigned) - len(completed_classes) - len(cancelled_classes),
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
    class_level: int | None = Query(default=None, ge=1, le=12),
    subject: str = Query(default="all"),
    status_filter: str = Query(default="all", alias="status"),
    search: str = Query(default="", max_length=120),
    teacher_claims: dict[str, Any] = Depends(require_teacher),
    db: Session = Depends(get_db),
) -> TeacherClassesListOut:
    teacher = db.get(TeacherAccount, int(teacher_claims["teacher_id"]))
    if teacher is None or not teacher.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Teacher account not found.")

    all_assigned = _load_assigned_classes(db, teacher)
    clean_subj = subject.strip().lower()
    clean_stat = status_filter.strip().lower()
    clean_search = " ".join(search.strip().lower().split())

    assigned: list[TeacherAssignedClassOut] = []
    completed: list[TeacherAssignedClassOut] = []
    for item in all_assigned:
        st = (item.status or "").lower()
        if st == "archived":
            continue
        if class_level is not None and item.class_level != class_level:
            continue
        if clean_subj and clean_subj != "all" and item.subject.lower() != clean_subj:
            continue
        if clean_stat and clean_stat != "all":
            if clean_stat == "today" and not item.is_today:
                continue
            elif clean_stat == "upcoming" and item.display_status != "Upcoming":
                continue
            elif clean_stat == "ready_to_start" and item.display_status != "Ready to Start":
                continue
            elif clean_stat in {"scheduled", "completed", "cancelled"} and st != clean_stat:
                continue
        if clean_search:
            hay = f"{item.title} {item.subject} {item.chapter} {item.topic} {item.board} {item.class_label}".lower()
            if clean_search not in hay:
                continue
        if st in {"ended", "completed"}:
            completed.append(item)
        else:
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
