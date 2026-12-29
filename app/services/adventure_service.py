"""Business logic for 100-round Dino Adventure World, sequential unlocking, milestones & badges."""

from dataclasses import dataclass
from datetime import datetime, timezone
import re
import time
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session, load_only

from app.models.adventure import (
    AdventureRound,
    StudentAdventureMilestone,
    StudentAdventureRoundRecord,
    StudentAdventureState,
)
from app.models.rewards import GameAttempt
from app.schemas.adventure import (
    AdminAdventureRoundOut,
    AdventureBadgeOut,
    AdventureBadgesResponse,
    AdventureMapResponse,
    AdventureMapRoundNodeOut,
    AdventureMilestoneOut,
    AdventureMilestoneRewardOut,
    AdventurePlayRoundResponse,
    AdventureQuestionResultOut,
    AdventureQuestionStudentOut,
    AdventureSubmitRequest,
    AdventureSubmitResponse,
    AdventureWorldSummaryOut,
)
from app.services.adventure_content import (
    WORLD_DEFINITIONS,
    build_all_100_round_seeds,
    grade_band_for_class,
    world_for_round,
)
from app.models.rewards import GameAttempt, Reward, StudentReward
from app.services.games_service import (
    ensure_reward_catalog,
    get_student_fast_adventure_totals,
    sync_student_rewards_and_progress,
)
from app.services.speaking_ai import evaluate_pronunciation

# 15 Signature Dino Achievement Badges matching the Adventure World cabinet
SIGNATURE_BADGE_SPECS: tuple[dict[str, Any], ...] = (
    {
        "code": "FIRST_ADVENTURE",
        "title": "First Adventure",
        "description": "Complete Round 1 in Dino Forest.",
        "unlock_condition": "Complete Round 1",
        "pose_key": "happy_wave",
        "target": 1,
    },
    {
        "code": "WORD_WIZARD",
        "title": "Word Master",
        "description": "Score 80%+ on Word Spelling or Word Scramble.",
        "unlock_condition": "Score 80%+ in Round 5 / Word Game",
        "pose_key": "abc_blocks",
        "target": 80,
    },
    {
        "code": "VOICE_EXPLORER",
        "title": "Speaking Star",
        "description": "Speak clearly with Dino in Speaking Challenges.",
        "unlock_condition": "Complete Speaking Practice or Round 18",
        "pose_key": "microphone",
        "target": 1,
    },
    {
        "code": "LISTENING_HERO",
        "title": "Listening Hero",
        "description": "Score 80%+ on Listening comprehension clues.",
        "unlock_condition": "Score 80%+ in Round 8 / Listening",
        "pose_key": "headphones",
        "target": 80,
    },
    {
        "code": "PRONUNCIATION_CHAMP",
        "title": "Pronunciation Champion",
        "description": "Deliver crisp 80%+ pronunciation accuracy.",
        "unlock_condition": "Score 80%+ in Round 9 / Pronunciation",
        "pose_key": "speaking_waves",
        "target": 80,
    },
    {
        "code": "GRAMMAR_GUARDIAN",
        "title": "Grammar Champion",
        "description": "Master grammar rounds with 80%+ accuracy.",
        "unlock_condition": "Score 80%+ in Grammar Rounds 11–16",
        "pose_key": "glasses_chalkboard",
        "target": 80,
    },
    {
        "code": "VOCAB_CHAMP",
        "title": "Vocabulary Master",
        "description": "Conquer the Vocabulary Treasure Hunt at 80%+.",
        "unlock_condition": "Score 80%+ in Round 10 / Vocab Match",
        "pose_key": "reading_bulb",
        "target": 80,
    },
    {
        "code": "DINO_EXPLORER",
        "title": "Dino Explorer",
        "description": "Complete 5 Adventure Rounds across Dino World.",
        "unlock_condition": "Complete 5 Adventure Rounds",
        "pose_key": "binoculars",
        "target": 5,
    },
    {
        "code": "PERFECT_SCORE",
        "title": "Perfect Score",
        "description": "Achieve 100% accuracy in any Adventure Round or Game.",
        "unlock_condition": "Score 100% in any Round",
        "pose_key": "golden_star",
        "target": 100,
    },
    {
        "code": "STREAK_CHAMPION",
        "title": "Streak Champion",
        "description": "Build a multi-day learning streak.",
        "unlock_condition": "Reach a 2-day learning streak",
        "pose_key": "calendar_flame",
        "target": 2,
    },
    {
        "code": "FOREST_CHAMPION",
        "title": "Forest Champion",
        "description": "Complete all 10 rounds in World 1: Dino Forest.",
        "unlock_condition": "Complete Rounds 1–10",
        "pose_key": "forest_leaf",
        "target": 10,
    },
    {
        "code": "WATERFALL_CHAMPION",
        "title": "Waterfall Champion",
        "description": "Conquer Rounds 11–20 in World 2: Magic Waterfall.",
        "unlock_condition": "Complete Rounds 11–20",
        "pose_key": "waterfall_splash",
        "target": 20,
    },
    {
        "code": "CRYSTAL_CHAMPION",
        "title": "Crystal Champion",
        "description": "Conquer Rounds 21–30 inside Crystal Cave.",
        "unlock_condition": "Complete Rounds 21–30",
        "pose_key": "crystal_gem",
        "target": 30,
    },
    {
        "code": "DINO_WORLD_CHAMPION",
        "title": "Dino World Champion",
        "description": "Complete 50 Adventure Rounds across Dino Kingdoms.",
        "unlock_condition": "Complete 50 Adventure Rounds",
        "pose_key": "trophy_crown",
        "target": 50,
    },
    {
        "code": "ULTIMATE_DINO_LEGEND",
        "title": "Ultimate Dino Legend",
        "description": "Reach Round 100 and conquer the Dino Champion Castle.",
        "unlock_condition": "Complete all 100 Rounds",
        "pose_key": "castle_king",
        "target": 100,
    },
)

