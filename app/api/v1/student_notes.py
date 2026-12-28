from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.rate_limit import enforce_rate_limit
from app.core.security import (
    create_student_access_token,
    require_student,
    revoke_token,
    verify_password_hash,
)
from app.db.session import get_db
from app.models.rewards import StudentShopItem
from app.models.student import Student
from app.models.study import AIStudyNote, Chapter, DirectStudyPdf, StudyMaterial, Subject
from app.services.module_rounds_service import ensure_dino_accessories_seeded
from app.schemas.student import (
    StudentProfileCompleteRequest,
    StudentProfileUpdateRequest,
    StudentSessionProfile,
    extract_indian_mobile_10,
    phone_lookup_candidates,
)
from app.schemas.study import (
    DiagramSpec,
    DirectPdfViewerInfoOut,
    ExamQAItem,
    FormulaItem,
    MindMapSpec,
    StudentAccessRequest,
    StudentAccessResponse,
    StudentChapterRef,
    StudentMaterialRef,
    StudentNotesFeedResponse,
    StudentPdfViewerInfoOut,
    StudentPublishedNoteOut,
    StudentSubjectRef,
)
from app.services.blob_storage import (
    load_direct_pdf_blob_bytes,
    load_material_blob_bytes,
    save_material_blob,
)
from app.services.games_service import sync_student_rewards_and_progress

router = APIRouter(prefix="/student", tags=["student-notes"])


@router.post(
    "/access",
    response_model=StudentAccessResponse,
    summary="Verify registered student email/mobile + password and issue session token",
    dependencies=[Depends(enforce_rate_limit("student_access"))],
)
def student_access(
    payload: StudentAccessRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> StudentAccessResponse:
    query = select(Student)
    if payload.email:
        query = query.where(Student.email == payload.email)
    elif payload.phone_number:
        candidates = phone_lookup_candidates(payload.phone_number)
        query = query.where(
            Student.phone_number.in_(candidates or [payload.phone_number])
        )
    if payload.class_level is not None:
        query = query.where(Student.class_level == payload.class_level)

    student = db.execute(query).scalar_one_or_none()
    secret = payload.password if payload.password is not None else payload.passcode
    if (
        student is None
        or not student.pin_hash
        or not secret
        or not verify_password_hash(secret, student.pin_hash)
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email address or password.",
        )

    if (student.account_status or "active") != "active":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account is currently inactive. Please contact your administrator.",
        )

    student.last_login_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(student)

    expires_minutes = 30 * 24 * 60 if payload.remember_me else None
    token, expires_in = create_student_access_token(
        student_id=student.id,
        class_level=student.class_level,
        full_name=student.full_name,
        settings=settings,
        expires_minutes=expires_minutes,
    )
    return StudentAccessResponse(
        access_token=token,
        expires_in=expires_in,
        student_id=student.id,
        student_name=student.full_name,
        email=student.email,
        phone_number=student.phone_number,
        class_level=student.class_level,
        class_label=f"Class {student.class_level}",
        location=student.location or "",
        account_status=student.account_status,
        last_login_at=student.last_login_at,
    )


@router.post(
    "/refresh",
    response_model=StudentAccessResponse,
    summary="Silently renew an active student session token without requiring re-login",
)
def student_refresh_session(
    remember_me: bool | None = Query(default=None),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    student: dict[str, Any] = Depends(require_student),
) -> StudentAccessResponse:
    student_id = int(student["student_id"])
    row = db.execute(select(Student).where(Student.id == student_id)).scalar_one_or_none()
    if row is None or (row.account_status or "active") != "active":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Student account is unavailable or inactive.",
        )

    keep_long = remember_me
    if keep_long is None:
        exp = int(student.get("exp") or 0)
        iat = int(student.get("iat") or 0)
        keep_long = (exp - iat) >= 7 * 24 * 3600

    expires_minutes = 30 * 24 * 60 if keep_long else None
    token, expires_in = create_student_access_token(
        student_id=row.id,
        class_level=row.class_level,
        full_name=row.full_name,
        settings=settings,
        expires_minutes=expires_minutes,
    )
    return StudentAccessResponse(
        access_token=token,
        expires_in=expires_in,
        student_id=row.id,
        student_name=row.full_name,
        email=row.email,
        phone_number=row.phone_number,
        class_level=row.class_level,
        class_label=f"Class {row.class_level}",
        location=row.location or "",
        account_status=row.account_status,
        last_login_at=row.last_login_at,
    )


