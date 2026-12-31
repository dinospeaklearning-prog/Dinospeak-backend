"""Step 5 Live Classroom APIs: Vercel-safe PostgreSQL signaling, WebRTC coordinator, chat, raise-hand & Admin monitoring."""

from datetime import datetime, timedelta, timezone
import json
import time
from typing import Any
import urllib.request
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import decode_verified_token, require_admin, require_student, require_teacher
from app.db.session import get_db
from app.models.academy import (
    AcademyClass,
    AcademyClassEntitlement,
    AcademyLiveAttendance,
    AcademyLiveChatMessage,
    AcademyLiveParticipant,
    AcademyLiveQuiz,
    AcademyLiveSession,
    AcademyLiveSignal,
)
from app.models.courses import BatchStudentMembership, Course, CourseBatch, CourseRegistration
from app.models.student import Student
from app.models.teacher import AcademyClassHistory, TeacherAccount, TeacherClassAssignment
from app.schemas.live_classroom import (
    AdminLiveMonitorClassItem,
    AdminLiveMonitorDetailOut,
    AdminLiveOverviewOut,
    EndLiveClassRequest,
    LiveChatModerateRequest,
    LiveChatMessageOut,
    LiveChatSendRequest,
    LiveParticipantOut,
    LiveRaiseHandRequest,
    LiveSessionInfoOut,
    LiveSignalOut,
    LiveSignalSendRequest,
    LiveSyncResponse,
    StudentLiveSyncRequest,
    StudentWaitingRoomOut,
    TeacherLiveSyncRequest,
    TeacherParticipantActionRequest,
    TeacherStartLiveRequest,
)
from app.services.academy_service import atomic_unlock_academy_class
from app.services.courses_service import verify_student_course_batch_live_access
from app.services.games_service import get_students_total_xp_batch
from app.services.mastery_service import finalize_quiz_mastery_for_participants
from app.services.step6_service import recalculate_session_attendance, serialize_live_quiz_state

IST_ZONE = ZoneInfo("Asia/Kolkata")
MAX_TESTED_P2P_PARTICIPANTS = 12
STALE_STUDENT_HEARTBEAT_SEC = 25
TEACHER_ABANDON_TIMEOUT_SEC = 900  # 15 minutes without teacher heartbeat closes abandoned session

# Simple in-memory spam guard (per session+peer) bounded to last 10s
_CHAT_RATE_WINDOW: dict[str, list[float]] = {}

router = APIRouter(tags=["live-classroom"])


