"""Step 6 Academy APIs: Teacher Quizzes/Homework, Live Quiz Engine, Attendance Tracking, Recorded Review, Admin Reports & Student Results."""

import csv
from datetime import datetime, timedelta, timezone
import io
import os
from pathlib import Path
from typing import Any
import uuid
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.security import require_admin, require_student, require_teacher
from app.db.session import get_db
from app.models.academy import (
    AcademyAssignment,
    AcademyClass,
    AcademyLiveAttendance,
    AcademyLiveParticipant,
    AcademyLiveQuiz,
    AcademyLiveQuizResponse,
    AcademyLiveSession,
    AcademyMediaBlob,
    AcademySubmission,
    AcademyXpTransaction,
)
from app.models.courses import BatchStudentMembership, Course, CourseBatch, CourseRegistration
from app.models.student import Student
from app.models.teacher import AcademyClassHistory, TeacherAccount, TeacherClassAssignment
from app.schemas.academy import AdminGradeSubmissionRequest
from app.schemas.step6_academy import (
    AdminRecordingReviewRequest,
    AttendancePolicyOut,
    AttendancePolicyUpdateRequest,
    AttendanceRecordOut,
    LiveQuizActionRequest,
    LiveQuizLaunchRequest,
    LiveQuizStateOut,
    LiveQuizSubmitAnswerRequest,
    RecordingClassOut,
    StudentCompletionResultOut,
    TeacherAssignmentOut,
    TeacherAssignmentUpsertRequest,
    TeacherAttendanceSummaryOut,
    TeacherRecordingSaveRequest,
)
from app.services.academy_service import ACADEMY_THUMBS_DIR, ACADEMY_VIDEOS_DIR
from app.services.courses_service import verify_student_course_batch_live_access
from app.services.mastery_service import finalize_quiz_mastery_for_participants
from app.services.step6_service import (
    build_live_quiz_leaderboard,
    compute_attendance_metrics,
    get_or_create_attendance_policy,
    policy_to_out,
    recalculate_session_attendance,
    serialize_live_quiz_state,
)

router = APIRouter(tags=["step6-academy"])

_IST = ZoneInfo("Asia/Kolkata")
_ALLOWED_VIDEO = {".mp4", ".webm"}
_ALLOWED_THUMB = {".png", ".jpg", ".jpeg", ".webp"}


def _as_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def _ist_date_str(dt: datetime | None) -> str:
    u = _as_utc(dt)
    return u.astimezone(_IST).strftime("%Y-%m-%d") if u else ""


def _get_teacher_and_class_ids(db: Session, teacher_claims: dict[str, Any]) -> tuple[TeacherAccount, set[int], set[int]]:
    tid = int(teacher_claims["teacher_id"])
    teacher = db.get(TeacherAccount, tid)
    if teacher is None or not teacher.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Teacher account is inactive or unavailable.")

    assigned_cids = set(
        db.execute(
            select(TeacherClassAssignment.academy_class_id).where(TeacherClassAssignment.teacher_id == tid)
        ).scalars().all()
    )
    direct_cids = set(
        db.execute(select(AcademyClass.id).where(AcademyClass.teacher_id == tid)).scalars().all()
    )
    all_cids = assigned_cids | direct_cids
    eligible_levels: set[int] = set()
    if all_cids:
        for lvl in db.execute(select(AcademyClass.class_level).where(AcademyClass.id.in_(all_cids))).scalars().all():
            eligible_levels.add(int(lvl))
    return teacher, eligible_levels, all_cids


def _require_assigned_teacher_class(db: Session, class_id: int, teacher_claims: dict[str, Any]) -> tuple[TeacherAccount, AcademyClass]:
    teacher, _, all_cids = _get_teacher_and_class_ids(db, teacher_claims)
    cls = db.get(AcademyClass, class_id)
    if cls is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Class not found.")
    if cls.id not in all_cids and cls.teacher_id != teacher.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You are not assigned to this class.")
    return teacher, cls


def _serialize_teacher_assignment(
    a: AcademyAssignment,
    sub_count: int,
    *,
    course_name: str = "",
    batch_name: str = "",
) -> TeacherAssignmentOut:
    return TeacherAssignmentOut(
        id=a.id,
        academy_class_id=a.academy_class_id,
        teacher_id=a.teacher_id,
        kind=a.kind,
        class_level=a.class_level,
        class_label=f"{course_name} — {batch_name}" if course_name and batch_name else f"Class {a.class_level}",
        board=a.board or "Tamil Nadu State Board",
        subject=a.subject,
        chapter=a.chapter or "",
        topic=a.topic or "",
        title=a.title,
        tamil_title=a.tamil_title or "",
        instructions=a.instructions or "",
        points_per_question=int(a.points_per_question or 10),
        time_limit_sec=int(a.time_limit_sec or 30),
        max_marks=int(a.max_marks or 10),
        xp_reward=int(a.xp_reward or 0),
        status=a.status or ("published" if a.is_published else "draft"),
        is_published=bool(a.is_published),
        questions_count=len(a.questions_json or []),
        questions_json=list(a.questions_json or []),
        course_name=course_name,
        batch_name=batch_name,
        submissions_count=sub_count,
        created_at=a.created_at,
    )


def _assignment_course_batch_map(db: Session, rows: list[AcademyAssignment]) -> dict[int, tuple[str, str]]:
    cids = {int(r.academy_class_id) for r in rows if r.academy_class_id}
    if not cids:
        return {}
    classes = list(db.execute(select(AcademyClass).where(AcademyClass.id.in_(cids))).scalars().all())
    course_ids = {int(c.course_id) for c in classes if c.course_id}
    batch_ids = {int(c.batch_id) for c in classes if c.batch_id}
    courses = (
        {c.id: c.course_name for c in db.execute(select(Course).where(Course.id.in_(course_ids))).scalars().all()}
        if course_ids
        else {}
    )
    batches = (
        {b.id: b.batch_name for b in db.execute(select(CourseBatch).where(CourseBatch.id.in_(batch_ids))).scalars().all()}
        if batch_ids
        else {}
    )
    return {
        c.id: (
            str(courses.get(c.course_id, "") if c.course_id else ""),
            str(batches.get(c.batch_id, "") if c.batch_id else ""),
        )
        for c in classes
    }


def _serialize_recording(c: AcademyClass) -> RecordingClassOut:
    return RecordingClassOut(
        id=c.id,
        code=c.code,
        title=c.title,
        tamil_title=c.tamil_title or "",
        class_level=c.class_level,
        class_label=f"Class {c.class_level}",
        board=c.board,
        subject=c.subject,
        chapter=c.chapter or "",
        topic=c.topic or "",
        description=c.description or "",
        language=c.language or "en",
        teacher_id=c.teacher_id,
        teacher_name=c.teacher_name,
        thumbnail_url=c.thumbnail_url,
        video_url=c.video_url,
        duration_minutes=int(c.duration_minutes or 15),
        required_xp=int(c.required_xp or 0),
        reward_xp=int(c.reward_xp or 0),
        status=c.status,
        is_published=bool(c.is_published),
        rejection_reason=c.rejection_reason,
        created_at=c.created_at,
    )


# ═══════════════════════════════════════════════════════════════════════════
# 1. TEACHER QUIZ & HOMEWORK CREATION + SUBMISSIONS
# ═══════════════════════════════════════════════════════════════════════════


