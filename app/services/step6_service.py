"""Core services for Step 6: Server-authoritative Live Quiz scoring/leaderboard & Automatic Attendance tracking."""

from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.academy import (
    AcademyAttendancePolicy,
    AcademyClass,
    AcademyClassEntitlement,
    AcademyLiveAttendance,
    AcademyLiveParticipant,
    AcademyLiveQuiz,
    AcademyLiveQuizResponse,
    AcademyLiveSession,
)
from app.models.student import Student
from app.schemas.step6_academy import (
    AttendancePolicyOut,
    LiveLeaderboardEntryOut,
    LiveQuizStateOut,
)


def _as_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def get_or_create_attendance_policy(db: Session) -> AcademyAttendancePolicy:
    policy = db.execute(select(AcademyAttendancePolicy).order_by(AcademyAttendancePolicy.id.asc()).limit(1)).scalar_one_or_none()
    if policy is None:
        policy = AcademyAttendancePolicy(
            present_min_percent=75,
            late_join_grace_minutes=10,
            min_duration_minutes=5,
            updated_by_admin="system",
        )
        db.add(policy)
        db.flush()
    return policy


def policy_to_out(policy: AcademyAttendancePolicy) -> AttendancePolicyOut:
    return AttendancePolicyOut(
        present_min_percent=policy.present_min_percent,
        late_join_grace_minutes=policy.late_join_grace_minutes,
        min_duration_minutes=policy.min_duration_minutes,
        rule_summary=(
            f"Present requires >= {policy.present_min_percent}% of live duration "
            f"(min {policy.min_duration_minutes}m); joining > {policy.late_join_grace_minutes}m after start is marked Late."
        ),
    )


def compute_attendance_metrics(
    *,
    connected_seconds: int,
    actual_class_duration_seconds: int,
    joined_at: datetime | None,
    session_started_at: datetime | None,
    policy: AcademyAttendancePolicy,
) -> tuple[int, str, bool]:
    """Compute bounded attendance percentage, status, and lateness without overlapping or fake values."""
    if connected_seconds <= 0 or joined_at is None:
        return 0, "absent", False

    class_dur = max(1, actual_class_duration_seconds)
    bounded_conn = min(max(0, connected_seconds), class_dur)
    pct = max(0, min(100, round((bounded_conn / class_dur) * 100)))

    is_late = False
    j_utc = _as_utc(joined_at)
    s_utc = _as_utc(session_started_at)
    if j_utc and s_utc:
        grace_cutoff = s_utc + timedelta(minutes=max(1, policy.late_join_grace_minutes))
        if j_utc > grace_cutoff:
            is_late = True

    min_dur_sec = max(1, policy.min_duration_minutes) * 60
    # Short test sessions (< min_duration_minutes) still credit attendance proportionally by percentage
    meets_min_duration = bounded_conn >= min_dur_sec or class_dur < min_dur_sec

    if pct >= policy.present_min_percent and meets_min_duration:
        status = "late" if is_late else "present"
    elif bounded_conn > 0:
        status = "partial"
    else:
        status = "absent"
    return pct, status, is_late


