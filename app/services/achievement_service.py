"""Backend-authoritative verification, persistence & deduplication for DinoSpeak's 9 Achievement Categories."""

from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.academy import (
    AcademyClass,
    AcademyLiveAttendance,
    AcademyLiveQuiz,
    AcademyLiveQuizResponse,
    AcademyLiveSession,
)
from app.models.achievements import StudentAchievement
from app.models.adventure import (
    StudentAdventureMilestone,
    StudentAdventureRoundRecord,
)
from app.models.courses import BatchStudentMembership, Course, CourseBatch, CourseRegistration
from app.models.fun_zone import (
    FunStudentArtwork,
    FunStudentDrawingProgress,
    FunStudentRhymeProgress,
    FunStudentStoryProgress,
    FunStudentTracingProgress,
)
from app.models.learning import StudentQuizAttempt
from app.models.module_rounds import ModuleRound, StudentModuleRoundRecord
from app.models.rewards import GameAttempt, Reward, StudentReward
from app.models.speaking import SpeakingAttempt
from app.models.student import Student
from app.schemas.achievements import StudentAchievementOut
from app.services.adventure_content import WORLD_DEFINITIONS
from app.services.games_service import _level_info, get_students_total_xp_batch
from app.services.module_rounds_catalog import MODULE_META_BY_KEY
from app.services.step6_service import build_live_quiz_leaderboard

MEANINGFUL_SPECIAL_BADGE_CODES: frozenset[str] = frozenset(
    {
        "WORD_WIZARD",
        "VOCAB_CHAMP",
        "SENTENCE_ARCHITECT",
        "GRAMMAR_GUARDIAN",
        "QUIZ_EXPLORER",
        "VOICE_EXPLORER",
        "LISTENING_HERO",
        "PRONUNCIATION_CHAMP",
        "DINO_EXPLORER",
        "PERFECT_SCORE",
        "DINO_ALL_ROUNDER",
        "DINO_WORLD_CHAMPION",
    }
)

BADGE_TEMPLATE_KEYS: dict[str, str] = {
    "WORD_WIZARD": "badge_word_wizard",
    "VOCAB_CHAMP": "badge_word_wizard",
    "GRAMMAR_GUARDIAN": "badge_word_wizard",
    "SENTENCE_ARCHITECT": "badge_word_wizard",
    "QUIZ_EXPLORER": "badge_shield",
    "DINO_ALL_ROUNDER": "badge_shield",
    "VOICE_EXPLORER": "badge_speaking",
    "PRONUNCIATION_CHAMP": "badge_speaking",
    "LISTENING_HERO": "badge_listening",
    "PERFECT_SCORE": "badge_perfect_trophy",
    "DINO_EXPLORER": "world_forest",
    "DINO_WORLD_CHAMPION": "ultimate_champion",
}

BADGE_TAMIL_TITLES: dict[str, tuple[str, str]] = {
    "WORD_WIZARD": ("சொல் மந்திரவாதி", "சொல் புதிர் விளையாட்டில் 80%+ மதிப்பெண் பெற்றீர்!"),
    "VOCAB_CHAMP": ("சொற்களஞ்சிய ஆய்வாளர்", "சொல் பொருத்தம் பயிற்சியில் 80%+ மதிப்பெண் பெற்றீர்!"),
    "SENTENCE_ARCHITECT": ("வாக்கிய சிற்பி", "80%+ துல்லியத்துடன் வாக்கியங்களை உருவாக்கினீர்!"),
    "GRAMMAR_GUARDIAN": ("இலக்கண காவலர்", "இலக்கண சவாலில் 80%+ மதிப்பெண் பெற்றீர்!"),
    "QUIZ_EXPLORER": ("கற்றல் வினாடி நட்சத்திரம்", "கற்றல் வினாடி-வினாவை வெற்றிகரமாக முடித்தீர்!"),
    "VOICE_EXPLORER": ("டினோ பேச்சாளர்", "பேசும் & உச்சரிப்பு பயிற்சியை நிறைவு செய்தீர்!"),
    "LISTENING_HERO": ("கேட்டல் நாயகன்", "கேட்டல் பயிற்சியில் 80%+ மதிப்பெண் பெற்றீர்!"),
    "PRONUNCIATION_CHAMP": ("உச்சரிப்பு சாம்பியன்", "உச்சரிப்பு பயிற்சியில் 80%+ துல்லியம் பெற்றீர்!"),
    "DINO_EXPLORER": ("டினோ ஆய்வாளர்", "5 சாகச சுற்றுகளை நிறைவு செய்து முதல் பெட்டியைத் திறந்தீர்!"),
    "PERFECT_SCORE": ("தங்க முட்டை 100%", "100% முழு மதிப்பெண் சாதனை படைத்தீர்!"),
    "DINO_ALL_ROUNDER": ("சகலகலா டினோ", "வினாடி-வினா, பேச்சு மற்றும் விளையாட்டில் சாதனை புரிந்தீர்!"),
    "DINO_WORLD_CHAMPION": ("டினோ உலக சாம்பியன்", "50 சாகச சுற்றுகளை வெற்றிகரமாக கடந்தீர்!"),
}

