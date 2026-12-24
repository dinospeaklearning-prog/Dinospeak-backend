"""Student REST, HTTP Range Video Streaming, and Live Classroom WebSocket APIs for Dino Academy."""

from datetime import datetime, timezone
from pathlib import Path
import re
from typing import Any
import uuid

from fastapi import (
    APIRouter,
    Depends,
    File,
    Header,
    HTTPException,
    Query,
    Request,
    UploadFile,
    WebSocket,
    WebSocketDisconnect,
    status,
)
from fastapi.responses import FileResponse, Response, StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import decode_verified_token, require_student
from app.db.session import SessionLocal, get_db
from app.models.academy import (
    AcademyAssignment,
    AcademyClass,
    AcademyClassEntitlement,
    AcademyLiveAttendance,
    AcademyLiveDoubt,
    AcademyLiveParticipant,
    AcademyLiveSession,
    AcademyMediaBlob,
    AcademySubmission,
    AcademyVideoProgress,
    AcademyXpTransaction,
)
from app.models.admin import AdminSession
from app.models.courses import BatchStudentMembership, CourseRegistration
from app.models.student import Student
from app.models.teacher import TeacherAccount, TeacherClassAssignment
from app.schemas.academy import (
    AcademyAssignmentOut,
    AcademyClassOut,
    AcademyDoubtCreateRequest,
    AcademyHomeworkSubmitRequest,
    AcademyLandingResponse,
    AcademyLiveDoubtOut,
    AcademyMyClassesResponse,
    AcademyQuizSubmitRequest,
    AcademySubmissionResultResponse,
    AcademyUnlockResponse,
    AcademyVideoProgressRequest,
    AcademyVideoTokenResponse,
)
from app.services.academy_service import (
    ACADEMY_MATERIALS_DIR,
    ACADEMY_THUMBS_DIR,
    ACADEMY_VIDEOS_DIR,
    atomic_unlock_academy_class,
    build_assignment_out,
    build_class_out,
    create_video_stream_token,
    recommend_academy_classes,
    verify_video_stream_token,
)
from app.services.academy_ws import LiveParticipant, academy_live_hub
from app.services.courses_service import verify_student_course_batch_live_access
from app.services.games_service import sync_student_rewards_and_progress

router = APIRouter(tags=["student-academy"])


def _student_ctx(student: dict[str, Any]) -> tuple[int, int, str]:
    return int(student["student_id"]), int(student["class_level"]), str(student.get("name", "Student"))


def _norm_board(b: str) -> str:
    low = (b or "").strip().lower()
    if low in {"tn state board", "tamil nadu state board"}:
        return "tn_state_board"
    return low


def _build_enriched_class_outs(
    db: Session,
    classes: list[AcademyClass],
    ents: dict[int, AcademyClassEntitlement],
    progs: dict[int, AcademyVideoProgress],
    atts: dict[int, AcademyLiveAttendance],
) -> list[AcademyClassOut]:
    if not classes:
        return []
    cids = [c.id for c in classes]
    assign_rows = {
        a.academy_class_id: a.teacher_id
        for a in db.execute(
            select(TeacherClassAssignment).where(TeacherClassAssignment.academy_class_id.in_(cids))
        ).scalars().all()
    }
    tids = list({tid for tid in assign_rows.values() if tid})
    teachers_map = (
        {
            t.id: t
            for t in db.execute(
                select(TeacherAccount).where(TeacherAccount.id.in_(tids))
            ).scalars().all()
        }
        if tids
        else {}
    )
    sess_map: dict[int, AcademyLiveSession] = {}
    for s in db.execute(
        select(AcademyLiveSession)
        .where(AcademyLiveSession.class_id.in_(cids))
        .order_by(AcademyLiveSession.id.asc())
    ).scalars().all():
        sess_map[s.class_id] = s

    live_sess_ids = [s.id for s in sess_map.values() if s.status == "live"]
    online_cnts = (
        {
            int(sid): int(cnt)
            for sid, cnt in db.execute(
                select(AcademyLiveParticipant.session_id, func.count(AcademyLiveParticipant.id))
                .where(
                    AcademyLiveParticipant.session_id.in_(live_sess_ids),
                    AcademyLiveParticipant.role == "student",
                    AcademyLiveParticipant.is_online.is_(True),
                    AcademyLiveParticipant.is_removed.is_(False),
                )
                .group_by(AcademyLiveParticipant.session_id)
            ).all()
        }
        if live_sess_ids
        else {}
    )

    result: list[AcademyClassOut] = []
    for c in classes:
        tid = assign_rows.get(c.id)
        tch = teachers_map.get(tid) if tid else None
        photo = f"/admin/teachers/media/{tch.photo_filename}" if tch and tch.photo_filename else None
        sess = sess_map.get(c.id)
        cnt = online_cnts.get(sess.id, 0) if (sess and sess.status == "live") else 0
        result.append(
            build_class_out(
                c,
                ent=ents.get(c.id),
                vprog=progs.get(c.id),
                att=atts.get(c.id),
                teacher_photo_url=photo,
                live_participants_count=cnt,
                actual_started_at=sess.actual_started_at if sess else None,
                actual_ended_at=sess.actual_ended_at if sess else None,
            )
        )
    return result


