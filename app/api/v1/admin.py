from datetime import date, datetime, timedelta, timezone
import math
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.rate_limit import enforce_rate_limit
from app.core.security import (
    create_admin_session_token,
    hash_password,
    require_admin,
    revoke_admin_session,
    verify_admin_credentials,
)
from app.db.session import get_db
from app.models.admin import AdminAccount, AdminSession
from app.models.adventure import StudentAdventureMilestone, StudentAdventureRoundRecord
from app.models.learning import LearningTopic, StudentQuizAttempt
from app.models.module_rounds import StudentModuleRoundRecord
from app.models.rewards import (
    GameAttempt,
    Reward,
    StudentReward,
    StudentShopItem,
)
from app.models.speaking import SpeakingAttempt
from app.models.student import Student
from app.models.study import AIStudyNote, StudyMaterial
from app.schemas.student import (
    AdminAIStatusResponse,
    AdminClassSummaryItem,
    AdminDashboardResponse,
    AdminGameScoreItem,
    AdminLoginRequest,
    AdminSecuritySettingsResponse,
    AdminStudentDetailResponse,
    AdminStudentsPageResponse,
    AdminTokenResponse,
    ClassCountItem,
    ClassStudentGroup,
    DailyActivityItem,
    DailyCountItem,
    ScheduledFeatureItem,
    StudentDetailBadgeItem,
    StudentDetailGameItem,
    StudentDetailQuizItem,
    StudentDetailSpeakingItem,
    StudentOut,
    StudentPasscodeUpdate,
)
from app.services.gemini_client import (
    get_ai_runtime_status,
    verify_gemini_connection,
)

router = APIRouter(prefix="/admin", tags=["admin"])


def _escape_like(term: str) -> str:
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _as_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _as_utc_date(dt: datetime | None) -> date | None:
    utc_dt = _as_utc(dt)
    return utc_dt.date() if utc_dt is not None else None