STREAK_MILESTONES: tuple[int, ...] = (7, 30, 100)
LEVEL_MILESTONES: tuple[int, ...] = (5, 10, 15, 20, 25, 30, 40, 50, 75, 100)

WORLD_TAMIL_NAMES: dict[int, str] = {
    1: "டினோ காடு",
    2: "மந்திர நீர்வீழ்ச்சி",
    3: "படிகக் குகை",
    4: "வானவில் நதி",
    5: "புதையல் தீவு",
    6: "தங்கப் பாலைவனம்",
    7: "பனி மலை",
    8: "எரிமலைப் பள்ளத்தாக்கு",
    9: "வான ராஜ்யம்",
    10: "மகா டினோ கோட்டை",
}

COURSE_TAMIL_FALLBACK: dict[str, str] = {
    "vedic_maths": "வேத கணிதம்",
    "abacus": "அபாகஸ்",
    "phonics": "ஒலிப்பு (Phonics)",
    "chess": "சதுரங்கம் (Chess)",
}


def _as_utc(dt: datetime | None) -> datetime:
    if dt is None:
        return datetime.now(timezone.utc)
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def extract_first_name(full_name: str | None) -> str:
    clean = " ".join((full_name or "").strip().split())
    if not clean:
        return "Champion"
    first = clean.split(" ")[0].strip()
    return first or clean


def serialize_achievement(row: StudentAchievement) -> StudentAchievementOut:
    return StudentAchievementOut(
        id=row.id,
        achievement_key=row.achievement_key,
        category=row.category,
        template_key=row.template_key,
        title_en=row.title_en,
        title_ta=row.title_ta or row.title_en,
        subtitle_en=row.subtitle_en,
        subtitle_ta=row.subtitle_ta or row.subtitle_en,
        description_en=row.description_en,
        description_ta=row.description_ta or row.description_en,
        congrats_en=row.congrats_en,
        congrats_ta=row.congrats_ta or row.congrats_en,
        source_type=row.source_type,
        source_id=row.source_id,
        course_name=row.course_name,
        module_key=row.module_key,
        world_number=row.world_number,
        world_name=row.world_name,
        badge_code=row.badge_code,
        rank_position=row.rank_position,
        score_correct=row.score_correct,
        score_total=row.score_total,
        score_percent=row.score_percent,
        streak_days=row.streak_days,
        rounds_completed=row.rounds_completed,
        rounds_total=row.rounds_total,
        level_number=row.level_number,
        level_title=row.level_title,
        xp_earned=int(row.xp_earned or 0),
        coins_earned=int(row.coins_earned or 0),
        metadata_json=dict(row.metadata_json or {}),
        achieved_at=row.achieved_at,
        celebrated_at=row.celebrated_at,
        shared_count=int(row.shared_count or 0),
        last_shared_at=row.last_shared_at,
    )