_SPACE_NORM_RE = re.compile(r"\s+")


def _norm_answer(text: str) -> str:
    cleaned = _SPACE_NORM_RE.sub(" ", (text or "").strip()).lower()
    return cleaned.strip()


def _stars_for_score(score_percent: int, passed: bool) -> int:
    if not passed:
        return 0
    if score_percent >= 90:
        return 3
    if score_percent >= 75:
        return 2
    return 1


@dataclass(frozen=True)
class _CachedRoundMeta:
    round_number: int
    world_number: int
    world_name: str
    world_theme: str
    title: str
    activity_type: str
    is_published: bool
    min_pass_score: int
    xp_reward: int
    points_reward: int


_ADV_META_CACHE: tuple[float, list[_CachedRoundMeta]] | None = None
_ADV_META_TTL_SEC = 45.0


def invalidate_adventure_rounds_cache() -> None:
    """Clear in-process Adventure rounds metadata cache after admin edits."""
    global _ADV_META_CACHE
    _ADV_META_CACHE = None


def _get_cached_adventure_rounds_meta(db: Session) -> list[_CachedRoundMeta]:
    global _ADV_META_CACHE
    now = time.monotonic()
    if _ADV_META_CACHE is not None and (now - _ADV_META_CACHE[0]) < _ADV_META_TTL_SEC:
        return _ADV_META_CACHE[1]

    rounds = ensure_adventure_world_seeded(db, load_full=False)
    meta = [
        _CachedRoundMeta(
            round_number=r.round_number,
            world_number=r.world_number,
            world_name=r.world_name,
            world_theme=r.world_theme,
            title=r.title,
            activity_type=r.activity_type,
            is_published=r.is_published,
            min_pass_score=r.min_pass_score,
            xp_reward=r.xp_reward,
            points_reward=r.points_reward,
        )
        for r in rounds
    ]
    _ADV_META_CACHE = (now, meta)
    return meta


def ensure_adventure_world_seeded(db: Session, *, load_full: bool = True) -> list[AdventureRound]:
    """Ensure Rounds 1..100 exist idempotently without modifying existing admin edits."""
    existing_count = int(db.execute(select(func.count(AdventureRound.id))).scalar_one() or 0)
    if existing_count < 100:
        existing_nums = set(db.execute(select(AdventureRound.round_number)).scalars().all())
        added = False
        for seed in build_all_100_round_seeds():
            if seed["round_number"] not in existing_nums:
                db.add(AdventureRound(**seed))
                added = True
        if added:
            db.commit()

    stmt = select(AdventureRound).order_by(AdventureRound.round_number.asc())
    if not load_full:
        stmt = stmt.options(
            load_only(
                AdventureRound.id,
                AdventureRound.round_number,
                AdventureRound.world_number,
                AdventureRound.world_name,
                AdventureRound.world_theme,
                AdventureRound.title,
                AdventureRound.activity_type,
                AdventureRound.is_published,
                AdventureRound.min_pass_score,
                AdventureRound.xp_reward,
                AdventureRound.points_reward,
            )
        )
    return list(db.execute(stmt).scalars().all())