@router.get("/live/ice-servers")
def get_live_webrtc_ice_servers(
    authorization: str | None = Header(default=None),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    """Return validated STUN/TURN ICE server configuration without embedding TURN secrets in frontend builds."""
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")
    tok = authorization.split(" ", 1)[1].strip()
    claims = decode_verified_token(tok, settings)
    if claims.get("role") not in ("teacher", "student", "admin"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Authorized role required.")

    servers: list[dict[str, Any]] = [
        {"urls": "stun:stun.l.google.com:19302"},
        {"urls": "stun:stun1.l.google.com:19302"},
        {"urls": "stun:stun2.l.google.com:19302"},
        {"urls": "stun:stun.cloudflare.com:3478"},
    ]
    has_turn = False

    raw_json = (settings.WEBRTC_ICE_SERVERS_JSON or "").strip()
    if raw_json:
        try:
            parsed = json.loads(raw_json)
            if isinstance(parsed, list):
                for item in parsed:
                    if isinstance(item, dict) and item.get("urls"):
                        urls_val = item["urls"]
                        urls_str = " ".join(urls_val) if isinstance(urls_val, list) else str(urls_val)
                        if "turn:" in urls_str or "turns:" in urls_str:
                            has_turn = True
                        servers.append(item)
        except Exception:
            pass

    if not has_turn and settings.METERED_TURN_DOMAIN and settings.METERED_TURN_API_KEY:
        try:
            domain = settings.METERED_TURN_DOMAIN.strip().rstrip("/")
            url = f"https://{domain}/api/v1/turn/credentials?apiKey={settings.METERED_TURN_API_KEY.strip()}"
            req = urllib.request.Request(url, headers={"User-Agent": "DinoSpeak-WebRTC/1.0"})
            with urllib.request.urlopen(req, timeout=4) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                if isinstance(data, list):
                    for item in data:
                        if isinstance(item, dict) and item.get("urls"):
                            urls_val = item["urls"]
                            urls_str = " ".join(urls_val) if isinstance(urls_val, list) else str(urls_val)
                            if "turn:" in urls_str or "turns:" in urls_str:
                                has_turn = True
                            servers.append(item)
        except Exception:
            pass

    return {
        "iceServers": servers,
        "iceCandidatePoolSize": 4,
        "has_turn": has_turn,
    }


def _as_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def _teacher_photo_url(teacher: TeacherAccount | None) -> str | None:
    if teacher and teacher.photo_filename:
        return f"/admin/teachers/media/{teacher.photo_filename}"
    return None


def _resolve_course_batch_meta(
    db: Session, cls: AcademyClass
) -> tuple[bool, str, str, str, int, int]:
    """Return (is_course_batch, course_name, batch_name, batch_code, assigned_count, effective_cap)."""
    is_cb = bool(getattr(cls, "is_course_batch_class", False) or getattr(cls, "batch_id", None))
    course = db.get(Course, cls.course_id) if getattr(cls, "course_id", None) else None
    batch = db.get(CourseBatch, cls.batch_id) if getattr(cls, "batch_id", None) else None
    if is_cb and batch is not None:
        course_name = course.name if course else cls.subject
        batch_name = batch.batch_name
        batch_code = batch.batch_code
        assigned_cnt = int(
            db.execute(
                select(func.count(BatchStudentMembership.id)).where(
                    BatchStudentMembership.batch_id == batch.id,
                    BatchStudentMembership.is_active.is_(True),
                )
            ).scalar_one()
        )
        cap = max(1, min(int(batch.capacity or assigned_cnt or 1), MAX_TESTED_P2P_PARTICIPANTS))
        return True, course_name, batch_name, batch_code, assigned_cnt, cap

    ent_cnt = int(
        db.execute(
            select(func.count(AcademyClassEntitlement.id)).where(
                AcademyClassEntitlement.class_id == cls.id,
                AcademyClassEntitlement.status == "active",
            )
        ).scalar_one()
    )
    cap = min(max(1, int(getattr(cls, "max_participants", 40) or 40)), MAX_TESTED_P2P_PARTICIPANTS)
    return False, cls.subject, "", "", ent_cnt, cap


def _get_assigned_teacher(db: Session, class_id: int) -> TeacherAccount | None:
    assign = db.execute(
        select(TeacherClassAssignment).where(TeacherClassAssignment.academy_class_id == class_id)
    ).scalar_one_or_none()
    if assign is None:
        return None
    return db.get(TeacherAccount, assign.teacher_id)


def is_teacher_start_window_open(cls: AcademyClass, now_utc: datetime | None = None) -> tuple[bool, str]:
    """Return (allowed, reason) for whether a live class is within the permitted starting window."""
    now = now_utc or datetime.now(timezone.utc)
    st = (cls.status or "").lower()
    if not cls.is_published or st == "draft":
        return False, "Class is still a Draft and must be published by Admin first."
    if cls.class_type != "live":
        return False, "Only Live classes can start a live classroom."
    if st in {"cancelled", "completed", "ended", "archived"}:
        return False, f"Cannot start a {st} class."
    if st == "live":
        return True, "Live session already active."
    if cls.scheduled_at is None:
        return True, "Ready to start live class."

    sched_utc = _as_utc(cls.scheduled_at)
    assert sched_utc is not None
    now_ist = now.astimezone(IST_ZONE)
    sched_ist = sched_utc.astimezone(IST_ZONE)

    # Permitted on scheduled IST calendar date OR within 60 minutes before scheduled start
    if sched_ist.date() == now_ist.date():
        return True, "Scheduled for today — ready to start Live Classroom."
    if (sched_utc - timedelta(minutes=60)) <= now:
        return True, "Within starting window — ready to start Live Classroom."
    return (
        False,
        f"Available on {sched_ist.strftime('%d %b %Y')} or within 60 minutes of start time ({sched_ist.strftime('%I:%M %p')} IST).",
    )


def _auto_close_abandoned_sessions(db: Session, class_id: int | None = None) -> None:
    """Safely close sessions left abandoned with zero teacher heartbeat for >15 minutes (does NOT close on scheduled end_at)."""
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(seconds=TEACHER_ABANDON_TIMEOUT_SEC)
    q = select(AcademyLiveSession).where(
        AcademyLiveSession.status == "live",
        AcademyLiveSession.teacher_heartbeat_at < cutoff,
    )
    if class_id is not None:
        q = q.where(AcademyLiveSession.class_id == class_id)
    abandoned = db.execute(q).scalars().all()
    if not abandoned:
        return
    for sess in abandoned:
        sess.status = "ended"
        sess.actual_ended_at = now
        sess.ended_by_role = "system_timeout"
        sess.end_reason = "Session closed automatically after extended teacher disconnection."
        cls = db.get(AcademyClass, sess.class_id)
        if cls and (cls.status or "").lower() == "live":
            cls.status = "completed"
        parts = db.execute(
            select(AcademyLiveParticipant).where(
                AcademyLiveParticipant.session_id == sess.id,
                AcademyLiveParticipant.is_online.is_(True),
            )
        ).scalars().all()
        for p in parts:
            p.is_online = False
            p.left_at = now
        if cls is not None:
            recalculate_session_attendance(db, sess, cls)
        db.add(
            AcademyLiveSignal(
                session_id=sess.id,
                from_peer_id=sess.teacher_peer_id,
                to_peer_id="*",
                signal_type="class_ended",
                payload_json={"reason": sess.end_reason, "ended_by": "system_timeout"},
            )
        )
    db.commit()


def _prune_stale_students(db: Session, sess: AcademyLiveSession, now: datetime) -> None:
    cutoff = now - timedelta(seconds=STALE_STUDENT_HEARTBEAT_SEC)
    stale = db.execute(
        select(AcademyLiveParticipant).where(
            AcademyLiveParticipant.session_id == sess.id,
            AcademyLiveParticipant.role == "student",
            AcademyLiveParticipant.is_online.is_(True),
            AcademyLiveParticipant.last_heartbeat_at < cutoff,
        )
    ).scalars().all()
    changed = False
    for p in stale:
        p.is_online = False
        p.left_at = now
        att = db.execute(
            select(AcademyLiveAttendance)
            .where(
                AcademyLiveAttendance.student_id == p.user_id,
                AcademyLiveAttendance.class_id == sess.class_id,
            )
            .order_by(AcademyLiveAttendance.id.asc())
            .limit(1)
        ).scalars().first()
        if att is not None:
            att.left_at = now
            att.connected_seconds = int(p.total_connected_seconds)
        changed = True
    if changed:
        db.flush()


def _serialize_session_and_sync(
    db: Session,
    *,
    sess: AcademyLiveSession,
    cls: AcademyClass,
    teacher: TeacherAccount | None,
    self_peer_id: str,
    last_signal_id: int,
    last_chat_id: int,
) -> LiveSyncResponse:
    now = datetime.now(timezone.utc)
    started_utc = _as_utc(sess.actual_started_at) or now
    ended_utc = _as_utc(sess.actual_ended_at)
    ref_end = ended_utc if (sess.status != "live" and ended_utc) else now
    elapsed = max(0, int((ref_end - started_utc).total_seconds()))

    online_students = list(
        db.execute(
            select(AcademyLiveParticipant)
            .where(
                AcademyLiveParticipant.session_id == sess.id,
                AcademyLiveParticipant.role == "student",
                AcademyLiveParticipant.is_online.is_(True),
                AcademyLiveParticipant.is_removed.is_(False),
            )
            .order_by(AcademyLiveParticipant.joined_at.asc())
        ).scalars().all()
    )
    self_row = db.execute(
        select(AcademyLiveParticipant).where(
            AcademyLiveParticipant.session_id == sess.id,
            AcademyLiveParticipant.peer_id == self_peer_id,
        )
    ).scalar_one_or_none()

    if len(online_students) > int(sess.peak_participants_count or 0):
        sess.peak_participants_count = len(online_students)

    teacher_hb = _as_utc(sess.teacher_heartbeat_at) or started_utc
    teacher_online = bool(sess.status == "live" and (now - teacher_hb).total_seconds() <= 30)

    if last_chat_id > 0:
        msg_rows = list(
            db.execute(
                select(AcademyLiveChatMessage)
                .where(
                    AcademyLiveChatMessage.session_id == sess.id,
                    AcademyLiveChatMessage.id > last_chat_id,
                )
                .order_by(AcademyLiveChatMessage.id.asc())
                .limit(100)
            ).scalars().all()
        )
    else:
        msg_rows = list(
            reversed(
                db.execute(
                    select(AcademyLiveChatMessage)
                    .where(AcademyLiveChatMessage.session_id == sess.id)
                    .order_by(AcademyLiveChatMessage.id.desc())
                    .limit(80)
                ).scalars().all()
            )
        )

    sig_rows = list(
        db.execute(
            select(AcademyLiveSignal)
            .where(
                AcademyLiveSignal.session_id == sess.id,
                AcademyLiveSignal.id > last_signal_id,
                AcademyLiveSignal.to_peer_id.in_([self_peer_id, "*"]),
                AcademyLiveSignal.from_peer_id != self_peer_id,
            )
            .order_by(AcademyLiveSignal.id.asc())
            .limit(120)
        ).scalars().all()
    )

    next_sig_cursor = max([last_signal_id] + [s.id for s in sig_rows])
    next_chat_cursor = max([last_chat_id] + [m.id for m in msg_rows])

    active_lq = db.execute(
        select(AcademyLiveQuiz)
        .where(AcademyLiveQuiz.live_session_id == sess.id)
        .order_by(AcademyLiveQuiz.id.desc())
        .limit(1)
    ).scalar_one_or_none()
    live_quiz_out = None
    if active_lq is not None:
        is_tch = self_peer_id == sess.teacher_peer_id
        st_id = int(self_row.user_id) if (self_row is not None and self_row.role == "student") else None
        stu_lang = "en"
        if st_id is not None:
            stu_obj = db.get(Student, st_id)
            if stu_obj and getattr(stu_obj, "language_mode", "en") == "ta":
                stu_lang = "ta"
        live_quiz_out = serialize_live_quiz_state(
            db,
            active_lq,
            role="teacher" if is_tch else "student",
            student_id=st_id,
            lang=stu_lang,
        ).model_dump(mode="json")
        if db.new or db.dirty:
            db.commit()

    is_cb, course_name, batch_name, batch_code, assigned_cnt, resolved_cap = _resolve_course_batch_meta(db, cls)
    resolved_label = f"{course_name} — {batch_name}" if is_cb and batch_name else f"Class {cls.class_level}"

    # Authoritative real-time XP batch fetch + deterministic stable descending rank
    xp_by_sid = get_students_total_xp_batch(db, [p.user_id for p in online_students])
    ranked_students = sorted(
        online_students,
        key=lambda p: (
            -int(xp_by_sid.get(p.user_id, 0)),
            (p.display_name or "").strip().lower(),
            _as_utc(p.joined_at) or now,
            int(p.user_id),
        ),
    )

    return LiveSyncResponse(
        session=LiveSessionInfoOut(
            id=sess.id,
            class_id=cls.id,
            class_title=cls.title,
            subject=cls.subject,
            class_level=cls.class_level,
            class_label=resolved_label,
            is_course_batch_class=is_cb,
            course_name=course_name,
            batch_name=batch_name,
            batch_code=batch_code,
            assigned_count=assigned_cnt,
            board=cls.board,
            chapter=cls.chapter or "",
            topic=cls.topic or "",
            teacher_id=sess.teacher_id,
            teacher_name=sess.teacher_name or cls.teacher_name,
            teacher_photo_url=_teacher_photo_url(teacher),
            teacher_peer_id=sess.teacher_peer_id,
            status=sess.status,
            actual_started_at=sess.actual_started_at,
            actual_ended_at=sess.actual_ended_at,
            ended_by_role=sess.ended_by_role,
            end_reason=sess.end_reason or "",
            elapsed_seconds=elapsed,
            camera_active=sess.camera_active,
            mic_active=sess.mic_active,
            screen_sharing_active=sess.screen_sharing_active,
            max_live_capacity=resolved_cap if is_cb else sess.max_live_capacity,
            participant_count=len(online_students),
            teacher_online=teacher_online,
        ),
        self_peer_id=self_peer_id,
        self_mic_permitted=bool(self_row.mic_permitted) if self_row else False,
        self_muted_by_teacher=bool(self_row.is_muted_by_teacher) if self_row else False,
        self_hand_raised=bool(self_row.hand_raised) if self_row else False,
        self_removed=bool(self_row.is_removed) if self_row else False,
        participants=[
            LiveParticipantOut(
                peer_id=p.peer_id,
                role=p.role,
                user_id=p.user_id,
                display_name=p.display_name,
                is_online=p.is_online,
                hand_raised=p.hand_raised,
                mic_permitted=p.mic_permitted,
                is_muted_by_teacher=p.is_muted_by_teacher,
                total_xp=int(xp_by_sid.get(p.user_id, 0)),
                rank=idx,
                joined_at=p.joined_at,
            )
            for idx, p in enumerate(ranked_students, start=1)
        ],
        messages=[
            LiveChatMessageOut(
                id=m.id,
                sender_role=m.sender_role,
                sender_user_id=m.sender_user_id,
                sender_name=m.sender_name,
                message_text="[Message removed by teacher]" if m.is_deleted else m.message_text,
                is_pinned=m.is_pinned,
                is_deleted=m.is_deleted,
                created_at=m.created_at,
            )
            for m in msg_rows
        ],
        signals=[
            LiveSignalOut(
                id=s.id,
                from_peer_id=s.from_peer_id,
                to_peer_id=s.to_peer_id,
                signal_type=s.signal_type,
                payload=dict(s.payload_json or {}),
                created_at=s.created_at,
            )
            for s in sig_rows
        ],
        last_signal_id=next_sig_cursor,
        last_chat_id=next_chat_cursor,
        live_quiz=live_quiz_out,
    )


def _require_assigned_teacher_and_class(
    db: Session, class_id: int, teacher_claims: dict[str, Any]
) -> tuple[TeacherAccount, AcademyClass]:
    tid = int(teacher_claims["teacher_id"])
    teacher = db.get(TeacherAccount, tid)
    if teacher is None or not teacher.is_active:
        raise HTTPException(status_code=403, detail="Teacher account is inactive or unavailable.")
    cls = db.get(AcademyClass, class_id)
    if cls is None:
        raise HTTPException(status_code=404, detail="Assigned class not found.")
    assign = db.execute(
        select(TeacherClassAssignment).where(
            TeacherClassAssignment.academy_class_id == class_id,
            TeacherClassAssignment.teacher_id == teacher.id,
        )
    ).scalar_one_or_none()
    if assign is None:
        raise HTTPException(
            status_code=403,
            detail="Only the assigned active teacher can operate this live classroom.",
        )
    return teacher, cls


# =============================================================================
# TEACHER LIVE CLASSROOM ROUTES
# =============================================================================


@router.post("/teacher/live/{class_id}/start", response_model=LiveSyncResponse)
def teacher_start_live_classroom(
    class_id: int,
    payload: TeacherStartLiveRequest,
    db: Session = Depends(get_db),
    teacher_claims: dict[str, Any] = Depends(require_teacher),
) -> LiveSyncResponse:
    _auto_close_abandoned_sessions(db)
    teacher, cls = _require_assigned_teacher_and_class(db, class_id, teacher_claims)
    allowed, reason = is_teacher_start_window_open(cls)
    if not allowed:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=reason)

    now = datetime.now(timezone.utc)
    teacher_peer = f"teacher_{teacher.id}"

    # Prevent duplicate live sessions across DIFFERENT classes for the same teacher
    other_live = db.execute(
        select(AcademyLiveSession).where(
            AcademyLiveSession.teacher_id == teacher.id,
            AcademyLiveSession.status == "live",
            AcademyLiveSession.class_id != class_id,
        )
    ).scalar_one_or_none()
    if other_live is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You already have an active live classroom session running. End it before starting another class.",
        )

    # Reuse existing live session for THIS class on reconnect/refresh (prevents duplicate sessions)
    sess = db.execute(
        select(AcademyLiveSession).where(
            AcademyLiveSession.class_id == class_id,
            AcademyLiveSession.status == "live",
        )
    ).scalar_one_or_none()

    if sess is None:
        _, _, _, _, _, resolved_cap = _resolve_course_batch_meta(db, cls)
        sess = AcademyLiveSession(
            class_id=cls.id,
            teacher_id=teacher.id,
            course_id=cls.course_id,
            batch_id=cls.batch_id,
            teacher_name=teacher.full_name,
            teacher_peer_id=teacher_peer,
            status="live",
            actual_started_at=now,
            camera_active=payload.camera_active,
            mic_active=payload.mic_active,
            screen_sharing_active=False,
            max_live_capacity=resolved_cap,
            peak_participants_count=0,
            teacher_heartbeat_at=now,
        )
        db.add(sess)
        db.flush()

        db.add(
            AcademyLiveParticipant(
                session_id=sess.id,
                class_id=cls.id,
                peer_id=teacher_peer,
                role="teacher",
                user_id=teacher.id,
                display_name=teacher.full_name,
                is_online=True,
                hand_raised=False,
                mic_permitted=True,
                joined_at=now,
                last_heartbeat_at=now,
            )
        )
        cls.status = "live"
        cls.is_published = True
        db.add(
            AcademyClassHistory(
                class_id=cls.id,
                teacher_id=teacher.id,
                admin_username=teacher.username,
                action="started_live",
                detail=f"Live classroom session #{sess.id} started by {teacher.full_name}.",
            )
        )
    else:
        sess.teacher_heartbeat_at = now
        sess.camera_active = payload.camera_active
        sess.mic_active = payload.mic_active
        cls.status = "live"
        # Clear stale WebRTC SDP/ICE signals on teacher reconnect so peers renegotiate cleanly
        db.execute(
            delete(AcademyLiveSignal).where(
                AcademyLiveSignal.session_id == sess.id,
                AcademyLiveSignal.signal_type.in_(["webrtc_offer", "webrtc_answer", "webrtc_ice", "webrtc_need_offer"]),
            )
        )

    db.commit()
    db.refresh(sess)
    return _serialize_session_and_sync(
        db,
        sess=sess,
        cls=cls,
        teacher=teacher,
        self_peer_id=teacher_peer,
        last_signal_id=0,
        last_chat_id=0,
    )