def _load_student_academy_maps(
    db: Session, sid: int, cls: int
) -> tuple[
    list[AcademyClass],
    dict[int, AcademyClassEntitlement],
    dict[int, AcademyVideoProgress],
    dict[int, AcademyLiveAttendance],
]:
    from sqlalchemy import and_, or_
    from app.api.v1.live_classroom import _auto_close_abandoned_sessions

    _auto_close_abandoned_sessions(db)
    # Active authorized batch IDs for this student
    active_batch_ids = list(
        db.execute(
            select(BatchStudentMembership.batch_id)
            .join(
                CourseRegistration,
                CourseRegistration.id == BatchStudentMembership.registration_id,
            )
            .where(
                BatchStudentMembership.student_id == sid,
                BatchStudentMembership.is_active.is_(True),
                CourseRegistration.authorized_by_admin.is_(True),
                CourseRegistration.status == "enrolled",
            )
        ).scalars().all()
    )

    # Recorded classes remain untouched (class_level-based); live classes include ONLY:
    # 1) course-batch live classes where student belongs to the exact authorized active batch
    # 2) historical school-class live classes (is_course_batch_class=False & batch_id IS NULL)
    live_batch_cond = (
        and_(
            AcademyClass.class_type == "live",
            AcademyClass.batch_id.in_(active_batch_ids),
        )
        if active_batch_ids
        else False
    )
    classes = db.execute(
        select(AcademyClass)
        .where(
            AcademyClass.is_published.is_(True),
            or_(
                and_(AcademyClass.class_type == "recorded", AcademyClass.class_level == cls),
                and_(
                    AcademyClass.class_type == "live",
                    AcademyClass.is_course_batch_class.is_(False),
                    AcademyClass.batch_id.is_(None),
                    AcademyClass.course_id.is_(None),
                    AcademyClass.class_level == cls,
                ),
                live_batch_cond,
            ),
        )
        .order_by(AcademyClass.scheduled_at.asc().nullslast(), AcademyClass.created_at.desc())
    ).scalars().all()
    ents = {
        e.class_id: e
        for e in db.execute(
            select(AcademyClassEntitlement).where(AcademyClassEntitlement.student_id == sid)
        ).scalars().all()
    }
    progs = {
        p.class_id: p
        for p in db.execute(
            select(AcademyVideoProgress).where(AcademyVideoProgress.student_id == sid)
        ).scalars().all()
    }
    atts = {
        a.class_id: a
        for a in db.execute(
            select(AcademyLiveAttendance).where(AcademyLiveAttendance.student_id == sid)
        ).scalars().all()
    }
    return list(classes), ents, progs, atts


@router.get("/student/academy/landing", response_model=AcademyLandingResponse)
def get_academy_landing(
    subject: str | None = Query(default=None),
    board: str | None = Query(default=None),
    language: str | None = Query(default=None),
    search: str | None = Query(default=None),
    class_type: str | None = Query(default=None),
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
) -> AcademyLandingResponse:
    sid, cls, _ = _student_ctx(student)
    summary, _, _ = sync_student_rewards_and_progress(db, sid, cls)
    db.commit()

    classes, ents, progs, atts = _load_student_academy_maps(db, sid, cls)
    all_out = _build_enriched_class_outs(db, classes, ents, progs, atts)

    # Filter view items without dropping global counts
    q_low = (search or "").strip().lower()
    filtered: list[AcademyClassOut] = []
    for item in all_out:
        if item.status == "archived":
            continue
        if board and board != "all" and board != "All Boards":
            if _norm_board(item.board) != _norm_board(board) and item.board != "All Boards":
                continue
        if subject and subject != "all" and item.subject.lower() != subject.lower():
            continue
        if language and language in ("en", "ta") and item.language not in (language, "both"):
            continue
        if class_type and class_type in ("live", "recorded") and item.class_type != class_type:
            continue
        if q_low:
            hay = f"{item.title} {item.tamil_title} {item.subject} {item.chapter} {item.teacher_name}".lower()
            if q_low not in hay:
                continue
        filtered.append(item)

    live_classes = sorted(
        [c for c in filtered if c.class_type == "live" and c.status != "cancelled"],
        key=lambda x: (0 if x.status == "live" else 1 if x.status in ("scheduled", "published") else 2, x.scheduled_at.isoformat() if x.scheduled_at else "9999"),
    )
    recorded_classes = [
        c
        for c in filtered
        if c.class_type == "recorded"
        and c.status not in ("draft", "pending_review", "rejected", "archived", "cancelled")
    ]
    continue_watching = [
        c for c in all_out if c.class_type == "recorded" and 0 < c.watch_progress_percent < 100
    ]
    upcoming_sched = [
        c for c in all_out if c.class_type == "live" and c.status in ("scheduled", "live", "published")
    ]
    recommendations = recommend_academy_classes(filtered, limit=4)

    assigns = db.execute(
        select(AcademyAssignment).where(
            AcademyAssignment.is_published.is_(True),
            AcademyAssignment.class_level == cls,
        )
    ).scalars().all()
    subs = {
        s.assignment_id: s
        for s in db.execute(
            select(AcademySubmission).where(AcademySubmission.student_id == sid)
        ).scalars().all()
    }
    pending_hw = sum(1 for a in assigns if a.kind == "homework" and a.id not in subs)
    pending_qz = sum(1 for a in assigns if a.kind == "quiz" and a.id not in subs)

    unlocked_cnt = sum(1 for c in all_out if c.is_unlocked and c.status != "cancelled")
    completed_cnt = sum(1 for c in all_out if c.watch_completed or (c.attended and c.status in ("ended", "completed")))
    ongoing_cnt = len(continue_watching)

    return AcademyLandingResponse(
        available_xp=summary.available_xp,
        total_earned_xp=summary.total_xp,
        coins_balance=summary.coins_balance,
        level=summary.level,
        unlocked_count=unlocked_cnt,
        ongoing_count=ongoing_cnt,
        completed_count=completed_cnt,
        live_classes=live_classes,
        recorded_classes=recorded_classes,
        continue_watching=continue_watching,
        recommendations=recommendations,
        upcoming_schedule=upcoming_sched[:6],
        pending_homework_count=pending_hw,
        pending_quizzes_count=pending_qz,
    )