def _equipped_accessories_for_student(db: Session, student_id: int) -> list[dict[str, Any]]:
    accessories = ensure_dino_accessories_seeded(db)
    acc_map = {a.code: a for a in accessories}
    owned_equipped = db.execute(
        select(StudentShopItem).where(
            StudentShopItem.student_id == student_id,
            StudentShopItem.is_equipped.is_(True),
        )
    ).scalars().all()
    return [
        {
            "code": s.item_code,
            "title": acc_map[s.item_code].title,
            "category": acc_map[s.item_code].category,
            "icon_emoji": acc_map[s.item_code].icon_emoji,
            "visual_key": acc_map[s.item_code].visual_key,
            "color_hex": acc_map[s.item_code].color_hex,
            "image_url": acc_map[s.item_code].image_url,
            "fit_config": dict(acc_map[s.item_code].fit_config or {}),
        }
        for s in owned_equipped
        if s.item_code in acc_map
    ]


@router.get(
    "/me",
    response_model=StudentSessionProfile,
    summary="Retrieve the logged-in student's current profile, class, and live progress from PostgreSQL",
)
def get_current_student_profile(
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
) -> StudentSessionProfile:
    student_id = int(student["student_id"])
    row = db.execute(select(Student).where(Student.id == student_id)).scalar_one_or_none()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Student account no longer exists. Please sign in again.",
        )
    summary, _, _ = sync_student_rewards_and_progress(db, row.id, row.class_level)
    equipped = _equipped_accessories_for_student(db, row.id)
    db.commit()
    return StudentSessionProfile(
        id=row.id,
        full_name=row.full_name,
        email=row.email,
        phone_number=row.phone_number,
        class_level=row.class_level,
        class_label=f"Class {row.class_level}",
        location=row.location or "",
        account_status=row.account_status,
        created_at=row.created_at,
        last_login_at=row.last_login_at,
        total_xp=summary.total_xp,
        coins_balance=summary.coins_balance,
        streak_days=summary.streak_days,
        lessons_completed=summary.lessons_completed,
        lessons_total=summary.lessons_total,
        practice_completed=summary.practice_completed,
        practice_target=summary.practice_target,
        level=summary.level,
        level_title=summary.level_title,
        unlocked_badges_count=summary.unlocked_badges_count,
        total_badges_count=summary.total_badges_count,
        equipped_accessories=equipped,
    )