@router.get("/teacher/live/{class_id}/roster")
def teacher_live_class_roster(
    class_id: int,
    db: Session = Depends(get_db),
    teacher_claims: dict[str, Any] = Depends(require_teacher),
) -> dict[str, Any]:
    """Return full assigned batch roster and realtime join/leave/mic/hand state for the live classroom."""
    teacher, cls = _require_assigned_teacher_and_class(db, class_id, teacher_claims)
    sess = db.execute(
        select(AcademyLiveSession)
        .where(AcademyLiveSession.class_id == class_id)
        .order_by(AcademyLiveSession.id.desc())
        .limit(1)
    ).scalar_one_or_none()

    if cls.batch_id is not None:
        mems = list(
            db.execute(
                select(BatchStudentMembership, Student)
                .join(Student, Student.id == BatchStudentMembership.student_id)
                .where(
                    BatchStudentMembership.batch_id == cls.batch_id,
                    BatchStudentMembership.is_active.is_(True),
                )
                .order_by(Student.full_name.asc())
            ).all()
        )
        assigned_students = [stu for _, stu in mems]
    else:
        assigned_students = list(
            db.execute(
                select(Student)
                .where(Student.class_level == cls.class_level)
                .order_by(Student.full_name.asc())
            ).scalars().all()
        )

    part_by_uid: dict[int, AcademyLiveParticipant] = {}
    if sess is not None:
        for p in db.execute(
            select(AcademyLiveParticipant).where(
                AcademyLiveParticipant.session_id == sess.id,
                AcademyLiveParticipant.role == "student",
            )
        ).scalars().all():
            part_by_uid[p.user_id] = p

    att_by_uid = {
        a.student_id: a
        for a in db.execute(
            select(AcademyLiveAttendance).where(AcademyLiveAttendance.class_id == class_id)
        ).scalars().all()
    }

    roster: list[dict[str, Any]] = []
    connected_cnt = 0
    joined_cnt = 0
    left_cnt = 0
    not_joined_cnt = 0
    xp_by_sid = get_students_total_xp_batch(db, [s.id for s in assigned_students])

    # Determine stable rank order among connected students first
    connected_ids_sorted = sorted(
        [
            stu.id
            for stu in assigned_students
            if (part_by_uid.get(stu.id) and part_by_uid[stu.id].is_online and not part_by_uid[stu.id].is_removed)
        ],
        key=lambda sid: (
            -int(xp_by_sid.get(sid, 0)),
            next((s.full_name.strip().lower() for s in assigned_students if s.id == sid), ""),
            int(sid),
        ),
    )
    rank_by_sid = {sid: idx for idx, sid in enumerate(connected_ids_sorted, start=1)}

    for stu in assigned_students:
        p = part_by_uid.get(stu.id)
        att = att_by_uid.get(stu.id)
        if p and p.is_online and not p.is_removed:
            conn_status = "connected"
            connected_cnt += 1
            joined_cnt += 1
        elif p is not None or att is not None:
            conn_status = "left"
            left_cnt += 1
            joined_cnt += 1
        else:
            conn_status = "not_joined"
            not_joined_cnt += 1
        roster.append(
            {
                "student_id": stu.id,
                "student_code": f"STD{stu.id:04d}",
                "student_name": stu.full_name,
                "class_level": stu.class_level,
                "peer_id": p.peer_id if p else f"student_{stu.id}",
                "status": conn_status,
                "hand_raised": bool(p and p.hand_raised),
                "mic_permitted": bool(p and p.mic_permitted),
                "is_muted_by_teacher": bool(p and p.is_muted_by_teacher),
                "total_xp": int(xp_by_sid.get(stu.id, 0)),
                "rank": rank_by_sid.get(stu.id),
                "joined_at": (p.joined_at if p else (att.joined_at if att else None)),
                "left_at": (p.left_at if p else (att.left_at if att else None)),
                "connected_seconds": int((p.total_connected_seconds if p else (att.connected_seconds if att else 0)) or 0),
            }
        )

    roster.sort(
        key=lambda item: (
            0 if item["status"] == "connected" else 1 if item["status"] == "left" else 2,
            -int(item["total_xp"]),
            str(item["student_name"]).strip().lower(),
            int(item["student_id"]),
        )
    )

    course = db.get(Course, cls.course_id) if getattr(cls, "course_id", None) else None
    batch = db.get(CourseBatch, cls.batch_id) if getattr(cls, "batch_id", None) else None
    return {
        "class_id": cls.id,
        "course_name": course.name if course else cls.subject,
        "batch_name": batch.batch_name if batch else cls.chapter,
        "batch_code": batch.batch_code if batch else "",
        "teacher_name": teacher.full_name,
        "total_assigned": len(assigned_students),
        "connected_count": connected_cnt,
        "joined_count": joined_cnt,
        "not_joined_count": not_joined_cnt,
        "left_count": left_cnt,
        "roster": roster,
    }


