"""Service layer for Live Quiz Mastery Stars, Daily Star History & Permanent Trophy Milestones."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.academy import (
    AcademyAssignment,
    AcademyClass,
    AcademyLiveQuiz,
    AcademyLiveQuizResponse,
)
from app.models.courses import Course, CourseBatch
from app.models.mastery import StudentMasteryQuizRecord, StudentTrophyMilestone
from app.models.student import Student
from app.schemas.mastery import (
    DailyStarPointOut,
    NextTrophyTargetOut,
    QuizAnswerReviewItemOut,
    QuizJourneyItemOut,
    QuizJourneyResponse,
    QuizMasteryResultOut,
    TrophyMilestoneOut,
    TrophyRoomResponse,
)

_IST = ZoneInfo("Asia/Kolkata")

TROPHY_MILESTONES: tuple[dict[str, Any], ...] = (
    {
        "code": "BRONZE_MASTER",
        "tier": "bronze",
        "threshold": 30,
        "title_en": "Bronze Master",
        "title_ta": "வெண்கல சாம்பியன்",
    },
    {
        "code": "SILVER_MASTER",
        "tier": "silver",
        "threshold": 60,
        "title_en": "Silver Master",
        "title_ta": "வெள்ளி சாம்பியன்",
    },
    {
        "code": "GOLDEN_MASTER",
        "tier": "gold",
        "threshold": 120,
        "title_en": "Golden Master",
        "title_ta": "தங்க சாம்பியன்",
    },
    {
        "code": "DIAMOND_MASTER",
        "tier": "diamond",
        "threshold": 180,
        "title_en": "Diamond Master",
        "title_ta": "வைர சாம்பியன்",
    },
    {
        "code": "LEGENDARY_MASTER",
        "tier": "legendary",
        "threshold": 270,
        "title_en": "Legendary Master",
        "title_ta": "புகழ்பெற்ற சாம்பியன்",
    },
)

MILESTONE_BY_CODE: dict[str, dict[str, Any]] = {m["code"]: m for m in TROPHY_MILESTONES}


def _as_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def _ist_date(dt: datetime | None) -> str:
    u = _as_utc(dt) or datetime.now(timezone.utc)
    return u.astimezone(_IST).strftime("%Y-%m-%d")


def _ist_short_label(dt: datetime | None) -> str:
    u = _as_utc(dt) or datetime.now(timezone.utc)
    return u.astimezone(_IST).strftime("%b %d")


def calculate_quiz_mastery_stars(correct_answers: int, total_questions: int) -> int:
    """Deterministic accuracy-to-stars conversion:
    - 100% -> 3 Mastery Stars
    - >=80% -> 2 Mastery Stars
    - >=60% -> 1 Mastery Star
    - <60% -> 0 Mastery Stars
    """
    if total_questions <= 0 or correct_answers <= 0:
        return 0
    if correct_answers >= total_questions:
        return 3
    scaled = correct_answers * 100
    if scaled >= total_questions * 80:
        return 2
    if scaled >= total_questions * 60:
        return 1
    return 0


def compute_next_trophy_target(total_stars: int) -> NextTrophyTargetOut:
    clean_stars = max(0, int(total_stars or 0))
    for item in TROPHY_MILESTONES:
        thr = int(item["threshold"])
        if clean_stars < thr:
            pct = max(0, min(99, int(round((clean_stars * 100) / thr))))
            return NextTrophyTargetOut(
                code=item["code"],
                tier=item["tier"],
                title_en=item["title_en"],
                title_ta=item["title_ta"],
                threshold_stars=thr,
                current_stars=clean_stars,
                stars_remaining=thr - clean_stars,
                progress_percent=pct,
                all_unlocked=False,
            )
    top = TROPHY_MILESTONES[-1]
    return NextTrophyTargetOut(
        code=top["code"],
        tier=top["tier"],
        title_en=top["title_en"],
        title_ta=top["title_ta"],
        threshold_stars=int(top["threshold"]),
        current_stars=clean_stars,
        stars_remaining=0,
        progress_percent=100,
        all_unlocked=True,
    )


def get_student_total_mastery_stars(db: Session, student_id: int) -> int:
    return int(
        db.execute(
            select(func.coalesce(func.sum(StudentMasteryQuizRecord.stars_earned), 0)).where(
                StudentMasteryQuizRecord.student_id == student_id
            )
        ).scalar_one()
        or 0
    )


def get_student_date_mastery_stars(db: Session, student_id: int, target_date_ist: str) -> int:
    rows = list(
        db.execute(
            select(StudentMasteryQuizRecord).where(
                StudentMasteryQuizRecord.student_id == student_id
            )
        )
        .scalars()
        .all()
    )
    return sum(int(r.stars_earned or 0) for r in rows if _ist_date(r.completed_at) == target_date_ist)


def _resolve_quiz_context(db: Session, lq: AcademyLiveQuiz) -> tuple[str, str, str, int | None, int | None]:
    course_id: int | None = None
    batch_id: int | None = None
    course_name = ""
    batch_name = ""
    topic = (lq.topic or "").strip()

    cls = db.get(AcademyClass, lq.class_id)
    if cls is not None:
        course_id = cls.course_id
        batch_id = cls.batch_id
        if not topic:
            topic = (cls.topic or cls.chapter or "").strip()
        if cls.course_id:
            course = db.get(Course, cls.course_id)
            if course is not None:
                course_name = (course.course_name or "").strip()
        if cls.batch_id:
            batch = db.get(CourseBatch, cls.batch_id)
            if batch is not None:
                batch_name = (batch.batch_name or "").strip()
        if not course_name:
            course_name = (cls.subject or cls.title or "").strip()
        if not batch_name:
            batch_name = f"Class {cls.class_level}"

    if lq.assignment_id:
        assign = db.get(AcademyAssignment, lq.assignment_id)
        if assign is not None:
            if not topic:
                topic = (assign.topic or assign.chapter or lq.title or "").strip()
            if not course_name:
                course_name = (assign.subject or "").strip()

    if not topic:
        topic = (lq.title or "").strip()
    return course_name, batch_name, topic, course_id, batch_id


def _build_answers_snapshot(
    lq: AcademyLiveQuiz,
    responses: list[AcademyLiveQuizResponse],
) -> list[dict[str, Any]]:
    questions = list(lq.questions_snapshot_json or [])
    resp_by_idx = {int(r.question_index): r for r in responses}
    out: list[dict[str, Any]] = []
    for idx, q_obj in enumerate(questions):
        r = resp_by_idx.get(idx)
        correct_idx = int(q_obj.get("correct_index", 0))
        opts = [str(o) for o in (q_obj.get("options_en") or [])]
        if r is None:
            st = "unanswered"
            sel_idx: int | None = None
            is_ok = False
        elif r.is_correct:
            st = "correct"
            sel_idx = int(r.selected_index)
            is_ok = True
        else:
            st = "incorrect"
            sel_idx = int(r.selected_index)
            is_ok = False
        out.append(
            {
                "question_index": idx,
                "question_text": str(q_obj.get("question_en") or ""),
                "question_text_ta": str(q_obj.get("question_ta") or ""),
                "options": opts,
                "options_ta": [str(o) for o in (q_obj.get("options_ta") or [])],
                "selected_index": sel_idx,
                "correct_index": correct_idx,
                "is_correct": is_ok,
                "status": st,
                "explanation": str(q_obj.get("explanation_en") or ""),
            }
        )
    return out


def sync_student_trophy_milestones(
    db: Session,
    student_id: int,
    *,
    total_stars: int | None = None,
    course_name: str = "",
    batch_name: str = "",
) -> list[StudentTrophyMilestone]:
    """Idempotently unlock all trophy milestones matching student's cumulative mastery stars."""
    stars = total_stars if total_stars is not None else get_student_total_mastery_stars(db, student_id)
    existing = {
        m.milestone_code: m
        for m in db.execute(
            select(StudentTrophyMilestone).where(StudentTrophyMilestone.student_id == student_id)
        )
        .scalars()
        .all()
    }
    newly_created: list[StudentTrophyMilestone] = []
    for cfg in TROPHY_MILESTONES:
        code = cfg["code"]
        thr = int(cfg["threshold"])
        if stars >= thr and code not in existing:
            row = StudentTrophyMilestone(
                student_id=student_id,
                milestone_code=code,
                title_en=cfg["title_en"],
                title_ta=cfg["title_ta"],
                threshold_stars=thr,
                total_stars_at_unlock=stars,
                course_name=course_name or "",
                batch_name=batch_name or "",
                celebrated_at=None,
            )
            try:
                with db.begin_nested():
                    db.add(row)
                    db.flush()
                existing[code] = row
                newly_created.append(row)
            except IntegrityError:
                pass
    return newly_created