@router.patch(
    "/profile",
    response_model=StudentSessionProfile,
    summary="Update permitted student profile details (full name, email, Indian mobile number)",
)
def update_student_profile(
    payload: StudentProfileUpdateRequest,
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
) -> StudentSessionProfile:
    student_id = int(student["student_id"])
    row = db.execute(select(Student).where(Student.id == student_id)).scalar_one_or_none()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Student account no longer exists.",
        )

    existing_email = (row.email or "").strip().lower()
    email_changed = payload.email != existing_email

    new_ten = extract_indian_mobile_10(payload.phone_number)
    try:
        old_ten = extract_indian_mobile_10(row.phone_number)
        phone_changed = new_ten != old_ten
    except ValueError:
        phone_changed = True

    if email_changed or phone_changed:
        secret = (payload.current_password or "").strip()
        if not secret or not row.pin_hash or not verify_password_hash(secret, row.pin_hash):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Please enter your correct current password to change email or mobile number.",
            )

    if email_changed:
        email_conflict = db.execute(
            select(Student.id).where(Student.email == payload.email, Student.id != row.id)
        ).scalar_one_or_none()
        if email_conflict is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This email address is already linked to another student account.",
            )

    candidates = phone_lookup_candidates(payload.phone_number)
    phone_conflict = db.execute(
        select(Student.id).where(
            Student.phone_number.in_(candidates or [payload.phone_number]),
            Student.id != row.id,
        )
    ).scalar_one_or_none()
    if phone_conflict is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This mobile number is already registered.",
        )

    row.full_name = payload.full_name
    row.email = payload.email
    row.phone_number = payload.phone_number
    summary, _, _ = sync_student_rewards_and_progress(db, row.id, row.class_level)
    equipped = _equipped_accessories_for_student(db, row.id)
    db.commit()
    db.refresh(row)
    return StudentSessionProfile(
        id=row.id,
        full_name=row.full_name,
        email=row.email,
        phone_number=row.phone_number,
        class_level=row.class_level,
        class_label=f"Class {row.class_level}",
        location=row.location or "",
        account_status=row.account_status,
        created_at=row.created_at,
        last_login_at=row.last_login_at,
        total_xp=summary.total_xp,
        coins_balance=summary.coins_balance,
        streak_days=summary.streak_days,
        lessons_completed=summary.lessons_completed,
        lessons_total=summary.lessons_total,
        practice_completed=summary.practice_completed,
        practice_target=summary.practice_target,
        level=summary.level,
        level_title=summary.level_title,
        unlocked_badges_count=summary.unlocked_badges_count,
        total_badges_count=summary.total_badges_count,
        equipped_accessories=equipped,
    )


@router.post(
    "/profile/complete",
    response_model=StudentSessionProfile,
    summary="Safely complete missing email or location details for an authenticated student",
)
def complete_student_profile(
    payload: StudentProfileCompleteRequest,
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
) -> StudentSessionProfile:
    student_id = int(student["student_id"])
    row = db.execute(select(Student).where(Student.id == student_id)).scalar_one_or_none()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Student account no longer exists.",
        )
    conflict = db.execute(
        select(Student.id).where(Student.email == payload.email, Student.id != row.id)
    ).scalar_one_or_none()
    if conflict is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This email address is already linked to another student account.",
        )
    row.email = payload.email
    if payload.location is not None:
        row.location = payload.location.strip()
    summary, _, _ = sync_student_rewards_and_progress(db, row.id, row.class_level)
    equipped = _equipped_accessories_for_student(db, row.id)
    db.commit()
    db.refresh(row)
    return StudentSessionProfile(
        id=row.id,
        full_name=row.full_name,
        email=row.email,
        phone_number=row.phone_number,
        class_level=row.class_level,
        class_label=f"Class {row.class_level}",
        location=row.location or "",
        account_status=row.account_status,
        created_at=row.created_at,
        last_login_at=row.last_login_at,
        total_xp=summary.total_xp,
        coins_balance=summary.coins_balance,
        streak_days=summary.streak_days,
        lessons_completed=summary.lessons_completed,
        lessons_total=summary.lessons_total,
        practice_completed=summary.practice_completed,
        practice_target=summary.practice_target,
        level=summary.level,
        level_title=summary.level_title,
        unlocked_badges_count=summary.unlocked_badges_count,
        total_badges_count=summary.total_badges_count,
        equipped_accessories=equipped,
    )