@router.get("/teacher/academy/assignments", response_model=list[TeacherAssignmentOut])
def teacher_list_assignments(
    kind: str | None = Query(default=None),
    class_level: int | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
    teacher_claims: dict[str, Any] = Depends(require_teacher),
) -> list[TeacherAssignmentOut]:
    teacher, eligible_levels, all_cids = _get_teacher_and_class_ids(db, teacher_claims)
    q = select(AcademyAssignment).where(
        or_(
            AcademyAssignment.teacher_id == teacher.id,
            AcademyAssignment.academy_class_id.in_(all_cids) if all_cids else False,
            AcademyAssignment.class_level.in_(eligible_levels) if eligible_levels else False,
        )
    )
    if kind in ("quiz", "homework"):
        q = q.where(AcademyAssignment.kind == kind)
    if class_level is not None:
        q = q.where(AcademyAssignment.class_level == class_level)
    if status_filter in ("draft", "published"):
        q = q.where(AcademyAssignment.status == status_filter)
    rows = db.execute(q.order_by(AcademyAssignment.created_at.desc())).scalars().all()
    if not rows:
        return []
    a_ids = [r.id for r in rows]
    sub_counts = {
        int(aid): int(cnt)
        for aid, cnt in db.execute(
            select(AcademySubmission.assignment_id, func.count(AcademySubmission.id))
            .where(AcademySubmission.assignment_id.in_(a_ids))
            .group_by(AcademySubmission.assignment_id)
        ).all()
    }
    cb_map = _assignment_course_batch_map(db, rows)
    return [
        _serialize_teacher_assignment(
            r,
            sub_counts.get(r.id, 0),
            course_name=cb_map.get(r.academy_class_id or 0, ("", ""))[0],
            batch_name=cb_map.get(r.academy_class_id or 0, ("", ""))[1],
        )
        for r in rows
    ]


@router.post("/teacher/academy/assignments", response_model=TeacherAssignmentOut, status_code=status.HTTP_201_CREATED)
def teacher_create_assignment(
    payload: TeacherAssignmentUpsertRequest,
    db: Session = Depends(get_db),
    teacher_claims: dict[str, Any] = Depends(require_teacher),
) -> TeacherAssignmentOut:
    teacher, eligible_levels, all_cids = _get_teacher_and_class_ids(db, teacher_claims)
    linked_cls: AcademyClass | None = None
    if payload.academy_class_id is not None:
        if payload.academy_class_id not in all_cids:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Selected class is not assigned to you.")
        linked_cls = db.get(AcademyClass, payload.academy_class_id)
    elif eligible_levels and payload.class_level not in eligible_levels:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"You are not assigned to Class {payload.class_level}.",
        )
    if payload.kind == "quiz" and not payload.questions:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Add at least one quiz question with four answer options.",
        )

    serialized_qs = [q.model_dump() for q in payload.questions]
    computed_marks = (
        sum(int(q.get("points", payload.points_per_question)) for q in serialized_qs)
        if payload.kind == "quiz" and serialized_qs
        else payload.max_marks
    )
    row = AcademyAssignment(
        academy_class_id=payload.academy_class_id,
        teacher_id=teacher.id,
        kind=payload.kind,
        class_level=linked_cls.class_level if linked_cls is not None else payload.class_level,
        board=payload.board.strip(),
        subject=payload.subject.strip(),
        chapter=payload.chapter.strip(),
        topic=payload.topic.strip(),
        title=payload.title.strip(),
        tamil_title=payload.tamil_title.strip(),
        instructions=payload.instructions.strip(),
        points_per_question=payload.points_per_question,
        time_limit_sec=payload.time_limit_sec,
        xp_reward=payload.xp_reward,
        max_marks=computed_marks,
        due_date=payload.due_date,
        status="published" if payload.publish else "draft",
        is_published=bool(payload.publish),
        questions_json=serialized_qs,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    cb_map = _assignment_course_batch_map(db, [row])
    cname, bname = cb_map.get(row.academy_class_id or 0, ("", ""))
    return _serialize_teacher_assignment(row, 0, course_name=cname, batch_name=bname)


@router.put("/teacher/academy/assignments/{assignment_id}", response_model=TeacherAssignmentOut)
def teacher_update_assignment(
    assignment_id: int,
    payload: TeacherAssignmentUpsertRequest,
    db: Session = Depends(get_db),
    teacher_claims: dict[str, Any] = Depends(require_teacher),
) -> TeacherAssignmentOut:
    teacher, eligible_levels, all_cids = _get_teacher_and_class_ids(db, teacher_claims)
    row = db.get(AcademyAssignment, assignment_id)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assignment not found.")
    if row.teacher_id not in (None, teacher.id) and (row.academy_class_id not in all_cids):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You cannot edit another teacher's item.")
    linked_cls: AcademyClass | None = None
    if payload.academy_class_id is not None:
        if payload.academy_class_id not in all_cids:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Target class not assigned to you.")
        linked_cls = db.get(AcademyClass, payload.academy_class_id)
    elif eligible_levels and payload.class_level not in eligible_levels:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Target class not assigned to you.")
    if payload.kind == "quiz" and not payload.questions:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Quiz requires at least one question.")

    serialized_qs = [q.model_dump() for q in payload.questions]
    row.academy_class_id = payload.academy_class_id
    row.teacher_id = teacher.id
    row.kind = payload.kind
    row.class_level = linked_cls.class_level if linked_cls is not None else payload.class_level
    row.board = payload.board.strip()
    row.subject = payload.subject.strip()
    row.chapter = payload.chapter.strip()
    row.topic = payload.topic.strip()
    row.title = payload.title.strip()
    row.tamil_title = payload.tamil_title.strip()
    row.instructions = payload.instructions.strip()
    row.points_per_question = payload.points_per_question
    row.time_limit_sec = payload.time_limit_sec
    row.xp_reward = payload.xp_reward
    row.max_marks = (
        sum(int(q.get("points", payload.points_per_question)) for q in serialized_qs)
        if payload.kind == "quiz" and serialized_qs
        else payload.max_marks
    )
    row.due_date = payload.due_date
    row.status = "published" if payload.publish else "draft"
    row.is_published = bool(payload.publish)
    row.questions_json = serialized_qs
    db.commit()
    db.refresh(row)

    sub_cnt = int(
        db.execute(
            select(func.count(AcademySubmission.id)).where(AcademySubmission.assignment_id == row.id)
        ).scalar_one()
    )
    cb_map = _assignment_course_batch_map(db, [row])
    cname, bname = cb_map.get(row.academy_class_id or 0, ("", ""))
    return _serialize_teacher_assignment(row, sub_cnt, course_name=cname, batch_name=bname)


@router.delete("/teacher/academy/assignments/{assignment_id}")
def teacher_delete_assignment(
    assignment_id: int,
    db: Session = Depends(get_db),
    teacher_claims: dict[str, Any] = Depends(require_teacher),
) -> dict[str, Any]:
    teacher, _, _ = _get_teacher_and_class_ids(db, teacher_claims)
    row = db.get(AcademyAssignment, assignment_id)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assignment not found.")
    if row.teacher_id != teacher.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the creator teacher can delete this item.")
    db.delete(row)
    db.commit()
    return {"deleted": True, "id": assignment_id}


@router.get("/teacher/academy/assignments/{assignment_id}/submissions")
def teacher_list_submissions(
    assignment_id: int,
    db: Session = Depends(get_db),
    teacher_claims: dict[str, Any] = Depends(require_teacher),
) -> list[dict[str, Any]]:
    teacher, eligible_levels, all_cids = _get_teacher_and_class_ids(db, teacher_claims)
    assign = db.get(AcademyAssignment, assignment_id)
    if assign is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assignment not found.")
    if assign.teacher_id not in (None, teacher.id) and assign.academy_class_id not in all_cids and assign.class_level not in eligible_levels:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied to this assignment.")

    rows = db.execute(
        select(AcademySubmission, Student.full_name, Student.class_level)
        .join(Student, AcademySubmission.student_id == Student.id)
        .where(AcademySubmission.assignment_id == assignment_id)
        .order_by(AcademySubmission.submitted_at.desc())
    ).all()
    return [
        {
            "id": sub.id,
            "assignment_id": sub.assignment_id,
            "student_id": sub.student_id,
            "student_name": st_name,
            "class_level": st_cls,
            "status": sub.status,
            "auto_score": sub.auto_score,
            "teacher_marks": sub.teacher_marks,
            "max_marks": int(assign.max_marks or 10),
            "text_answer": sub.text_answer,
            "attachment_url": sub.attachment_url,
            "teacher_feedback": sub.teacher_feedback,
            "submitted_at": sub.submitted_at.isoformat(),
        }
        for sub, st_name, st_cls in rows
    ]


@router.post("/teacher/academy/submissions/{submission_id}/grade")
def teacher_grade_submission(
    submission_id: int,
    payload: AdminGradeSubmissionRequest,
    db: Session = Depends(get_db),
    teacher_claims: dict[str, Any] = Depends(require_teacher),
) -> dict[str, Any]:
    teacher, eligible_levels, all_cids = _get_teacher_and_class_ids(db, teacher_claims)
    sub = db.get(AcademySubmission, submission_id)
    if sub is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Submission not found.")
    assign = db.get(AcademyAssignment, sub.assignment_id)
    if assign is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Parent assignment not found.")
    if assign.teacher_id not in (None, teacher.id) and assign.academy_class_id not in all_cids and assign.class_level not in eligible_levels:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to grade this submission.")

    max_m = int(assign.max_marks or 10)
    sub.teacher_marks = min(payload.teacher_marks, max_m)
    sub.teacher_feedback = payload.teacher_feedback.strip()
    sub.status = "graded"
    db.commit()
    return {
        "graded": True,
        "teacher_marks": sub.teacher_marks,
        "max_marks": max_m,
        "status": sub.status,
    }


# ═══════════════════════════════════════════════════════════════════════════
# 2. LIVE QUIZ INSIDE LIVE CLASSROOM (TEACHER CONTROL + STUDENT SUBMIT)
# ═══════════════════════════════════════════════════════════════════════════


@router.get("/teacher/live/{class_id}/quiz/available", response_model=list[TeacherAssignmentOut])
def teacher_available_live_quizzes(
    class_id: int,
    db: Session = Depends(get_db),
    teacher_claims: dict[str, Any] = Depends(require_teacher),
) -> list[TeacherAssignmentOut]:
    teacher, cls = _require_assigned_teacher_class(db, class_id, teacher_claims)
    rows = db.execute(
        select(AcademyAssignment)
        .where(
            AcademyAssignment.kind == "quiz",
            AcademyAssignment.is_published.is_(True),
            AcademyAssignment.status == "published",
            or_(
                AcademyAssignment.academy_class_id == cls.id,
                AcademyAssignment.teacher_id == teacher.id,
                AcademyAssignment.class_level == cls.class_level,
            ),
        )
        .order_by(AcademyAssignment.created_at.desc())
    ).scalars().all()
    valid = [r for r in rows if len(r.questions_json or []) > 0]
    valid.sort(key=lambda r: (0 if r.academy_class_id == cls.id else 1, -int(r.id)))
    cb_map = _assignment_course_batch_map(db, valid)
    return [
        _serialize_teacher_assignment(
            r,
            0,
            course_name=cb_map.get(r.academy_class_id or 0, ("", ""))[0],
            batch_name=cb_map.get(r.academy_class_id or 0, ("", ""))[1],
        )
        for r in valid
    ]


@router.post("/teacher/live/{class_id}/quiz/launch", response_model=LiveQuizStateOut)
def teacher_launch_live_quiz(
    class_id: int,
    payload: LiveQuizLaunchRequest,
    db: Session = Depends(get_db),
    teacher_claims: dict[str, Any] = Depends(require_teacher),
) -> LiveQuizStateOut:
    teacher, cls = _require_assigned_teacher_class(db, class_id, teacher_claims)
    sess = db.execute(
        select(AcademyLiveSession)
        .where(AcademyLiveSession.class_id == class_id, AcademyLiveSession.status == "live")
        .order_by(AcademyLiveSession.id.desc())
        .limit(1)
    ).scalar_one_or_none()
    if sess is None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Start the live class before launching a quiz.")

    assign = db.get(AcademyAssignment, payload.assignment_id)
    if assign is None or assign.kind != "quiz":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Quiz not found.")
    if not bool(assign.is_published) or (assign.status or "").lower() != "published":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Save and mark this quiz as Ready before launching live.",
        )
    if (
        assign.academy_class_id != cls.id
        and assign.teacher_id != teacher.id
        and assign.class_level != cls.class_level
    ):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Quiz class does not match live class.")
    questions = list(assign.questions_json or [])
    if not questions:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Quiz has no questions.")

    existing_active = db.execute(
        select(AcademyLiveQuiz).where(
            AcademyLiveQuiz.live_session_id == sess.id,
            AcademyLiveQuiz.status == "active",
            AcademyLiveQuiz.assignment_id == assign.id,
        )
    ).scalar_one_or_none()
    if existing_active is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This quiz is already active in this live session.",
        )

    now = datetime.now(timezone.utc)
    # Close any different previously active quiz in this session
    for prev in db.execute(
        select(AcademyLiveQuiz).where(AcademyLiveQuiz.live_session_id == sess.id, AcademyLiveQuiz.status == "active")
    ).scalars().all():
        prev.status = "completed"
        prev.ended_at = now
        if prev.question_status == "active":
            prev.question_status = "ended"
        finalize_quiz_mastery_for_participants(db, prev)

    q0 = questions[0]
    dur0 = int(payload.time_limit_override_sec or q0.get("time_limit_sec") or assign.time_limit_sec or 30)
    lq = AcademyLiveQuiz(
        live_session_id=sess.id,
        class_id=class_id,
        assignment_id=assign.id,
        teacher_id=teacher.id,
        title=assign.title,
        topic=(assign.topic or cls.topic or cls.chapter or "").strip(),
        status="active",
        current_question_index=0,
        question_status="active" if payload.auto_start_first else "idle",
        question_duration_sec=dur0,
        question_started_at=now if payload.auto_start_first else None,
        question_deadline_at=(now + timedelta(seconds=dur0)) if payload.auto_start_first else None,
        questions_snapshot_json=questions,
        joined_student_ids_json=[],
    )
    db.add(lq)
    db.commit()
    db.refresh(lq)
    return serialize_live_quiz_state(db, lq, role="teacher")