def recalculate_session_attendance(db: Session, sess: AcademyLiveSession, cls: AcademyClass) -> None:
    """Sync all participant durations into AcademyLiveAttendance cleanly when session ends or syncs."""
    policy = get_or_create_attendance_policy(db)
    started = _as_utc(sess.actual_started_at) or datetime.now(timezone.utc)
    ended = _as_utc(sess.actual_ended_at) or datetime.now(timezone.utc)
    class_dur_sec = max(1, int((ended - started).total_seconds()))

    parts = list(
        db.execute(
            select(AcademyLiveParticipant).where(
                AcademyLiveParticipant.session_id == sess.id,
                AcademyLiveParticipant.role == "student",
            )
        ).scalars().all()
    )

    for p in parts:
        # Ensure minimum 1s credit if joined & left quickly without hitting a second heartbeat
        j_utc = _as_utc(p.joined_at) or started
        l_utc = _as_utc(p.left_at) or ended
        wall_span = max(0, int((l_utc - j_utc).total_seconds()))
        effective_conn = min(max(int(p.total_connected_seconds or 0), wall_span if wall_span <= 30 else 0), class_dur_sec)
        if effective_conn == 0 and p.joined_at is not None and l_utc > j_utc:
            effective_conn = min(max(1, wall_span), class_dur_sec)

        pct, st_label, is_late = compute_attendance_metrics(
            connected_seconds=effective_conn,
            actual_class_duration_seconds=class_dur_sec,
            joined_at=p.joined_at,
            session_started_at=sess.actual_started_at,
            policy=policy,
        )

        att = db.execute(
            select(AcademyLiveAttendance)
            .where(
                AcademyLiveAttendance.student_id == p.user_id,
                AcademyLiveAttendance.class_id == cls.id,
            )
            .order_by(AcademyLiveAttendance.id.asc())
            .limit(1)
        ).scalars().first()
        if att is None:
            att = AcademyLiveAttendance(
                student_id=p.user_id,
                class_id=cls.id,
                joined_at=p.joined_at,
                left_at=p.left_at or ended,
                hand_raised=p.hand_raised,
                mic_permitted=p.mic_permitted,
                connected_seconds=effective_conn,
                attended_minutes=max(0, round(effective_conn / 60)),
                rejoin_count=0,
                live_session_id=sess.id,
                class_duration_sec=class_dur_sec,
                attendance_percent=pct,
                attendance_status=st_label,
                is_late=is_late,
            )
            db.add(att)
        else:
            att.live_session_id = sess.id
            att.left_at = p.left_at or ended
            att.connected_seconds = max(int(att.connected_seconds or 0), effective_conn)
            att.attended_minutes = max(0, round(att.connected_seconds / 60))
            att.class_duration_sec = class_dur_sec
            pct2, st2, late2 = compute_attendance_metrics(
                connected_seconds=att.connected_seconds,
                actual_class_duration_seconds=class_dur_sec,
                joined_at=att.joined_at,
                session_started_at=sess.actual_started_at,
                policy=policy,
            )
            att.attendance_percent = pct2
            att.attendance_status = st2
            att.is_late = late2


def build_live_quiz_leaderboard(
    db: Session, lq: AcademyLiveQuiz
) -> list[LiveLeaderboardEntryOut]:
    total_q = len(lq.questions_snapshot_json or [])
    rows = list(
        db.execute(
            select(AcademyLiveQuizResponse).where(AcademyLiveQuizResponse.live_quiz_id == lq.id)
        ).scalars().all()
    )
    if not rows:
        return []

    agg: dict[int, dict[str, Any]] = {}
    for r in rows:
        entry = agg.get(r.student_id)
        if entry is None:
            entry = {
                "student_id": r.student_id,
                "student_name": r.student_name,
                "correct_answers": 0,
                "points_earned": 0,
                "total_response_ms": 0,
            }
            agg[r.student_id] = entry
        if r.is_correct:
            entry["correct_answers"] += 1
        entry["points_earned"] += int(r.points_earned or 0)
        entry["total_response_ms"] += int(r.response_ms or 0)

    ordered = sorted(
        agg.values(),
        key=lambda x: (-x["points_earned"], -x["correct_answers"], x["total_response_ms"], x["student_id"]),
    )

    out: list[LiveLeaderboardEntryOut] = []
    prev_key: tuple[int, int] | None = None
    prev_rank = 0
    for idx, item in enumerate(ordered, start=1):
        tie_key = (item["points_earned"], item["correct_answers"])
        if tie_key == prev_key:
            rank = prev_rank
        else:
            rank = idx
            prev_rank = idx
            prev_key = tie_key
        out.append(
            LiveLeaderboardEntryOut(
                rank=rank,
                student_id=item["student_id"],
                student_name=item["student_name"],
                correct_answers=item["correct_answers"],
                total_questions=total_q,
                points_earned=item["points_earned"],
                total_response_ms=item["total_response_ms"],
            )
        )
    return out