@router.patch(
    "/profile",
    response_model=StudentSessionProfile,
    summary="Update permitted student profile details (full name, email, Indian mobile number)",
)
def update_student_profile(
    payload: StudentProfileUpdateRequest,
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
) -> StudentSessionProfile:
    student_id = int(student["student_id"])
    row = db.execute(select(Student).where(Student.id == student_id)).scalar_one_or_none()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Student account no longer exists.",
        )

    existing_email = (row.email or "").strip().lower()
    email_changed = payload.email != existing_email

    new_ten = extract_indian_mobile_10(payload.phone_number)
    try:
        old_ten = extract_indian_mobile_10(row.phone_number)
        phone_changed = new_ten != old_ten
    except ValueError:
        phone_changed = True

    if email_changed or phone_changed:
        secret = (payload.current_password or "").strip()
        if not secret or not row.pin_hash or not verify_password_hash(secret, row.pin_hash):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Please enter your correct current password to change email or mobile number.",
            )

    if email_changed:
        email_conflict = db.execute(
            select(Student.id).where(Student.email == payload.email, Student.id != row.id)
        ).scalar_one_or_none()
        if email_conflict is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This email address is already linked to another student account.",
            )

    candidates = phone_lookup_candidates(payload.phone_number)
    phone_conflict = db.execute(
        select(Student.id).where(
            Student.phone_number.in_(candidates or [payload.phone_number]),
            Student.id != row.id,
        )
    ).scalar_one_or_none()
    if phone_conflict is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This mobile number is already registered.",
        )

    row.full_name = payload.full_name
    row.email = payload.email
    row.phone_number = payload.phone_number
    summary, _, _ = sync_student_rewards_and_progress(db, row.id, row.class_level)
    equipped = _equipped_accessories_for_student(db, row.id)
    db.commit()
    db.refresh(row)
    return StudentSessionProfile(
        id=row.id,
        full_name=row.full_name,
        email=row.email,
        phone_number=row.phone_number,
        class_level=row.class_level,
        class_label=f"Class {row.class_level}",
        location=row.location or "",
        account_status=row.account_status,
        created_at=row.created_at,
        last_login_at=row.last_login_at,
        total_xp=summary.total_xp,
        coins_balance=summary.coins_balance,
        streak_days=summary.streak_days,
        lessons_completed=summary.lessons_completed,
        lessons_total=summary.lessons_total,
        practice_completed=summary.practice_completed,
        practice_target=summary.practice_target,
        level=summary.level,
        level_title=summary.level_title,
        unlocked_badges_count=summary.unlocked_badges_count,
        total_badges_count=summary.total_badges_count,
        equipped_accessories=equipped,
    )


@router.post(
    "/logout",
    summary="Revoke the active student session token",
)
def student_logout(
    student: dict[str, Any] = Depends(require_student),
) -> dict[str, str]:
    revoke_token(student.get("jti"))
    return {"status": "logged_out"}


def _note_matches_search(
    note: AIStudyNote,
    subject_name: str,
    chapter_title: str,
    query: str,
) -> bool:
    needle = query.strip().lower()
    if not needle:
        return True
    haystack_parts = [
        note.title or "",
        note.summary or "",
        subject_name or "",
        chapter_title or "",
        " ".join(str(k) for k in (note.keywords or [])),
        " ".join(str(d) for d in (note.definitions or [])),
        " ".join(str(e) for e in (note.examples or [])),
    ]
    return any(needle in part.lower() for part in haystack_parts if part)


def _load_published_material_bundle(
    db: Session,
    student_class: int,
    material_id: int,
) -> tuple[StudyMaterial, Subject, Chapter, list[AIStudyNote]]:
    """Verify same-class student ownership and published-notes availability."""
    row = db.execute(
        select(StudyMaterial, Subject, Chapter)
        .join(Subject, StudyMaterial.subject_id == Subject.id)
        .join(Chapter, StudyMaterial.chapter_id == Chapter.id)
        .where(StudyMaterial.id == material_id)
    ).first()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Study material not found.",
        )

    material, subject, chapter = row
    if material.class_level != student_class:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Access denied: you can only view published notes for Class {student_class}.",
        )

    notes = list(
        db.execute(
            select(AIStudyNote)
            .where(
                AIStudyNote.material_id == material_id,
                AIStudyNote.class_level == student_class,
                AIStudyNote.is_published.is_(True),
                AIStudyNote.approval_status != "rejected",
            )
            .order_by(AIStudyNote.note_order.asc())
        )
        .scalars()
        .all()
    )
    if not notes:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No published notes are available for this chapter yet.",
        )
    return material, subject, chapter, notes