@router.post("/teacher/live/{class_id}/quiz/action", response_model=LiveQuizStateOut)
def teacher_live_quiz_action(
    class_id: int,
    payload: LiveQuizActionRequest,
    db: Session = Depends(get_db),
    teacher_claims: dict[str, Any] = Depends(require_teacher),
) -> LiveQuizStateOut:
    _require_assigned_teacher_class(db, class_id, teacher_claims)
    sess = db.execute(
        select(AcademyLiveSession)
        .where(AcademyLiveSession.class_id == class_id, AcademyLiveSession.status == "live")
        .order_by(AcademyLiveSession.id.desc())
        .limit(1)
    ).scalar_one_or_none()
    if sess is None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Live session is not active.")

    lq = db.execute(
        select(AcademyLiveQuiz)
        .where(AcademyLiveQuiz.live_session_id == sess.id)
        .order_by(AcademyLiveQuiz.id.desc())
        .limit(1)
    ).scalar_one_or_none()
    if lq is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No live quiz launched in this session.")

    questions = list(lq.questions_snapshot_json or [])
    total_q = len(questions)
    now = datetime.now(timezone.utc)

    if payload.action == "start_question":
        idx = payload.question_index if payload.question_index is not None else lq.current_question_index
        if idx < 0 or idx >= total_q:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid question index.")
        q_obj = questions[idx]
        dur = int(payload.time_limit_sec or q_obj.get("time_limit_sec") or lq.question_duration_sec or 30)
        lq.status = "active"
        lq.current_question_index = idx
        lq.question_status = "active"
        lq.question_duration_sec = dur
        lq.question_started_at = now
        lq.question_deadline_at = now + timedelta(seconds=dur)
    elif payload.action == "end_question":
        lq.question_status = "ended"
        lq.question_deadline_at = now
    elif payload.action == "reveal_answer":
        lq.question_status = "revealed"
        lq.question_deadline_at = now
    elif payload.action == "next_question":
        nxt = lq.current_question_index + 1
        if nxt >= total_q:
            lq.status = "completed"
            lq.question_status = "revealed"
            lq.ended_at = now
        else:
            q_obj = questions[nxt]
            dur = int(payload.time_limit_sec or q_obj.get("time_limit_sec") or lq.question_duration_sec or 30)
            lq.status = "active"
            lq.current_question_index = nxt
            lq.question_status = "active"
            lq.question_duration_sec = dur
            lq.question_started_at = now
            lq.question_deadline_at = now + timedelta(seconds=dur)
    elif payload.action == "end_quiz":
        lq.status = "completed"
        if lq.question_status in ("idle", "active", "ended"):
            lq.question_status = "revealed"
        lq.ended_at = now

    if lq.status == "completed":
        finalize_quiz_mastery_for_participants(db, lq)

    db.commit()
    db.refresh(lq)
    return serialize_live_quiz_state(db, lq, role="teacher")