@router.post("/teacher/live/{class_id}/sync", response_model=LiveSyncResponse)
def teacher_sync_live_classroom(
    class_id: int,
    payload: TeacherLiveSyncRequest,
    db: Session = Depends(get_db),
    teacher_claims: dict[str, Any] = Depends(require_teacher),
) -> LiveSyncResponse:
    _auto_close_abandoned_sessions(db, class_id=class_id)
    teacher, cls = _require_assigned_teacher_and_class(db, class_id, teacher_claims)
    sess = db.execute(
        select(AcademyLiveSession)
        .where(AcademyLiveSession.class_id == class_id)
        .order_by(AcademyLiveSession.id.desc())
        .limit(1)
    ).scalar_one_or_none()
    if sess is None:
        raise HTTPException(status_code=404, detail="No live session started for this class yet.")

    now = datetime.now(timezone.utc)
    if sess.status == "live":
        sess.teacher_heartbeat_at = now
        if payload.camera_active is not None:
            sess.camera_active = payload.camera_active
        if payload.mic_active is not None:
            sess.mic_active = payload.mic_active
        if payload.screen_sharing_active is not None:
            sess.screen_sharing_active = payload.screen_sharing_active
        _prune_stale_students(db, sess, now)
        db.commit()

    return _serialize_session_and_sync(
        db,
        sess=sess,
        cls=cls,
        teacher=teacher,
        self_peer_id=f"teacher_{teacher.id}",
        last_signal_id=payload.last_signal_id,
        last_chat_id=payload.last_chat_id,
    )


@router.post("/teacher/live/{class_id}/signal")
def teacher_send_live_signal(
    class_id: int,
    payload: LiveSignalSendRequest,
    db: Session = Depends(get_db),
    teacher_claims: dict[str, Any] = Depends(require_teacher),
) -> dict[str, Any]:
    teacher, _ = _require_assigned_teacher_and_class(db, class_id, teacher_claims)
    sess = db.execute(
        select(AcademyLiveSession).where(
            AcademyLiveSession.class_id == class_id,
            AcademyLiveSession.status == "live",
        )
    ).scalar_one_or_none()
    if sess is None:
        raise HTTPException(status_code=409, detail="Live session is not active.")
    sig = AcademyLiveSignal(
        session_id=sess.id,
        from_peer_id=f"teacher_{teacher.id}",
        to_peer_id=payload.to_peer_id,
        signal_type=payload.signal_type,
        payload_json=payload.payload,
    )
    db.add(sig)
    db.commit()
    return {"sent": True, "id": sig.id}


@router.post("/teacher/live/{class_id}/chat", response_model=LiveChatMessageOut)
def teacher_send_live_chat(
    class_id: int,
    payload: LiveChatSendRequest,
    db: Session = Depends(get_db),
    teacher_claims: dict[str, Any] = Depends(require_teacher),
) -> LiveChatMessageOut:
    teacher, _ = _require_assigned_teacher_and_class(db, class_id, teacher_claims)
    sess = db.execute(
        select(AcademyLiveSession).where(
            AcademyLiveSession.class_id == class_id,
            AcademyLiveSession.status == "live",
        )
    ).scalar_one_or_none()
    if sess is None:
        raise HTTPException(status_code=409, detail="Start live class before sending classroom messages.")
    msg = AcademyLiveChatMessage(
        session_id=sess.id,
        class_id=class_id,
        sender_role="teacher",
        sender_user_id=teacher.id,
        sender_name=teacher.full_name,
        message_text=payload.message_text,
    )
    db.add(msg)
    db.commit()
    db.refresh(msg)
    return LiveChatMessageOut(
        id=msg.id,
        sender_role=msg.sender_role,
        sender_user_id=msg.sender_user_id,
        sender_name=msg.sender_name,
        message_text=msg.message_text,
        is_pinned=msg.is_pinned,
        is_deleted=msg.is_deleted,
        created_at=msg.created_at,
    )


@router.post("/teacher/live/{class_id}/chat/{message_id}/moderate")
def teacher_moderate_chat_message(
    class_id: int,
    message_id: int,
    payload: LiveChatModerateRequest,
    db: Session = Depends(get_db),
    teacher_claims: dict[str, Any] = Depends(require_teacher),
) -> dict[str, Any]:
    _require_assigned_teacher_and_class(db, class_id, teacher_claims)
    msg = db.get(AcademyLiveChatMessage, message_id)
    if msg is None or msg.class_id != class_id:
        raise HTTPException(status_code=404, detail="Chat message not found.")
    if payload.action == "delete":
        msg.is_deleted = True
        msg.is_pinned = False
    elif payload.action == "pin":
        msg.is_pinned = True
    elif payload.action == "unpin":
        msg.is_pinned = False
    db.commit()
    return {"ok": True, "action": payload.action}