@router.get("/student/academy/my-classes", response_model=AcademyMyClassesResponse)
def get_academy_my_classes(
    subject: str | None = Query(default=None),
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
) -> AcademyMyClassesResponse:
    sid, cls, _ = _student_ctx(student)
    summary, _, _ = sync_student_rewards_and_progress(db, sid, cls)
    db.commit()

    classes, ents, progs, atts = _load_student_academy_maps(db, sid, cls)
    all_out = _build_enriched_class_outs(db, classes, ents, progs, atts)

    if subject and subject != "all":
        scoped = [c for c in all_out if c.subject.lower() == subject.lower()]
    else:
        scoped = all_out

    unlocked_list = [c for c in scoped if c.is_unlocked and c.status != "cancelled"]
    unlocked_recorded = [c for c in unlocked_list if c.class_type == "recorded"]
    unlocked_live = [c for c in unlocked_list if c.class_type == "live"]
    continue_watching = [c for c in unlocked_recorded if 0 < c.watch_progress_percent < 100]
    completed_classes = [
        c for c in unlocked_list if c.watch_completed or (c.attended and c.status in ("ended", "completed"))
    ]
    upcoming_enrolled = [
        c for c in unlocked_live if c.status in ("scheduled", "live", "published")
    ]

    assigns = db.execute(
        select(AcademyAssignment).where(
            AcademyAssignment.is_published.is_(True),
            AcademyAssignment.class_level == cls,
        )
    ).scalars().all()
    subs = {
        s.assignment_id: s
        for s in db.execute(
            select(AcademySubmission).where(AcademySubmission.student_id == sid)
        ).scalars().all()
    }
    hw_pending = sum(1 for a in assigns if a.kind == "homework" and a.id not in subs)
    hw_completed = sum(1 for a in assigns if a.kind == "homework" and a.id in subs)

    avg_view = (
        round(sum(c.watch_progress_percent for c in unlocked_recorded) / len(unlocked_recorded))
        if unlocked_recorded
        else 0
    )
    attended_live = sum(1 for c in unlocked_live if c.attended)
    att_pct = round((attended_live / len(unlocked_live)) * 100) if unlocked_live else 0

    quiz_subs = [
        (a, subs[a.id])
        for a in assigns
        if a.kind == "quiz" and a.id in subs and a.max_marks > 0
    ]
    avg_quiz = (
        round(
            sum(((s.teacher_marks if s.teacher_marks is not None else (s.auto_score or 0)) / a.max_marks) * 100 for a, s in quiz_subs)
            / len(quiz_subs)
        )
        if quiz_subs
        else 0
    )

    return AcademyMyClassesResponse(
        available_xp=summary.available_xp,
        total_earned_xp=summary.total_xp,
        level=summary.level,
        unlocked_count=len(unlocked_list),
        completed_count=len(completed_classes),
        upcoming_count=len(upcoming_enrolled),
        homework_pending_count=hw_pending,
        homework_completed_count=hw_completed,
        overall_viewing_percent=avg_view,
        attendance_percent=att_pct,
        avg_quiz_score_percent=avg_quiz,
        continue_watching=continue_watching,
        unlocked_recorded=unlocked_recorded,
        unlocked_live=unlocked_live,
        completed_classes=completed_classes,
        upcoming_enrolled=upcoming_enrolled,
        recommendations=recommend_academy_classes(all_out, limit=4),
    )


@router.get("/student/academy/schedule", response_model=list[AcademyClassOut])
def get_academy_schedule(
    subject: str | None = Query(default=None),
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
) -> list[AcademyClassOut]:
    sid, cls, _ = _student_ctx(student)
    classes, ents, progs, atts = _load_student_academy_maps(db, sid, cls)
    all_out = _build_enriched_class_outs(db, classes, ents, progs, atts)
    out = []
    for c in all_out:
        if c.class_type != "live" and c.scheduled_at is None:
            continue
        if subject and subject != "all" and c.subject.lower() != subject.lower():
            continue
        out.append(c)
    return out


@router.post("/student/academy/classes/{class_id}/unlock", response_model=AcademyUnlockResponse)
def unlock_academy_class(
    class_id: int,
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
) -> AcademyUnlockResponse:
    sid, cls, _ = _student_ctx(student)
    ok, already, deducted, avail_xp, total_xp, msg = atomic_unlock_academy_class(
        db, student_id=sid, class_level=cls, class_id=class_id
    )
    return AcademyUnlockResponse(
        unlocked=ok,
        already_unlocked=already,
        xp_deducted=deducted,
        available_xp=avail_xp,
        total_earned_xp=total_xp,
        message=msg,
    )