@router.post("/student/live/{class_id}/quiz/join", response_model=LiveQuizStateOut)
def student_join_live_quiz(
    class_id: int,
    db: Session = Depends(get_db),
    student_claims: dict[str, Any] = Depends(require_student),
) -> LiveQuizStateOut:
    sid = int(student_claims["student_id"])
    stu = db.get(Student, sid)
    cls = db.get(AcademyClass, class_id)
    if stu is None or cls is None or not cls.is_published:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not eligible for this live class quiz.")
    if cls.is_course_batch_class or cls.batch_id is not None or cls.course_id is not None:
        ok, reason, _, _ = verify_student_course_batch_live_access(db, student_id=sid, academy_class=cls)
        if not ok:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=reason)
    elif stu.class_level != cls.class_level:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not eligible for this live class quiz.")

    sess = db.execute(
        select(AcademyLiveSession)
        .where(AcademyLiveSession.class_id == class_id, AcademyLiveSession.status == "live")
        .order_by(AcademyLiveSession.id.desc())
        .limit(1)
    ).scalar_one_or_none()
    if sess is None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Live session is not active.")

    lq = db.execute(
        select(AcademyLiveQuiz)
        .where(AcademyLiveQuiz.live_session_id == sess.id)
        .order_by(AcademyLiveQuiz.id.desc())
        .limit(1)
    ).scalar_one_or_none()
    if lq is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No live quiz found for this session.")

    joined = list(lq.joined_student_ids_json or [])
    if sid not in joined:
        joined.append(sid)
        lq.joined_student_ids_json = joined
        db.commit()
        db.refresh(lq)

    return serialize_live_quiz_state(
        db,
        lq,
        role="student",
        student_id=sid,
        lang="ta" if getattr(stu, "language_mode", "en") == "ta" else "en",
    )


@router.post("/student/live/{class_id}/quiz/submit", response_model=LiveQuizStateOut)
def student_submit_live_quiz_answer(
    class_id: int,
    payload: LiveQuizSubmitAnswerRequest,
    db: Session = Depends(get_db),
    student_claims: dict[str, Any] = Depends(require_student),
) -> LiveQuizStateOut:
    sid = int(student_claims["student_id"])
    stu = db.get(Student, sid)
    cls = db.get(AcademyClass, class_id)
    if stu is None or cls is None or not cls.is_published:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not eligible for this live class quiz.")
    if cls.is_course_batch_class or cls.batch_id is not None or cls.course_id is not None:
        ok, reason, _, _ = verify_student_course_batch_live_access(db, student_id=sid, academy_class=cls)
        if not ok:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=reason)
    elif stu.class_level != cls.class_level:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not eligible for this live class quiz.")

    sess = db.execute(
        select(AcademyLiveSession)
        .where(AcademyLiveSession.class_id == class_id, AcademyLiveSession.status == "live")
        .order_by(AcademyLiveSession.id.desc())
        .limit(1)
    ).scalar_one_or_none()
    if sess is None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Live session is not active.")

    part = db.execute(
        select(AcademyLiveParticipant)
        .where(
            AcademyLiveParticipant.session_id == sess.id,
            AcademyLiveParticipant.peer_id == f"student_{sid}",
        )
        .with_for_update()
    ).scalar_one_or_none()
    if part is None or part.is_removed:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Join the live class before submitting answers.")

    lq = db.execute(
        select(AcademyLiveQuiz)
        .where(AcademyLiveQuiz.live_session_id == sess.id, AcademyLiveQuiz.status == "active")
        .order_by(AcademyLiveQuiz.id.desc())
        .limit(1)
    ).scalar_one_or_none()
    if lq is None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="No active live quiz right now.")

    now = datetime.now(timezone.utc)
    dl = _as_utc(lq.question_deadline_at)
    if lq.question_status != "active":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Question is not open for answers.")
    if dl is not None and now > dl:
        lq.question_status = "ended"
        db.commit()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Time is up for this question.")
    if payload.question_index != lq.current_question_index:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Question has already moved on.")

    dup = db.execute(
        select(AcademyLiveQuizResponse).where(
            AcademyLiveQuizResponse.live_quiz_id == lq.id,
            AcademyLiveQuizResponse.question_index == payload.question_index,
            AcademyLiveQuizResponse.student_id == sid,
        )
    ).scalar_one_or_none()
    if dup is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="You have already submitted an answer for this question.")

    questions = list(lq.questions_snapshot_json or [])
    q_obj = questions[payload.question_index]
    is_correct = int(payload.selected_index) == int(q_obj.get("correct_index", 0))
    pts = int(q_obj.get("points", 10)) if is_correct else 0
    started = _as_utc(lq.question_started_at) or now
    resp_ms = max(0, int((now - started).total_seconds() * 1000))

    db.add(
        AcademyLiveQuizResponse(
            live_quiz_id=lq.id,
            class_id=class_id,
            student_id=sid,
            student_name=stu.full_name,
            question_index=payload.question_index,
            selected_index=payload.selected_index,
            is_correct=is_correct,
            points_earned=pts,
            response_ms=resp_ms,
        )
    )
    if is_correct and pts > 0:
        tx_desc = f"Live quiz #{lq.id} Q{payload.question_index + 1} correct answer"
        existing_tx = db.execute(
            select(AcademyXpTransaction.id).where(
                AcademyXpTransaction.student_id == sid,
                AcademyXpTransaction.class_id == class_id,
                AcademyXpTransaction.tx_type == "reward",
                AcademyXpTransaction.description == tx_desc,
            )
        ).scalar_one_or_none()
        if existing_tx is None:
            db.add(
                AcademyXpTransaction(
                    student_id=sid,
                    class_id=class_id,
                    tx_type="reward",
                    amount=pts,
                    description=tx_desc,
                )
            )
    db.commit()
    return serialize_live_quiz_state(
        db,
        lq,
        role="student",
        student_id=sid,
        lang="ta" if getattr(stu, "language_mode", "en") == "ta" else "en",
    )


# ═══════════════════════════════════════════════════════════════════════════
# 3. ATTENDANCE ENGINE HELPERS & TEACHER / ADMIN / STUDENT ATTENDANCE
# ═══════════════════════════════════════════════════════════════════════════