@router.post("/teacher/live/{class_id}/participants/{peer_id}/action")
def teacher_moderate_participant(
    class_id: int,
    peer_id: str,
    payload: TeacherParticipantActionRequest,
    db: Session = Depends(get_db),
    teacher_claims: dict[str, Any] = Depends(require_teacher),
) -> dict[str, Any]:
    teacher, _ = _require_assigned_teacher_and_class(db, class_id, teacher_claims)
    sess = db.execute(
        select(AcademyLiveSession).where(
            AcademyLiveSession.class_id == class_id,
            AcademyLiveSession.status == "live",
        )
    ).scalar_one_or_none()
    if sess is None:
        raise HTTPException(status_code=409, detail="No active live session.")

    teacher_peer = f"teacher_{teacher.id}"
    now = datetime.now(timezone.utc)

    if payload.action == "mute_all":
        students = db.execute(
            select(AcademyLiveParticipant).where(
                AcademyLiveParticipant.session_id == sess.id,
                AcademyLiveParticipant.role == "student",
            )
        ).scalars().all()
        for st in students:
            st.mic_permitted = False
            st.is_muted_by_teacher = True
        db.add(
            AcademyLiveSignal(
                session_id=sess.id,
                from_peer_id=teacher_peer,
                to_peer_id="*",
                signal_type="mute_all",
                payload_json={"muted": True},
            )
        )
        db.commit()
        return {"ok": True, "action": "mute_all"}

    target = db.execute(
        select(AcademyLiveParticipant).where(
            AcademyLiveParticipant.session_id == sess.id,
            AcademyLiveParticipant.peer_id == peer_id,
            AcademyLiveParticipant.role == "student",
        )
    ).scalar_one_or_none()
    if target is None:
        raise HTTPException(status_code=404, detail="Participant not found in this live session.")

    if payload.action in {"acknowledge_hand", "dismiss_hand"}:
        target.hand_raised = False
        att = db.execute(
            select(AcademyLiveAttendance).where(
                AcademyLiveAttendance.student_id == target.user_id,
                AcademyLiveAttendance.class_id == class_id,
            )
        ).scalar_one_or_none()
        if att:
            att.hand_raised = False
        db.add(
            AcademyLiveSignal(
                session_id=sess.id,
                from_peer_id=teacher_peer,
                to_peer_id=target.peer_id,
                signal_type="hand_ack",
                payload_json={"action": payload.action},
            )
        )
    elif payload.action == "allow_mic":
        target.mic_permitted = True
        target.is_muted_by_teacher = False
        att = db.execute(
            select(AcademyLiveAttendance).where(
                AcademyLiveAttendance.student_id == target.user_id,
                AcademyLiveAttendance.class_id == class_id,
            )
        ).scalar_one_or_none()
        if att:
            att.mic_permitted = True
        db.add(
            AcademyLiveSignal(
                session_id=sess.id,
                from_peer_id=teacher_peer,
                to_peer_id=target.peer_id,
                signal_type="mic_permission",
                payload_json={"allowed": True},
            )
        )
    elif payload.action in {"revoke_mic", "mute"}:
        target.mic_permitted = False
        target.is_muted_by_teacher = True
        att = db.execute(
            select(AcademyLiveAttendance).where(
                AcademyLiveAttendance.student_id == target.user_id,
                AcademyLiveAttendance.class_id == class_id,
            )
        ).scalar_one_or_none()
        if att:
            att.mic_permitted = False
        db.add(
            AcademyLiveSignal(
                session_id=sess.id,
                from_peer_id=teacher_peer,
                to_peer_id=target.peer_id,
                signal_type="mic_permission",
                payload_json={"allowed": False},
            )
        )
    elif payload.action == "remove":
        target.is_removed = True
        target.is_online = False
        target.mic_permitted = False
        target.hand_raised = False
        target.left_at = now
        db.add(
            AcademyLiveSignal(
                session_id=sess.id,
                from_peer_id=teacher_peer,
                to_peer_id=target.peer_id,
                signal_type="kicked",
                payload_json={"reason": "Removed from classroom by teacher"},
            )
        )
        db.add(
            AcademyClassHistory(
                class_id=class_id,
                teacher_id=teacher.id,
                admin_username=teacher.username,
                action="participant_removed",
                detail=f"Removed disruptive participant {target.display_name} ({target.peer_id}).",
            )
        )

    db.commit()
    return {"ok": True, "action": payload.action, "peer_id": peer_id}


def _close_live_session_cleanly(
    db: Session,
    *,
    sess: AcademyLiveSession,
    cls: AcademyClass,
    ended_by_role: str,
    actor_username: str,
    reason: str,
) -> None:
    now = datetime.now(timezone.utc)
    sess.status = "ended"
    sess.actual_ended_at = now
    sess.ended_by_role = ended_by_role
    sess.end_reason = reason.strip() or f"Ended by {ended_by_role}"
    sess.camera_active = False
    sess.mic_active = False
    sess.screen_sharing_active = False
    cls.status = "completed"

    parts = db.execute(
        select(AcademyLiveParticipant).where(
            AcademyLiveParticipant.session_id == sess.id,
            AcademyLiveParticipant.is_online.is_(True),
        )
    ).scalars().all()
    for p in parts:
        p.is_online = False
        p.left_at = now
        p.mic_permitted = False
        if p.role == "student":
            att = db.execute(
                select(AcademyLiveAttendance)
                .where(
                    AcademyLiveAttendance.student_id == p.user_id,
                    AcademyLiveAttendance.class_id == cls.id,
                )
                .order_by(AcademyLiveAttendance.id.asc())
                .limit(1)
            ).scalars().first()
            if att is not None:
                att.left_at = now
                att.connected_seconds = int(p.total_connected_seconds)

    # Finalize genuine attendance percentages & close any running live quiz cleanly
    recalculate_session_attendance(db, sess, cls)
    open_quizzes = list(
        db.execute(
            select(AcademyLiveQuiz).where(
                AcademyLiveQuiz.live_session_id == sess.id,
                AcademyLiveQuiz.status == "active",
            )
        ).scalars().all()
    )
    for lq in open_quizzes:
        lq.status = "completed"
        lq.ended_at = now
        if lq.question_status == "active":
            lq.question_status = "ended"
        finalize_quiz_mastery_for_participants(db, lq)

    # Clear noisy ICE/SDP signals for ended session and emit a clean class_ended broadcast
    db.execute(
        delete(AcademyLiveSignal).where(
            AcademyLiveSignal.session_id == sess.id,
            AcademyLiveSignal.signal_type.in_(["webrtc_offer", "webrtc_answer", "webrtc_ice"]),
        )
    )
    db.add(
        AcademyLiveSignal(
            session_id=sess.id,
            from_peer_id=sess.teacher_peer_id,
            to_peer_id="*",
            signal_type="class_ended",
            payload_json={"reason": sess.end_reason, "ended_by": ended_by_role},
        )
    )
    db.add(
        AcademyClassHistory(
            class_id=cls.id,
            teacher_id=sess.teacher_id,
            admin_username=actor_username,
            action="ended_live" if ended_by_role == "teacher" else "emergency_ended_live",
            detail=f"Session #{sess.id} ended by {ended_by_role}: {sess.end_reason}",
        )
    )


@router.post("/teacher/live/{class_id}/end", response_model=LiveSyncResponse)
def teacher_end_live_classroom(
    class_id: int,
    payload: EndLiveClassRequest,
    db: Session = Depends(get_db),
    teacher_claims: dict[str, Any] = Depends(require_teacher),
) -> LiveSyncResponse:
    teacher, cls = _require_assigned_teacher_and_class(db, class_id, teacher_claims)
    sess = db.execute(
        select(AcademyLiveSession)
        .where(AcademyLiveSession.class_id == class_id, AcademyLiveSession.status == "live")
        .order_by(AcademyLiveSession.id.desc())
        .limit(1)
    ).scalar_one_or_none()
    if sess is None:
        raise HTTPException(status_code=404, detail="No active live session to end.")

    _close_live_session_cleanly(
        db,
        sess=sess,
        cls=cls,
        ended_by_role="teacher",
        actor_username=teacher.username,
        reason=payload.reason,
    )
    db.commit()
    db.refresh(sess)
    return _serialize_session_and_sync(
        db,
        sess=sess,
        cls=cls,
        teacher=teacher,
        self_peer_id=f"teacher_{teacher.id}",
        last_signal_id=0,
        last_chat_id=0,
    )


# =============================================================================
# STUDENT LIVE CLASSROOM & WAITING ROOM ROUTES
# =============================================================================


def _require_student_live_access(
    db: Session, class_id: int, student_claims: dict[str, Any]
) -> tuple[int, int, str, AcademyClass, bool]:
    sid = int(student_claims["student_id"])
    cls_lvl = int(student_claims["class_level"])
    name = str(student_claims.get("name") or "Student")

    cls = db.get(AcademyClass, class_id)
    if cls is None or not cls.is_published or cls.class_type != "live":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to access this live class.",
        )

    if cls.is_course_batch_class or cls.batch_id is not None or cls.course_id is not None:
        ok, reason, _, _ = verify_student_course_batch_live_access(db, student_id=sid, academy_class=cls)
        if not ok:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=reason,
            )
        return sid, cls_lvl, name, cls, True

    if cls.class_level != cls_lvl:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to access this live class.",
        )

    ent = db.execute(
        select(AcademyClassEntitlement).where(
            AcademyClassEntitlement.student_id == sid,
            AcademyClassEntitlement.class_id == class_id,
            AcademyClassEntitlement.status == "active",
        )
    ).scalar_one_or_none()
    unlocked = bool((ent is not None) or cls.required_xp == 0)
    return sid, cls_lvl, name, cls, unlocked


