from pathlib import Path
from typing import Any
import uuid

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_runtime_storage_root
from app.core.security import require_admin
from app.db.session import get_db
from app.models.learning import StudentQuizAttempt
from app.models.rewards import DinoAccessory, GameAttempt, Reward, StudentReward, StudentShopItem
from app.models.speaking import SpeakingAttempt
from app.models.student import Student
from app.schemas.games import (
    AdminEngagementSummaryResponse,
    ClassEngagementItem,
    LeaderboardEntryOut,
    RewardBadgeOut,
)
from app.schemas.module_rounds import (
    AdminAccessoryCreateRequest,
    AdminAccessoryUpdateRequest,
    AdminRewardCreateRequest,
    AdminRewardUpdateRequest,
    DinoAccessoryOut,
)
from app.services.games_service import ensure_reward_catalog
from app.services.module_rounds_service import ensure_dino_accessories_seeded

router = APIRouter(prefix="/admin/engagement", tags=["admin-engagement"])


@router.get("/summary", response_model=AdminEngagementSummaryResponse)
def get_admin_engagement_summary(
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> AdminEngagementSummaryResponse:
    catalog = ensure_reward_catalog(db)
    db.commit()

    students = db.execute(
        select(Student).order_by(Student.class_level.asc(), Student.id.asc())
    ).scalars().all()

    quiz_rows = db.execute(select(StudentQuizAttempt)).scalars().all()
    speaking_rows = db.execute(select(SpeakingAttempt)).scalars().all()
    game_rows = db.execute(select(GameAttempt)).scalars().all()
    award_rows = db.execute(
        select(StudentReward, Reward)
        .join(Reward, StudentReward.reward_id == Reward.id)
    ).all()

    student_class_by_id = {s.id: s.class_level for s in students}

    # Aggregate class breakdown (Grades 1-12)
    class_student_counts: dict[int, int] = {c: 0 for c in range(1, 13)}
    for s in students:
        class_student_counts[s.class_level] = class_student_counts.get(s.class_level, 0) + 1

    quiz_by_class: dict[int, int] = {}
    speaking_by_class: dict[int, int] = {}
    game_by_class: dict[int, int] = {}
    badges_by_class: dict[int, int] = {}

    xp_by_student: dict[int, int] = {s.id: 0 for s in students}
    badges_by_student: dict[int, int] = {s.id: 0 for s in students}
    games_by_student: dict[int, int] = {s.id: 0 for s in students}

    for q in quiz_rows:
        cls = q.class_level or student_class_by_id.get(q.student_id)
        if cls:
            quiz_by_class[cls] = quiz_by_class.get(cls, 0) + 1
        xp_by_student[q.student_id] = xp_by_student.get(q.student_id, 0) + (q.stars_earned * 10)

    for sp in speaking_rows:
        cls = sp.class_level or student_class_by_id.get(sp.student_id)
        if cls:
            speaking_by_class[cls] = speaking_by_class.get(cls, 0) + 1
        xp_by_student[sp.student_id] = xp_by_student.get(sp.student_id, 0) + (sp.stars_earned * 10)

    for g in game_rows:
        cls = g.class_level or student_class_by_id.get(g.student_id)
        if cls:
            game_by_class[cls] = game_by_class.get(cls, 0) + 1
        xp_by_student[g.student_id] = xp_by_student.get(g.student_id, 0) + g.points_earned
        games_by_student[g.student_id] = games_by_student.get(g.student_id, 0) + 1

    for sr, reward in award_rows:
        cls = student_class_by_id.get(sr.student_id)
        if cls:
            badges_by_class[cls] = badges_by_class.get(cls, 0) + 1
        xp_by_student[sr.student_id] = xp_by_student.get(sr.student_id, 0) + reward.points_value
        badges_by_student[sr.student_id] = badges_by_student.get(sr.student_id, 0) + 1

    class_breakdown = [
        ClassEngagementItem(
            class_level=cls,
            class_label=f"Class {cls}",
            students_count=class_student_counts.get(cls, 0),
            quiz_attempts=quiz_by_class.get(cls, 0),
            speaking_attempts=speaking_by_class.get(cls, 0),
            game_attempts=game_by_class.get(cls, 0),
            badges_unlocked=badges_by_class.get(cls, 0),
        )
        for cls in range(1, 13)
        if class_student_counts.get(cls, 0) > 0
        or quiz_by_class.get(cls, 0) > 0
        or speaking_by_class.get(cls, 0) > 0
        or game_by_class.get(cls, 0) > 0
    ]

    top_learners = sorted(
        [
            LeaderboardEntryOut(
                student_id=s.id,
                full_name=s.full_name,
                class_level=s.class_level,
                total_xp=xp_by_student.get(s.id, 0),
                badges_count=badges_by_student.get(s.id, 0),
                games_played=games_by_student.get(s.id, 0),
            )
            for s in students
        ],
        key=lambda item: (-item.total_xp, -item.badges_count, item.class_level, item.full_name),
    )[:10]

    badges_catalog = [
        RewardBadgeOut(
            id=r.id,
            code=r.code,
            title=r.title,
            description=r.description,
            category=r.category,
            points_value=r.points_value,
            badge_icon_key=r.badge_icon_key,
            color_tone=r.color_tone,
            unlocked=True,
        )
        for r in catalog
        if r.is_active
    ]

    return AdminEngagementSummaryResponse(
        total_students=len(students),
        total_quiz_attempts=len(quiz_rows),
        total_speaking_attempts=len(speaking_rows),
        total_game_attempts=len(game_rows),
        total_badges_unlocked=len(award_rows),
        class_breakdown=class_breakdown,
        top_learners=top_learners,
        badges_catalog=badges_catalog,
    )


_ACCESSORY_ASSETS_DIR = (get_runtime_storage_root() / "storage" / "accessories").resolve()
_ALLOWED_EXT = {".png", ".jpg", ".jpeg", ".webp", ".svg"}


def _admin_acc_out(a: DinoAccessory) -> DinoAccessoryOut:
    return DinoAccessoryOut(
        id=a.id,
        code=a.code,
        title=a.title,
        description=a.description,
        category=a.category,
        icon_emoji=a.icon_emoji,
        visual_key=a.visual_key,
        color_hex=a.color_hex,
        image_url=a.image_url,
        fit_config=dict(a.fit_config or {}),
        price_coins=a.price_coins,
        is_published=a.is_published,
        is_active=a.is_active,
    )


@router.post("/accessories/upload-image")
async def upload_accessory_image(
    file: UploadFile = File(...),
    _: dict[str, Any] = Depends(require_admin),
) -> dict[str, str]:
    raw_name = Path(file.filename or "accessory.png").name
    ext = Path(raw_name).suffix.lower()
    if ext not in _ALLOWED_EXT:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only PNG, JPG, WEBP, or SVG accessory images are supported.",
        )
    content = await file.read()
    if not content or len(content) > 2 * 1024 * 1024:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Image must be non-empty and under 2 MB.",
        )
    _ACCESSORY_ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    saved_name = f"acc_{uuid.uuid4().hex[:12]}{ext}"
    (_ACCESSORY_ASSETS_DIR / saved_name).write_bytes(content)
    return {"image_url": f"/student/games/shop/assets/{saved_name}"}