def _gather_attendance_records(
    db: Session,
    classes: list[AcademyClass],
    *,
    class_level: int | None = None,
    subject: str | None = None,
    date_ist: str | None = None,
    session_id: int | None = None,
    search: str | None = None,
) -> tuple[list[AttendanceRecordOut], list[dict[str, Any]], int, int]:
    policy = get_or_create_attendance_policy(db)
    if not classes:
        return [], [], 0, 0

    filtered_classes: list[AcademyClass] = []
    for c in classes:
        if class_level is not None and c.class_level != class_level:
            continue
        if subject and subject != "all" and c.subject.lower() != subject.lower():
            continue
        filtered_classes.append(c)
    if not filtered_classes:
        return [], [], 0, 0

    cids = [c.id for c in filtered_classes]
    sessions = list(
        db.execute(
            select(AcademyLiveSession)
            .where(AcademyLiveSession.class_id.in_(cids))
            .order_by(AcademyLiveSession.actual_started_at.desc())
        ).scalars().all()
    )
    sess_by_cid: dict[int, AcademyLiveSession] = {}
    for s in sessions:
        if s.class_id not in sess_by_cid:
            sess_by_cid[s.class_id] = s

    # Refresh metrics for any live/ended sessions
    cls_map = {c.id: c for c in filtered_classes}
    changed = False
    for s in sessions:
        c = cls_map.get(s.class_id)
        if c is not None:
            recalculate_session_attendance(db, s, c)
            changed = True
    if changed:
        db.flush()

    target_classes: list[AcademyClass] = []
    session_summaries: list[dict[str, Any]] = []
    for c in filtered_classes:
        s = sess_by_cid.get(c.id)
        if s is None and c.status not in ("live", "ended", "completed"):
            continue
        if session_id is not None and (s is None or s.id != session_id):
            continue
        s_date = _ist_date_str((s.actual_started_at if s else None) or c.scheduled_at or c.created_at)
        if date_ist and s_date != date_ist:
            continue
        target_classes.append(c)
        if s is not None:
            started = _as_utc(s.actual_started_at) or datetime.now(timezone.utc)
            ended = _as_utc(s.actual_ended_at) or datetime.now(timezone.utc)
            dur = max(1, int((ended - started).total_seconds()))
            session_summaries.append(
                {
                    "session_id": s.id,
                    "class_id": c.id,
                    "title": c.title,
                    "class_level": c.class_level,
                    "subject": c.subject,
                    "status": s.status,
                    "date_ist": s_date,
                    "duration_seconds": dur,
                    "peak_participants": int(s.peak_participants_count or 0),
                }
            )

    if not target_classes:
        return [], session_summaries, 0, 0

    lvls = sorted({c.class_level for c in target_classes})
    students_by_lvl: dict[int, list[Student]] = {l: [] for l in lvls}
    for st in db.execute(select(Student).where(Student.class_level.in_(lvls)).order_by(Student.full_name.asc())).scalars().all():
        students_by_lvl.setdefault(st.class_level, []).append(st)

    att_rows = db.execute(
        select(AcademyLiveAttendance).where(AcademyLiveAttendance.class_id.in_([c.id for c in target_classes]))
    ).scalars().all()
    att_map = {(a.class_id, a.student_id): a for a in att_rows}

    q_low = (search or "").strip().lower()
    records: list[AttendanceRecordOut] = []
    eligible_pairs = 0
    attended_cnt = 0

    for c in target_classes:
        s = sess_by_cid.get(c.id)
        started = _as_utc(s.actual_started_at) if s else _as_utc(c.scheduled_at)
        ended = _as_utc(s.actual_ended_at) if (s and s.actual_ended_at) else datetime.now(timezone.utc)
        class_dur = max(1, int((ended - started).total_seconds())) if started else max(60, int((c.duration_minutes or 30) * 60))
        s_date = _ist_date_str((s.actual_started_at if s else None) or c.scheduled_at or c.created_at)

        for st in (
            db.execute(
                select(Student)
                .join(BatchStudentMembership, BatchStudentMembership.student_id == Student.id)
                .where(
                    BatchStudentMembership.batch_id == c.batch_id,
                    BatchStudentMembership.is_active.is_(True),
                )
                .order_by(Student.full_name.asc())
            ).scalars().all()
            if (c.is_course_batch_class or c.batch_id is not None) and c.batch_id is not None
            else students_by_lvl.get(c.class_level, [])
        ):
            att = att_map.get((c.id, st.id))
            eligible_pairs += 1
            if att is not None:
                attended_cnt += 1
                pct, st_label, is_late = compute_attendance_metrics(
                    connected_seconds=int(att.connected_seconds or 0),
                    actual_class_duration_seconds=int(att.class_duration_sec or class_dur),
                    joined_at=att.joined_at,
                    session_started_at=s.actual_started_at if s else None,
                    policy=policy,
                )
                rec = AttendanceRecordOut(
                    student_id=st.id,
                    student_name=st.full_name,
                    class_level=st.class_level,
                    class_id=c.id,
                    class_title=c.title,
                    subject=c.subject,
                    session_id=s.id if s else att.live_session_id,
                    scheduled_date_ist=s_date,
                    join_time=att.joined_at,
                    leave_time=att.left_at,
                    rejoin_count=int(att.rejoin_count or 0),
                    total_duration_seconds=int(att.connected_seconds or 0),
                    actual_class_duration_seconds=int(att.class_duration_sec or class_dur),
                    attendance_percent=pct,
                    attendance_status=st_label,
                    is_late=is_late,
                )
            else:
                rec = AttendanceRecordOut(
                    student_id=st.id,
                    student_name=st.full_name,
                    class_level=st.class_level,
                    class_id=c.id,
                    class_title=c.title,
                    subject=c.subject,
                    session_id=s.id if s else None,
                    scheduled_date_ist=s_date,
                    join_time=None,
                    leave_time=None,
                    rejoin_count=0,
                    total_duration_seconds=0,
                    actual_class_duration_seconds=class_dur,
                    attendance_percent=0,
                    attendance_status="absent",
                    is_late=False,
                )
            if q_low and q_low not in rec.student_name.lower() and q_low not in rec.class_title.lower():
                continue
            records.append(rec)

    return records, session_summaries, eligible_pairs, attended_cnt


@router.get("/teacher/academy/attendance", response_model=TeacherAttendanceSummaryOut)
def teacher_get_attendance_dashboard(
    class_id: int | None = Query(default=None),
    class_level: int | None = Query(default=None),
    subject: str | None = Query(default=None),
    date_ist: str | None = Query(default=None),
    search: str | None = Query(default=None),
    db: Session = Depends(get_db),
    teacher_claims: dict[str, Any] = Depends(require_teacher),
) -> TeacherAttendanceSummaryOut:
    teacher, _, all_cids = _get_teacher_and_class_ids(db, teacher_claims)
    policy = get_or_create_attendance_policy(db)
    q = select(AcademyClass).where(
        AcademyClass.class_type == "live",
        or_(
            AcademyClass.teacher_id == teacher.id,
            AcademyClass.id.in_(all_cids) if all_cids else False,
        ),
    )
    if class_id is not None:
        if class_id not in all_cids:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Class is not assigned to you.")
        q = q.where(AcademyClass.id == class_id)
    classes = list(db.execute(q.order_by(AcademyClass.scheduled_at.desc().nullslast(), AcademyClass.id.desc())).scalars().all())
    records, sess_list, eligible_cnt, attended_cnt = _gather_attendance_records(
        db,
        classes,
        class_level=class_level,
        subject=subject,
        date_ist=date_ist,
        search=search,
    )
    db.commit()

    present_cnt = sum(1 for r in records if r.attendance_status in ("present", "late"))
    late_cnt = sum(1 for r in records if r.is_late)
    absent_cnt = sum(1 for r in records if r.attendance_status == "absent")
    avg_pct = round(sum(r.attendance_percent for r in records) / len(records)) if records else 0

    return TeacherAttendanceSummaryOut(
        policy=policy_to_out(policy),
        total_eligible_students=eligible_cnt,
        actual_attended_students=attended_cnt,
        present_students=present_cnt,
        late_joiners=late_cnt,
        absent_students=absent_cnt,
        average_attendance_percent=avg_pct,
        records=records,
        sessions=sess_list,
    )