@router.get(
    "/notes",
    response_model=StudentNotesFeedResponse,
    summary="Read-only published AI study notes for the authenticated student's class",
)
def get_student_published_notes(
    class_level: int | None = Query(default=None, ge=1, le=12),
    education_board: str | None = Query(default=None, max_length=64),
    subject_id: int | None = Query(default=None, ge=1),
    chapter_id: int | None = Query(default=None, ge=1),
    section_type: str | None = Query(default=None, max_length=40),
    search: str | None = Query(default=None, max_length=120),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    student: dict[str, Any] = Depends(require_student),
) -> StudentNotesFeedResponse:
    student_class = int(student["class_level"])
    if class_level is not None and class_level != student_class:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Access denied: you can only view published notes for Class {student_class}.",
        )

    # Always filter strictly by authenticated student's class_level and published status
    base_stmt = (
        select(AIStudyNote, Subject, Chapter)
        .join(Subject, AIStudyNote.subject_id == Subject.id)
        .join(Chapter, AIStudyNote.chapter_id == Chapter.id)
        .where(
            AIStudyNote.class_level == student_class,
            AIStudyNote.is_published.is_(True),
            AIStudyNote.approval_status != "rejected",
        )
    )

    all_published_rows = db.execute(
        base_stmt.order_by(Subject.name.asc(), Chapter.chapter_number.asc(), AIStudyNote.note_order.asc())
    ).all()

    direct_pdf_stmt = (
        select(DirectStudyPdf, Subject, Chapter)
        .join(Subject, DirectStudyPdf.subject_id == Subject.id)
        .join(Chapter, DirectStudyPdf.chapter_id == Chapter.id)
        .where(
            DirectStudyPdf.class_level == student_class,
            DirectStudyPdf.is_published.is_(True),
        )
    )
    if education_board and education_board.strip():
        direct_pdf_stmt = direct_pdf_stmt.where(
            DirectStudyPdf.education_board == education_board.strip()
        )
    direct_pdf_rows = db.execute(
        direct_pdf_stmt.order_by(
            Subject.name.asc(),
            Chapter.chapter_number.asc(),
            DirectStudyPdf.published_at.desc(),
            DirectStudyPdf.created_at.desc(),
        )
    ).all()

    subjects_map: dict[int, tuple[str, str, dict[int, StudentChapterRef]]] = {}
    for _, subj, chap in all_published_rows:
        if subj.id not in subjects_map:
            subjects_map[subj.id] = (subj.name, subj.education_board, {})
        subjects_map[subj.id][2][chap.id] = StudentChapterRef(
            id=chap.id,
            chapter_number=chap.chapter_number,
            title=chap.title,
        )
    for _, subj, chap in direct_pdf_rows:
        if subj.id not in subjects_map:
            subjects_map[subj.id] = (subj.name, subj.education_board, {})
        if chap.id not in subjects_map[subj.id][2]:
            subjects_map[subj.id][2][chap.id] = StudentChapterRef(
                id=chap.id,
                chapter_number=chap.chapter_number,
                title=chap.title,
            )

    subjects = [
        StudentSubjectRef(
            id=sid,
            name=sname,
            education_board=board,
            chapters=sorted(chaps.values(), key=lambda c: c.chapter_number),
        )
        for sid, (sname, board, chaps) in sorted(subjects_map.items(), key=lambda item: item[1][0])
    ]

    normalized_section = (section_type or "").strip().lower()
    normalized_search = (search or "").strip()

    filtered_notes = [
        StudentPublishedNoteOut(
            id=note.id,
            material_id=note.material_id,
            class_level=note.class_level,
            subject_id=note.subject_id,
            subject_name=subj.name,
            education_board=subj.education_board,
            chapter_id=note.chapter_id,
            chapter_number=chap.chapter_number,
            chapter_title=chap.title,
            note_order=note.note_order,
            title=note.title,
            summary=note.summary,
            keywords=list(note.keywords or []),
            definitions=list(note.definitions or []),
            examples=list(note.examples or []),
            color_theme=note.color_theme,  # type: ignore[arg-type]
            section_type=note.section_type,  # type: ignore[arg-type]
            language=note.language,  # type: ignore[arg-type]
            source_pages=[int(p) for p in (note.source_pages or [])],
            formulas=[FormulaItem.model_validate(f) for f in (note.formulas or [])],
            exam_qas=[ExamQAItem.model_validate(q) for q in (note.exam_qas or [])],
            mind_map=MindMapSpec.model_validate(note.mind_map) if note.mind_map else None,
            diagram_spec=DiagramSpec.model_validate(note.diagram_spec) if note.diagram_spec else None,
            ai_provider=note.ai_provider,
            published_at=note.published_at,
        )
        for note, subj, chap in all_published_rows
        if (subject_id is None or note.subject_id == subject_id)
        and (chapter_id is None or note.chapter_id == chapter_id)
        and (not normalized_section or (note.section_type or "").lower() == normalized_section)
        and (
            not normalized_search
            or _note_matches_search(note, subj.name, chap.title, normalized_search)
        )
    ]

    notes_by_material: dict[int, tuple[Subject, Chapter, list[AIStudyNote]]] = {}
    for note, subj, chap in all_published_rows:
        if note.material_id not in notes_by_material:
            notes_by_material[note.material_id] = (subj, chap, [])
        notes_by_material[note.material_id][2].append(note)

    published_material_ids = sorted(notes_by_material.keys())
    material_refs: list[StudentMaterialRef] = []
    if published_material_ids:
        mat_rows = (
            db.execute(
                select(StudyMaterial)
                .where(
                    StudyMaterial.id.in_(published_material_ids),
                    StudyMaterial.class_level == student_class,
                )
                .order_by(StudyMaterial.created_at.desc())
            )
            .scalars()
            .all()
        )
        for m in mat_rows:
            subj_ref, chap_ref, mat_notes = notes_by_material[m.id]
            smart_pages = int(m.published_page_count or 0)
            if smart_pages <= 0 or not m.published_pdf_filename:
                generated_pdf_bytes = render_handwritten_notebook_pdf(
                    material=m,
                    subject=subj_ref,
                    chapter=chap_ref,
                    notes=mat_notes,
                )
                with fitz.open(stream=generated_pdf_bytes, filetype="pdf") as gen_doc:
                    smart_pages = max(1, gen_doc.page_count)
            material_refs.append(
                StudentMaterialRef(
                    id=m.id,
                    title=m.title,
                    subject_id=m.subject_id,
                    chapter_id=m.chapter_id,
                    education_board=m.education_board,
                    language=m.language,  # type: ignore[arg-type]
                    material_type="ai_smart_notes",
                    smart_notes_page_count=smart_pages,
                    published_notes_count=len(mat_notes),
                    published_version=max(1, int(m.published_version or 1)),
                    published_at=m.published_at,
                )
            )

    for dp, _subj_ref, _chap_ref in direct_pdf_rows:
        material_refs.append(
            StudentMaterialRef(
                id=dp.id,
                title=dp.title,
                subject_id=dp.subject_id,
                chapter_id=dp.chapter_id,
                education_board=dp.education_board,
                language=dp.language,  # type: ignore[arg-type]
                material_type="direct_pdf",
                description=dp.description,
                smart_notes_page_count=max(1, int(dp.page_count or 1)),
                published_notes_count=0,
                published_version=1,
                published_at=dp.published_at,
            )
        )

    return StudentNotesFeedResponse(
        student_name=str(student.get("name", "Student")),
        class_level=student_class,
        class_label=f"Class {student_class}",
        is_senior_hub=(10 <= student_class <= 12),
        subjects=subjects,
        materials=material_refs,
        notes=filtered_notes,
    )