@router.get("/student/academy/videos/{class_id}/play-token", response_model=AcademyVideoTokenResponse)
def get_protected_video_token(
    class_id: int,
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
) -> AcademyVideoTokenResponse:
    sid, cls, _ = _student_ctx(student)
    cls_obj = db.get(AcademyClass, class_id)
    if (
        cls_obj is None
        or not cls_obj.is_published
        or cls_obj.class_level != cls
        or cls_obj.status in ("draft", "pending_review", "rejected", "archived", "cancelled")
    ):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Class video not found.")
    if not cls_obj.video_url:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No video uploaded for this class.")

    ent = db.execute(
        select(AcademyClassEntitlement).where(
            AcademyClassEntitlement.student_id == sid,
            AcademyClassEntitlement.class_id == class_id,
            AcademyClassEntitlement.status == "active",
        )
    ).scalar_one_or_none()
    if ent is None:
        if cls_obj.required_xp == 0:
            ok, _, _, _, _, err = atomic_unlock_academy_class(
                db, student_id=sid, class_level=cls, class_id=class_id
            )
            if not ok:
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=err)
        else:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Unlock this class using Available XP before watching the protected video.",
            )

    vp = db.execute(
        select(AcademyVideoProgress).where(
            AcademyVideoProgress.student_id == sid,
            AcademyVideoProgress.class_id == class_id,
        )
    ).scalar_one_or_none()

    if cls_obj.video_url.startswith(("http://", "https://")):
        return AcademyVideoTokenResponse(
            stream_url=cls_obj.video_url,
            last_position_sec=vp.last_position_sec if vp else 0.0,
        )

    tok = create_video_stream_token(sid, class_id, role="student")
    return AcademyVideoTokenResponse(
        stream_url=f"/academy/media/video/{class_id}/stream?token={tok}",
        last_position_sec=vp.last_position_sec if vp else 0.0,
    )


@router.post("/student/academy/videos/{class_id}/progress")
def save_recorded_video_progress(
    class_id: int,
    payload: AcademyVideoProgressRequest,
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
) -> dict[str, Any]:
    sid, cls, _ = _student_ctx(student)
    cls_obj = db.get(AcademyClass, class_id)
    if cls_obj is None or not cls_obj.is_published or cls_obj.class_level != cls:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Class not found.")

    ent = db.execute(
        select(AcademyClassEntitlement).where(
            AcademyClassEntitlement.student_id == sid,
            AcademyClassEntitlement.class_id == class_id,
            AcademyClassEntitlement.status == "active",
        )
    ).scalar_one_or_none()
    if ent is None and cls_obj.required_xp > 0:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Unlock class first.")

    dur = max(1.0, payload.duration_sec or float(cls_obj.duration_minutes * 60))
    pct = max(0, min(100, round((payload.position_sec / dur) * 100)))
    just_completed = pct >= 85

    existing_vp = db.execute(
        select(AcademyVideoProgress).where(
            AcademyVideoProgress.student_id == sid,
            AcademyVideoProgress.class_id == class_id,
        )
    ).scalar_one_or_none()
    merged_pct = max(existing_vp.progress_percent, pct) if existing_vp else pct
    merged_completed = bool((existing_vp and existing_vp.completed) or just_completed)

    now_utc = datetime.now(timezone.utc)
    stmt = (
        pg_insert(AcademyVideoProgress)
        .values(
            student_id=sid,
            class_id=class_id,
            last_position_sec=payload.position_sec,
            duration_sec=dur,
            progress_percent=merged_pct,
            completed=merged_completed,
            first_accessed_at=now_utc,
        )
        .on_conflict_do_update(
            index_elements=["student_id", "class_id"],
            set_={
                "last_position_sec": payload.position_sec,
                "duration_sec": dur,
                "progress_percent": merged_pct,
                "completed": merged_completed,
                "first_accessed_at": func.coalesce(AcademyVideoProgress.first_accessed_at, now_utc),
                "updated_at": now_utc,
            },
        )
    )
    db.execute(stmt)
    db.flush()
    vp = db.execute(
        select(AcademyVideoProgress)
        .where(
            AcademyVideoProgress.student_id == sid,
            AcademyVideoProgress.class_id == class_id,
        )
        .execution_options(populate_existing=True)
    ).scalar_one()

    xp_earned = 0
    if vp.completed and cls_obj.reward_xp > 0:
        existing_reward = db.execute(
            select(AcademyXpTransaction).where(
                AcademyXpTransaction.student_id == sid,
                AcademyXpTransaction.class_id == class_id,
                AcademyXpTransaction.tx_type == "reward",
                AcademyXpTransaction.description.like("Completed Academy video lesson:%"),
            )
        ).scalar_one_or_none()
        if existing_reward is None:
            xp_earned = cls_obj.reward_xp
            db.add(
                AcademyXpTransaction(
                    student_id=sid,
                    class_id=class_id,
                    tx_type="reward",
                    amount=xp_earned,
                    description=f"Completed Academy video lesson: {cls_obj.title}",
                )
            )

    db.flush()
    summary, _, _ = sync_student_rewards_and_progress(db, sid, cls)
    db.commit()
    return {
        "progress_percent": vp.progress_percent,
        "completed": vp.completed,
        "xp_earned": xp_earned,
        "available_xp": summary.available_xp,
        "total_earned_xp": summary.total_xp,
    }