@router.get("/student/live/{class_id}/waiting-status", response_model=StudentWaitingRoomOut)
def student_waiting_room_status(
    class_id: int,
    db: Session = Depends(get_db),
    student_claims: dict[str, Any] = Depends(require_student),
) -> StudentWaitingRoomOut:
    _auto_close_abandoned_sessions(db, class_id=class_id)
    sid, _, _, cls, unlocked = _require_student_live_access(db, class_id, student_claims)
    teacher = _get_assigned_teacher(db, class_id)

    date_ist, start_ist, end_ist = "", "", ""
    if cls.scheduled_at:
        s_ist = _as_utc(cls.scheduled_at).astimezone(IST_ZONE)  # type: ignore[union-attr]
        e_utc = _as_utc(cls.end_at) or (_as_utc(cls.scheduled_at) + timedelta(minutes=max(10, cls.duration_minutes or 45)))  # type: ignore[operator]
        e_ist = e_utc.astimezone(IST_ZONE)
        date_ist = s_ist.strftime("%d %b %Y")
        start_ist = s_ist.strftime("%I:%M %p")
        end_ist = e_ist.strftime("%I:%M %p")

    latest_sess = db.execute(
        select(AcademyLiveSession)
        .where(AcademyLiveSession.class_id == class_id)
        .order_by(AcademyLiveSession.id.desc())
        .limit(1)
    ).scalar_one_or_none()

    live_started = bool(cls.status == "live" and latest_sess is not None and latest_sess.status == "live")
    online_count = 0
    is_cb, course_name, batch_name, batch_code, assigned_cnt, cap = _resolve_course_batch_meta(db, cls)
    resolved_label = f"{course_name} — {batch_name}" if is_cb and batch_name else f"Class {cls.class_level}"
    blocked_reason: str | None = None

    if latest_sess and latest_sess.status == "live":
        if not is_cb:
            cap = latest_sess.max_live_capacity
        online_count = int(
            db.execute(
                select(func.count(AcademyLiveParticipant.id)).where(
                    AcademyLiveParticipant.session_id == latest_sess.id,
                    AcademyLiveParticipant.role == "student",
                    AcademyLiveParticipant.is_online.is_(True),
                    AcademyLiveParticipant.is_removed.is_(False),
                )
            ).scalar_one()
        )
        removed_row = db.execute(
            select(AcademyLiveParticipant).where(
                AcademyLiveParticipant.session_id == latest_sess.id,
                AcademyLiveParticipant.peer_id == f"student_{sid}",
                AcademyLiveParticipant.is_removed.is_(True),
            )
        ).scalar_one_or_none()
        if removed_row is not None:
            blocked_reason = "You were removed from this live classroom by the teacher."
        elif online_count >= cap:
            already_in = db.execute(
                select(AcademyLiveParticipant).where(
                    AcademyLiveParticipant.session_id == latest_sess.id,
                    AcademyLiveParticipant.peer_id == f"student_{sid}",
                )
            ).scalar_one_or_none()
            if already_in is None:
                blocked_reason = f"Live classroom reached the current free WebRTC P2P limit ({cap} participants)."

    if not unlocked:
        blocked_reason = f"Unlock this class using {cls.required_xp} XP first."
    elif cls.status == "cancelled":
        blocked_reason = getattr(cls, "cancel_reason", None) or "This class was cancelled."
    elif cls.status in {"ended", "completed"}:
        blocked_reason = "This live class has been completed."

    can_join = bool(live_started and unlocked and blocked_reason is None)
    return StudentWaitingRoomOut(
        class_id=cls.id,
        title=cls.title,
        tamil_title=cls.tamil_title or "",
        class_level=cls.class_level,
        class_label=resolved_label,
        is_course_batch_class=is_cb,
        course_name=course_name,
        batch_name=batch_name,
        batch_code=batch_code,
        assigned_count=assigned_cnt,
        subject=cls.subject,
        board=cls.board,
        chapter=cls.chapter or "",
        topic=cls.topic or "",
        teacher_name=teacher.full_name if teacher else cls.teacher_name,
        teacher_photo_url=_teacher_photo_url(teacher),
        scheduled_date_ist=date_ist,
        start_time_ist=start_ist,
        end_time_ist=end_ist,
        duration_minutes=cls.duration_minutes,
        status=cls.status,
        live_started=live_started,
        can_join=can_join,
        is_unlocked=unlocked,
        required_xp=cls.required_xp,
        participant_count=online_count,
        max_live_capacity=cap,
        actual_started_at=latest_sess.actual_started_at if latest_sess else None,
        actual_ended_at=latest_sess.actual_ended_at if latest_sess else None,
        end_reason=latest_sess.end_reason if latest_sess else "",
        join_blocked_reason=blocked_reason,
    )


@router.post("/student/live/{class_id}/join", response_model=LiveSyncResponse)
def student_join_live_classroom(
    class_id: int,
    db: Session = Depends(get_db),
    student_claims: dict[str, Any] = Depends(require_student),
) -> LiveSyncResponse:
    _auto_close_abandoned_sessions(db, class_id=class_id)
    sid, cls_lvl, name, cls, unlocked = _require_student_live_access(db, class_id, student_claims)
    if not unlocked:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Unlock this class using {cls.required_xp} XP before joining.",
        )

    sess = db.execute(
        select(AcademyLiveSession)
        .where(AcademyLiveSession.class_id == class_id, AcademyLiveSession.status == "live")
        .order_by(AcademyLiveSession.id.desc())
        .limit(1)
    ).scalar_one_or_none()
    if sess is None or cls.status != "live":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Your teacher has not started this live class yet.",
        )

    now = datetime.now(timezone.utc)
    _prune_stale_students(db, sess, now)

    student_peer = f"student_{sid}"
    existing = db.execute(
        select(AcademyLiveParticipant).where(
            AcademyLiveParticipant.session_id == sess.id,
            AcademyLiveParticipant.peer_id == student_peer,
        )
    ).scalar_one_or_none()

    if existing is not None and existing.is_removed:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You were removed from this live classroom by the teacher.",
        )

    if existing is None:
        current_count = int(
            db.execute(
                select(func.count(AcademyLiveParticipant.id)).where(
                    AcademyLiveParticipant.session_id == sess.id,
                    AcademyLiveParticipant.role == "student",
                    AcademyLiveParticipant.is_online.is_(True),
                    AcademyLiveParticipant.is_removed.is_(False),
                )
            ).scalar_one()
        )
        if current_count >= sess.max_live_capacity:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Classroom is at full free WebRTC P2P capacity ({sess.max_live_capacity} participants).",
            )

    if cls.required_xp == 0:
        atomic_unlock_academy_class(db, student_id=sid, class_level=cls_lvl, class_id=class_id)

    if existing is None:
        db.add(
            AcademyLiveParticipant(
                session_id=sess.id,
                class_id=class_id,
                peer_id=student_peer,
                role="student",
                user_id=sid,
                display_name=name,
                is_online=True,
                hand_raised=False,
                mic_permitted=False,
                is_muted_by_teacher=False,
                is_removed=False,
                joined_at=now,
                last_heartbeat_at=now,
            )
        )
    else:
        existing.display_name = name
        existing.is_online = True
        existing.left_at = None
        existing.last_heartbeat_at = now

    att = db.execute(
        select(AcademyLiveAttendance)
        .where(
            AcademyLiveAttendance.student_id == sid,
            AcademyLiveAttendance.class_id == class_id,
        )
        .order_by(AcademyLiveAttendance.id.asc())
        .limit(1)
    ).scalars().first()
    if att is None:
        db.add(
            AcademyLiveAttendance(
                student_id=sid,
                class_id=class_id,
                course_id=cls.course_id,
                batch_id=cls.batch_id,
                joined_at=now,
                rejoin_count=0,
                connected_seconds=0,
                live_session_id=sess.id,
            )
        )
    else:
        if att.joined_at is None:
            att.joined_at = now
        att.live_session_id = sess.id
        att.course_id = att.course_id or cls.course_id
        att.batch_id = att.batch_id or cls.batch_id
        att.left_at = None
        att.rejoin_count = int(att.rejoin_count or 0) + 1

    # Clear stale WebRTC SDP/ICE signals for this student from prior connections so rejoin starts clean
    db.execute(
        delete(AcademyLiveSignal).where(
            AcademyLiveSignal.session_id == sess.id,
            AcademyLiveSignal.signal_type.in_(["webrtc_offer", "webrtc_answer", "webrtc_ice", "webrtc_need_offer"]),
            (
                (AcademyLiveSignal.to_peer_id == student_peer)
                | (AcademyLiveSignal.from_peer_id == student_peer)
            ),
        )
    )

    db.commit()
    teacher = _get_assigned_teacher(db, class_id)
    return _serialize_session_and_sync(
        db,
        sess=sess,
        cls=cls,
        teacher=teacher,
        self_peer_id=student_peer,
        last_signal_id=0,
        last_chat_id=0,
    )