def _compute_student_streak_days(db: Session, student_id: int) -> int:
    activity_dates: set[Any] = set()

    def _track(dt: datetime | None) -> None:
        if dt is not None:
            utc_dt = dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)
            activity_dates.add(utc_dt.date())

    for dt in db.execute(
        select(StudentQuizAttempt.submitted_at).where(StudentQuizAttempt.student_id == student_id)
    ).scalars():
        _track(dt)
    for dt in db.execute(
        select(SpeakingAttempt.created_at).where(SpeakingAttempt.student_id == student_id)
    ).scalars():
        _track(dt)
    for dt in db.execute(
        select(GameAttempt.created_at).where(GameAttempt.student_id == student_id)
    ).scalars():
        _track(dt)
    for dt in db.execute(
        select(StudentAdventureRoundRecord.last_attempted_at).where(
            StudentAdventureRoundRecord.student_id == student_id
        )
    ).scalars():
        _track(dt)
    for dt in db.execute(
        select(StudentModuleRoundRecord.last_attempted_at).where(
            StudentModuleRoundRecord.student_id == student_id
        )
    ).scalars():
        _track(dt)
    for dt in db.execute(
        select(FunStudentArtwork.created_at).where(FunStudentArtwork.student_id == student_id)
    ).scalars():
        _track(dt)
    for fd in db.execute(
        select(FunStudentDrawingProgress).where(FunStudentDrawingProgress.student_id == student_id)
    ).scalars():
        if fd.attempts_count > 0:
            _track(fd.completed_at or fd.updated_at)
    for ft in db.execute(
        select(FunStudentTracingProgress).where(FunStudentTracingProgress.student_id == student_id)
    ).scalars():
        if ft.completed:
            _track(ft.updated_at)
    for fs in db.execute(
        select(FunStudentStoryProgress).where(FunStudentStoryProgress.student_id == student_id)
    ).scalars():
        if fs.read_completed or fs.quiz_completed:
            _track(fs.updated_at)
    for fr in db.execute(
        select(FunStudentRhymeProgress).where(FunStudentRhymeProgress.student_id == student_id)
    ).scalars():
        if fr.listened_completed or fr.sing_along_completed:
            _track(fr.updated_at)
    for att in db.execute(
        select(AcademyLiveAttendance).where(
            AcademyLiveAttendance.student_id == student_id,
            AcademyLiveAttendance.attendance_status.in_(["present", "late"]),
        )
    ).scalars():
        _track(att.joined_at)

    today_utc = datetime.now(timezone.utc).date()
    anchor = today_utc if today_utc in activity_dates else (today_utc - timedelta(days=1))
    streak = 0
    cursor = anchor
    while cursor in activity_dates:
        streak += 1
        cursor = cursor - timedelta(days=1)
    return streak