def finalize_quiz_mastery_for_participants(
    db: Session,
    lq: AcademyLiveQuiz,
    *,
    extra_student_id: int | None = None,
) -> list[StudentMasteryQuizRecord]:
    """Persist idempotent mastery star records and unlock milestone trophies when a quiz is completed."""
    if lq.status != "completed":
        return []

    questions = list(lq.questions_snapshot_json or [])
    total_q = len(questions)
    all_resps = list(
        db.execute(
            select(AcademyLiveQuizResponse).where(AcademyLiveQuizResponse.live_quiz_id == lq.id)
        )
        .scalars()
        .all()
    )
    by_student: dict[int, list[AcademyLiveQuizResponse]] = {}
    for r in all_resps:
        by_student.setdefault(int(r.student_id), []).append(r)

    joined_ids = {int(s) for s in (lq.joined_student_ids_json or []) if isinstance(s, (int, str)) and str(s).isdigit()}
    target_sids = set(by_student.keys()) | joined_ids
    if extra_student_id is not None:
        target_sids.add(int(extra_student_id))

    course_name, batch_name, topic, course_id, batch_id = _resolve_quiz_context(db, lq)
    completed_dt = _as_utc(lq.ended_at) or datetime.now(timezone.utc)

    created_or_loaded: list[StudentMasteryQuizRecord] = []
    for sid in sorted(target_sids):
        existing = db.execute(
            select(StudentMasteryQuizRecord).where(
                StudentMasteryQuizRecord.student_id == sid,
                StudentMasteryQuizRecord.live_quiz_id == lq.id,
            )
        ).scalar_one_or_none()
        if existing is not None:
            created_or_loaded.append(existing)
            continue

        s_resps = by_student.get(sid, [])
        correct_cnt = sum(1 for r in s_resps if r.is_correct)
        xp_sum = sum(int(r.points_earned or 0) for r in s_resps)
        accuracy = int(round((correct_cnt * 100) / total_q)) if total_q > 0 else 0
        stars = calculate_quiz_mastery_stars(correct_cnt, total_q)
        snapshot = _build_answers_snapshot(lq, s_resps)

        rec = StudentMasteryQuizRecord(
            student_id=sid,
            live_quiz_id=lq.id,
            class_id=lq.class_id,
            course_id=course_id,
            batch_id=batch_id,
            course_name=course_name,
            batch_name=batch_name,
            quiz_title=lq.title,
            topic=topic,
            correct_answers=correct_cnt,
            total_questions=total_q,
            accuracy_percent=accuracy,
            stars_earned=stars,
            xp_earned=xp_sum,
            answers_snapshot_json=snapshot,
            completed_at=completed_dt,
        )
        try:
            with db.begin_nested():
                db.add(rec)
                db.flush()
        except IntegrityError:
            rec = db.execute(
                select(StudentMasteryQuizRecord).where(
                    StudentMasteryQuizRecord.student_id == sid,
                    StudentMasteryQuizRecord.live_quiz_id == lq.id,
                )
            ).scalar_one()

        total_stars = get_student_total_mastery_stars(db, sid)
        sync_student_trophy_milestones(
            db,
            sid,
            total_stars=total_stars,
            course_name=course_name,
            batch_name=batch_name,
        )
        created_or_loaded.append(rec)

    return created_or_loaded