@router.get("/accessories", response_model=list[DinoAccessoryOut])
def list_admin_accessories(
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> list[DinoAccessoryOut]:
    items = ensure_dino_accessories_seeded(db)
    return [_admin_acc_out(a) for a in items]


@router.post("/accessories", response_model=DinoAccessoryOut, status_code=status.HTTP_201_CREATED)
def create_admin_accessory(
    payload: AdminAccessoryCreateRequest,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> DinoAccessoryOut:
    ensure_dino_accessories_seeded(db)
    item = DinoAccessory(
        code=payload.code,
        title=payload.title.strip(),
        description=payload.description.strip(),
        category=payload.category,
        icon_emoji=payload.icon_emoji.strip() or "🧢",
        visual_key=payload.visual_key.strip() or "hat_explorer",
        color_hex=payload.color_hex.strip() or "#10B981",
        image_url=payload.image_url.strip() if payload.image_url else None,
        fit_config=dict(payload.fit_config or {}),
        price_coins=payload.price_coins,
        is_published=payload.is_published,
        is_active=True,
    )
    db.add(item)
    try:
        db.commit()
        db.refresh(item)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Accessory code '{payload.code}' already exists.",
        ) from exc
    return _admin_acc_out(item)


@router.patch("/accessories/{accessory_id}", response_model=DinoAccessoryOut)
def update_admin_accessory(
    accessory_id: int,
    payload: AdminAccessoryUpdateRequest,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> DinoAccessoryOut:
    item = db.get(DinoAccessory, accessory_id)
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Accessory not found.")
    if payload.title is not None:
        item.title = payload.title.strip()
    if payload.description is not None:
        item.description = payload.description.strip()
    if payload.category is not None:
        item.category = payload.category
    if payload.icon_emoji is not None:
        item.icon_emoji = payload.icon_emoji.strip()
    if payload.visual_key is not None:
        item.visual_key = payload.visual_key.strip()
    if payload.color_hex is not None:
        item.color_hex = payload.color_hex.strip()
    if payload.image_url is not None:
        item.image_url = payload.image_url.strip() or None
    if payload.fit_config is not None:
        item.fit_config = dict(payload.fit_config)
    if payload.price_coins is not None:
        item.price_coins = payload.price_coins
    if payload.is_published is not None:
        item.is_published = payload.is_published
    if payload.is_active is not None:
        item.is_active = payload.is_active
    db.commit()
    db.refresh(item)
    return _admin_acc_out(item)


@router.delete("/accessories/{accessory_id}", status_code=status.HTTP_204_NO_CONTENT)
def disable_or_delete_admin_accessory(
    accessory_id: int,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> None:
    item = db.get(DinoAccessory, accessory_id)
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Accessory not found.")
    purchased_cnt = int(
        db.execute(
            select(func.count(StudentShopItem.id)).where(StudentShopItem.item_code == item.code)
        ).scalar_one()
    )
    if purchased_cnt > 0:
        item.is_active = False
        item.is_published = False
    else:
        db.delete(item)
    db.commit()


@router.post("/rewards", response_model=RewardBadgeOut, status_code=status.HTTP_201_CREATED)
def create_admin_reward(
    payload: AdminRewardCreateRequest,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> RewardBadgeOut:
    ensure_reward_catalog(db)
    r = Reward(
        code=payload.code,
        title=payload.title.strip(),
        description=payload.description.strip(),
        category=payload.category.strip(),
        points_value=payload.points_value,
        badge_icon_key=payload.badge_icon_key.strip(),
        color_tone=payload.color_tone.strip(),
        is_active=True,
    )
    db.add(r)
    try:
        db.commit()
        db.refresh(r)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Reward code '{payload.code}' exists.") from exc
    return RewardBadgeOut(
        id=r.id,
        code=r.code,
        title=r.title,
        description=r.description,
        category=r.category,
        points_value=r.points_value,
        badge_icon_key=r.badge_icon_key,
        color_tone=r.color_tone,
        unlocked=True,
    )


@router.patch("/rewards/{reward_id}", response_model=RewardBadgeOut)
def update_admin_reward(
    reward_id: int,
    payload: AdminRewardUpdateRequest,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> RewardBadgeOut:
    r = db.get(Reward, reward_id)
    if r is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reward badge not found.")
    if payload.title is not None:
        r.title = payload.title.strip()
    if payload.description is not None:
        r.description = payload.description.strip()
    if payload.points_value is not None:
        r.points_value = payload.points_value
    if payload.is_active is not None:
        r.is_active = payload.is_active
    db.commit()
    db.refresh(r)
    return RewardBadgeOut(
        id=r.id,
        code=r.code,
        title=r.title,
        description=r.description,
        category=r.category,
        points_value=r.points_value,
        badge_icon_key=r.badge_icon_key,
        color_tone=r.color_tone,
        unlocked=True,
    )