def _resolve_published_smart_notes_pdf(
    db: Session,
    material: StudyMaterial,
    subject: Subject,
    chapter: Chapter,
    notes: list[AIStudyNote],
    settings: Settings,
) -> bytes:
    """Return frozen published Smart Notes PDF bytes from cache/DB; render & persist once for legacy rows."""
    pub_dir = Path(settings.PUBLISHED_PDF_DIR)
    cached = load_material_blob_bytes(
        db,
        material_id=material.id,
        blob_kind="published_pdf",
        filename=material.published_pdf_filename,
        local_dir=pub_dir,
    )
    if cached:
        return cached

    from app.services.pdf_exporter import render_handwritten_notebook_pdf

    rendered = render_handwritten_notebook_pdf(
        material=material,
        subject=subject,
        chapter=chapter,
        notes=notes,
    )
    fallback_name = (
        material.published_pdf_filename
        or f"mat_{material.id}_pub_v{material.published_version or 1}.pdf"
    )
    try:
        save_material_blob(
            db,
            material_id=material.id,
            blob_kind="published_pdf",
            filename=fallback_name,
            file_bytes=rendered,
            local_dir=pub_dir,
        )
        if not material.published_pdf_filename:
            material.published_pdf_filename = fallback_name
        db.commit()
    except Exception:
        db.rollback()
        try:
            pub_dir.mkdir(parents=True, exist_ok=True)
            (pub_dir / fallback_name).write_bytes(rendered)
        except OSError:
            pass
    return rendered