@router.post("/student/live/{class_id}/sync", response_model=LiveSyncResponse)
def student_sync_live_classroom(
    class_id: int,
    payload: StudentLiveSyncRequest,
    db: Session = Depends(get_db),
    student_claims: dict[str, Any] = Depends(require_student),
) -> LiveSyncResponse:
    _auto_close_abandoned_sessions(db, class_id=class_id)
    sid, _, _, cls, _ = _require_student_live_access(db, class_id, student_claims)
    sess = db.execute(
        select(AcademyLiveSession)
        .where(AcademyLiveSession.class_id == class_id)
        .order_by(AcademyLiveSession.id.desc())
        .limit(1)
    ).scalar_one_or_none()
    if sess is None:
        raise HTTPException(status_code=404, detail="Live session not found.")

    student_peer = f"student_{sid}"
    part = db.execute(
        select(AcademyLiveParticipant).where(
            AcademyLiveParticipant.session_id == sess.id,
            AcademyLiveParticipant.peer_id == student_peer,
        )
    ).scalar_one_or_none()
    if part is None:
        raise HTTPException(status_code=403, detail="Join the classroom before syncing.")

    now = datetime.now(timezone.utc)
    if sess.status == "live" and not part.is_removed:
        prev_hb = _as_utc(part.last_heartbeat_at) or now
        delta = max(0, min(15, int((now - prev_hb).total_seconds())))
        part.total_connected_seconds = int(part.total_connected_seconds or 0) + delta
        part.last_heartbeat_at = now
        part.is_online = True
        _prune_stale_students(db, sess, now)
        db.commit()

    teacher = _get_assigned_teacher(db, class_id)
    return _serialize_session_and_sync(
        db,
        sess=sess,
        cls=cls,
        teacher=teacher,
        self_peer_id=student_peer,
        last_signal_id=payload.last_signal_id,
        last_chat_id=payload.last_chat_id,
    )


@router.post("/student/live/{class_id}/signal")
def student_send_live_signal(
    class_id: int,
    payload: LiveSignalSendRequest,
    db: Session = Depends(get_db),
    student_claims: dict[str, Any] = Depends(require_student),
) -> dict[str, Any]:
    sid, _, _, _, _ = _require_student_live_access(db, class_id, student_claims)
    sess = db.execute(
        select(AcademyLiveSession).where(
            AcademyLiveSession.class_id == class_id,
            AcademyLiveSession.status == "live",
        )
    ).scalar_one_or_none()
    if sess is None:
        raise HTTPException(status_code=409, detail="Live session ended.")
    student_peer = f"student_{sid}"
    part = db.execute(
        select(AcademyLiveParticipant).where(
            AcademyLiveParticipant.session_id == sess.id,
            AcademyLiveParticipant.peer_id == student_peer,
            AcademyLiveParticipant.is_removed.is_(False),
        )
    ).scalar_one_or_none()
    if part is None:
        raise HTTPException(status_code=403, detail="Join the classroom first.")
    # Enforce student signaling only targets the class teacher and stays strictly audio-only
    if payload.to_peer_id != sess.teacher_peer_id:
        raise HTTPException(status_code=403, detail="Students can only signal the classroom teacher.")
    if payload.signal_type in ("camera_state", "screen_share", "student_video", "video_offer"):
        raise HTTPException(status_code=403, detail="Students are strictly restricted to audio-only participation.")
    if payload.signal_type == "webrtc_answer" and isinstance(payload.payload, dict):
        sdp_raw = str(payload.payload.get("sdp") or "")
        for section in sdp_raw.split("m=video")[1:]:
            video_section = section.split("m=", 1)[0]
            if "a=sendrecv" in video_section or "a=sendonly" in video_section:
                raise HTTPException(
                    status_code=403,
                    detail="Unauthorized student video publishing rejected (audio-only policy).",
                )

    sig = AcademyLiveSignal(
        session_id=sess.id,
        from_peer_id=student_peer,
        to_peer_id=payload.to_peer_id,
        signal_type=payload.signal_type,
        payload_json=payload.payload,
    )
    db.add(sig)
    db.commit()
    return {"sent": True, "id": sig.id}


@router.post("/student/live/{class_id}/leave")
def student_leave_live_classroom(
    class_id: int,
    db: Session = Depends(get_db),
    student_claims: dict[str, Any] = Depends(require_student),
) -> dict[str, Any]:
    sid = int(student_claims["student_id"])
    sess = db.execute(
        select(AcademyLiveSession)
        .where(AcademyLiveSession.class_id == class_id)
        .order_by(AcademyLiveSession.id.desc())
        .limit(1)
    ).scalar_one_or_none()
    if sess is None:
        return {"left": True}
    now = datetime.now(timezone.utc)
    part = db.execute(
        select(AcademyLiveParticipant).where(
            AcademyLiveParticipant.session_id == sess.id,
            AcademyLiveParticipant.peer_id == f"student_{sid}",
        )
    ).scalar_one_or_none()
    if part is not None:
        part.is_online = False
        part.left_at = now
        part.hand_raised = False
        part.mic_permitted = False
        att = db.execute(
            select(AcademyLiveAttendance).where(
                AcademyLiveAttendance.student_id == sid,
                AcademyLiveAttendance.class_id == class_id,
            )
        ).scalar_one_or_none()
        if att is not None:
            att.live_session_id = sess.id
            att.left_at = now
            att.hand_raised = False
            att.connected_seconds = max(int(att.connected_seconds or 0), int(part.total_connected_seconds or 0))
        cls_obj = db.get(AcademyClass, class_id)
        if cls_obj is not None:
            recalculate_session_attendance(db, sess, cls_obj)
        db.commit()
    return {"left": True}


@router.post("/student/live/{class_id}/raise-hand")
def student_toggle_raise_hand(
    class_id: int,
    payload: LiveRaiseHandRequest,
    db: Session = Depends(get_db),
    student_claims: dict[str, Any] = Depends(require_student),
) -> dict[str, Any]:
    sid, _, _, _, _ = _require_student_live_access(db, class_id, student_claims)
    sess = db.execute(
        select(AcademyLiveSession).where(
            AcademyLiveSession.class_id == class_id,
            AcademyLiveSession.status == "live",
        )
    ).scalar_one_or_none()
    if sess is None:
        raise HTTPException(status_code=409, detail="Live session is not active.")
    part = db.execute(
        select(AcademyLiveParticipant).where(
            AcademyLiveParticipant.session_id == sess.id,
            AcademyLiveParticipant.peer_id == f"student_{sid}",
            AcademyLiveParticipant.is_removed.is_(False),
        )
    ).scalar_one_or_none()
    if part is None:
        raise HTTPException(status_code=403, detail="Join the classroom first.")
    now = datetime.now(timezone.utc)
    part.hand_raised = bool(payload.raised)
    part.hand_raised_at = now if payload.raised else None
    att = db.execute(
        select(AcademyLiveAttendance)
        .where(
            AcademyLiveAttendance.student_id == sid,
            AcademyLiveAttendance.class_id == class_id,
        )
        .order_by(AcademyLiveAttendance.id.asc())
        .limit(1)
    ).scalars().first()
    if att is not None:
        att.hand_raised = bool(payload.raised)
    db.commit()
    return {"hand_raised": part.hand_raised}


@router.post("/student/live/{class_id}/chat", response_model=LiveChatMessageOut)
def student_send_live_chat(
    class_id: int,
    payload: LiveChatSendRequest,
    db: Session = Depends(get_db),
    student_claims: dict[str, Any] = Depends(require_student),
) -> LiveChatMessageOut:
    sid, _, name, _, _ = _require_student_live_access(db, class_id, student_claims)
    sess = db.execute(
        select(AcademyLiveSession).where(
            AcademyLiveSession.class_id == class_id,
            AcademyLiveSession.status == "live",
        )
    ).scalar_one_or_none()
    if sess is None:
        raise HTTPException(status_code=409, detail="Live session is not active.")
    part = db.execute(
        select(AcademyLiveParticipant).where(
            AcademyLiveParticipant.session_id == sess.id,
            AcademyLiveParticipant.peer_id == f"student_{sid}",
            AcademyLiveParticipant.is_removed.is_(False),
        )
    ).scalar_one_or_none()
    if part is None:
        raise HTTPException(status_code=403, detail="Join the live classroom before sending messages.")

    # Anti-spam limit: max 5 messages per 10 seconds per student
    rk = f"{sess.id}:{sid}"
    now_ts = time.time()
    recent = [t for t in _CHAT_RATE_WINDOW.get(rk, []) if now_ts - t <= 10.0]
    if len(recent) >= 5:
        raise HTTPException(status_code=429, detail="Slow down slightly before sending more messages.")
    recent.append(now_ts)
    _CHAT_RATE_WINDOW[rk] = recent

    msg = AcademyLiveChatMessage(
        session_id=sess.id,
        class_id=class_id,
        sender_role="student",
        sender_user_id=sid,
        sender_name=name,
        message_text=payload.message_text,
    )
    db.add(msg)
    db.commit()
    db.refresh(msg)
    return LiveChatMessageOut(
        id=msg.id,
        sender_role=msg.sender_role,
        sender_user_id=msg.sender_user_id,
        sender_name=msg.sender_name,
        message_text=msg.message_text,
        is_pinned=msg.is_pinned,
        is_deleted=msg.is_deleted,
        created_at=msg.created_at,
    )