@router.get("/teacher/academy/attendance/export")
def teacher_export_attendance_csv(
    class_id: int | None = Query(default=None),
    class_level: int | None = Query(default=None),
    subject: str | None = Query(default=None),
    date_ist: str | None = Query(default=None),
    db: Session = Depends(get_db),
    teacher_claims: dict[str, Any] = Depends(require_teacher),
) -> Response:
    summary = teacher_get_attendance_dashboard(
        class_id=class_id,
        class_level=class_level,
        subject=subject,
        date_ist=date_ist,
        search=None,
        db=db,
        teacher_claims=teacher_claims,
    )
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "Student ID",
            "Student Name",
            "Class",
            "Class Title",
            "Subject",
            "Date (IST)",
            "Join Time (UTC)",
            "Leave Time (UTC)",
            "Duration (sec)",
            "Actual Class Duration (sec)",
            "Attendance %",
            "Status",
            "Late Join",
            "Rejoins",
        ]
    )
    for r in summary.records:
        writer.writerow(
            [
                r.student_id,
                r.student_name,
                r.class_label if hasattr(r, "class_label") else f"Class {r.class_level}",
                r.class_title,
                r.subject,
                r.scheduled_date_ist,
                r.join_time.isoformat() if r.join_time else "",
                r.leave_time.isoformat() if r.leave_time else "",
                r.total_duration_seconds,
                r.actual_class_duration_seconds,
                f"{r.attendance_percent}%",
                r.attendance_status.upper(),
                "Yes" if r.is_late else "No",
                r.rejoin_count,
            ]
        )
    return Response(
        content=buf.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="dinospeak_attendance_report.csv"'},
    )


# ═══════════════════════════════════════════════════════════════════════════
# 4. TEACHER RECORDED CLASSES UPLOAD & ADMIN REVIEW WORKFLOW
# ═══════════════════════════════════════════════════════════════════════════


@router.post("/teacher/academy/upload-media")
async def teacher_upload_academy_media(
    file: UploadFile = File(...),
    media_type: str = Query(default="video", pattern="^(video|thumb)$"),
    db: Session = Depends(get_db),
    teacher_claims: dict[str, Any] = Depends(require_teacher),
) -> dict[str, str]:
    _get_teacher_and_class_ids(db, teacher_claims)
    raw_name = Path(file.filename or "upload").name
    ext = Path(raw_name).suffix.lower()
    is_vercel = bool(os.environ.get("VERCEL"))
    if media_type == "video":
        allowed, dest_dir, url_prefix = _ALLOWED_VIDEO, ACADEMY_VIDEOS_DIR, "videos"
        max_bytes = (4 * 1024 * 1024) if is_vercel else (25 * 1024 * 1024)
    else:
        allowed, dest_dir, url_prefix = _ALLOWED_THUMB, ACADEMY_THUMBS_DIR, "/academy/assets/thumbs"
        max_bytes = 3 * 1024 * 1024

    if ext not in allowed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file type '{ext}'. Allowed: {', '.join(sorted(allowed))}",
        )

    content = await file.read()
    if not content:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty.")
    if len(content) > max_bytes:
        limit_mb = max(1, max_bytes // (1024 * 1024))
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=(
                f"File exceeds {limit_mb} MB limit on this free server. "
                "Upload a smaller MP4/WebM clip or provide an authorized HTTPS video link."
            ),
        )

    dest_dir.mkdir(parents=True, exist_ok=True)
    saved_name = f"tch_{media_type}_{uuid.uuid4().hex[:12]}{ext}"
    (dest_dir / saved_name).write_bytes(content)

    default_mime = "video/webm" if ext == ".webm" else "video/mp4" if ext == ".mp4" else "image/png"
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


@router.get("/teacher/academy/recorded", response_model=list[RecordingClassOut])
def teacher_list_recordings(
    status_filter: str | None = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
    teacher_claims: dict[str, Any] = Depends(require_teacher),
) -> list[RecordingClassOut]:
    teacher, _, all_cids = _get_teacher_and_class_ids(db, teacher_claims)
    q = select(AcademyClass).where(
        AcademyClass.class_type == "recorded",
        or_(
            AcademyClass.teacher_id == teacher.id,
            AcademyClass.id.in_(all_cids) if all_cids else False,
        ),
    )
    if status_filter and status_filter != "all":
        q = q.where(AcademyClass.status == status_filter)
    rows = db.execute(q.order_by(AcademyClass.created_at.desc())).scalars().all()
    return [_serialize_recording(r) for r in rows]


@router.post("/teacher/academy/recorded", response_model=RecordingClassOut, status_code=status.HTTP_201_CREATED)
def teacher_create_recording(
    payload: TeacherRecordingSaveRequest,
    db: Session = Depends(get_db),
    teacher_claims: dict[str, Any] = Depends(require_teacher),
) -> RecordingClassOut:
    teacher, eligible_levels, _ = _get_teacher_and_class_ids(db, teacher_claims)
    if eligible_levels and payload.class_level not in eligible_levels:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"You are not assigned to Class {payload.class_level}.",
        )
    vurl = payload.video_url.strip()
    if vurl.lower().startswith("http://"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="External video URL must use HTTPS.")

    row = AcademyClass(
        code=f"rec_{uuid.uuid4().hex[:10]}",
        class_type="recorded",
        class_level=payload.class_level,
        board=payload.board.strip(),
        subject=payload.subject.strip(),
        chapter=payload.chapter.strip(),
        topic=payload.topic.strip(),
        title=payload.title.strip(),
        tamil_title=payload.tamil_title.strip(),
        description=payload.description.strip(),
        language=payload.language,
        teacher_id=teacher.id,
        teacher_name=teacher.full_name,
        duration_minutes=payload.duration_minutes,
        required_xp=payload.required_xp,
        reward_xp=payload.reward_xp,
        thumbnail_url=payload.thumbnail_url.strip() if payload.thumbnail_url else None,
        video_url=vurl,
        status="pending_review" if payload.submit_for_review else "draft",
        is_published=False,
        rejection_reason=None,
    )
    db.add(row)
    db.flush()
    db.add(TeacherClassAssignment(teacher_id=teacher.id, academy_class_id=row.id, role_label="recorder", assigned_by_admin=teacher.username))
    db.commit()
    db.refresh(row)
    return _serialize_recording(row)


@router.put("/teacher/academy/recorded/{class_id}", response_model=RecordingClassOut)
def teacher_update_recording(
    class_id: int,
    payload: TeacherRecordingSaveRequest,
    db: Session = Depends(get_db),
    teacher_claims: dict[str, Any] = Depends(require_teacher),
) -> RecordingClassOut:
    teacher, row = _require_assigned_teacher_class(db, class_id, teacher_claims)
    if row.class_type != "recorded":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only recorded classes can be edited here.")
    if row.status == "published":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Published recordings are locked; ask Admin to unpublish first.")

    row.title = payload.title.strip()
    row.tamil_title = payload.tamil_title.strip()
    row.class_level = payload.class_level
    row.board = payload.board.strip()
    row.subject = payload.subject.strip()
    row.chapter = payload.chapter.strip()
    row.topic = payload.topic.strip()
    row.description = payload.description.strip()
    row.language = payload.language
    row.duration_minutes = payload.duration_minutes
    row.required_xp = payload.required_xp
    row.reward_xp = payload.reward_xp
    row.thumbnail_url = payload.thumbnail_url.strip() if payload.thumbnail_url else row.thumbnail_url
    row.video_url = payload.video_url.strip()
    row.teacher_id = teacher.id
    row.status = "pending_review" if payload.submit_for_review else "draft"
    row.is_published = False
    if payload.submit_for_review:
        row.rejection_reason = None
    db.commit()
    db.refresh(row)
    return _serialize_recording(row)


@router.post("/teacher/academy/recorded/{class_id}/submit", response_model=RecordingClassOut)
def teacher_submit_recording_for_review(
    class_id: int,
    db: Session = Depends(get_db),
    teacher_claims: dict[str, Any] = Depends(require_teacher),
) -> RecordingClassOut:
    _, row = _require_assigned_teacher_class(db, class_id, teacher_claims)
    if row.class_type != "recorded":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Not a recorded class.")
    if not row.video_url:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Upload a video before submitting.")
    row.status = "pending_review"
    row.is_published = False
    row.rejection_reason = None
    db.commit()
    db.refresh(row)
    return _serialize_recording(row)