def sync_student_achievements(
    db: Session,
    student_id: int,
    *,
    mark_historical_celebrated: bool = False,
) -> tuple[list[StudentAchievement], list[StudentAchievement]]:
    """
    Evaluate all 9 DinoSpeak achievement categories from authoritative PostgreSQL records,
    insert any missing achievements idempotently (no duplicates, no extra rewards),
    refresh metadata/templates on legacy rows safely, prevent login popup storms for
    historical achievements, and return (all_achievements_desc, newly_unlocked).
    """
    student = db.get(Student, student_id)
    if student is None:
        return [], []

    existing_rows = list(
        db.execute(
            select(StudentAchievement).where(StudentAchievement.student_id == student_id)
        ).scalars().all()
    )
    had_zero_rows = len(existing_rows) == 0
    existing_by_key: dict[str, StudentAchievement] = {r.achievement_key: r for r in existing_rows}
    candidates: list[dict[str, Any]] = []

    # ── CATEGORY A & B: LIVE CLASS QUIZ FULL MARKS + FINALIZED TOP 3 PERFORMERS ──
    student_quiz_ids = list(
        db.execute(
            select(AcademyLiveQuizResponse.live_quiz_id)
            .where(AcademyLiveQuizResponse.student_id == student_id)
            .distinct()
        ).scalars().all()
    )
    if student_quiz_ids:
        completed_quizzes = list(
            db.execute(
                select(AcademyLiveQuiz).where(
                    AcademyLiveQuiz.id.in_(student_quiz_ids),
                    AcademyLiveQuiz.status == "completed",
                )
            ).scalars().all()
        )
        cls_ids = {lq.class_id for lq in completed_quizzes}
        classes_by_id = (
            {
                c.id: c
                for c in db.execute(select(AcademyClass).where(AcademyClass.id.in_(cls_ids))).scalars().all()
            }
            if cls_ids
            else {}
        )
        course_ids = {c.course_id for c in classes_by_id.values() if c.course_id}
        courses_by_id = (
            {
                co.id: co
                for co in db.execute(select(Course).where(Course.id.in_(course_ids))).scalars().all()
            }
            if course_ids
            else {}
        )

        for lq in completed_quizzes:
            total_q = len(lq.questions_snapshot_json or [])
            if total_q <= 0:
                continue
            cls = classes_by_id.get(lq.class_id)
            course_obj = courses_by_id.get(cls.course_id) if cls and cls.course_id else None
            c_name_en = course_obj.name if course_obj else (cls.subject if cls else "Live Class")
            c_name_ta = (
                (course_obj.tamil_name or course_obj.name)
                if course_obj
                else (cls.tamil_title or c_name_en if cls else "நேரலை வகுப்பு")
            )
            achieved_dt = _as_utc(lq.ended_at or lq.launched_at)

            my_resps = list(
                db.execute(
                    select(AcademyLiveQuizResponse).where(
                        AcademyLiveQuizResponse.live_quiz_id == lq.id,
                        AcademyLiveQuizResponse.student_id == student_id,
                    )
                ).scalars().all()
            )
            correct_cnt = sum(1 for r in my_resps if r.is_correct)
            quiz_pts = sum(int(r.points_earned or 0) for r in my_resps)

            # A. Live Class Quiz Full Marks (only if answered all questions and got 100%)
            if len(my_resps) >= total_q and correct_cnt == total_q:
                candidates.append(
                    {
                        "achievement_key": f"live_quiz_full:{lq.id}",
                        "category": "live_quiz_full_marks",
                        "template_key": "quiz_perfect",
                        "title_en": "Perfect Score Champion",
                        "title_ta": "முழு மதிப்பெண் சாம்பியன்",
                        "subtitle_en": f"{c_name_en} • Live Quiz",
                        "subtitle_ta": f"{c_name_ta} • நேரலை வினாடி-வினா",
                        "description_en": f"{correct_cnt}/{total_q} — Full Marks!",
                        "description_ta": f"{correct_cnt}/{total_q} — முழு மதிப்பெண்!",
                        "congrats_en": "Congratulations!",
                        "congrats_ta": "வாழ்த்துக்கள்!",
                        "source_type": "academy_live_quiz",
                        "source_id": str(lq.id),
                        "course_name": c_name_en,
                        "score_correct": correct_cnt,
                        "score_total": total_q,
                        "score_percent": 100,
                        "xp_earned": max(0, quiz_pts),
                        "coins_earned": 0,
                        "achieved_at": achieved_dt,
                        "metadata_json": {"quiz_title": lq.title, "course_name_ta": c_name_ta},
                    }
                )

            # B. Live Class Quiz Top Three Performers (finalized quiz rank 1, 2, or 3)
            leaderboard = build_live_quiz_leaderboard(db, lq)
            rank_entry = next((item for item in leaderboard if item.student_id == student_id), None)
            if rank_entry is not None and rank_entry.rank in (1, 2, 3):
                rank = rank_entry.rank
                rank_title_en = {
                    1: "1st Place Quiz Champion",
                    2: "2nd Place Quiz Winner",
                    3: "3rd Place Quiz Achiever",
                }[rank]
                rank_title_ta = {
                    1: "முதல் இடம் • வினாடி சாம்பியன்",
                    2: "இரண்டாம் இடம் • வெற்றியாளர்",
                    3: "மூன்றாம் இடம் • சாதனையாளர்",
                }[rank]
                rank_ord_en = {1: "1st Place • Gold Medal", 2: "2nd Place • Silver Medal", 3: "3rd Place • Bronze Medal"}[rank]
                rank_ord_ta = {1: "முதல் இடம் • தங்கப் பதக்கம்", 2: "இரண்டாம் இடம் • வெள்ளிப் பதக்கம்", 3: "மூன்றாம் இடம் • வெண்கலப் பதக்கம்"}[rank]
                score_pct = round((rank_entry.correct_answers / max(1, total_q)) * 100)
                candidates.append(
                    {
                        "achievement_key": f"live_quiz_rank:{lq.id}",
                        "category": "live_quiz_top_three",
                        "template_key": f"quiz_rank_{rank}",
                        "title_en": rank_title_en,
                        "title_ta": rank_title_ta,
                        "subtitle_en": f"{c_name_en} • {lq.title}",
                        "subtitle_ta": f"{c_name_ta} • {lq.title}",
                        "description_en": f"{rank_ord_en} • {rank_entry.correct_answers}/{total_q} ({score_pct}%)",
                        "description_ta": f"{rank_ord_ta} • {rank_entry.correct_answers}/{total_q} ({score_pct}%)",
                        "congrats_en": "Outstanding Performance!",
                        "congrats_ta": "சிறப்பான சாதனை!",
                        "source_type": "academy_live_quiz_rank",
                        "source_id": str(lq.id),
                        "course_name": c_name_en,
                        "rank_position": rank,
                        "score_correct": rank_entry.correct_answers,
                        "score_total": total_q,
                        "score_percent": score_pct,
                        "xp_earned": max(0, int(rank_entry.points_earned or 0)),
                        "coins_earned": 0,
                        "achieved_at": achieved_dt,
                        "metadata_json": {"quiz_title": lq.title, "course_name_ta": c_name_ta},
                    }
                )

    # ── CATEGORY C: SPECIAL BADGE UNLOCK (MEANINGFUL SPECIAL BADGES ONLY) ──
    badge_rows = db.execute(
        select(StudentReward, Reward)
        .join(Reward, StudentReward.reward_id == Reward.id)
        .where(
            StudentReward.student_id == student_id,
            Reward.code.in_(MEANINGFUL_SPECIAL_BADGE_CODES),
        )
    ).all()
    for sr, reward_obj in badge_rows:
        ta_pair = BADGE_TAMIL_TITLES.get(reward_obj.code)
        b_ta_title = ta_pair[0] if ta_pair else reward_obj.title
        b_ta_desc = ta_pair[1] if ta_pair else reward_obj.description
        tpl_key = BADGE_TEMPLATE_KEYS.get(reward_obj.code, "badge_shield")
        candidates.append(
            {
                "achievement_key": f"badge:{reward_obj.code}",
                "category": "special_badge",
                "template_key": tpl_key,
                "title_en": reward_obj.title,
                "title_ta": b_ta_title,
                "subtitle_en": "Special Skill Badge",
                "subtitle_ta": "சிறப்புத் திறன் பதக்கம்",
                "description_en": reward_obj.description,
                "description_ta": b_ta_desc,
                "congrats_en": "Way to Go!",
                "congrats_ta": "சூப்பர் சாதனை!",
                "source_type": "student_reward",
                "source_id": reward_obj.code,
                "badge_code": reward_obj.code,
                "xp_earned": max(0, int(reward_obj.points_value or 0)),
                "coins_earned": 0,
                "achieved_at": _as_utc(sr.awarded_at),
                "metadata_json": {"badge_icon_key": reward_obj.badge_icon_key},
            }
        )

    # ── CATEGORY D: LEARNING STREAK MILESTONES (7, 30, 100 CONSECUTIVE DAYS) ──
    streak_days = _compute_student_streak_days(db, student_id)
    now_utc = datetime.now(timezone.utc)
    for milestone_day in STREAK_MILESTONES:
        if streak_days >= milestone_day:
            candidates.append(
                {
                    "achievement_key": f"streak:{milestone_day}",
                    "category": "streak_milestone",
                    "template_key": f"streak_{milestone_day}",
                    "title_en": f"{milestone_day}-Day Streak Champion",
                    "title_ta": f"{milestone_day}-நாள் தொடர் கற்றல் சாம்பியன்",
                    "subtitle_en": f"Consecutive Daily Learning Milestone",
                    "subtitle_ta": f"தொடர் தினசரி கற்றல் மைல்கல்",
                    "description_en": f"{milestone_day} Days — Learning Streak",
                    "description_ta": f"{milestone_day} நாட்கள் — தொடர் கற்றல்",
                    "congrats_en": "Keep Learning!",
                    "congrats_ta": "தொடர்ந்து கற்றுக்கொள்!",
                    "source_type": "learning_streak",
                    "source_id": str(milestone_day),
                    "streak_days": milestone_day,
                    "xp_earned": 0,
                    "coins_earned": 0,
                    "achieved_at": now_utc,
                    "metadata_json": {"streak_tier": milestone_day},
                }
            )

    # ── CATEGORY E & F: INDIVIDUAL ADVENTURE WORLD + COMPLETE 10 WORLDS / 100 ROUNDS ──
    adv_records = list(
        db.execute(
            select(StudentAdventureRoundRecord).where(
                StudentAdventureRoundRecord.student_id == student_id,
                StudentAdventureRoundRecord.status == "completed",
            )
        ).scalars().all()
    )
    adv_completed_map = {r.round_number: r for r in adv_records}
    adv_milestones = {
        m.milestone_round: m
        for m in db.execute(
            select(StudentAdventureMilestone).where(
                StudentAdventureMilestone.student_id == student_id
            )
        ).scalars().all()
    }

    completed_worlds_count = 0
    for w_def in WORLD_DEFINITIONS:
        w_num = int(w_def["world_number"])
        s_rnd = int(w_def["start_round"])
        e_rnd = int(w_def["end_round"])
        total_w_rounds = e_rnd - s_rnd + 1
        w_name = str(w_def["world_name"])
        w_theme = str(w_def["world_theme"])
        w_ta = WORLD_TAMIL_NAMES.get(w_num, w_name)

        if all(r_num in adv_completed_map for r_num in range(s_rnd, e_rnd + 1)):
            completed_worlds_count += 1
            ms = adv_milestones.get(e_rnd)
            world_xp = sum(int(adv_completed_map[rn].xp_awarded or 0) for rn in range(s_rnd, e_rnd + 1)) + (
                int(ms.xp_awarded or 0) if ms else 0
            )
            world_coins = sum(
                int(adv_completed_map[rn].points_awarded or 0) for rn in range(s_rnd, e_rnd + 1)
            ) + (int(ms.points_awarded or 0) if ms else 0)
            world_stars = sum(int(adv_completed_map[rn].best_stars or 0) for rn in range(s_rnd, e_rnd + 1))
            latest_dt = max(
                (_as_utc(adv_completed_map[rn].first_completed_at or adv_completed_map[rn].last_attempted_at) for rn in range(s_rnd, e_rnd + 1)),
                default=now_utc,
            )
            candidates.append(
                {
                    "achievement_key": f"world_complete:{w_num}",
                    "category": "world_complete",
                    "template_key": f"world_{w_theme}",
                    "title_en": f"{w_name} Conqueror",
                    "title_ta": f"{w_ta} வெற்றியாளர்",
                    "subtitle_en": f"Adventure World {w_num} Completed",
                    "subtitle_ta": f"சாகச உலகம் {w_num} நிறைவு",
                    "description_en": f"{total_w_rounds}/{total_w_rounds} Rounds • {world_stars} Stars Earned",
                    "description_ta": f"{total_w_rounds}/{total_w_rounds} சுற்றுகள் • {world_stars} நட்சத்திரங்கள்",
                    "congrats_en": "World Conquered!",
                    "congrats_ta": "உலகம் வெல்லப்பட்டது!",
                    "source_type": "adventure_world",
                    "source_id": str(w_num),
                    "world_number": w_num,
                    "world_name": w_name,
                    "rounds_completed": total_w_rounds,
                    "rounds_total": total_w_rounds,
                    "xp_earned": max(0, world_xp),
                    "coins_earned": max(0, world_coins),
                    "achieved_at": _as_utc(ms.claimed_at) if ms else latest_dt,
                    "metadata_json": {"world_theme": w_theme, "world_name_ta": w_ta, "stars_earned": world_stars},
                }
            )

    if completed_worlds_count >= 10 and all(rn in adv_completed_map for rn in range(1, 101)):
        ms_100 = adv_milestones.get(100)
        legend_badge = db.execute(
            select(Reward).where(Reward.code == "ULTIMATE_DINO_LEGEND")
        ).scalar_one_or_none()
        ms_xp = int(ms_100.xp_awarded or 0) if ms_100 else 0
        ms_coins = int(ms_100.points_awarded or 0) if ms_100 else 0
        if legend_badge:
            ms_xp += int(legend_badge.points_value or 0)
        final_dt = _as_utc(
            ms_100.claimed_at
            if ms_100
            else (adv_completed_map[100].first_completed_at or adv_completed_map[100].last_attempted_at)
        )
        candidates.append(
            {
                "achievement_key": "ultimate_adventure:100",
                "category": "ultimate_adventure",
                "template_key": "ultimate_champion",
                "title_en": "Ultimate Dino Champion",
                "title_ta": "மகா டினோ சாம்பியன்",
                "subtitle_en": "Adventure World Master",
                "subtitle_ta": "சாகச உலக மாஸ்டர்",
                "description_en": "10 Worlds Completed • 100 Rounds Completed",
                "description_ta": "10 உலகங்கள் • 100 சுற்றுகள் முடிந்தது",
                "congrats_en": "Congratulations, Champion!",
                "congrats_ta": "வாழ்த்துக்கள், சாம்பியன்!",
                "source_type": "adventure_complete",
                "source_id": "100",
                "world_number": 10,
                "world_name": "All 10 Worlds",
                "rounds_completed": 100,
                "rounds_total": 100,
                "xp_earned": max(0, ms_xp),
                "coins_earned": max(0, ms_coins),
                "achieved_at": final_dt,
                "metadata_json": {"worlds_completed": 10},
            }
        )

    # ── CATEGORY G: LEARNING MODULE COMPLETION ──
    published_counts_rows = db.execute(
        select(ModuleRound.module_key, ModuleRound.round_number).where(
            ModuleRound.class_scope == 0,
            ModuleRound.is_published.is_(True),
        )
    ).all()
    published_by_module: dict[str, set[int]] = {}
    for m_key, r_num in published_counts_rows:
        published_by_module.setdefault(str(m_key), set()).add(int(r_num))

    stu_mod_recs = list(
        db.execute(
            select(StudentModuleRoundRecord).where(
                StudentModuleRoundRecord.student_id == student_id,
                StudentModuleRoundRecord.status == "completed",
            )
        ).scalars().all()
    )
    recs_by_module: dict[str, list[StudentModuleRoundRecord]] = {}
    for rec in stu_mod_recs:
        recs_by_module.setdefault(rec.module_key, []).append(rec)

    for m_key, pub_set in published_by_module.items():
        if not pub_set:
            continue
        done_recs = [r for r in recs_by_module.get(m_key, []) if r.round_number in pub_set]
        done_nums = {r.round_number for r in done_recs}
        if len(done_nums) >= len(pub_set):
            meta = MODULE_META_BY_KEY.get(m_key, {})
            mod_title_en = str(meta.get("title") or m_key.replace("_", " ").title())
            mod_title_ta = str(meta.get("tamil_title") or mod_title_en)
            mod_xp = sum(int(r.xp_awarded or 0) for r in done_recs)
            mod_coins = sum(int(r.coins_awarded or 0) for r in done_recs)
            mod_dt = max(
                (_as_utc(r.first_completed_at or r.last_attempted_at) for r in done_recs),
                default=now_utc,
            )
            candidates.append(
                {
                    "achievement_key": f"module_master:{m_key}",
                    "category": "module_master",
                    "template_key": f"module_{m_key}",
                    "title_en": f"{mod_title_en} Master",
                    "title_ta": f"{mod_title_ta} நிபுணர்",
                    "subtitle_en": "Learning Module Completed",
                    "subtitle_ta": "கற்றல் தொகுதி நிறைவடைந்தது",
                    "description_en": f"{len(done_nums)}/{len(pub_set)} Rounds Completed",
                    "description_ta": f"{len(done_nums)}/{len(pub_set)} சுற்றுகள் முடிந்தது",
                    "congrats_en": "Mastery Achieved!",
                    "congrats_ta": "சிறப்பான தேர்ச்சி!",
                    "source_type": "module_rounds",
                    "source_id": m_key,
                    "module_key": m_key,
                    "rounds_completed": len(done_nums),
                    "rounds_total": len(pub_set),
                    "xp_earned": max(0, mod_xp),
                    "coins_earned": max(0, mod_coins),
                    "achieved_at": mod_dt,
                    "metadata_json": {"module_title_en": mod_title_en, "module_title_ta": mod_title_ta},
                }
            )

    # ── CATEGORY H: VERIFIED COURSE COMPLETION (NEVER ON MERE REGISTRATION OR PAYMENT) ──
    reg_rows = list(
        db.execute(
            select(CourseRegistration).where(
                CourseRegistration.student_id == student_id,
                CourseRegistration.status.in_(["enrolled", "completed"]),
                CourseRegistration.batch_id.is_not(None),
            )
        ).scalars().all()
    )
    for reg in reg_rows:
        if not reg.authorized_by_admin or not reg.batch_id:
            continue
        batch = db.get(CourseBatch, reg.batch_id)
        course = db.get(Course, reg.course_id)
        if batch is None or course is None or batch.status != "completed":
            continue
        membership = db.execute(
            select(BatchStudentMembership).where(
                BatchStudentMembership.batch_id == batch.id,
                BatchStudentMembership.student_id == student_id,
            )
        ).scalar_one_or_none()
        if membership is None:
            continue
        batch_classes = list(
            db.execute(
                select(AcademyClass).where(
                    AcademyClass.batch_id == batch.id,
                    AcademyClass.class_type == "live",
                    AcademyClass.is_published.is_(True),
                )
            ).scalars().all()
        )
        # Do not grant premature course completion while scheduled classes remain active/unended
        has_unfinished_class = any(
            (c.status or "").lower() in {"scheduled", "live", "rescheduled"} for c in batch_classes
        )
        if has_unfinished_class:
            continue

        c_name_en = course.name
        c_name_ta = course.tamil_name or COURSE_TAMIL_FALLBACK.get(course.illustration_key, course.name)
        prop_key = course.illustration_key or "general"
        candidates.append(
            {
                "achievement_key": f"course_complete:{course.id}:{batch.id}",
                "category": "course_complete",
                "template_key": f"course_{prop_key}",
                "title_en": f"{c_name_en} Achiever",
                "title_ta": f"{c_name_ta} வெற்றியாளர்",
                "subtitle_en": "Verified Course Graduation",
                "subtitle_ta": "அங்கீகரிக்கப்பட்ட பாடநெறி நிறைவு",
                "description_en": f"Course Completed • {batch.batch_name}",
                "description_ta": f"பாடநெறி நிறைவடைந்தது • {batch.batch_name}",
                "congrats_en": "Proud Graduate!",
                "congrats_ta": "பெருமைமிகு பட்டதாரி!",
                "source_type": "course_batch",
                "source_id": f"{course.id}:{batch.id}",
                "course_name": c_name_en,
                "xp_earned": 0,
                "coins_earned": 0,
                "achieved_at": _as_utc(batch.updated_at or reg.updated_at),
                "metadata_json": {
                    "course_code": course.code,
                    "illustration_key": prop_key,
                    "batch_name": batch.batch_name,
                    "course_name_ta": c_name_ta,
                },
            }
        )

    # ── CATEGORY I: SPECIAL LEVEL MILESTONES (ONLY MEANINGFUL MILESTONES) ──
    xp_map = get_students_total_xp_batch(db, [student_id])
    current_xp = int(xp_map.get(student_id, 0) or 0)
    current_level, _, _, _ = _level_info(current_xp)
    for milestone_lvl in LEVEL_MILESTONES:
        if current_level >= milestone_lvl:
            _, lvl_title, _, _ = _level_info((milestone_lvl - 1) * 100)
            candidates.append(
                {
                    "achievement_key": f"level_milestone:{milestone_lvl}",
                    "category": "level_milestone",
                    "template_key": "level_legend",
                    "title_en": f"Level {milestone_lvl} Dino Legend",
                    "title_ta": f"நிலை {milestone_lvl} டினோ சகாப்தம்",
                    "subtitle_en": lvl_title,
                    "subtitle_ta": f"நிலை {milestone_lvl} • {lvl_title}",
                    "description_en": f"Reached Level {milestone_lvl} • {lvl_title}",
                    "description_ta": f"நிலை {milestone_lvl} மைல்கல் • {lvl_title}",
                    "congrats_en": "Legendary Progress!",
                    "congrats_ta": "சிறப்பான முன்னேற்றம்!",
                    "source_type": "level_system",
                    "source_id": str(milestone_lvl),
                    "level_number": milestone_lvl,
                    "level_title": lvl_title,
                    "xp_earned": 0,
                    "coins_earned": 0,
                    "achieved_at": now_utc,
                    "metadata_json": {"total_xp_at_check": current_xp},
                }
            )

    newly_unlocked: list[StudentAchievement] = []
    mutated = False
    stale_cutoff = now_utc - timedelta(minutes=3)

    for cand in candidates:
        akey = cand["achievement_key"]
        existing = existing_by_key.get(akey)
        if existing is not None:
            # Refresh upgraded titles & achievement-specific template keys on previously synced rows
            if (
                existing.template_key != cand["template_key"]
                or existing.title_en != cand["title_en"]
                or existing.subtitle_en != cand["subtitle_en"]
            ):
                existing.template_key = cand["template_key"]
                existing.title_en = cand["title_en"]
                existing.title_ta = cand["title_ta"]
                existing.subtitle_en = cand["subtitle_en"]
                existing.subtitle_ta = cand["subtitle_ta"]
                mutated = True
            # Prevent old historical backlog popups from firing consecutively on passive GET
            if mark_historical_celebrated and existing.celebrated_at is None and _as_utc(existing.achieved_at) < stale_cutoff:
                existing.celebrated_at = now_utc
                mutated = True
            continue

        row_kwargs = dict(cand)
        if mark_historical_celebrated and (had_zero_rows or _as_utc(cand["achieved_at"]) < stale_cutoff):
            row_kwargs["celebrated_at"] = now_utc
        row = StudentAchievement(student_id=student_id, **row_kwargs)
        db.add(row)
        db.flush()
        existing_by_key[akey] = row
        if row.celebrated_at is None:
            newly_unlocked.append(row)
        mutated = True

    if mutated:
        db.commit()
        for item in newly_unlocked:
            db.refresh(item)

    all_rows = list(
        db.execute(
            select(StudentAchievement)
            .where(StudentAchievement.student_id == student_id)
            .order_by(StudentAchievement.achieved_at.desc(), StudentAchievement.id.desc())
        ).scalars().all()
    )
    return all_rows, newly_unlocked


def acknowledge_all_pending_celebrations(db: Session, student_id: int) -> int:
    now = datetime.now(timezone.utc)
    pending = list(
        db.execute(
            select(StudentAchievement).where(
                StudentAchievement.student_id == student_id,
                StudentAchievement.celebrated_at.is_(None),
            )
        ).scalars().all()
    )
    if not pending:
        return 0
    for item in pending:
        item.celebrated_at = now
    db.commit()
    return len(pending)