@router.get("/academy/media/video/{class_id}/stream")
def stream_protected_video(
    class_id: int,
    request: Request,
    token: str = Query(default=""),
    range_header: str | None = Header(default=None, alias="Range"),
    db: Session = Depends(get_db),
):
    """Protected HTTP Range (206 Partial Content) video streamer requiring signed active entitlement token."""
    claims = verify_video_stream_token(token, class_id)
    if claims is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Valid playback token is required to stream protected Academy video.",
        )

    cls_obj = db.get(AcademyClass, class_id)
    if cls_obj is None or not cls_obj.video_url:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Video not found.")

    if claims.get("role") == "student":
        if not cls_obj.is_published or cls_obj.status in ("draft", "pending_review", "rejected", "archived", "cancelled"):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Video not found.")
        sid = int(claims["sid"])
        stu_row = db.get(Student, sid)
        if stu_row is None or stu_row.class_level != cls_obj.class_level:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Class mismatch for video stream.")
        ent = db.execute(
            select(AcademyClassEntitlement).where(
                AcademyClassEntitlement.student_id == sid,
                AcademyClassEntitlement.class_id == class_id,
                AcademyClassEntitlement.status == "active",
            )
        ).scalar_one_or_none()
        if ent is None and cls_obj.required_xp > 0:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Active entitlement required.")

    raw_name = Path(cls_obj.video_url).name
    video_path = (ACADEMY_VIDEOS_DIR / raw_name).resolve()
    eff_range = range_header or request.headers.get("range")

    def _parse_range(total_len: int) -> tuple[int, int] | None:
        if not eff_range:
            return None
        m = re.match(r"bytes=(\d+)-(\d*)", eff_range.strip())
        if not m:
            return None
        start = int(m.group(1))
        end = int(m.group(2)) if m.group(2) else min(total_len - 1, start + 1024 * 1024 - 1)
        if start >= total_len or end < start:
            raise HTTPException(status_code=416, detail="Requested range not satisfiable.")
        return start, min(end, total_len - 1)

    if str(video_path).startswith(str(ACADEMY_VIDEOS_DIR)) and video_path.exists():
        file_size = video_path.stat().st_size
        media_type = "video/webm" if video_path.suffix.lower() == ".webm" else "video/mp4"
        rng = _parse_range(file_size)
        if rng:
            start, end = rng
            chunk_len = (end - start) + 1

            def _iter_range():
                with open(video_path, "rb") as f:
                    f.seek(start)
                    rem = chunk_len
                    while rem > 0:
                        buf = f.read(min(65536, rem))
                        if not buf:
                            break
                        rem -= len(buf)
                        yield buf

            headers = {
                "Content-Range": f"bytes {start}-{end}/{file_size}",
                "Accept-Ranges": "bytes",
                "Content-Length": str(chunk_len),
                "Cache-Control": "private, no-store",
            }
            return StreamingResponse(_iter_range(), status_code=206, media_type=media_type, headers=headers)
        return FileResponse(
            video_path,
            media_type=media_type,
            headers={"Accept-Ranges": "bytes", "Cache-Control": "private, no-store"},
        )

    blob = db.execute(
        select(AcademyMediaBlob).where(AcademyMediaBlob.storage_key == raw_name)
    ).scalar_one_or_none()
    if blob is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Video file missing on server.")

    raw_bytes = bytes(blob.content_bytes or b"")
    file_size = len(raw_bytes)
    media_type = blob.mime_type or ("video/webm" if raw_name.lower().endswith(".webm") else "video/mp4")
    rng = _parse_range(file_size)
    if rng:
        start, end = rng
        slice_bytes = raw_bytes[start : end + 1]
        return Response(
            content=slice_bytes,
            status_code=206,
            media_type=media_type,
            headers={
                "Content-Range": f"bytes {start}-{end}/{file_size}",
                "Accept-Ranges": "bytes",
                "Content-Length": str(len(slice_bytes)),
                "Cache-Control": "private, no-store",
            },
        )
    return Response(
        content=raw_bytes,
        media_type=media_type,
        headers={
            "Accept-Ranges": "bytes",
            "Content-Length": str(file_size),
            "Cache-Control": "private, no-store",
        },
    )


@router.get("/academy/assets/{kind}/{filename}")
def get_academy_asset(kind: str, filename: str, db: Session = Depends(get_db)):
    """Serve uploaded Academy thumbnails and material PDFs cleanly with traversal defense + DB blob fallback."""
    safe = Path(filename).name
    if not safe or safe != filename or ".." in safe:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found.")
    base_dir = ACADEMY_THUMBS_DIR if kind == "thumbs" else ACADEMY_MATERIALS_DIR if kind == "materials" else None
    if base_dir is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invalid asset bucket.")
    target = (base_dir / safe).resolve()
    if str(target).startswith(str(base_dir)) and target.exists():
        return FileResponse(target, headers={"Cache-Control": "public, max-age=3600"})
    blob = db.execute(
        select(AcademyMediaBlob).where(AcademyMediaBlob.storage_key == safe)
    ).scalar_one_or_none()
    if blob is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found.")
    return Response(
        content=bytes(blob.content_bytes or b""),
        media_type=blob.mime_type or "application/octet-stream",
        headers={"Cache-Control": "public, max-age=3600"},
    )