def _serialize_trophy_item(
    cfg: dict[str, Any],
    unlocked_row: StudentTrophyMilestone | None,
    total_stars: int,
) -> TrophyMilestoneOut:
    thr = int(cfg["threshold"])
    return TrophyMilestoneOut(
        code=cfg["code"],
        tier=cfg["tier"],
        title_en=cfg["title_en"],
        title_ta=cfg["title_ta"],
        threshold_stars=thr,
        unlocked=unlocked_row is not None,
        unlocked_at=unlocked_row.achieved_at if unlocked_row else None,
        celebrated_at=unlocked_row.celebrated_at if unlocked_row else None,
        total_stars_at_unlock=unlocked_row.total_stars_at_unlock if unlocked_row else None,
        course_name=unlocked_row.course_name if unlocked_row else "",
        batch_name=unlocked_row.batch_name if unlocked_row else "",
        stars_remaining=0 if unlocked_row is not None else max(0, thr - total_stars),
    )


def get_student_quiz_mastery_result(
    db: Session,
    student_id: int,
    live_quiz_id: int,
    *,
    lang: str = "en",
) -> QuizMasteryResultOut | None:
    lq = db.get(AcademyLiveQuiz, live_quiz_id)
    if lq is None:
        return None
    if lq.status == "completed":
        finalize_quiz_mastery_for_participants(db, lq)
        db.flush()

    rec = db.execute(
        select(StudentMasteryQuizRecord).where(
            StudentMasteryQuizRecord.student_id == student_id,
            StudentMasteryQuizRecord.live_quiz_id == live_quiz_id,
        )
    ).scalar_one_or_none()

    if rec is None:
        return None

    total_stars = get_student_total_mastery_stars(db, student_id)
    today_date = _ist_date(rec.completed_at)
    today_stars = get_student_date_mastery_stars(db, student_id, today_date)

    sync_student_trophy_milestones(
        db,
        student_id,
        total_stars=total_stars,
        course_name=rec.course_name,
        batch_name=rec.batch_name,
    )
    unlocked_rows = list(
        db.execute(
            select(StudentTrophyMilestone)
            .where(StudentTrophyMilestone.student_id == student_id)
            .order_by(StudentTrophyMilestone.threshold_stars.asc())
        )
        .scalars()
        .all()
    )
    newly_uncelebrated = [
        _serialize_trophy_item(MILESTONE_BY_CODE[r.milestone_code], r, total_stars)
        for r in unlocked_rows
        if r.celebrated_at is None and r.milestone_code in MILESTONE_BY_CODE
    ]

    if rec.stars_earned >= 3:
        msg_en = "Awesome! Full marks & 3 Mastery Stars earned!"
        msg_ta = "அருமை! முழு மதிப்பெண் & 3 தேர்ச்சி நட்சத்திரங்கள் பெற்றீர்!"
    elif rec.stars_earned == 2:
        msg_en = "Great job! You earned 2 Mastery Stars!"
        msg_ta = "நன்று! 2 தேர்ச்சி நட்சத்திரங்கள் பெற்றீர்!"
    elif rec.stars_earned == 1:
        msg_en = "Well done! You earned 1 Mastery Star — aim even higher next time!"
        msg_ta = "நல்ல முயற்சி! 1 தேர்ச்சி நட்சத்திரம் பெற்றீர்!"
    else:
        msg_en = "Keep going! Practice makes Mastery Stars — you've got this!"
        msg_ta = "தொடர்ந்து முயற்சி செய்! பயிற்சியால் நட்சத்திரங்கள் நிச்சயம்!"

    review_items: list[QuizAnswerReviewItemOut] = []
    for raw in rec.answers_snapshot_json or []:
        q_txt = (
            (raw.get("question_text_ta") or raw.get("question_text") or "")
            if lang == "ta"
            else (raw.get("question_text") or "")
        )
        opts = (
            (raw.get("options_ta") if len(raw.get("options_ta") or []) == 4 else None)
            or raw.get("options")
            or []
        ) if lang == "ta" else (raw.get("options") or [])
        review_items.append(
            QuizAnswerReviewItemOut(
                question_index=int(raw.get("question_index", 0)),
                question_text=str(q_txt),
                options=[str(o) for o in opts],
                selected_index=raw.get("selected_index"),
                correct_index=int(raw.get("correct_index", 0)),
                is_correct=bool(raw.get("is_correct", False)),
                status=raw.get("status", "unanswered"),
                explanation=str(raw.get("explanation") or ""),
            )
        )

    return QuizMasteryResultOut(
        live_quiz_id=rec.live_quiz_id,
        class_id=rec.class_id,
        quiz_title=rec.quiz_title,
        topic=rec.topic,
        course_name=rec.course_name,
        batch_name=rec.batch_name,
        correct_answers=rec.correct_answers,
        total_questions=rec.total_questions,
        accuracy_percent=rec.accuracy_percent,
        stars_earned=rec.stars_earned,
        today_stars=today_stars,
        total_mastery_stars=total_stars,
        xp_earned=rec.xp_earned,
        completed_at=rec.completed_at,
        encouraging_message_en=msg_en,
        encouraging_message_ta=msg_ta,
        next_trophy=compute_next_trophy_target(total_stars),
        newly_unlocked_trophies=newly_uncelebrated,
        answer_review=review_items,
    )