# ═══════════════════════════════════════════════════════════════════════════
# 5. ADMIN RECORDED REVIEW + ATTENDANCE POLICY + ADMIN ACADEMY REPORTS
# ═══════════════════════════════════════════════════════════════════════════


@router.get("/admin/academy/recorded", response_model=list[RecordingClassOut])
def admin_list_recorded_classes(
    status_filter: str | None = Query(default=None, alias="status"),
    teacher_id: int | None = Query(default=None),
    class_level: int | None = Query(default=None),
    subject: str | None = Query(default=None),
    search: str | None = Query(default=None),
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> list[RecordingClassOut]:
    q = select(AcademyClass).where(AcademyClass.class_type == "recorded")
    if status_filter and status_filter != "all":
        q = q.where(AcademyClass.status == status_filter)
    if teacher_id is not None:
        q = q.where(AcademyClass.teacher_id == teacher_id)
    if class_level is not None:
        q = q.where(AcademyClass.class_level == class_level)
    if subject and subject != "all":
        q = q.where(func.lower(AcademyClass.subject) == subject.lower())
    rows = db.execute(q.order_by(AcademyClass.created_at.desc())).scalars().all()
    q_low = (search or "").strip().lower()
    if q_low:
        rows = [r for r in rows if q_low in f"{r.title} {r.teacher_name} {r.subject} {r.chapter}".lower()]
    return [_serialize_recording(r) for r in rows]


@router.post("/admin/academy/recorded/{class_id}/review", response_model=RecordingClassOut)
def admin_review_recorded_class(
    class_id: int,
    payload: AdminRecordingReviewRequest,
    db: Session = Depends(get_db),
    admin: dict[str, Any] = Depends(require_admin),
) -> RecordingClassOut:
    row = db.get(AcademyClass, class_id)
    if row is None or row.class_type != "recorded":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recorded class not found.")

    admin_name = str(admin.get("sub") or "admin")
    if payload.action == "approve_publish":
        if not row.video_url:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot publish without a video.")
        row.status = "published"
        row.is_published = True
        row.rejection_reason = None
        action_lbl = "approved_recording"
        detail = f"Admin approved & published recording '{row.title}'"
    elif payload.action == "reject":
        reason = payload.rejection_reason.strip()
        if len(reason) < 2:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Provide a rejection reason.")
        row.status = "rejected"
        row.is_published = False
        row.rejection_reason = reason
        action_lbl = "rejected_recording"
        detail = f"Admin rejected recording '{row.title}': {reason}"
    else:
        row.status = "draft"
        row.is_published = False
        action_lbl = "unpublished_recording"
        detail = f"Admin unpublished recording '{row.title}'"

    db.add(
        AcademyClassHistory(
            class_id=row.id,
            teacher_id=row.teacher_id,
            admin_username=admin_name,
            action=action_lbl,
            detail=detail,
        )
    )
    db.commit()
    db.refresh(row)
    return _serialize_recording(row)


@router.get("/admin/academy/attendance-policy", response_model=AttendancePolicyOut)
def admin_get_attendance_policy(
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> AttendancePolicyOut:
    policy = get_or_create_attendance_policy(db)
    db.commit()
    return policy_to_out(policy)


@router.put("/admin/academy/attendance-policy", response_model=AttendancePolicyOut)
def admin_update_attendance_policy(
    payload: AttendancePolicyUpdateRequest,
    db: Session = Depends(get_db),
    admin: dict[str, Any] = Depends(require_admin),
) -> AttendancePolicyOut:
    policy = get_or_create_attendance_policy(db)
    policy.present_min_percent = payload.present_min_percent
    policy.late_join_grace_minutes = payload.late_join_grace_minutes
    policy.min_duration_minutes = payload.min_duration_minutes
    policy.updated_by_admin = str(admin.get("sub") or "admin")
    db.commit()
    db.refresh(policy)
    return policy_to_out(policy)


@router.get("/admin/academy/reports")
def admin_academy_reports(
    teacher_id: int | None = Query(default=None),
    class_level: int | None = Query(default=None),
    subject: str | None = Query(default=None),
    date_ist: str | None = Query(default=None),
    session_id: int | None = Query(default=None),
    search: str | None = Query(default=None),
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> dict[str, Any]:
    policy = get_or_create_attendance_policy(db)

    live_q = select(AcademyClass).where(AcademyClass.class_type == "live")
    if teacher_id is not None:
        assigned_ids = set(
            db.execute(
                select(TeacherClassAssignment.academy_class_id).where(TeacherClassAssignment.teacher_id == teacher_id)
            ).scalars().all()
        )
        live_q = live_q.where(
            or_(
                AcademyClass.teacher_id == teacher_id,
                AcademyClass.id.in_(assigned_ids) if assigned_ids else False,
            )
        )
    all_live_classes = list(
        db.execute(live_q.order_by(AcademyClass.scheduled_at.desc().nullslast(), AcademyClass.id.desc())).scalars().all()
    )
    records, sess_list, eligible_cnt, attended_cnt = _gather_attendance_records(
        db,
        all_live_classes,
        class_level=class_level,
        subject=subject,
        date_ist=date_ist,
        session_id=session_id,
        search=search,
    )

    # Aggregate Teacher-wise & Class-wise summaries from records
    teacher_map: dict[str, dict[str, Any]] = {}
    class_map: dict[int, dict[str, Any]] = {}
    cls_by_id = {c.id: c for c in all_live_classes}

    for r in records:
        c = cls_by_id.get(r.class_id)
        t_name = c.teacher_name if c else "Assigned Teacher"
        t_entry = teacher_map.setdefault(
            t_name,
            {"teacher_name": t_name, "classes": set(), "records": 0, "present": 0, "pct_sum": 0},
        )
        t_entry["classes"].add(r.class_id)
        t_entry["records"] += 1
        if r.attendance_status in ("present", "late"):
            t_entry["present"] += 1
        t_entry["pct_sum"] += r.attendance_percent

        c_entry = class_map.setdefault(
            r.class_level,
            {"class_level": r.class_level, "class_label": f"Class {r.class_level}", "records": 0, "present": 0, "pct_sum": 0},
        )
        c_entry["records"] += 1
        if r.attendance_status in ("present", "late"):
            c_entry["present"] += 1
        c_entry["pct_sum"] += r.attendance_percent

    teacher_summary = [
        {
            "teacher_name": v["teacher_name"],
            "conducted_classes": len(v["classes"]),
            "total_records": v["records"],
            "present_count": v["present"],
            "avg_attendance_percent": round(v["pct_sum"] / v["records"]) if v["records"] else 0,
        }
        for v in teacher_map.values()
    ]
    class_summary = [
        {
            "class_level": v["class_level"],
            "class_label": v["class_label"],
            "total_records": v["records"],
            "present_count": v["present"],
            "avg_attendance_percent": round(v["pct_sum"] / v["records"]) if v["records"] else 0,
        }
        for v in sorted(class_map.values(), key=lambda x: x["class_level"])
    ]

    # Live Quiz Reports
    lq_rows = list(db.execute(select(AcademyLiveQuiz).order_by(AcademyLiveQuiz.launched_at.desc()).limit(40)).scalars().all())
    quiz_reports: list[dict[str, Any]] = []
    total_quiz_responses = 0
    for lq in lq_rows:
        cls_obj = db.get(AcademyClass, lq.class_id)
        if class_level is not None and (cls_obj is None or cls_obj.class_level != class_level):
            continue
        if session_id is not None and lq.live_session_id != session_id:
            continue
        lb = build_live_quiz_leaderboard(db, lq)
        resp_cnt = int(
            db.execute(
                select(func.count(AcademyLiveQuizResponse.id)).where(AcademyLiveQuizResponse.live_quiz_id == lq.id)
            ).scalar_one()
        )
        total_quiz_responses += resp_cnt
        avg_score = round(sum(e.points_earned for e in lb) / len(lb)) if lb else 0
        quiz_reports.append(
            {
                "live_quiz_id": lq.id,
                "class_id": lq.class_id,
                "class_title": cls_obj.title if cls_obj else f"Class #{lq.class_id}",
                "class_level": cls_obj.class_level if cls_obj else 0,
                "subject": cls_obj.subject if cls_obj else "",
                "quiz_title": lq.title,
                "status": lq.status,
                "participants_count": len(lb),
                "responses_count": resp_cnt,
                "avg_score": avg_score,
                "top_winner": lb[0].student_name if lb else None,
                "created_at": lq.launched_at.isoformat(),
            }
        )

    db.commit()
    conducted_total = int(
        db.execute(
            select(func.count(AcademyLiveSession.id)).where(AcademyLiveSession.status.in_(["live", "ended"]))
        ).scalar_one()
    )
    avg_att_pct = round(sum(r.attendance_percent for r in records) / len(records)) if records else 0

    return {
        "policy": policy_to_out(policy).model_dump(mode="json"),
        "kpis": {
            "total_conducted_classes": conducted_total,
            "filtered_sessions_count": len(sess_list),
            "eligible_student_entries": eligible_cnt,
            "actual_attended_entries": attended_cnt,
            "average_attendance_percent": avg_att_pct,
            "total_live_quizzes": len(quiz_reports),
            "total_quiz_responses": total_quiz_responses,
        },
        "teacher_summary": teacher_summary,
        "class_summary": class_summary,
        "sessions": sess_list,
        "quiz_reports": quiz_reports,
        "attendance_records": [r.model_dump(mode="json") for r in records[:200]],
    }


# ═══════════════════════════════════════════════════════════════════════════
# 6. STUDENT CLASS COMPLETION RESULT & ACADEMY HISTORY
# ═══════════════════════════════════════════════════════════════════════════


def _build_student_completion_result(
    db: Session,
    *,
    stu: Student,
    cls: AcademyClass,
    sess: AcademyLiveSession | None,
    policy_out: AttendancePolicyOut,
) -> StudentCompletionResultOut:
    policy = get_or_create_attendance_policy(db)
    if sess is not None:
        recalculate_session_attendance(db, sess, cls)

    att = db.execute(
        select(AcademyLiveAttendance).where(
            AcademyLiveAttendance.student_id == stu.id,
            AcademyLiveAttendance.class_id == cls.id,
        )
    ).scalar_one_or_none()

    started = _as_utc(sess.actual_started_at) if sess else _as_utc(cls.scheduled_at)
    ended = _as_utc(sess.actual_ended_at) if (sess and sess.actual_ended_at) else datetime.now(timezone.utc)
    class_dur = max(1, int((ended - started).total_seconds())) if started else max(60, int((cls.duration_minutes or 30) * 60))

    if att is not None:
        pct, st_label, _ = compute_attendance_metrics(
            connected_seconds=int(att.connected_seconds or 0),
            actual_class_duration_seconds=int(att.class_duration_sec or class_dur),
            joined_at=att.joined_at,
            session_started_at=sess.actual_started_at if sess else None,
            policy=policy,
        )
        att_dur = int(att.connected_seconds or 0)
        act_dur = int(att.class_duration_sec or class_dur)
    else:
        pct, st_label, att_dur, act_dur = 0, "absent", 0, class_dur

    lq = None
    if sess is not None:
        lq = db.execute(
            select(AcademyLiveQuiz)
            .where(AcademyLiveQuiz.live_session_id == sess.id)
            .order_by(AcademyLiveQuiz.id.desc())
            .limit(1)
        ).scalar_one_or_none()

    quiz_conducted = lq is not None
    quiz_title = lq.title if lq else ""
    quiz_score = 0
    quiz_correct = 0
    quiz_total = len(lq.questions_snapshot_json or []) if lq else 0
    quiz_rank: int | None = None
    lb = build_live_quiz_leaderboard(db, lq) if lq else []
    for entry in lb:
        if entry.student_id == stu.id:
            quiz_score = entry.points_earned
            quiz_correct = entry.correct_answers
            quiz_rank = entry.rank
            break

    return StudentCompletionResultOut(
        class_id=cls.id,
        title=cls.title,
        subject=cls.subject,
        chapter=cls.chapter or "",
        topic=cls.topic or "",
        teacher_name=cls.teacher_name,
        class_status=cls.status,
        actual_started_at=sess.actual_started_at if sess else cls.scheduled_at,
        actual_ended_at=sess.actual_ended_at if sess else None,
        attendance_duration_seconds=att_dur,
        actual_class_duration_seconds=act_dur,
        attendance_percent=pct,
        attendance_status=st_label,
        attendance_rule=policy_out.rule_summary,
        quiz_conducted=quiz_conducted,
        quiz_title=quiz_title,
        quiz_score=quiz_score,
        quiz_correct_answers=quiz_correct,
        quiz_total_questions=quiz_total,
        quiz_rank=quiz_rank,
        leaderboard=lb,
    )


@router.get("/student/live/{class_id}/completion-result", response_model=StudentCompletionResultOut)
def student_get_live_completion_result(
    class_id: int,
    db: Session = Depends(get_db),
    student_claims: dict[str, Any] = Depends(require_student),
) -> StudentCompletionResultOut:
    sid = int(student_claims["student_id"])
    stu = db.get(Student, sid)
    cls = db.get(AcademyClass, class_id)
    if stu is None or cls is None or not cls.is_published:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Class result not found.")
    if cls.is_course_batch_class or cls.batch_id is not None or cls.course_id is not None:
        ok, _, _, _ = verify_student_course_batch_live_access(db, student_id=sid, academy_class=cls)
        if not ok:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized for this class result.")
    elif stu.class_level != cls.class_level:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Class result not found.")

    sess = db.execute(
        select(AcademyLiveSession)
        .where(AcademyLiveSession.class_id == class_id)
        .order_by(AcademyLiveSession.id.desc())
        .limit(1)
    ).scalar_one_or_none()
    policy = get_or_create_attendance_policy(db)
    res = _build_student_completion_result(db, stu=stu, cls=cls, sess=sess, policy_out=policy_to_out(policy))
    db.commit()
    return res


@router.get("/student/academy/results", response_model=list[StudentCompletionResultOut])
def student_list_academy_results(
    db: Session = Depends(get_db),
    student_claims: dict[str, Any] = Depends(require_student),
) -> list[StudentCompletionResultOut]:
    sid = int(student_claims["student_id"])
    stu = db.get(Student, sid)
    if stu is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found.")

    active_bids = list(
        db.execute(
            select(BatchStudentMembership.batch_id)
            .join(CourseRegistration, CourseRegistration.id == BatchStudentMembership.registration_id)
            .where(
                BatchStudentMembership.student_id == sid,
                BatchStudentMembership.is_active.is_(True),
                CourseRegistration.authorized_by_admin.is_(True),
                CourseRegistration.status == "enrolled",
            )
        ).scalars().all()
    )
    classes = list(
        db.execute(
            select(AcademyClass)
            .where(
                AcademyClass.is_published.is_(True),
                AcademyClass.class_type == "live",
                AcademyClass.status.in_(["ended", "completed"]),
                or_(
                    AcademyClass.class_level == stu.class_level,
                    AcademyClass.batch_id.in_(active_bids) if active_bids else False,
                ),
            )
            .order_by(AcademyClass.scheduled_at.desc().nullslast(), AcademyClass.id.desc())
            .limit(30)
        ).scalars().all()
    )
    policy_out = policy_to_out(get_or_create_attendance_policy(db))
    out: list[StudentCompletionResultOut] = []
    for cls in classes:
        sess = db.execute(
            select(AcademyLiveSession)
            .where(AcademyLiveSession.class_id == cls.id)
            .order_by(AcademyLiveSession.id.desc())
            .limit(1)
        ).scalar_one_or_none()
        out.append(_build_student_completion_result(db, stu=stu, cls=cls, sess=sess, policy_out=policy_out))
    db.commit()
    return out