# ── LIVE CLASS DOUBTS + WEBRTC SIGNALING ─────────────────────────────────────


@router.get("/student/academy/live/{class_id}/doubts", response_model=list[AcademyLiveDoubtOut])
def list_live_class_doubts(
    class_id: int,
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
) -> list[AcademyLiveDoubtOut]:
    sid, _, _ = _student_ctx(student)
    cls_obj = db.get(AcademyClass, class_id)
    if cls_obj is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Live class not found.")
    if cls_obj.is_course_batch_class or cls_obj.batch_id is not None or cls_obj.course_id is not None:
        ok, reason, _, _ = verify_student_course_batch_live_access(db, student_id=sid, academy_class=cls_obj)
        if not ok:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=reason)
    rows = db.execute(
        select(AcademyLiveDoubt)
        .where(AcademyLiveDoubt.class_id == class_id)
        .order_by(AcademyLiveDoubt.created_at.desc())
    ).scalars().all()
    # Student sees approved/answered public doubts AND their own pending doubts (moderated safety)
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
        if d.status in ("approved", "answered") or d.student_id == sid
    ]


@router.post("/student/academy/live/{class_id}/doubts", response_model=AcademyLiveDoubtOut)
async def submit_live_doubt(
    class_id: int,
    payload: AcademyDoubtCreateRequest,
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
) -> AcademyLiveDoubtOut:
    sid, cls, name = _student_ctx(student)
    cls_obj = db.get(AcademyClass, class_id)
    if cls_obj is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Live class not found.")
    if cls_obj.is_course_batch_class or cls_obj.batch_id is not None or cls_obj.course_id is not None:
        ok, reason, _, _ = verify_student_course_batch_live_access(db, student_id=sid, academy_class=cls_obj)
        if not ok:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=reason)
    elif cls_obj.class_level != cls:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Live class not found.")
    doubt = AcademyLiveDoubt(
        class_id=class_id,
        student_id=sid,
        student_name=name,
        question_text=payload.question_text.strip(),
        status="pending",
    )
    db.add(doubt)
    db.commit()
    db.refresh(doubt)
    await academy_live_hub.send_to_teachers(class_id, {"type": "doubts_refresh"})
    return AcademyLiveDoubtOut(
        id=doubt.id,
        class_id=doubt.class_id,
        student_id=doubt.student_id,
        student_name=doubt.student_name,
        question_text=doubt.question_text,
        status=doubt.status,
        teacher_reply=doubt.teacher_reply,
        created_at=doubt.created_at,
    )


@router.websocket("/academy/ws/live/{class_id}")
async def academy_live_websocket(
    websocket: WebSocket,
    class_id: int,
    token: str = Query(default=""),
):
    """
    Authenticated WebRTC signaling + whiteboard + hand-raise socket for Teacher (admin) and Students.
    Rejects unauthenticated or un-entitled connections.
    """
    settings = get_settings()
    try:
        claims = decode_verified_token(token, settings)
    except HTTPException:
        await websocket.close(code=1008)
        return

    role_claim = str(claims.get("role") or "")
    peer_id: str
    participant: LiveParticipant

    with SessionLocal() as db:
        cls_obj = db.get(AcademyClass, class_id)
        if cls_obj is None or cls_obj.class_type != "live":
            await websocket.close(code=1008)
            return

        if role_claim == "admin":
            jti = claims.get("jti")
            sess = (
                db.execute(
                    select(AdminSession).where(
                        AdminSession.jti == jti,
                        AdminSession.is_revoked.is_(False),
                    )
                ).scalar_one_or_none()
                if jti
                else None
            )
            if sess is None and jti:
                await websocket.close(code=1008)
                return
            peer_id = f"teacher_{claims.get('admin_id', 1)}"
            participant = LiveParticipant(
                peer_id=peer_id,
                role="teacher",
                user_id=int(claims.get("admin_id", 1)),
                name=str(cls_obj.teacher_name or claims.get("sub") or "Teacher"),
                ws=websocket,
                mic_permitted=True,
            )
        elif role_claim == "student":
            sid = int(claims["student_id"])
            cls_lvl = int(claims["class_level"])
            if not cls_obj.is_published:
                await websocket.close(code=1008)
                return
            if cls_obj.is_course_batch_class or cls_obj.batch_id is not None or cls_obj.course_id is not None:
                ok, _, _, _ = verify_student_course_batch_live_access(db, student_id=sid, academy_class=cls_obj)
                if not ok:
                    await websocket.close(code=1008)
                    return
            else:
                if cls_obj.class_level != cls_lvl:
                    await websocket.close(code=1008)
                    return
                ent = db.execute(
                    select(AcademyClassEntitlement).where(
                        AcademyClassEntitlement.student_id == sid,
                        AcademyClassEntitlement.class_id == class_id,
                        AcademyClassEntitlement.status == "active",
                    )
                ).scalar_one_or_none()
                if ent is None and cls_obj.required_xp > 0:
                    await websocket.close(code=1008)
                    return
                if ent is None and cls_obj.required_xp == 0:
                    atomic_unlock_academy_class(db, student_id=sid, class_level=cls_lvl, class_id=class_id)

            att = db.execute(
                select(AcademyLiveAttendance).where(
                    AcademyLiveAttendance.student_id == sid,
                    AcademyLiveAttendance.class_id == class_id,
                )
            ).scalar_one_or_none()
            session_started_at = datetime.now(timezone.utc)
            if att is None:
                db.add(AcademyLiveAttendance(student_id=sid, class_id=class_id, rejoin_count=0, connected_seconds=0))
            else:
                att.left_at = None
                att.rejoin_count = int(att.rejoin_count or 0) + 1
            db.commit()

            peer_id = f"student_{sid}"
            participant = LiveParticipant(
                peer_id=peer_id,
                role="student",
                user_id=sid,
                name=str(claims.get("name", "Student")),
                ws=websocket,
                mic_permitted=False,
            )
        else:
            await websocket.close(code=1008)
            return

    await academy_live_hub.connect(class_id, participant)
    try:
        while True:
            msg = await websocket.receive_json()
            if isinstance(msg, dict):
                if participant.role == "student" and msg.get("type") == "raise_hand":
                    with SessionLocal() as db:
                        att = db.execute(
                            select(AcademyLiveAttendance).where(
                                AcademyLiveAttendance.student_id == participant.user_id,
                                AcademyLiveAttendance.class_id == class_id,
                            )
                        ).scalar_one_or_none()
                        if att:
                            att.hand_raised = bool(msg.get("raised", True))
                            db.commit()
                await academy_live_hub.handle_message(class_id, participant, msg)
    except WebSocketDisconnect:
        pass
    finally:
        if participant.role == "student":
            with SessionLocal() as db:
                att = db.execute(
                    select(AcademyLiveAttendance).where(
                        AcademyLiveAttendance.student_id == participant.user_id,
                        AcademyLiveAttendance.class_id == class_id,
                    )
                ).scalar_one_or_none()
                if att:
                    now_utc = datetime.now(timezone.utc)
                    att.left_at = now_utc
                    anchor = session_started_at if "session_started_at" in locals() else att.joined_at
                    delta_sec = max(1, int((now_utc - anchor).total_seconds()))
                    att.connected_seconds = int(att.connected_seconds or 0) + delta_sec
                    delta_min = max(1, round(att.connected_seconds / 60.0))
                    att.attended_minutes = max(att.attended_minutes, delta_min)
                    db.commit()
        await academy_live_hub.disconnect(class_id, peer_id)