def build_trophy_room_response(db: Session, student: Student) -> TrophyRoomResponse:
    total_stars = get_student_total_mastery_stars(db, student.id)
    today_date = _ist_date(datetime.now(timezone.utc))
    today_stars = get_student_date_mastery_stars(db, student.id, today_date)

    sync_student_trophy_milestones(db, student.id, total_stars=total_stars)
    db.flush()

    unlocked_map = {
        r.milestone_code: r
        for r in db.execute(
            select(StudentTrophyMilestone).where(StudentTrophyMilestone.student_id == student.id)
        )
        .scalars()
        .all()
    }
    trophies = [
        _serialize_trophy_item(cfg, unlocked_map.get(cfg["code"]), total_stars)
        for cfg in TROPHY_MILESTONES
    ]
    pending = next((t for t in trophies if t.unlocked and t.celebrated_at is None), None)
    first_name = (student.full_name or "Champion").strip().split()[0]

    return TrophyRoomResponse(
        student_id=student.id,
        student_name=student.full_name,
        student_first_name=first_name,
        total_mastery_stars=total_stars,
        today_stars=today_stars,
        unlocked_count=sum(1 for t in trophies if t.unlocked),
        total_trophies=len(TROPHY_MILESTONES),
        next_trophy=compute_next_trophy_target(total_stars),
        trophies=trophies,
        pending_celebration_trophy=pending,
    )