@router.get(
    "/notes/material/{material_id}/viewer-info",
    response_model=StudentPdfViewerInfoOut,
    summary="Metadata & page count for integrated read-only student Smart Notes PDF viewer",
)
def get_student_pdf_viewer_info(
    material_id: int,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    student: dict[str, Any] = Depends(require_student),
) -> StudentPdfViewerInfoOut:
    student_class = int(student["class_level"])
    material, subject, chapter, notes = _load_published_material_bundle(
        db, student_class, material_id
    )
    pdf_bytes = _resolve_published_smart_notes_pdf(
        db, material, subject, chapter, notes, settings
    )
    import pymupdf as fitz

    with fitz.open(stream=pdf_bytes, filetype="pdf") as doc:
        page_count = doc.page_count

    return StudentPdfViewerInfoOut(
        material_id=material.id,
        title=material.title,
        class_level=material.class_level,
        subject_name=subject.name,
        chapter_number=chapter.chapter_number,
        chapter_title=chapter.title,
        page_count=page_count,
        has_original_pdf=False,
        original_page_count=0,
    )


@router.get(
    "/notes/material/{material_id}/viewer-page/{page_number}",
    summary="Render a single page of published Smart Notes PDF as a read-only PNG",
)
def render_student_viewer_page(
    material_id: int,
    page_number: int,
    kind: str = Query(default="handwritten", pattern="^(handwritten|original)$"),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    student: dict[str, Any] = Depends(require_student),
) -> Response:
    if kind == "original":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Original uploaded PDFs are strictly private to administrators.",
        )

    student_class = int(student["class_level"])
    material, subject, chapter, notes = _load_published_material_bundle(
        db, student_class, material_id
    )
    source_bytes = _resolve_published_smart_notes_pdf(
        db, material, subject, chapter, notes, settings
    )
    import pymupdf as fitz

    with fitz.open(stream=source_bytes, filetype="pdf") as doc:
        if page_number < 1 or page_number > doc.page_count:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Page {page_number} is out of range (1–{doc.page_count}).",
            )
        pixmap = doc[page_number - 1].get_pixmap(dpi=150, alpha=False)
        png_bytes = pixmap.tobytes("png")

    return Response(
        content=png_bytes,
        media_type="image/png",
        headers={
            "Cache-Control": "no-store, private",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get(
    "/notes/material/{material_id}/pdf",
    summary="Stream approved published handwritten PDF notes for student's own class",
)
def download_student_handwritten_pdf(
    material_id: int,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    student: dict[str, Any] = Depends(require_student),
) -> Response:
    student_class = int(student["class_level"])
    material, subject, chapter, notes = _load_published_material_bundle(
        db, student_class, material_id
    )
    pdf_bytes = _resolve_published_smart_notes_pdf(
        db, material, subject, chapter, notes, settings
    )
    safe_name = f"DinoSpeak_Class{student_class}_Ch{chapter.chapter_number}_HandwrittenNotes.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'inline; filename="{safe_name}"',
            "Cache-Control": "no-store, private",
        },
    )