# ── HOMEWORK & QUIZZES ───────────────────────────────────────────────────────


@router.get("/student/academy/assignments", response_model=list[AcademyAssignmentOut])
def list_student_assignments(
    kind: str | None = Query(default=None),
    subject: str | None = Query(default=None),
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
) -> list[AcademyAssignmentOut]:
    sid, cls, _ = _student_ctx(student)
    q = select(AcademyAssignment).where(
        AcademyAssignment.is_published.is_(True),
        AcademyAssignment.class_level == cls,
    )
    if kind and kind in ("homework", "quiz"):
        q = q.where(AcademyAssignment.kind == kind)
    if subject and subject != "all":
        q = q.where(func.lower(AcademyAssignment.subject) == subject.lower())
    rows = db.execute(q.order_by(AcademyAssignment.created_at.desc())).scalars().all()
    subs = {
        s.assignment_id: s
        for s in db.execute(
            select(AcademySubmission).where(AcademySubmission.student_id == sid)
        ).scalars().all()
    }
    return [build_assignment_out(a, subs.get(a.id)) for a in rows]


_ALLOWED_WORKSHEET = {".pdf", ".png", ".jpg", ".jpeg", ".webp", ".doc", ".docx", ".txt"}


@router.post("/student/academy/upload-worksheet")
async def student_upload_worksheet(
    file: UploadFile = File(...),
    student: dict[str, Any] = Depends(require_student),
) -> dict[str, str]:
    sid, _, _ = _student_ctx(student)
    raw_name = Path(file.filename or "worksheet.pdf").name
    ext = Path(raw_name).suffix.lower()
    if ext not in _ALLOWED_WORKSHEET:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported worksheet file type. Upload PDF, image, or document.",
        )
    data = await file.read()
    if len(data) > 10 * 1024 * 1024:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Worksheet file exceeds 10 MB limit.",
        )
    safe_name = f"ws_s{sid}_{uuid.uuid4().hex[:10]}{ext}"
    ACADEMY_MATERIALS_DIR.mkdir(parents=True, exist_ok=True)
    (ACADEMY_MATERIALS_DIR / safe_name).write_bytes(data)
    return {
        "url": f"/academy/assets/materials/{safe_name}",
        "filename": raw_name,
    }