def build_quiz_journey_response(db: Session, student: Student) -> QuizJourneyResponse:
    room = build_trophy_room_response(db, student)
    records = list(
        db.execute(
            select(StudentMasteryQuizRecord)
            .where(StudentMasteryQuizRecord.student_id == student.id)
            .order_by(StudentMasteryQuizRecord.completed_at.desc(), StudentMasteryQuizRecord.id.desc())
            .limit(100)
        )
        .scalars()
        .all()
    )

    recent_items: list[QuizJourneyItemOut] = []
    by_day_stars: dict[str, int] = {}
    by_day_count: dict[str, int] = {}
    today_ist = _ist_date(datetime.now(timezone.utc))

    for rec in records:
        d_ist = _ist_date(rec.completed_at)
        lbl = "Today" if d_ist == today_ist else _ist_short_label(rec.completed_at)
        by_day_stars[d_ist] = by_day_stars.get(d_ist, 0) + int(rec.stars_earned or 0)
        by_day_count[d_ist] = by_day_count.get(d_ist, 0) + 1
        recent_items.append(
            QuizJourneyItemOut(
                id=rec.id,
                live_quiz_id=rec.live_quiz_id,
                class_id=rec.class_id,
                date_ist=d_ist,
                date_short_label=lbl,
                quiz_title=rec.quiz_title,
                topic=rec.topic,
                course_name=rec.course_name,
                batch_name=rec.batch_name,
                correct_answers=rec.correct_answers,
                total_questions=rec.total_questions,
                accuracy_percent=rec.accuracy_percent,
                stars_earned=rec.stars_earned,
                xp_earned=rec.xp_earned,
                completed_at=rec.completed_at,
            )
        )

    # Last 14 calendar days + any earlier active quiz days, newest last for charts or sorted desc
    daily_points: list[DailyStarPointOut] = []
    now_ist = datetime.now(timezone.utc).astimezone(_IST).date()
    for offset in range(13, -1, -1):
        d = now_ist - timedelta(days=offset)
        d_str = d.strftime("%Y-%m-%d")
        daily_points.append(
            DailyStarPointOut(
                date_ist=d_str,
                label="Today" if offset == 0 else d.strftime("%d %b"),
                stars=by_day_stars.get(d_str, 0),
                quizzes_count=by_day_count.get(d_str, 0),
            )
        )

    return QuizJourneyResponse(
        student_id=student.id,
        student_name=student.full_name,
        student_first_name=room.student_first_name,
        total_mastery_stars=room.total_mastery_stars,
        today_stars=room.today_stars,
        quizzes_completed=len(records),
        next_trophy=room.next_trophy,
        recent_quizzes=recent_items,
        daily_star_history=daily_points,
        milestones=room.trophies,
    )