def ensure_student_adventure_state(
    db: Session,
    student_id: int,
) -> StudentAdventureState:
    """Load or create student's persistent Adventure state, mapping compatible prior games."""
    state = db.execute(
        select(StudentAdventureState).where(
            StudentAdventureState.student_id == student_id
        )
    ).scalar_one_or_none()
    if state is not None:
        return state

    existing_records = db.execute(
        select(StudentAdventureRoundRecord).where(
            StudentAdventureRoundRecord.student_id == student_id,
            StudentAdventureRoundRecord.status == "completed",
        )
    ).scalars().all()

    highest_done = max((r.round_number for r in existing_records), default=0)

    # Preserve compatible pre-Step-2 completed game records cleanly (zero duplicate XP)
    if highest_done == 0:
        passed_games = db.execute(
            select(GameAttempt)
            .where(
                GameAttempt.student_id == student_id,
                GameAttempt.score_percent >= 60,
            )
            .order_by(GameAttempt.created_at.asc())
        ).scalars().all()
        unique_challenges = []
        seen_ids: set[str] = set()
        for g in passed_games:
            if g.challenge_id not in seen_ids:
                seen_ids.add(g.challenge_id)
                unique_challenges.append(g)

        mapped_count = min(4, len(unique_challenges))
        now = datetime.now(timezone.utc)
        for idx in range(1, mapped_count + 1):
            src = unique_challenges[idx - 1]
            db.add(
                StudentAdventureRoundRecord(
                    student_id=student_id,
                    round_number=idx,
                    status="completed",
                    best_score_percent=src.score_percent,
                    latest_score_percent=src.score_percent,
                    accuracy_percent=src.score_percent,
                    attempts_count=1,
                    best_stars=min(3, max(1, src.stars_earned)),
                    xp_awarded=0,  # Already counted inside GameAttempt
                    points_awarded=0,
                    first_completed_at=src.created_at or now,
                    last_attempted_at=src.created_at or now,
                )
            )
        highest_done = mapped_count

    state = StudentAdventureState(
        student_id=student_id,
        current_round=highest_done + 1,
        highest_completed_round=highest_done,
        active_round_number=None,
        active_round_progress={},
    )
    db.add(state)
    db.commit()
    db.refresh(state)
    return state


def _questions_for_round(round_obj: AdventureRound, class_level: int) -> list[dict[str, Any]]:
    band = grade_band_for_class(class_level)
    variants = round_obj.class_variants or {}
    items = variants.get(band)
    if items:
        return list(items)
    for fallback_band in ("5-8", "1-4", "9-12"):
        if variants.get(fallback_band):
            return list(variants[fallback_band])
    return []


def _compute_next_playable_round(
    rounds: list[Any],
    highest_completed_round: int,
) -> int:
    candidate = highest_completed_round + 1
    by_num = {r.round_number: r for r in rounds}
    if candidate in by_num:
        return candidate
    return max(1, highest_completed_round or 1)


def _build_adventure_badges_list(
    db: Session,
    *,
    student_id: int,
    class_level: int,
    completed_rounds: set[int],
    best_by_round: dict[int, int],
    reward_badges: list[Any],
    streak_days: int,
    game_best_by_type: dict[str, int],
    speaking_count: int,
) -> list[AdventureBadgeOut]:
    by_code = {b.code: b for b in reward_badges}
    highest_score_any = max([0, *best_by_round.values(), *game_best_by_type.values()])
    max_grammar_adv = max((best_by_round.get(r, 0) for r in range(11, 17)), default=0)

    progress_map: dict[str, int] = {
        "FIRST_ADVENTURE": 1 if 1 in completed_rounds else 0,
        "WORD_WIZARD": max(best_by_round.get(5, 0), game_best_by_type.get("word_scramble", 0)),
        "VOICE_EXPLORER": 1 if (speaking_count >= 1 or 18 in completed_rounds) else 0,
        "LISTENING_HERO": best_by_round.get(8, 0),
        "PRONUNCIATION_CHAMP": best_by_round.get(9, 0),
        "GRAMMAR_GUARDIAN": max(max_grammar_adv, game_best_by_type.get("grammar_quest", 0)),
        "VOCAB_CHAMP": max(best_by_round.get(10, 0), game_best_by_type.get("vocab_match", 0)),
        "DINO_EXPLORER": min(5, len(completed_rounds)),
        "PERFECT_SCORE": highest_score_any,
        "STREAK_CHAMPION": min(2, streak_days),
        "FOREST_CHAMPION": sum(1 for r in range(1, 11) if r in completed_rounds),
        "WATERFALL_CHAMPION": sum(1 for r in range(11, 21) if r in completed_rounds),
        "CRYSTAL_CHAMPION": sum(1 for r in range(21, 31) if r in completed_rounds),
        "DINO_WORLD_CHAMPION": min(50, len(completed_rounds)),
        "ULTIMATE_DINO_LEGEND": min(100, len(completed_rounds)),
    }

    output: list[AdventureBadgeOut] = []
    for spec in SIGNATURE_BADGE_SPECS:
        code = spec["code"]
        b_row = by_code.get(code)
        target = int(spec["target"])
        prog_curr = min(target, int(progress_map.get(code, 0)))
        unlocked = bool(b_row and b_row.unlocked)
        if unlocked:
            prog_curr = target
        pct = round((prog_curr / max(1, target)) * 100)
        output.append(
            AdventureBadgeOut(
                code=code,
                title=spec["title"],
                description=spec["description"],
                unlock_condition=spec["unlock_condition"],
                pose_key=spec["pose_key"],
                color_tone=b_row.color_tone if b_row else "amber",
                points_value=b_row.points_value if b_row else 50,
                unlocked=unlocked,
                awarded_at=b_row.awarded_at if b_row else None,
                progress_current=prog_curr,
                progress_target=target,
                progress_percent=pct,
            )
        )
    return output