@router.post("/student/academy/assignments/{assignment_id}/homework", response_model=AcademySubmissionResultResponse)
def submit_academy_homework(
    assignment_id: int,
    payload: AcademyHomeworkSubmitRequest,
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
) -> AcademySubmissionResultResponse:
    sid, cls, _ = _student_ctx(student)
    assign = db.get(AcademyAssignment, assignment_id)
    if assign is None or not assign.is_published or assign.class_level != cls or assign.kind != "homework":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Homework assignment not found.")

    if not payload.text_answer.strip() and not payload.attachment_url and not payload.answers:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Provide an answer or worksheet upload.")

    existing = db.execute(
        select(AcademySubmission).where(
            AcademySubmission.assignment_id == assignment_id,
            AcademySubmission.student_id == sid,
        )
    ).scalar_one_or_none()

    xp_earned = 0
    if existing is None:
        xp_earned = min(20, assign.xp_reward) if assign.xp_reward > 0 else 0
        sub = AcademySubmission(
            assignment_id=assignment_id,
            student_id=sid,
            answers_json=payload.answers,
            text_answer=payload.text_answer.strip(),
            attachment_url=payload.attachment_url,
            status="submitted",
            xp_awarded=xp_earned,
        )
        db.add(sub)
        if xp_earned > 0:
            db.add(
                AcademyXpTransaction(
                    student_id=sid,
                    class_id=assign.academy_class_id,
                    tx_type="reward",
                    amount=xp_earned,
                    description=f"Submitted Academy homework: {assign.title}",
                )
            )
    else:
        sub = existing
        sub.text_answer = payload.text_answer.strip()
        sub.attachment_url = payload.attachment_url or sub.attachment_url
        sub.answers_json = payload.answers or sub.answers_json

    db.flush()
    summary, _, _ = sync_student_rewards_and_progress(db, sid, cls)
    db.commit()
    db.refresh(sub)

    return AcademySubmissionResultResponse(
        assignment_id=assign.id,
        status=sub.status,
        auto_score=sub.auto_score,
        max_marks=assign.max_marks,
        xp_earned=xp_earned,
        available_xp=summary.available_xp,
        total_earned_xp=summary.total_xp,
        message=(
            f"Homework submitted cleanly! +{xp_earned} XP earned; teacher feedback coming soon!"
            if xp_earned > 0
            else "Homework updated cleanly!"
        ),
        assignment=build_assignment_out(assign, sub),
    )


@router.post("/student/academy/assignments/{assignment_id}/quiz", response_model=AcademySubmissionResultResponse)
def submit_academy_quiz(
    assignment_id: int,
    payload: AcademyQuizSubmitRequest,
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
) -> AcademySubmissionResultResponse:
    sid, cls, _ = _student_ctx(student)
    assign = db.get(AcademyAssignment, assignment_id)
    if assign is None or not assign.is_published or assign.class_level != cls or assign.kind != "quiz":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Academy quiz not found.")

    questions = list(assign.questions_json or [])
    if not questions:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Quiz has no questions.")

    earned_marks = 0
    total_obj_marks = 0
    has_subjective = False
    for idx, q in enumerate(questions):
        qtype = str(q.get("question_type") or "mcq")
        qmarks = int(q.get("marks") or 1)
        ans = payload.answers[idx] if idx < len(payload.answers) else None
        if qtype in ("mcq", "true_false"):
            total_obj_marks += qmarks
            corr = q.get("correct_index")
            if ans is not None and corr is not None and int(ans) == int(corr):
                earned_marks += qmarks
        else:
            has_subjective = True
            exp = str(q.get("expected_answer") or "").strip().lower()
            if exp and isinstance(ans, str) and ans.strip().lower() == exp:
                earned_marks += qmarks

    scaled_score = (
        round((earned_marks / max(1, assign.max_marks)) * assign.max_marks)
        if not has_subjective
        else earned_marks
    )

    existing = db.execute(
        select(AcademySubmission).where(
            AcademySubmission.assignment_id == assignment_id,
            AcademySubmission.student_id == sid,
        )
    ).scalar_one_or_none()

    xp_earned = 0
    pct = round((scaled_score / max(1, assign.max_marks)) * 100)
    eligible_for_xp = pct >= 50 or (has_subjective and len(payload.answers) >= len(questions))

    if existing is None:
        if eligible_for_xp and assign.xp_reward > 0:
            xp_earned = assign.xp_reward
        sub = AcademySubmission(
            assignment_id=assignment_id,
            student_id=sid,
            answers_json=payload.answers,
            auto_score=scaled_score,
            teacher_marks=scaled_score if not has_subjective else None,
            status="graded" if not has_subjective else "submitted",
            xp_awarded=xp_earned,
        )
        db.add(sub)
        if xp_earned > 0:
            db.add(
                AcademyXpTransaction(
                    student_id=sid,
                    class_id=assign.academy_class_id,
                    tx_type="reward",
                    amount=xp_earned,
                    description=f"Completed Academy quiz: {assign.title}",
                )
            )
    else:
        sub = existing
        sub.answers_json = payload.answers
        sub.auto_score = max(sub.auto_score or 0, scaled_score)

    db.flush()
    summary, _, _ = sync_student_rewards_and_progress(db, sid, cls)
    db.commit()
    db.refresh(sub)

    return AcademySubmissionResultResponse(
        assignment_id=assign.id,
        status=sub.status,
        auto_score=sub.auto_score,
        max_marks=assign.max_marks,
        xp_earned=xp_earned,
        available_xp=summary.available_xp,
        total_earned_xp=summary.total_xp,
        message=(
            f"Quiz completed! Score: {scaled_score}/{assign.max_marks} ({pct}%)"
            + (f" • +{xp_earned} XP earned!" if xp_earned > 0 else "")
        ),
        assignment=build_assignment_out(assign, sub),
    )