# =============================================================================
# ADMIN LIVE CLASSROOM MONITORING & EMERGENCY END CONTROLS
# =============================================================================


def _build_admin_monitor_item(
    db: Session,
    cls: AcademyClass,
    *,
    teacher: TeacherAccount | None,
    latest_sess: AcademyLiveSession | None,
    online_count: int,
) -> AdminLiveMonitorClassItem:
    from app.api.v1.admin_scheduling import format_ist_times_and_display_status

    date_ist, start_ist, end_ist, disp, _, _ = format_ist_times_and_display_status(cls)
    return AdminLiveMonitorClassItem(
        class_id=cls.id,
        code=cls.code,
        title=cls.title,
        class_level=cls.class_level,
        class_label=f"Class {cls.class_level}",
        subject=cls.subject,
        board=cls.board,
        chapter=cls.chapter or "",
        topic=cls.topic or "",
        teacher_id=teacher.id if teacher else None,
        teacher_code=f"TEA{teacher.id:03d}" if teacher else "",
        teacher_name=teacher.full_name if teacher else cls.teacher_name,
        teacher_photo_url=_teacher_photo_url(teacher),
        status=cls.status,
        display_status="LIVE NOW" if cls.status == "live" else disp,
        scheduled_date_ist=date_ist,
        start_time_ist=start_ist,
        end_time_ist=end_ist,
        duration_minutes=cls.duration_minutes,
        actual_started_at=latest_sess.actual_started_at if latest_sess else None,
        actual_ended_at=latest_sess.actual_ended_at if latest_sess else None,
        participant_count=online_count,
        max_live_capacity=latest_sess.max_live_capacity if latest_sess else min(int(getattr(cls, "max_participants", 40) or 40), MAX_TESTED_P2P_PARTICIPANTS),
        session_id=latest_sess.id if latest_sess else None,
    )


@router.get("/admin/live/overview", response_model=AdminLiveOverviewOut)
def admin_live_monitoring_overview(
    db: Session = Depends(get_db),
    _admin: dict[str, Any] = Depends(require_admin),
) -> AdminLiveOverviewOut:
    _auto_close_abandoned_sessions(db)
    classes = list(
        db.execute(
            select(AcademyClass)
            .where(AcademyClass.class_type == "live")
            .order_by(AcademyClass.scheduled_at.desc().nullslast(), AcademyClass.id.desc())
        ).scalars().all()
    )
    assigns = {
        a.academy_class_id: a.teacher_id
        for a in db.execute(select(TeacherClassAssignment)).scalars().all()
    }
    teachers = {t.id: t for t in db.execute(select(TeacherAccount)).scalars().all()}

    sessions_by_class: dict[int, AcademyLiveSession] = {}
    for s in db.execute(select(AcademyLiveSession).order_by(AcademyLiveSession.id.asc())).scalars().all():
        sessions_by_class[s.class_id] = s

    online_counts: dict[int, int] = {
        int(sid): int(cnt)
        for sid, cnt in db.execute(
            select(AcademyLiveParticipant.session_id, func.count(AcademyLiveParticipant.id))
            .where(
                AcademyLiveParticipant.role == "student",
                AcademyLiveParticipant.is_online.is_(True),
                AcademyLiveParticipant.is_removed.is_(False),
            )
            .group_by(AcademyLiveParticipant.session_id)
        ).all()
    }

    now_ist_date = datetime.now(IST_ZONE).date()
    live_now: list[AdminLiveMonitorClassItem] = []
    todays: list[AdminLiveMonitorClassItem] = []
    upcoming: list[AdminLiveMonitorClassItem] = []
    completed: list[AdminLiveMonitorClassItem] = []
    cancelled: list[AdminLiveMonitorClassItem] = []

    for c in classes:
        tid = assigns.get(c.id)
        tch = teachers.get(tid) if tid is not None else None
        sess = sessions_by_class.get(c.id)
        p_cnt = online_counts.get(sess.id, 0) if (sess and sess.status == "live") else 0
        item = _build_admin_monitor_item(db, c, teacher=tch, latest_sess=sess, online_count=p_cnt)
        st = (c.status or "").lower()
        if st == "live" and sess and sess.status == "live":
            live_now.append(item)
        elif st == "cancelled":
            cancelled.append(item)
        elif st in {"completed", "ended"}:
            completed.append(item)
        elif st != "draft" and c.is_published:
            s_utc = _as_utc(c.scheduled_at)
            if s_utc and s_utc.astimezone(IST_ZONE).date() == now_ist_date:
                todays.append(item)
            else:
                upcoming.append(item)

    return AdminLiveOverviewOut(
        live_now=live_now,
        todays=todays,
        upcoming=upcoming,
        completed=completed,
        cancelled=cancelled,
    )


@router.get("/admin/live/{class_id}/monitor", response_model=AdminLiveMonitorDetailOut)
def admin_monitor_live_class(
    class_id: int,
    db: Session = Depends(get_db),
    _admin: dict[str, Any] = Depends(require_admin),
) -> AdminLiveMonitorDetailOut:
    cls = db.get(AcademyClass, class_id)
    if cls is None:
        raise HTTPException(status_code=404, detail="Live class not found.")
    teacher = _get_assigned_teacher(db, class_id)
    sess = db.execute(
        select(AcademyLiveSession)
        .where(AcademyLiveSession.class_id == class_id)
        .order_by(AcademyLiveSession.id.desc())
        .limit(1)
    ).scalar_one_or_none()

    parts: list[AcademyLiveParticipant] = []
    msgs: list[AcademyLiveChatMessage] = []
    online_cnt = 0
    if sess is not None:
        parts = list(
            db.execute(
                select(AcademyLiveParticipant)
                .where(
                    AcademyLiveParticipant.session_id == sess.id,
                    AcademyLiveParticipant.role == "student",
                )
                .order_by(AcademyLiveParticipant.joined_at.asc())
            ).scalars().all()
        )
        online_cnt = sum(1 for p in parts if p.is_online and not p.is_removed)
        msgs = list(
            db.execute(
                select(AcademyLiveChatMessage)
                .where(AcademyLiveChatMessage.session_id == sess.id)
                .order_by(AcademyLiveChatMessage.id.desc())
                .limit(30)
            ).scalars().all()
        )
        msgs.reverse()

    return AdminLiveMonitorDetailOut(
        item=_build_admin_monitor_item(db, cls, teacher=teacher, latest_sess=sess, online_count=online_cnt),
        participants=[
            LiveParticipantOut(
                peer_id=p.peer_id,
                role=p.role,
                user_id=p.user_id,
                display_name=p.display_name,
                is_online=p.is_online,
                hand_raised=p.hand_raised,
                mic_permitted=p.mic_permitted,
                is_muted_by_teacher=p.is_muted_by_teacher,
                joined_at=p.joined_at,
            )
            for p in parts
        ],
        recent_messages=[
            LiveChatMessageOut(
                id=m.id,
                sender_role=m.sender_role,
                sender_user_id=m.sender_user_id,
                sender_name=m.sender_name,
                message_text="[Deleted]" if m.is_deleted else m.message_text,
                is_pinned=m.is_pinned,
                is_deleted=m.is_deleted,
                created_at=m.created_at,
            )
            for m in msgs
        ],
    )


@router.post("/admin/live/{class_id}/emergency-end")
def admin_emergency_end_live_class(
    class_id: int,
    payload: EndLiveClassRequest,
    db: Session = Depends(get_db),
    admin: dict[str, Any] = Depends(require_admin),
) -> dict[str, Any]:
    cls = db.get(AcademyClass, class_id)
    if cls is None:
        raise HTTPException(status_code=404, detail="Live class not found.")
    sess = db.execute(
        select(AcademyLiveSession)
        .where(AcademyLiveSession.class_id == class_id, AcademyLiveSession.status == "live")
        .order_by(AcademyLiveSession.id.desc())
        .limit(1)
    ).scalar_one_or_none()
    admin_user = str(admin.get("sub", "admin"))
    if sess is not None:
        _close_live_session_cleanly(
            db,
            sess=sess,
            cls=cls,
            ended_by_role="admin",
            actor_username=admin_user,
            reason=payload.reason or "Emergency ended by administrator",
        )
    else:
        cls.status = "ended"
        db.add(
            AcademyClassHistory(
                class_id=cls.id,
                teacher_id=None,
                admin_username=admin_user,
                action="emergency_ended_live",
                detail=f"Force ended by Admin: {payload.reason}",
            )
        )
    db.commit()
    return {"ended": True, "class_id": class_id, "status": "ended"}