def _level_info(total_xp: int) -> tuple[int, str]:
    level = max(1, (total_xp // 100) + 1)
    titles = (
        "Hatchling Explorer",
        "Jungle Sprout",
        "Dino Pathfinder",
        "Word Ranger",
        "Grammar Guardian",
        "DinoSpeak Legend",
    )
    return level, titles[min(level - 1, len(titles) - 1)]


def _compute_student_metrics_map(
    db: Session,
) -> tuple[dict[int, dict[str, Any]], int, int, int, int]:
    """Compute real database metrics per student without duplicating queries."""
    quiz_rows = db.execute(select(StudentQuizAttempt)).scalars().all()
    speaking_rows = db.execute(select(SpeakingAttempt)).scalars().all()
    game_rows = db.execute(select(GameAttempt)).scalars().all()
    award_rows = db.execute(
        select(StudentReward, Reward).join(Reward, StudentReward.reward_id == Reward.id)
    ).all()
    mod_rows = db.execute(select(StudentModuleRoundRecord)).scalars().all()
    adv_rows = db.execute(select(StudentAdventureRoundRecord)).scalars().all()
    adv_mile_rows = db.execute(select(StudentAdventureMilestone)).scalars().all()
    shop_rows = db.execute(
        select(
            StudentShopItem.student_id,
            func.coalesce(func.sum(StudentShopItem.coins_spent), 0),
        ).group_by(StudentShopItem.student_id)
    ).all()

    spent_by_student = {int(sid): int(spent) for sid, spent in shop_rows}

    pub_topics_by_class: dict[int, int] = {
        int(cls): int(cnt)
        for cls, cnt in db.execute(
            select(LearningTopic.class_level, func.count(LearningTopic.id))
            .where(LearningTopic.is_published.is_(True))
            .group_by(LearningTopic.class_level)
        ).all()
    }
    pub_notes_by_class: dict[int, int] = {
        int(cls): int(cnt)
        for cls, cnt in db.execute(
            select(AIStudyNote.class_level, func.count(AIStudyNote.id))
            .where(AIStudyNote.is_published.is_(True))
            .group_by(AIStudyNote.class_level)
        ).all()
    }

    metrics: dict[int, dict[str, Any]] = {}

    def _entry(student_id: int) -> dict[str, Any]:
        if student_id not in metrics:
            metrics[student_id] = {
                "quiz_attempts": 0,
                "quiz_stars": 0,
                "distinct_topics": set(),
                "speaking_attempts": 0,
                "speaking_stars": 0,
                "games_played": 0,
                "game_points": 0,
                "game_stars": 0,
                "best_game_score": 0,
                "badge_points": 0,
                "badges_count": 0,
                "mod_xp": 0,
                "mod_coins": 0,
                "mod_completed": 0,
                "adv_xp": 0,
                "adv_coins": 0,
                "activity_dates": set(),
            }
        return metrics[student_id]

    for q in quiz_rows:
        m = _entry(q.student_id)
        m["quiz_attempts"] += 1
        m["quiz_stars"] += int(q.stars_earned)
        m["distinct_topics"].add(q.topic_id)
        d = _as_utc_date(q.submitted_at)
        if d:
            m["activity_dates"].add(d)

    for sp in speaking_rows:
        m = _entry(sp.student_id)
        m["speaking_attempts"] += 1
        m["speaking_stars"] += int(sp.stars_earned)
        d = _as_utc_date(sp.created_at)
        if d:
            m["activity_dates"].add(d)

    for g in game_rows:
        m = _entry(g.student_id)
        m["games_played"] += 1
        m["game_points"] += int(g.points_earned)
        m["game_stars"] += int(g.stars_earned)
        if int(g.score_percent) > m["best_game_score"]:
            m["best_game_score"] = int(g.score_percent)
        d = _as_utc_date(g.created_at)
        if d:
            m["activity_dates"].add(d)

    for sr, reward in award_rows:
        m = _entry(sr.student_id)
        m["badge_points"] += int(reward.points_value)
        m["badges_count"] += 1

    for mr in mod_rows:
        m = _entry(mr.student_id)
        m["mod_xp"] += int(mr.xp_awarded)
        m["mod_coins"] += int(mr.coins_awarded)
        if mr.status == "completed":
            m["mod_completed"] += 1
        d = _as_utc_date(mr.last_attempted_at)
        if d:
            m["activity_dates"].add(d)

    for ar in adv_rows:
        m = _entry(ar.student_id)
        m["adv_xp"] += int(ar.xp_awarded)
        m["adv_coins"] += int(ar.points_awarded)
        if ar.status == "completed":
            m["mod_completed"] += 1
        d = _as_utc_date(ar.last_attempted_at)
        if d:
            m["activity_dates"].add(d)

    for am in adv_mile_rows:
        m = _entry(am.student_id)
        m["adv_xp"] += int(am.xp_awarded)
        m["adv_coins"] += int(am.points_awarded)

    today_utc = datetime.now(timezone.utc).date()
    students = db.execute(select(Student.id, Student.class_level)).all()
    total_xp_all = 0
    for sid, cls_lvl in students:
        m = _entry(int(sid))
        base_xp = (
            m["game_points"]
            + (m["quiz_stars"] * 10)
            + (m["speaking_stars"] * 10)
            + m["badge_points"]
        )
        total_xp = base_xp + m["mod_xp"] + m["adv_xp"]
        spent = spent_by_student.get(int(sid), 0)
        coins = max(0, base_xp + m["mod_coins"] + m["adv_coins"] - spent)

        dates = m["activity_dates"]
        anchor = today_utc if today_utc in dates else (today_utc - timedelta(days=1))
        streak = 0
        cursor = anchor
        while cursor in dates:
            streak += 1
            cursor -= timedelta(days=1)

        practice_pct = min(
            100,
            round(((m["speaking_attempts"] + m["games_played"] + m["mod_completed"]) / 10) * 100),
        )
        if cls_lvl <= 9 and pub_topics_by_class.get(cls_lvl, 0) > 0:
            lesson_pct = min(
                100,
                round((len(m["distinct_topics"]) / pub_topics_by_class[cls_lvl]) * 100),
            )
            progress_pct = round((practice_pct + lesson_pct) / 2)
        elif cls_lvl >= 10 and pub_notes_by_class.get(cls_lvl, 0) > 0:
            progress_pct = practice_pct
        else:
            progress_pct = practice_pct

        m["total_xp"] = total_xp
        m["coins_balance"] = coins
        m["streak_days"] = streak
        m["progress_percent"] = min(100, max(0, progress_pct))
        total_xp_all += total_xp

    return (
        metrics,
        len(quiz_rows),
        len(speaking_rows),
        len(game_rows),
        total_xp_all,
    )


def _date_cutoff(date_filter: str | None) -> datetime | None:
    if not date_filter or date_filter == "all":
        return None
    now = datetime.now(timezone.utc)
    if date_filter == "today":
        return now.replace(hour=0, minute=0, second=0, microsecond=0)
    if date_filter == "7d":
        return now - timedelta(days=7)
    if date_filter == "30d":
        return now - timedelta(days=30)
    return None


def _query_filtered_students(
    db: Session,
    search: str | None,
    class_level: int | None,
    date_filter: str | None = None,
) -> list[Student]:
    stmt = select(Student)
    if class_level is not None:
        stmt = stmt.where(Student.class_level == class_level)
    cutoff = _date_cutoff(date_filter)
    if cutoff is not None:
        stmt = stmt.where(Student.created_at >= cutoff)
    if search and search.strip():
        escaped = _escape_like(search.strip())
        pattern = f"%{escaped}%"
        stmt = stmt.where(
            or_(
                Student.full_name.ilike(pattern, escape="\\"),
                Student.phone_number.ilike(pattern, escape="\\"),
                Student.email.ilike(pattern, escape="\\"),
            )
        )
    stmt = stmt.order_by(Student.class_level.asc(), Student.created_at.desc(), Student.id.desc())
    return list(db.execute(stmt).scalars().all())


def _to_student_out(student: Student, metrics_map: dict[int, dict[str, Any]]) -> StudentOut:
    m = metrics_map.get(student.id, {})
    return StudentOut.from_orm_student(
        student,
        quiz_attempts=m.get("quiz_attempts", 0),
        speaking_attempts=m.get("speaking_attempts", 0),
        games_played=m.get("games_played", 0),
        best_game_score=m.get("best_game_score", 0),
        total_xp=m.get("total_xp", 0),
        coins_balance=m.get("coins_balance", 0),
        streak_days=m.get("streak_days", 0),
        progress_percent=m.get("progress_percent", 0),
        badges_count=m.get("badges_count", 0),
    )


def _sort_student_dtos(dtos: list[StudentOut], sort_by: str) -> list[StudentOut]:
    if sort_by == "newest":
        return sorted(dtos, key=lambda s: (_as_utc(s.created_at) or datetime.min.replace(tzinfo=timezone.utc), s.id), reverse=True)
    if sort_by == "oldest":
        return sorted(dtos, key=lambda s: (_as_utc(s.created_at) or datetime.min.replace(tzinfo=timezone.utc), s.id))
    if sort_by == "name_asc":
        return sorted(dtos, key=lambda s: (s.full_name.lower(), s.id))
    if sort_by == "name_desc":
        return sorted(dtos, key=lambda s: (s.full_name.lower(), s.id), reverse=True)
    if sort_by == "points_desc":
        return sorted(dtos, key=lambda s: (-s.total_xp, -s.progress_percent, s.id))
    if sort_by == "progress_desc":
        return sorted(dtos, key=lambda s: (-s.progress_percent, -s.total_xp, s.id))
    # Default: class_asc
    return sorted(dtos, key=lambda s: (s.class_level, -s.id))


@router.post(
    "/login",
    response_model=AdminTokenResponse,
    summary="Authenticate as the Single Authorized DinoSpeak Owner Admin",
    dependencies=[Depends(enforce_rate_limit("admin_login"))],
)
def admin_login(
    payload: AdminLoginRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AdminTokenResponse:
    admin_account = verify_admin_credentials(db, payload.username, payload.password)
    if admin_account is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid admin username or password.",
        )

    token, expires_in = create_admin_session_token(
        db=db,
        admin_account=admin_account,
        settings=settings,
    )
    return AdminTokenResponse(
        access_token=token,
        expires_in=expires_in,
        username=admin_account.username,
    )


@router.get("/me", summary="Verify current active owner admin session")
def admin_me(admin: dict[str, Any] = Depends(require_admin)) -> dict[str, Any]:
    return {"username": admin["sub"], "role": admin["role"], "admin_id": admin["admin_id"]}


@router.post("/logout", summary="Revoke current admin session token in PostgreSQL")
def admin_logout(
    db: Session = Depends(get_db),
    admin: dict[str, Any] = Depends(require_admin),
) -> dict[str, str]:
    revoke_admin_session(db, str(admin.get("jti", "")))
    return {"message": "Signed out cleanly."}


@router.get(
    "/dashboard",
    response_model=AdminDashboardResponse,
    summary="Get real PostgreSQL totals, trends, charts, and filtered student directory",
)
def get_admin_dashboard(
    search: str | None = Query(default=None, max_length=100),
    class_level: int | None = Query(default=None, ge=1, le=12),
    date_filter: str = Query(default="all", pattern="^(all|today|7d|30d)$"),
    sort_by: str = Query(
        default="class_asc",
        pattern="^(class_asc|newest|oldest|name_asc|name_desc|points_desc|progress_desc)$",
    ),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    _: dict[str, Any] = Depends(require_admin),
) -> AdminDashboardResponse:
    count_rows = db.execute(
        select(Student.class_level, func.count(Student.id)).group_by(Student.class_level)
    ).all()
    counts_by_class: dict[int, int] = {int(level): int(count) for level, count in count_rows}
    total_students = sum(counts_by_class.values())

    class_counts = [
        ClassCountItem(
            class_level=level,
            label=f"Class {level}",
            count=counts_by_class.get(level, 0),
        )
        for level in range(1, 13)
    ]

    metrics_map, total_quizzes, total_speaking, total_games, total_xp_all = _compute_student_metrics_map(db)

    matched_records = _query_filtered_students(
        db, search=search, class_level=class_level, date_filter=date_filter
    )

    today_start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    today_registrations = int(
        db.execute(
            select(func.count(Student.id)).where(Student.created_at >= today_start)
        ).scalar_one()
    )
    total_pdfs = int(db.execute(select(func.count(StudyMaterial.id))).scalar_one())
    total_notes = int(db.execute(select(func.count(AIStudyNote.id))).scalar_one())
    published_notes = int(
        db.execute(
            select(func.count(AIStudyNote.id)).where(AIStudyNote.is_published.is_(True))
        ).scalar_one()
    )
    draft_notes = max(0, total_notes - published_notes)

    active_student_ids = {
        sid
        for sid, m in metrics_map.items()
        if m["quiz_attempts"] + m["speaking_attempts"] + m["games_played"] > 0
    }

    student_dtos = _sort_student_dtos(
        [_to_student_out(s, metrics_map) for s in matched_records],
        sort_by=sort_by,
    )

    total_pages = max(1, math.ceil(len(student_dtos) / page_size))

    all_students_recent = db.execute(
        select(Student).order_by(Student.created_at.desc(), Student.id.desc()).limit(6)
    ).scalars().all()
    recent_registrations = [_to_student_out(s, metrics_map) for s in all_students_recent]

    # Last 7 UTC days registration trends & weekly learning activity
    today_utc = datetime.now(timezone.utc).date()
    days = [today_utc - timedelta(days=offset) for offset in range(6, -1, -1)]
    reg_by_day: dict[date, int] = {d: 0 for d in days}
    quiz_by_day: dict[date, int] = {d: 0 for d in days}
    speak_by_day: dict[date, int] = {d: 0 for d in days}
    game_by_day: dict[date, int] = {d: 0 for d in days}

    window_start = datetime.combine(days[0], datetime.min.time(), tzinfo=timezone.utc)
    for (created_dt,) in db.execute(
        select(Student.created_at).where(Student.created_at >= window_start)
    ).all():
        d = _as_utc_date(created_dt)
        if d in reg_by_day:
            reg_by_day[d] += 1

    for (sub_dt,) in db.execute(
        select(StudentQuizAttempt.submitted_at).where(StudentQuizAttempt.submitted_at >= window_start)
    ).all():
        d = _as_utc_date(sub_dt)
        if d in quiz_by_day:
            quiz_by_day[d] += 1

    for (sp_dt,) in db.execute(
        select(SpeakingAttempt.created_at).where(SpeakingAttempt.created_at >= window_start)
    ).all():
        d = _as_utc_date(sp_dt)
        if d in speak_by_day:
            speak_by_day[d] += 1

    for (gm_dt,) in db.execute(
        select(GameAttempt.created_at).where(GameAttempt.created_at >= window_start)
    ).all():
        d = _as_utc_date(gm_dt)
        if d in game_by_day:
            game_by_day[d] += 1

    registration_trends = [
        DailyCountItem(
            date=d.isoformat(),
            label=d.strftime("%a"),
            count=reg_by_day[d],
        )
        for d in days
    ]
    weekly_learning_activity = [
        DailyActivityItem(
            date=d.isoformat(),
            label=d.strftime("%a"),
            quizzes=quiz_by_day[d],
            speaking=speak_by_day[d],
            games=game_by_day[d],
            total=quiz_by_day[d] + speak_by_day[d] + game_by_day[d],
        )
        for d in days
    ]

    recent_game_rows = db.execute(
        select(GameAttempt, Student)
        .join(Student, GameAttempt.student_id == Student.id)
        .order_by(GameAttempt.created_at.desc(), GameAttempt.id.desc())
        .limit(10)
    ).all()
    recent_game_scores = [
        AdminGameScoreItem(
            id=g.id,
            student_id=st.id,
            student_name=st.full_name,
            class_level=st.class_level,
            game_type=g.game_type,
            challenge_title=g.challenge_title,
            score_percent=g.score_percent,
            points_earned=g.points_earned,
            created_at=g.created_at,
        )
        for g, st in recent_game_rows
    ]

    grouped_map: dict[int, list[StudentOut]] = {level: [] for level in range(1, 13)}
    for student in student_dtos:
        grouped_map[student.class_level].append(student)

    target_levels = [class_level] if class_level is not None else list(range(1, 13))
    class_groups = [
        ClassStudentGroup(
            class_level=level,
            label=f"Class {level}",
            count=len(grouped_map[level]),
            students=grouped_map[level],
        )
        for level in target_levels
    ]

    ai_health = get_ai_runtime_status(settings)
    return AdminDashboardResponse(
        total_students=total_students,
        filtered_count=len(student_dtos),
        today_registrations=today_registrations,
        active_students_count=len(active_student_ids),
        total_pdfs=total_pdfs,
        total_notes=total_notes,
        draft_notes=draft_notes,
        published_notes=published_notes,
        total_quiz_attempts=total_quizzes,
        total_speaking_attempts=total_speaking,
        total_game_attempts=total_games,
        total_xp_earned=total_xp_all,
        gemini_configured=bool(ai_health["gemini_configured"]),
        gemini_model=str(ai_health["gemini_model"]),
        ai_status=str(ai_health["ai_status"]),
        ai_status_label=str(ai_health["ai_status_label"]),
        ai_status_detail=str(ai_health["ai_status_detail"]),
        fallback_active=bool(ai_health["fallback_active"]),
        page=min(page, total_pages),
        page_size=page_size,
        total_pages=total_pages,
        class_counts=class_counts,
        class_groups=class_groups,
        students=student_dtos,
        recent_registrations=recent_registrations,
        registration_trends=registration_trends,
        weekly_learning_activity=weekly_learning_activity,
        recent_game_scores=recent_game_scores,
    )


@router.get(
    "/students",
    response_model=list[StudentOut],
    summary="List students filtered by class level or search term (Admin only)",
)
def list_students(
    search: str | None = Query(default=None, max_length=100),
    class_level: int | None = Query(default=None, ge=1, le=12),
    date_filter: str = Query(default="all", pattern="^(all|today|7d|30d)$"),
    sort_by: str = Query(
        default="class_asc",
        pattern="^(class_asc|newest|oldest|name_asc|name_desc|points_desc|progress_desc)$",
    ),
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> list[StudentOut]:
    metrics_map, *_ = _compute_student_metrics_map(db)
    records = _query_filtered_students(
        db, search=search, class_level=class_level, date_filter=date_filter
    )
    return _sort_student_dtos(
        [_to_student_out(s, metrics_map) for s in records],
        sort_by=sort_by,
    )


@router.get(
    "/students/directory",
    response_model=AdminStudentsPageResponse,
    summary="Paginated, searchable, sortable student directory (Admin only)",
)
def list_students_paginated(
    search: str | None = Query(default=None, max_length=100),
    class_level: int | None = Query(default=None, ge=1, le=12),
    date_filter: str = Query(default="all", pattern="^(all|today|7d|30d)$"),
    sort_by: str = Query(
        default="newest",
        pattern="^(class_asc|newest|oldest|name_asc|name_desc|points_desc|progress_desc)$",
    ),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=8, ge=1, le=100),
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> AdminStudentsPageResponse:
    metrics_map, *_ = _compute_student_metrics_map(db)
    records = _query_filtered_students(
        db, search=search, class_level=class_level, date_filter=date_filter
    )
    sorted_dtos = _sort_student_dtos(
        [_to_student_out(s, metrics_map) for s in records],
        sort_by=sort_by,
    )
    total = len(sorted_dtos)
    total_pages = max(1, math.ceil(total / page_size))
    safe_page = min(page, total_pages)
    start = (safe_page - 1) * page_size
    end = start + page_size
    return AdminStudentsPageResponse(
        total=total,
        page=safe_page,
        page_size=page_size,
        total_pages=total_pages,
        items=sorted_dtos[start:end],
    )


@router.get(
    "/students/{student_id}",
    response_model=AdminStudentDetailResponse,
    summary="Get complete read-only details and learning performance for a student",
)
def get_student_detail(
    student_id: int,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> AdminStudentDetailResponse:
    student = db.execute(
        select(Student).where(Student.id == student_id)
    ).scalar_one_or_none()
    if student is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student not found.",
        )

    metrics_map, *_ = _compute_student_metrics_map(db)
    m = metrics_map.get(student.id, {})
    total_xp = int(m.get("total_xp", 0))
    level, level_title = _level_info(total_xp)

    quiz_rows = db.execute(
        select(StudentQuizAttempt, LearningTopic.title)
        .join(LearningTopic, StudentQuizAttempt.topic_id == LearningTopic.id)
        .where(StudentQuizAttempt.student_id == student.id)
        .order_by(StudentQuizAttempt.submitted_at.desc(), StudentQuizAttempt.id.desc())
        .limit(15)
    ).all()
    all_quizzes = db.execute(
        select(StudentQuizAttempt.score_percent, StudentQuizAttempt.stars_earned).where(
            StudentQuizAttempt.student_id == student.id
        )
    ).all()
    avg_quiz = (
        round(sum(s for s, _ in all_quizzes) / len(all_quizzes)) if all_quizzes else 0
    )

    speaking_rows = db.execute(
        select(SpeakingAttempt)
        .where(SpeakingAttempt.student_id == student.id)
        .order_by(SpeakingAttempt.created_at.desc(), SpeakingAttempt.id.desc())
        .limit(15)
    ).scalars().all()
    all_speaking = db.execute(
        select(SpeakingAttempt.activity_type, SpeakingAttempt.accuracy_score, SpeakingAttempt.stars_earned).where(
            SpeakingAttempt.student_id == student.id
        )
    ).all()
    listening_count = sum(1 for atype, _, _ in all_speaking if atype == "listening")
    avg_speaking = (
        round(sum(acc for _, acc, _ in all_speaking) / len(all_speaking))
        if all_speaking
        else 0
    )

    game_rows = db.execute(
        select(GameAttempt)
        .where(GameAttempt.student_id == student.id)
        .order_by(GameAttempt.created_at.desc(), GameAttempt.id.desc())
        .limit(15)
    ).scalars().all()

    badge_rows = db.execute(
        select(StudentReward, Reward)
        .join(Reward, StudentReward.reward_id == Reward.id)
        .where(StudentReward.student_id == student.id)
        .order_by(StudentReward.awarded_at.desc())
    ).all()

    total_stars = (
        int(m.get("quiz_stars", 0))
        + int(m.get("speaking_stars", 0))
        + int(m.get("game_stars", 0))
    )
    completed_activities = (
        int(m.get("quiz_attempts", 0))
        + int(m.get("speaking_attempts", 0))
        + int(m.get("games_played", 0))
    )

    return AdminStudentDetailResponse(
        id=student.id,
        full_name=student.full_name,
        email=student.email,
        phone_number=student.phone_number,
        class_level=student.class_level,
        class_label=f"Class {student.class_level}",
        location=student.location or "",
        account_status=student.account_status or "active",
        created_at=student.created_at,
        last_login_at=student.last_login_at,
        total_xp=total_xp,
        coins_balance=int(m.get("coins_balance", 0)),
        streak_days=int(m.get("streak_days", 0)),
        level=level,
        level_title=level_title,
        progress_percent=int(m.get("progress_percent", 0)),
        total_stars=total_stars,
        completed_activities_count=completed_activities,
        quiz_attempts_count=int(m.get("quiz_attempts", 0)),
        avg_quiz_score=avg_quiz,
        speaking_attempts_count=int(m.get("speaking_attempts", 0)),
        listening_attempts_count=listening_count,
        avg_speaking_score=avg_speaking,
        games_played_count=int(m.get("games_played", 0)),
        best_game_score=int(m.get("best_game_score", 0)),
        badges=[
            StudentDetailBadgeItem(
                code=reward.code,
                title=reward.title,
                category=reward.category,
                points_value=reward.points_value,
                awarded_at=sr.awarded_at,
            )
            for sr, reward in badge_rows
        ],
        recent_quizzes=[
            StudentDetailQuizItem(
                id=q.id,
                topic_id=q.topic_id,
                topic_title=topic_title,
                score_percent=q.score_percent,
                correct_answers=q.correct_answers,
                total_questions=q.total_questions,
                stars_earned=q.stars_earned,
                submitted_at=q.submitted_at,
            )
            for q, topic_title in quiz_rows
        ],
        recent_speaking=[
            StudentDetailSpeakingItem(
                id=sp.id,
                activity_type=sp.activity_type,
                prompt_title=sp.prompt_title,
                accuracy_score=sp.accuracy_score,
                stars_earned=sp.stars_earned,
                created_at=sp.created_at,
            )
            for sp in speaking_rows
        ],
        recent_games=[
            StudentDetailGameItem(
                id=g.id,
                game_type=g.game_type,
                challenge_title=g.challenge_title,
                score_percent=g.score_percent,
                points_earned=g.points_earned,
                stars_earned=g.stars_earned,
                created_at=g.created_at,
            )
            for g in game_rows
        ],
    )


@router.get(
    "/classes",
    response_model=list[AdminClassSummaryItem],
    summary="Class-wise breakdown (1-12) with students, materials, notes, and progress",
)
def get_admin_classes(
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> list[AdminClassSummaryItem]:
    metrics_map, *_ = _compute_student_metrics_map(db)
    all_students = db.execute(
        select(Student).order_by(Student.class_level.asc(), Student.full_name.asc())
    ).scalars().all()

    students_by_class: dict[int, list[StudentOut]] = {lvl: [] for lvl in range(1, 13)}
    for st in all_students:
        students_by_class[st.class_level].append(_to_student_out(st, metrics_map))

    materials_by_class = {
        int(cls): int(cnt)
        for cls, cnt in db.execute(
            select(StudyMaterial.class_level, func.count(StudyMaterial.id)).group_by(
                StudyMaterial.class_level
            )
        ).all()
    }
    notes_by_class = {
        int(cls): int(cnt)
        for cls, cnt in db.execute(
            select(AIStudyNote.class_level, func.count(AIStudyNote.id)).group_by(
                AIStudyNote.class_level
            )
        ).all()
    }
    pub_notes_by_class = {
        int(cls): int(cnt)
        for cls, cnt in db.execute(
            select(AIStudyNote.class_level, func.count(AIStudyNote.id))
            .where(AIStudyNote.is_published.is_(True))
            .group_by(AIStudyNote.class_level)
        ).all()
    }
    topics_by_class = {
        int(cls): int(cnt)
        for cls, cnt in db.execute(
            select(LearningTopic.class_level, func.count(LearningTopic.id)).group_by(
                LearningTopic.class_level
            )
        ).all()
    }
    pub_topics_by_class = {
        int(cls): int(cnt)
        for cls, cnt in db.execute(
            select(LearningTopic.class_level, func.count(LearningTopic.id))
            .where(LearningTopic.is_published.is_(True))
            .group_by(LearningTopic.class_level)
        ).all()
    }

    items: list[AdminClassSummaryItem] = []
    for level in range(1, 13):
        class_students = students_by_class[level]
        active_cnt = sum(
            1
            for st in class_students
            if st.quiz_attempts + st.speaking_attempts + st.games_played > 0
        )
        avg_prog = (
            round(sum(st.progress_percent for st in class_students) / len(class_students))
            if class_students
            else 0
        )
        items.append(
            AdminClassSummaryItem(
                class_level=level,
                label=f"Class {level}",
                students_count=len(class_students),
                active_students_count=active_cnt,
                materials_count=materials_by_class.get(level, 0),
                generated_notes_count=notes_by_class.get(level, 0),
                published_notes_count=pub_notes_by_class.get(level, 0),
                learning_topics_count=topics_by_class.get(level, 0),
                published_topics_count=pub_topics_by_class.get(level, 0),
                avg_progress_percent=avg_prog,
                students=class_students,
            )
        )
    return items


@router.get(
    "/settings",
    response_model=AdminSecuritySettingsResponse,
    summary="Read-only security status of the single authorized admin & upcoming step roadmap",
)
def get_admin_settings(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    _: dict[str, Any] = Depends(require_admin),
) -> AdminSecuritySettingsResponse:
    active_admin = db.execute(
        select(AdminAccount).where(AdminAccount.is_active.is_(True))
    ).scalar_one_or_none()
    active_count = int(
        db.execute(
            select(func.count(AdminAccount.id)).where(AdminAccount.is_active.is_(True))
        ).scalar_one()
    )
    inactive_count = int(
        db.execute(
            select(func.count(AdminAccount.id)).where(AdminAccount.is_active.is_(False))
        ).scalar_one()
    )
    active_sessions = int(
        db.execute(
            select(func.count(AdminSession.id)).where(AdminSession.is_revoked.is_(False))
        ).scalar_one()
    )
    ai_health = get_ai_runtime_status(settings)
    return AdminSecuritySettingsResponse(
        active_admin_username=active_admin.username if active_admin else "unconfigured",
        active_admin_count=active_count,
        inactive_admin_count=inactive_count,
        active_sessions_count=active_sessions,
        last_login_at=active_admin.last_login_at if active_admin else None,
        gemini_configured=bool(ai_health["gemini_configured"]),
        gemini_model=str(ai_health["gemini_model"]),
        ai_status=str(ai_health["ai_status"]),
        ai_status_label=str(ai_health["ai_status_label"]),
        ai_status_detail=str(ai_health["ai_status_detail"]),
        fallback_active=bool(ai_health["fallback_active"]),
        scheduled_features=[
            ScheduledFeatureItem(
                step="Step 5–8",
                title="PDF Processing, Handwritten PDFs & Student Viewer",
                description="Completed multi-page ReportLab PDF generation, draft/publish workflow & student viewer.",
                status="completed",
            ),
            ScheduledFeatureItem(
                step="Adv 1",
                title="Gemini Free-Tier Hybrid AI Integration",
                description="Hybrid google-genai Free-Tier integration across AI Tutor, Smart Notes, Quiz & Speaking with automatic local fallback.",
                status="active",
            ),
            ScheduledFeatureItem(
                step="Adv 2–6",
                title="Upcoming Interactive Dinosaur & Revision Enhancements",
                description="Future interactive voice, spaced-revision, and learning enhancements (scheduled after Step 1 approval).",
                status="scheduled",
            ),
        ],
    )


@router.get(
    "/ai-status",
    response_model=AdminAIStatusResponse,
    summary="Protected 4-state Gemini Free-Tier & Local Fallback status indicator",
)
def get_admin_ai_status(
    settings: Settings = Depends(get_settings),
    _: dict[str, Any] = Depends(require_admin),
) -> AdminAIStatusResponse:
    return AdminAIStatusResponse(**get_ai_runtime_status(settings))


@router.post(
    "/ai-status/verify",
    response_model=AdminAIStatusResponse,
    summary="Run one minimal Free-Tier Gemini check and refresh Admin AI status",
    dependencies=[Depends(enforce_rate_limit("admin_ai_verify", limit_override=6))],
)
def verify_admin_ai_status(
    _: dict[str, Any] = Depends(require_admin),
) -> AdminAIStatusResponse:
    get_settings.cache_clear()
    fresh_settings = get_settings()
    if fresh_settings.GEMINI_API_KEY.strip():
        verify_gemini_connection(
            api_key=fresh_settings.GEMINI_API_KEY,
            model=fresh_settings.GEMINI_MODEL,
        )
    return AdminAIStatusResponse(**get_ai_runtime_status(fresh_settings))


@router.post(
    "/students/{student_id}/passcode",
    summary="Assign or reset a student login passcode (Admin only)",
)
def set_student_passcode(
    student_id: int,
    payload: StudentPasscodeUpdate,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> dict[str, Any]:
    row = db.execute(select(Student).where(Student.id == student_id)).scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found.")
    row.pin_hash = hash_password(payload.passcode)
    db.commit()
    return {"status": "updated", "student_id": row.id}