def serialize_live_quiz_state(
    db: Session,
    lq: AcademyLiveQuiz,
    *,
    role: str,
    student_id: int | None = None,
    lang: str = "en",
) -> LiveQuizStateOut:
    now = datetime.now(timezone.utc)
    questions = list(lq.questions_snapshot_json or [])
    total_q = len(questions)
    idx = max(0, min(lq.current_question_index, max(0, total_q - 1)))

    # Auto-close active question if server deadline has passed
    if lq.status == "active" and lq.question_status == "active" and lq.question_deadline_at is not None:
        dl = _as_utc(lq.question_deadline_at)
        if dl and now > dl:
            lq.question_status = "ended"
            db.flush()

    q_obj: dict[str, Any] = questions[idx] if total_q > 0 else {}
    q_text = (q_obj.get("question_ta") or q_obj.get("question_en") or "") if lang == "ta" else (q_obj.get("question_en") or "")
    opts = (
        (q_obj.get("options_ta") if len(q_obj.get("options_ta") or []) == 4 else None)
        or q_obj.get("options_en")
        or []
    ) if lang == "ta" else (q_obj.get("options_en") or [])

    dl_utc = _as_utc(lq.question_deadline_at)
    secs_rem = 0
    if lq.question_status == "active" and dl_utc is not None:
        secs_rem = max(0, int((dl_utc - now).total_seconds()))

    resp_count = int(
        db.execute(
            select(func.count(AcademyLiveQuizResponse.id)).where(
                AcademyLiveQuizResponse.live_quiz_id == lq.id,
                AcademyLiveQuizResponse.question_index == idx,
            )
        ).scalar_one()
    )

    reveal_allowed = role == "teacher" or lq.question_status == "revealed" or lq.status == "completed"
    correct_idx = int(q_obj.get("correct_index", 0)) if (reveal_allowed and q_obj) else None
    expl = str(q_obj.get("explanation_en") or "") if (reveal_allowed and q_obj) else ""

    self_sub = False
    self_sel: int | None = None
    self_ok: bool | None = None
    self_pts = 0
    self_total = 0
    self_correct_cnt = 0

    if student_id is not None:
        all_mine = list(
            db.execute(
                select(AcademyLiveQuizResponse).where(
                    AcademyLiveQuizResponse.live_quiz_id == lq.id,
                    AcademyLiveQuizResponse.student_id == student_id,
                )
            ).scalars().all()
        )
        for r in all_mine:
            self_total += int(r.points_earned or 0)
            if r.is_correct:
                self_correct_cnt += 1
            if r.question_index == idx:
                self_sub = True
                self_sel = r.selected_index
                if reveal_allowed:
                    self_ok = r.is_correct
                    self_pts = r.points_earned

    from app.services.mastery_service import (
        _resolve_quiz_context,
        finalize_quiz_mastery_for_participants,
        get_student_quiz_mastery_result,
    )

    course_name, batch_name, topic, _, _ = _resolve_quiz_context(db, lq)
    joined_ids = {int(s) for s in (lq.joined_student_ids_json or []) if isinstance(s, (int, str)) and str(s).isdigit()}
    resp_sids = {
        int(sid_val)
        for sid_val in db.execute(
            select(AcademyLiveQuizResponse.student_id).where(AcademyLiveQuizResponse.live_quiz_id == lq.id)
        ).scalars().all()
    }
    all_joined_ids = joined_ids | resp_sids

    mastery_res = None
    if lq.status == "completed" and role == "student" and student_id is not None:
        if student_id in all_joined_ids:
            finalize_quiz_mastery_for_participants(db, lq, extra_student_id=student_id)
            mastery_res = get_student_quiz_mastery_result(db, student_id, lq.id, lang=lang)

    lb = build_live_quiz_leaderboard(db, lq)
    return LiveQuizStateOut(
        live_quiz_id=lq.id,
        assignment_id=lq.assignment_id,
        title=lq.title,
        topic=topic,
        course_name=course_name,
        batch_name=batch_name,
        status=lq.status,
        total_questions=total_q,
        current_question_index=idx,
        question_status=lq.question_status,
        question_text=q_text,
        options=[str(o) for o in opts],
        points=int(q_obj.get("points", 10)) if q_obj else 10,
        time_limit_sec=int(lq.question_duration_sec or (q_obj.get("time_limit_sec", 30) if q_obj else 30)),
        seconds_remaining=secs_rem,
        question_deadline_at=lq.question_deadline_at,
        joined_count=len(all_joined_ids),
        self_joined=(student_id in all_joined_ids) if student_id is not None else False,
        response_count=resp_count,
        correct_index=correct_idx,
        explanation=expl,
        self_submitted=self_sub,
        self_selected_index=self_sel,
        self_is_correct=self_ok,
        self_points_earned=self_pts,
        self_total_score=self_total,
        self_correct_count=self_correct_cnt,
        leaderboard=lb,
        mastery_result=mastery_res,
    )