def _build_milestones_list(
    rounds: list[AdventureRound],
    claimed_rows: list[StudentAdventureMilestone],
    highest_completed: int,
) -> list[AdventureMilestoneOut]:
    max_round = max((r.round_number for r in rounds), default=100)
    claimed_map = {c.milestone_round: c for c in claimed_rows}
    out: list[AdventureMilestoneOut] = []
    for m_round in range(5, max_round + 1, 5):
        w = world_for_round(m_round)
        is_major = m_round % 10 == 0
        claim = claimed_map.get(m_round)
        out.append(
            AdventureMilestoneOut(
                milestone_round=m_round,
                world_number=w["world_number"],
                is_major_world_reward=is_major,
                title=(
                    f"{w['world_name']} Master Chest!"
                    if is_major
                    else f"Round {m_round} Explorer Chest"
                ),
                xp_reward=100 if is_major else 40,
                points_reward=50 if is_major else 20,
                stars_reward=3 if is_major else 1,
                badge_code=w.get("badge_code") if is_major else None,
                unlocked=highest_completed >= m_round,
                claimed=claim is not None,
                claimed_at=claim.claimed_at if claim else None,
            )
        )
    return out


def get_student_adventure_map(
    db: Session,
    *,
    student_id: int,
    student_name: str,
    class_level: int,
    scope: str = "full",
) -> AdventureMapResponse:
    rounds = _get_cached_adventure_rounds_meta(db)
    state = ensure_student_adventure_state(db, student_id)
    fast_stats = get_student_fast_adventure_totals(db, student_id)

    records = db.execute(
        select(StudentAdventureRoundRecord).where(
            StudentAdventureRoundRecord.student_id == student_id
        )
    ).scalars().all()
    rec_by_num = {r.round_number: r for r in records}
    completed_set = {r.round_number for r in records if r.status == "completed"}

    claimed_rows = db.execute(
        select(StudentAdventureMilestone).where(
            StudentAdventureMilestone.student_id == student_id
        )
    ).scalars().all()
    claimed_milestones = {c.milestone_round for c in claimed_rows}

    next_unlocked_num = _compute_next_playable_round(rounds, state.highest_completed_round)
    current_world_num = max(1, ((next_unlocked_num - 1) // 10) + 1)

    world_groups: dict[int, list[_CachedRoundMeta]] = {}
    node_list: list[AdventureMapRoundNodeOut] = []

    for rnd in rounds:
        world_groups.setdefault(rnd.world_number, []).append(rnd)
        if scope == "initial" and rnd.world_number not in (1, current_world_num):
            continue
        rec = rec_by_num.get(rnd.round_number)
        is_completed = rnd.round_number in completed_set
        if is_completed:
            st = "completed"
        elif not rnd.is_published:
            st = "unpublished"
        elif rnd.round_number <= next_unlocked_num:
            st = "current"
        else:
            st = "locked"

        is_ms = rnd.round_number % 5 == 0
        is_major = rnd.round_number % 10 == 0
        node_list.append(
            AdventureMapRoundNodeOut(
                round_number=rnd.round_number,
                world_number=rnd.world_number,
                world_name=rnd.world_name,
                world_theme=rnd.world_theme,
                title=rnd.title,
                activity_type=rnd.activity_type,
                status=st,  # type: ignore[arg-type]
                is_published=rnd.is_published,
                min_pass_score=rnd.min_pass_score,
                xp_reward=rnd.xp_reward,
                points_reward=rnd.points_reward,
                best_score_percent=rec.best_score_percent if rec else 0,
                latest_score_percent=rec.latest_score_percent if rec else 0,
                attempts_count=rec.attempts_count if rec else 0,
                best_stars=rec.best_stars if rec else 0,
                is_milestone=is_ms,
                is_major_world_milestone=is_major,
                milestone_claimed=rnd.round_number in claimed_milestones,
            )
        )

    worlds_out: list[AdventureWorldSummaryOut] = []
    for w_num in sorted(world_groups.keys()):
        w_rounds = world_groups[w_num]
        first = w_rounds[0]
        last = w_rounds[-1]
        worlds_out.append(
            AdventureWorldSummaryOut(
                world_number=w_num,
                world_name=first.world_name,
                world_theme=first.world_theme,
                start_round=first.round_number,
                end_round=last.round_number,
                published_rounds_count=sum(1 for r in w_rounds if r.is_published),
                completed_rounds_count=sum(1 for r in w_rounds if r.round_number in completed_set),
                total_stars_earned=sum(
                    rec_by_num[r.round_number].best_stars
                    for r in w_rounds
                    if r.round_number in rec_by_num
                ),
                max_stars=len(w_rounds) * 3,
            )
        )

    award_rows = db.execute(
        select(Reward.code, Reward.points_value, StudentReward.awarded_at)
        .join(StudentReward, StudentReward.reward_id == Reward.id)
        .where(StudentReward.student_id == student_id, Reward.is_active.is_(True))
    ).all()
    unlocked_badge_codes = {r[0] for r in award_rows}

    if scope == "initial":
        adv_badges = []
        milestones = []
        unlocked_badges_count = len(unlocked_badge_codes)
        total_badges_count = len(SIGNATURE_BADGE_SPECS)
    else:
        game_attempt_rows = db.execute(
            select(GameAttempt.game_type, func.max(GameAttempt.score_percent))
            .where(GameAttempt.student_id == student_id)
            .group_by(GameAttempt.game_type)
        ).all()
        game_best_map = {str(gt): int(mx or 0) for gt, mx in game_attempt_rows}

        class _BadgeStub:
            def __init__(self, code: str, pts: int, at: Any):
                self.code = code
                self.points_value = pts
                self.unlocked = True
                self.awarded_at = at
                self.color_tone = "amber"

        reward_stubs = [_BadgeStub(str(c), int(pv or 50), at) for c, pv, at in award_rows]
        adv_badges = _build_adventure_badges_list(
            db,
            student_id=student_id,
            class_level=class_level,
            completed_rounds=completed_set,
            best_by_round={k: v.best_score_percent for k, v in rec_by_num.items()},
            reward_badges=reward_stubs,
            streak_days=0,
            game_best_by_type=game_best_map,
            speaking_count=int(fast_stats["speaking_count"]),
        )
        milestones = _build_milestones_list(rounds, list(claimed_rows), state.highest_completed_round)
        unlocked_badges_count = sum(1 for b in adv_badges if b.unlocked)
        total_badges_count = len(adv_badges)

    return AdventureMapResponse(
        student_id=student_id,
        student_name=student_name,
        class_level=class_level,
        class_label=f"Class {class_level}",
        grade_band=grade_band_for_class(class_level),
        total_rounds=len(rounds),
        published_rounds_count=sum(1 for r in rounds if r.is_published),
        completed_rounds_count=len(completed_set),
        current_round=next_unlocked_num,
        highest_completed_round=state.highest_completed_round,
        resumable_round=state.active_round_number,
        total_xp=int(fast_stats["total_xp"]),
        coins_balance=int(fast_stats["coins_balance"]),
        level=int(fast_stats["level"]),
        level_title=str(fast_stats["level_title"]),
        total_stars=int(fast_stats["total_stars"]),
        streak_days=0,
        unlocked_badges_count=unlocked_badges_count,
        total_badges_count=total_badges_count,
        worlds=worlds_out,
        rounds=node_list,
        milestones=milestones,
        badges=adv_badges,
    )


def validate_round_access(
    db: Session,
    *,
    student_id: int,
    round_number: int,
) -> tuple[AdventureRound, StudentAdventureState]:
    ensure_adventure_world_seeded(db)
    state = ensure_student_adventure_state(db, student_id)
    round_obj = db.execute(
        select(AdventureRound).where(AdventureRound.round_number == round_number)
    ).scalar_one_or_none()
    if round_obj is None:
        raise ValueError("NOT_FOUND")
    if not round_obj.is_published:
        raise PermissionError(
            f"Round {round_number} ({round_obj.title}) is coming soon! Wait for admin publication."
        )
    max_unlocked = max(1, state.highest_completed_round + 1)
    if round_number > max_unlocked:
        raise PermissionError(
            f"Round {round_number} is locked! Complete Round {max_unlocked} first to unlock it."
        )
    return round_obj, state


def get_student_round_detail(
    db: Session,
    *,
    student_id: int,
    class_level: int,
    round_number: int,
) -> AdventurePlayRoundResponse:
    round_obj, state = validate_round_access(
        db, student_id=student_id, round_number=round_number
    )
    rec = db.execute(
        select(StudentAdventureRoundRecord).where(
            StudentAdventureRoundRecord.student_id == student_id,
            StudentAdventureRoundRecord.round_number == round_number,
        )
    ).scalar_one_or_none()

    raw_questions = _questions_for_round(round_obj, class_level)
    student_questions = [
        AdventureQuestionStudentOut(
            id=str(q["id"]),
            kind=q.get("kind", "choice"),
            prompt=str(q["prompt"]),
            hint=str(q.get("hint", "")),
            options=list(q.get("options") or []),
            masked_word=str(q.get("masked_word", "")),
            letter_tiles=list(q.get("letter_tiles") or []),
            shuffled_tokens=list(q.get("shuffled_tokens") or []),
            audio_text=str(q.get("audio_text", "")),
            target_sentence=str(q.get("target_sentence", "")),
            visual_emoji=str(q.get("visual_emoji", "🦕")),
        )
        for q in raw_questions
    ]

    saved = (
        dict(state.active_round_progress or {})
        if state.active_round_number == round_number
        else {}
    )

    return AdventurePlayRoundResponse(
        round_number=round_obj.round_number,
        world_number=round_obj.world_number,
        world_name=round_obj.world_name,
        world_theme=round_obj.world_theme,
        title=round_obj.title,
        description=round_obj.description,
        activity_type=round_obj.activity_type,
        grade_band=grade_band_for_class(class_level),
        min_pass_score=round_obj.min_pass_score,
        xp_reward=round_obj.xp_reward,
        points_reward=round_obj.points_reward,
        media_url=round_obj.media_url,
        audio_url=round_obj.audio_url,
        is_replay=bool(rec and rec.status == "completed"),
        previous_best_score=rec.best_score_percent if rec else 0,
        previous_latest_score=rec.latest_score_percent if rec else 0,
        previous_stars=rec.best_stars if rec else 0,
        attempts_count=rec.attempts_count if rec else 0,
        saved_progress=saved,
        questions=student_questions,
    )


def save_student_round_progress(
    db: Session,
    *,
    student_id: int,
    round_number: int,
    current_index: int,
    answers: dict[str, str],
) -> dict[str, Any]:
    _, state = validate_round_access(db, student_id=student_id, round_number=round_number)
    state.active_round_number = round_number
    state.active_round_progress = {
        "current_index": current_index,
        "answers": {str(k): str(v) for k, v in answers.items()},
    }
    db.commit()
    return {"status": "saved", "round_number": round_number}


def submit_student_round(
    db: Session,
    *,
    student_id: int,
    class_level: int,
    round_number: int,
    payload: AdventureSubmitRequest,
) -> AdventureSubmitResponse:
    round_obj, state = validate_round_access(
        db, student_id=student_id, round_number=round_number
    )
    questions = _questions_for_round(round_obj, class_level)
    if not questions:
        raise ValueError("Round has no configured questions yet.")

    submitted_map = {item.question_id: item.answer for item in payload.answers}
    results: list[AdventureQuestionResultOut] = []
    correct_count = 0

    for q in questions:
        qid = str(q["id"])
        expected = str(q["correct_answer"])
        user_ans = str(submitted_map.get(qid, "") or "").strip()
        kind = q.get("kind", "choice")

        if kind == "speaking":
            eval_res = evaluate_pronunciation(expected, user_ans)
            is_correct = eval_res["accuracy_score"] >= 60
        elif kind == "spelling":
            is_correct = re.sub(r"[^A-Za-z]", "", user_ans).upper() == re.sub(
                r"[^A-Za-z]", "", expected
            ).upper()
        elif kind == "sentence":
            norm_u = re.sub(r"[.!?]+$", "", _norm_answer(user_ans))
            norm_e = re.sub(r"[.!?]+$", "", _norm_answer(expected))
            is_correct = norm_u == norm_e
        else:
            is_correct = _norm_answer(user_ans) == _norm_answer(expected)

        if is_correct:
            correct_count += 1

        results.append(
            AdventureQuestionResultOut(
                question_id=qid,
                prompt=str(q["prompt"]),
                is_correct=is_correct,
                submitted_answer=user_ans or "(no answer)",
                expected_answer=expected,
                explanation=str(q.get("explanation", "")),
            )
        )

    total_count = len(questions)
    score_percent = round((correct_count / max(1, total_count)) * 100)
    passed = score_percent >= round_obj.min_pass_score
    stars_earned = _stars_for_score(score_percent, passed)
    now = datetime.now(timezone.utc)

    rec = db.execute(
        select(StudentAdventureRoundRecord).where(
            StudentAdventureRoundRecord.student_id == student_id,
            StudentAdventureRoundRecord.round_number == round_number,
        )
    ).scalar_one_or_none()

    was_already_completed = bool(rec and rec.status == "completed")
    prev_best = rec.best_score_percent if rec else 0

    xp_earned = 0
    points_earned = 0

    if rec is None:
        rec = StudentAdventureRoundRecord(
            student_id=student_id,
            round_number=round_number,
            status="completed" if passed else "in_progress",
            best_score_percent=score_percent,
            latest_score_percent=score_percent,
            accuracy_percent=score_percent,
            attempts_count=1,
            best_stars=stars_earned,
            xp_awarded=round_obj.xp_reward if passed else 0,
            points_awarded=round_obj.points_reward if passed else 0,
            first_completed_at=now if passed else None,
            last_attempted_at=now,
        )
        if passed:
            xp_earned = round_obj.xp_reward
            points_earned = round_obj.points_reward
        db.add(rec)
    else:
        rec.latest_score_percent = score_percent
        rec.accuracy_percent = max(rec.accuracy_percent, score_percent)
        rec.best_score_percent = max(rec.best_score_percent, score_percent)
        rec.best_stars = max(rec.best_stars, stars_earned)
        rec.attempts_count += 1
        rec.last_attempted_at = now
        if passed and not was_already_completed:
            rec.status = "completed"
            rec.first_completed_at = now
            rec.xp_awarded = round_obj.xp_reward
            rec.points_awarded = round_obj.points_reward
            xp_earned = round_obj.xp_reward
            points_earned = round_obj.points_reward

    if passed:
        state.highest_completed_round = max(state.highest_completed_round, round_number)
        state.current_round = max(state.current_round, round_number + 1)
        if state.active_round_number == round_number:
            state.active_round_number = None
            state.active_round_progress = {}

    db.flush()

    # Claim unclaimed milestone chest(s) every 5 rounds up to highest_completed_round
    unlocked_milestone_out: AdventureMilestoneRewardOut | None = None
    if passed:
        existing_claimed = {
            m.milestone_round
            for m in db.execute(
                select(StudentAdventureMilestone).where(
                    StudentAdventureMilestone.student_id == student_id
                )
            )
            .scalars()
            .all()
        }
        for ms in range(5, state.highest_completed_round + 1, 5):
            if ms not in existing_claimed:
                w = world_for_round(ms)
                is_major = ms % 10 == 0
                ms_xp = 100 if is_major else 40
                ms_pts = 50 if is_major else 20
                ms_stars = 3 if is_major else 1
                db.add(
                    StudentAdventureMilestone(
                        student_id=student_id,
                        milestone_round=ms,
                        is_major_world_reward=is_major,
                        xp_awarded=ms_xp,
                        points_awarded=ms_pts,
                        stars_awarded=ms_stars,
                        badge_code=w.get("badge_code") if is_major else None,
                    )
                )
                xp_earned += ms_xp
                points_earned += ms_pts
                unlocked_milestone_out = AdventureMilestoneRewardOut(
                    milestone_round=ms,
                    is_major_world_reward=is_major,
                    title=(
                        f"{w['world_name']} Master Chest Unlocked!"
                        if is_major
                        else f"Round {ms} Milestone Chest Unlocked!"
                    ),
                    xp_awarded=ms_xp,
                    points_awarded=ms_pts,
                    stars_awarded=ms_stars,
                    badge_title=w["world_name"] + " Champion" if is_major and w.get("badge_code") else None,
                )

    db.flush()
    progress, reward_badges, newly_unlocked_raw = sync_student_rewards_and_progress(
        db, student_id, class_level
    )
    db.commit()

    next_round_obj = db.execute(
        select(AdventureRound).where(AdventureRound.round_number == round_number + 1)
    ).scalar_one_or_none()
    next_num = next_round_obj.round_number if next_round_obj else None
    next_pub = bool(next_round_obj and next_round_obj.is_published)
    next_unlocked = bool(next_num and state.highest_completed_round >= round_number and next_pub)

    newly_unlocked_codes = {b.code for b in newly_unlocked_raw}
    records_after = db.execute(
        select(StudentAdventureRoundRecord).where(
            StudentAdventureRoundRecord.student_id == student_id
        )
    ).scalars().all()
    completed_set = {r.round_number for r in records_after if r.status == "completed"}
    best_by_round = {r.round_number: r.best_score_percent for r in records_after}
    game_best_map = {
        a.activity_key.replace("game:", ""): a.best_score_percent
        for a in progress.activities
        if a.activity_key.startswith("game:")
    }
    adv_badges = _build_adventure_badges_list(
        db,
        student_id=student_id,
        class_level=class_level,
        completed_rounds=completed_set,
        best_by_round=best_by_round,
        reward_badges=reward_badges,
        streak_days=progress.streak_days,
        game_best_by_type=game_best_map,
        speaking_count=progress.speaking_attempts_count,
    )
    new_adv_badges = [b for b in adv_badges if b.code in newly_unlocked_codes]

    if not passed:
        dino_msg = (
            f"Nice try, Explorer! You scored {score_percent}% ({round_obj.min_pass_score}% needed to unlock the next stone). Review Leo's explanations and try again!"
        )
    elif not next_pub and round_number >= 20:
        dino_msg = (
            "Congratulations, Dino Explorer! Your next adventure is coming soon!"
        )
    elif stars_earned == 3:
        dino_msg = f"Roar-some 3-Star Victory on Round {round_number}!"
    else:
        dino_msg = f"Great job! You completed Round {round_number} and unlocked the path ahead!"

    if was_already_completed:
        if score_percent > prev_best:
            imp_fb = f"New personal best! Improved from {prev_best}% to {score_percent}%. (Base round XP already collected.)"
        else:
            imp_fb = f"Great replay practice ({score_percent}%)! Your best score remains {rec.best_score_percent}% (no duplicate farming XP)."
    elif passed:
        imp_fb = f"First completion reward granted: +{xp_earned} XP and +{points_earned} Dino Points!"
    else:
        imp_fb = f"Score {round_obj.min_pass_score}%+ on your next try to unlock Round {round_number + 1}."

    total_rounds_count = int(
        db.execute(select(func.count(AdventureRound.id))).scalar_one()
    )

    return AdventureSubmitResponse(
        round_number=round_number,
        world_number=round_obj.world_number,
        world_name=round_obj.world_name,
        round_title=round_obj.title,
        passed=passed,
        is_first_completion=(passed and not was_already_completed),
        is_replay=was_already_completed,
        score_percent=score_percent,
        accuracy_percent=score_percent,
        correct_count=correct_count,
        total_count=total_count,
        stars_earned=stars_earned,
        previous_best_score=prev_best,
        best_score_percent=rec.best_score_percent,
        xp_earned=xp_earned,
        points_earned=points_earned,
        total_xp=progress.total_xp,
        coins_balance=progress.coins_balance,
        level=progress.level,
        level_title=progress.level_title,
        total_stars=progress.total_stars,
        completed_rounds_count=len(completed_set),
        total_rounds_count=total_rounds_count,
        next_round_number=next_num,
        next_round_unlocked=next_unlocked,
        next_round_published=next_pub,
        dino_message=dino_msg,
        improvement_feedback=imp_fb,
        item_results=results,
        newly_unlocked_badges=new_adv_badges,
        milestone_unlocked=unlocked_milestone_out,
    )


def get_student_badges_showcase(
    db: Session,
    *,
    student_id: int,
    student_name: str,
    class_level: int,
) -> AdventureBadgesResponse:
    adv_map = get_student_adventure_map(
        db,
        student_id=student_id,
        student_name=student_name,
        class_level=class_level,
    )
    unlocked_cnt = adv_map.unlocked_badges_count
    total_cnt = max(1, adv_map.total_badges_count)
    return AdventureBadgesResponse(
        student_id=student_id,
        student_name=student_name,
        class_level=class_level,
        unlocked_count=unlocked_cnt,
        total_count=adv_map.total_badges_count,
        collection_percent=round((unlocked_cnt / total_cnt) * 100),
        completed_rounds_count=adv_map.completed_rounds_count,
        total_rounds_count=adv_map.total_rounds,
        badges=adv_map.badges,
        milestones=adv_map.milestones,
    )


def admin_round_to_out(
    round_obj: AdventureRound,
    completed_cnt: int = 0,
    attempts_cnt: int = 0,
    avg_score: int = 0,
) -> AdminAdventureRoundOut:
    variants = round_obj.class_variants or {}
    return AdminAdventureRoundOut(
        id=round_obj.id,
        round_number=round_obj.round_number,
        world_number=round_obj.world_number,
        world_name=round_obj.world_name,
        world_theme=round_obj.world_theme,
        title=round_obj.title,
        description=round_obj.description,
        activity_type=round_obj.activity_type,
        min_pass_score=round_obj.min_pass_score,
        xp_reward=round_obj.xp_reward,
        points_reward=round_obj.points_reward,
        difficulty_mode=round_obj.difficulty_mode,
        is_published=round_obj.is_published,
        media_url=round_obj.media_url,
        audio_url=round_obj.audio_url,
        class_variants=variants,
        question_count_by_band={
            band: len(variants.get(band) or []) for band in ("1-4", "5-8", "9-12")
        },
        students_completed_count=completed_cnt,
        total_attempts_count=attempts_cnt,
        average_score_percent=avg_score,
    )