def _load_published_direct_pdf_bundle(
    db: Session,
    student_class: int,
    direct_pdf_id: int,
    settings: Settings,
) -> tuple[DirectStudyPdf, Subject, Chapter, bytes]:
    pair = db.execute(
        select(DirectStudyPdf, Subject, Chapter)
        .join(Subject, DirectStudyPdf.subject_id == Subject.id)
        .join(Chapter, DirectStudyPdf.chapter_id == Chapter.id)
        .where(DirectStudyPdf.id == direct_pdf_id)
    ).first()
    if pair is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Direct PDF study material not found.",
        )

    dp, subject, chapter = pair
    if int(dp.class_level) != int(student_class):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Access denied: you can only view study materials for Class {student_class}.",
        )
    if not dp.is_published:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="This study PDF is not published yet.",
        )

    pdf_bytes = load_direct_pdf_blob_bytes(
        db,
        direct_pdf_id=dp.id,
        filename=dp.stored_filename,
        local_dir=Path(settings.DIRECT_PDF_DIR),
    )
    if pdf_bytes is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Published Direct PDF file is unavailable.",
        )
    return dp, subject, chapter, pdf_bytes


@router.get(
    "/notes/direct-pdf/{direct_pdf_id}/viewer-info",
    response_model=DirectPdfViewerInfoOut,
    summary="Metadata & page count for integrated read-only student Direct PDF viewer",
)
def get_student_direct_pdf_viewer_info(
    direct_pdf_id: int,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    student: dict[str, Any] = Depends(require_student),
) -> DirectPdfViewerInfoOut:
    student_class = int(student["class_level"])
    dp, subject, chapter, pdf_bytes = _load_published_direct_pdf_bundle(
        db, student_class, direct_pdf_id, settings
    )
    import pymupdf as fitz

    with fitz.open(stream=pdf_bytes, filetype="pdf") as doc:
        page_count = doc.page_count

    return DirectPdfViewerInfoOut(
        direct_pdf_id=dp.id,
        title=dp.title,
        class_level=dp.class_level,
        education_board=dp.education_board,
        subject_name=subject.name,
        chapter_number=chapter.chapter_number,
        chapter_title=chapter.title,
        language=dp.language,  # type: ignore[arg-type]
        description=dp.description,
        original_filename=dp.original_filename,
        page_count=page_count,
        published_at=dp.published_at,
    )


@router.get(
    "/notes/direct-pdf/{direct_pdf_id}/viewer-page/{page_number}",
    summary="Render a single page of a published Direct PDF as a read-only PNG",
)
def render_student_direct_pdf_page(
    direct_pdf_id: int,
    page_number: int,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    student: dict[str, Any] = Depends(require_student),
) -> Response:
    student_class = int(student["class_level"])
    _, _, _, source_bytes = _load_published_direct_pdf_bundle(
        db, student_class, direct_pdf_id, settings
    )
    import pymupdf as fitz

    with fitz.open(stream=source_bytes, filetype="pdf") as doc:
        if page_number < 1 or page_number > doc.page_count:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Page {page_number} is out of range (1–{doc.page_count}).",
            )
        pixmap = doc[page_number - 1].get_pixmap(dpi=150, alpha=False)
        png_bytes = pixmap.tobytes("png")

    return Response(
        content=png_bytes,
        media_type="image/png",
        headers={
            "Cache-Control": "no-store, private",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get(
    "/tts",
    summary="Synthesize natural English or Tamil speech MP3 for student learning modules",
)
async def synthesize_student_speech(
    text: str = Query(..., min_length=1, max_length=1500),
    lang: str = Query(default="en", max_length=12),
    speed: str = Query(default="normal", max_length=12),
    student: dict[str, Any] = Depends(require_student),
) -> Response:
    from app.services.tts_service import synthesize_tts_mp3_async

    try:
        mp3_bytes = await synthesize_tts_mp3_async(text, lang=lang, speed=speed)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Natural speech service is temporarily unavailable.",
        ) from exc

    return Response(
        content=mp3_bytes,
        media_type="audio/mpeg",
        headers={
            "Cache-Control": "public, max-age=86400",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get(
    "/notes/material/{material_id}/original-pdf",
    summary="Strictly blocked: original uploaded textbook PDFs are admin-only",
)
def download_student_original_pdf(
    material_id: int,
    student: dict[str, Any] = Depends(require_student),
) -> Response:
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Original uploaded PDFs are strictly private to administrators.",
    )
