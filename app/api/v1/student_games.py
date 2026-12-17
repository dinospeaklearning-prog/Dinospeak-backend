from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import require_student
from app.db.session import get_db
from app.models.rewards import DinoAccessory, GameAttempt, StudentShopItem
from app.models.student import Student
from app.schemas.games import (
    GamesHubResponse,
    GameSubmitRequest,
    GameSubmitResponse,
    GameType,
    RecentGameAttemptOut,
    ShopBuyRequest,
    ShopBuyResponse,
    ShopItemOut,
)
from app.schemas.module_rounds import (
    DinoAccessoryOut,
    EquipAccessoryRequest,
    SaveLookRequest,
    StudentShopCatalogResponse,
)
from app.services.games_service import (
    CHALLENGES_BY_ID,
    challenge_to_schema,
    get_challenges_for_class,
    grade_game_submission,
    sync_student_rewards_and_progress,
)
from app.services.module_rounds_service import ensure_dino_accessories_seeded

from app.core.config import get_runtime_storage_root

router = APIRouter(prefix="/student/games", tags=["student-games"])

_ACCESSORY_ASSETS_DIR = (get_runtime_storage_root() / "storage" / "accessories").resolve()

_SLOT_BY_CATEGORY: dict[str, str] = {
    "hat": "head_top",
    "crown": "head_top",
    "glasses": "eyes",
    "headphones": "ears",
    "scarf": "neck",
    "bowtie": "neck",
    "tshirt": "torso",
    "shirt": "torso",
    "jacket": "torso",
    "hoodie": "torso",
    "costume": "torso",
    "backpack": "back",
    "shoes": "feet",
    "accessory": "hand",
    "extra": "hand",
}


def _slot_categories_for(category: str) -> set[str]:
    slot = _SLOT_BY_CATEGORY.get(category, category)
    cats = {k for k, v in _SLOT_BY_CATEGORY.items() if v == slot}
    return cats or {category}


def _student_ctx(student: dict[str, Any]) -> tuple[int, int, str]:
    return (
        int(student["student_id"]),
        int(student["class_level"]),
        str(student.get("name", "Student")),
    )


def _acc_to_out(a: DinoAccessory, is_owned: bool, is_eq: bool) -> DinoAccessoryOut:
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
        owned=is_owned,
        is_equipped=is_eq,
    )


def _acc_to_shop_item(a: DinoAccessory, is_owned: bool, is_eq: bool) -> ShopItemOut:
    return ShopItemOut(
        code=a.code,
        title=a.title,
        description=a.description,
        emoji=a.icon_emoji,
        cost_coins=a.price_coins,
        owned=is_owned,
        category=a.category,
        visual_key=a.visual_key,
        color_hex=a.color_hex,
        image_url=a.image_url,
        fit_config=dict(a.fit_config or {}),
        is_equipped=is_eq,
    )


def _build_shop_catalog(
    db: Session, student_id: int
) -> tuple[list[ShopItemOut], list[DinoAccessoryOut]]:
    accessories = ensure_dino_accessories_seeded(db)
    owned_rows = db.execute(
        select(StudentShopItem).where(StudentShopItem.student_id == student_id)
    ).scalars().all()
    owned_map = {r.item_code: r for r in owned_rows}

    shop_items: list[ShopItemOut] = []
    acc_out: list[DinoAccessoryOut] = []
    for a in accessories:
        own_row = owned_map.get(a.code)
        is_owned = own_row is not None
        # Preserve student purchases cleanly even if an item was unpublished or disabled later
        if not ((a.is_published and a.is_active) or is_owned):
            continue
        is_eq = bool(own_row.is_equipped) if own_row is not None else False
        shop_items.append(_acc_to_shop_item(a, is_owned, is_eq))
        acc_out.append(_acc_to_out(a, is_owned, is_eq))
    return shop_items, acc_out


def _build_shop_list(db: Session, student_id: int) -> list[ShopItemOut]:
    return _build_shop_catalog(db, student_id)[0]


@router.get("/hub", response_model=GamesHubResponse)
def get_games_and_rewards_hub(
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
) -> GamesHubResponse:
    student_id, class_level, student_name = _student_ctx(student)

    progress, badges, _ = sync_student_rewards_and_progress(db, student_id, class_level)
    recent_rows = db.execute(
        select(GameAttempt)
        .where(GameAttempt.student_id == student_id)
        .order_by(GameAttempt.created_at.desc(), GameAttempt.id.desc())
        .limit(10)
    ).scalars().all()
    db.commit()

    challenges = [challenge_to_schema(c) for c in get_challenges_for_class(class_level)]

    return GamesHubResponse(
        student_id=student_id,
        student_name=student_name,
        class_level=class_level,
        class_label=f"Class {class_level}",
        progress=progress,
        challenges=challenges,
        badges=badges,
        recent_games=[
            RecentGameAttemptOut(
                id=g.id,
                game_type=g.game_type,
                challenge_title=g.challenge_title,
                score_percent=g.score_percent,
                correct_count=g.correct_count,
                total_count=g.total_count,
                points_earned=g.points_earned,
                stars_earned=g.stars_earned,
                created_at=g.created_at,
            )
            for g in recent_rows
        ],
        shop_items=_build_shop_list(db, student_id),
    )


@router.get("/shop", response_model=StudentShopCatalogResponse)
def get_student_accessories_shop(
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
) -> StudentShopCatalogResponse:
    student_id, class_level, _ = _student_ctx(student)
    progress, _, _ = sync_student_rewards_and_progress(db, student_id, class_level)
    _, acc_items = _build_shop_catalog(db, student_id)
    db.commit()
    equipped = [a for a in acc_items if a.is_equipped]
    return StudentShopCatalogResponse(
        coins_balance=progress.coins_balance,
        equipped_codes=[a.code for a in equipped],
        equipped_accessories=equipped,
        items=acc_items,
    )


@router.get("/shop/assets/{filename}")
def get_shop_accessory_asset(filename: str) -> FileResponse:
    safe_name = Path(filename).name
    if safe_name != filename or not safe_name:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid filename.")
    target = (_ACCESSORY_ASSETS_DIR / safe_name).resolve()
    if target.parent != _ACCESSORY_ASSETS_DIR or not target.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found.")
    return FileResponse(target)


@router.post("/shop/buy", response_model=ShopBuyResponse)
def buy_shop_item(
    payload: ShopBuyRequest,
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
) -> ShopBuyResponse:
    student_id, class_level, _ = _student_ctx(student)
    ensure_dino_accessories_seeded(db)
    code = payload.item_code.strip().upper()
    acc = db.execute(
        select(DinoAccessory).where(
            DinoAccessory.code == code,
            DinoAccessory.is_published.is_(True),
            DinoAccessory.is_active.is_(True),
        )
    ).scalar_one_or_none()
    if acc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Shop item not found.")

    # Serialize purchases per student inside the PostgreSQL transaction to prevent race double-spends
    db.execute(select(Student.id).where(Student.id == student_id).with_for_update()).scalar_one_or_none()

    existing = db.execute(
        select(StudentShopItem).where(
            StudentShopItem.student_id == student_id,
            StudentShopItem.item_code == code,
        )
    ).scalar_one_or_none()
    if existing:
        progress, _, _ = sync_student_rewards_and_progress(db, student_id, class_level)
        db.commit()
        return ShopBuyResponse(
            item=_acc_to_shop_item(acc, True, existing.is_equipped),
            coins_balance=progress.coins_balance,
            message=f"You already own {acc.title}!",
        )

    progress, _, _ = sync_student_rewards_and_progress(db, student_id, class_level)
    if progress.coins_balance < acc.price_coins:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"You need {acc.price_coins} Dino Coins for {acc.title} (you have {progress.coins_balance}). Complete learning rounds or games to earn more!",
        )

    # Unequip conflicting same-slot items so compatible outfits layer cleanly without overlap
    conflict_cats = _slot_categories_for(acc.category)
    same_slot_items = db.execute(
        select(StudentShopItem).where(
            StudentShopItem.student_id == student_id,
            StudentShopItem.category.in_(conflict_cats),
            StudentShopItem.is_equipped.is_(True),
        )
    ).scalars().all()
    for prev_item in same_slot_items:
        prev_item.is_equipped = False

    db.add(
        StudentShopItem(
            student_id=student_id,
            item_code=acc.code,
            category=acc.category,
            is_equipped=True,
            coins_spent=acc.price_coins,
        )
    )
    db.flush()
    updated_progress, _, _ = sync_student_rewards_and_progress(db, student_id, class_level)
    db.commit()
    return ShopBuyResponse(
        item=_acc_to_shop_item(acc, True, True),
        coins_balance=updated_progress.coins_balance,
        message=f"Awesome! Unlocked and equipped {acc.title}!",
    )


@router.post("/shop/equip", response_model=StudentShopCatalogResponse)
def equip_or_unequip_accessory(
    payload: EquipAccessoryRequest,
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
) -> StudentShopCatalogResponse:
    student_id, class_level, _ = _student_ctx(student)
    ensure_dino_accessories_seeded(db)
    code = payload.item_code.strip().upper()
    acc = db.execute(select(DinoAccessory).where(DinoAccessory.code == code)).scalar_one_or_none()
    if acc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Accessory not found.")

    owned = db.execute(
        select(StudentShopItem).where(
            StudentShopItem.student_id == student_id,
            StudentShopItem.item_code == code,
        )
    ).scalar_one_or_none()
    if owned is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Purchase {acc.title} with Dino Coins before equipping.",
        )

    if payload.equip:
        conflict_cats = _slot_categories_for(acc.category)
        other_same = db.execute(
            select(StudentShopItem).where(
                StudentShopItem.student_id == student_id,
                StudentShopItem.category.in_(conflict_cats),
                StudentShopItem.item_code != code,
                StudentShopItem.is_equipped.is_(True),
            )
        ).scalars().all()
        for it in other_same:
            it.is_equipped = False
    owned.category = acc.category
    owned.is_equipped = payload.equip
    db.commit()

    progress, _, _ = sync_student_rewards_and_progress(db, student_id, class_level)
    _, acc_items = _build_shop_catalog(db, student_id)
    equipped = [a for a in acc_items if a.is_equipped]
    return StudentShopCatalogResponse(
        coins_balance=progress.coins_balance,
        equipped_codes=[a.code for a in equipped],
        equipped_accessories=equipped,
        items=acc_items,
    )


@router.post("/shop/save-look", response_model=StudentShopCatalogResponse)
def save_dino_look(
    payload: SaveLookRequest,
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
) -> StudentShopCatalogResponse:
    student_id, class_level, _ = _student_ctx(student)
    accessories = ensure_dino_accessories_seeded(db)
    acc_by_code = {a.code: a for a in accessories}

    owned_rows = db.execute(
        select(StudentShopItem).where(StudentShopItem.student_id == student_id)
    ).scalars().all()
    owned_by_code = {r.item_code: r for r in owned_rows}

    requested = [c.strip().upper() for c in payload.equipped_codes if c.strip()]
    for code in requested:
        if code not in owned_by_code:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Purchase {code} before saving it to your Dino's look.",
            )

    # Resolve compatible clothing slots so the final saved look has at most one item per slot
    slot_winner: dict[str, str] = {}
    for code in requested:
        acc = acc_by_code.get(code)
        cat = acc.category if acc else owned_by_code[code].category
        slot = _SLOT_BY_CATEGORY.get(cat, cat)
        slot_winner[slot] = code

    keep_equipped = set(slot_winner.values())
    for code, row in owned_by_code.items():
        acc = acc_by_code.get(code)
        if acc is not None:
            row.category = acc.category
        row.is_equipped = code in keep_equipped
    db.commit()

    progress, _, _ = sync_student_rewards_and_progress(db, student_id, class_level)
    _, acc_items = _build_shop_catalog(db, student_id)
    equipped = [a for a in acc_items if a.is_equipped]
    return StudentShopCatalogResponse(
        coins_balance=progress.coins_balance,
        equipped_codes=[a.code for a in equipped],
        equipped_accessories=equipped,
        items=acc_items,
    )


@router.post("/shop/reset-look", response_model=StudentShopCatalogResponse)
def reset_dino_look(
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
) -> StudentShopCatalogResponse:
    student_id, class_level, _ = _student_ctx(student)
    owned_rows = db.execute(
        select(StudentShopItem).where(
            StudentShopItem.student_id == student_id,
            StudentShopItem.is_equipped.is_(True),
        )
    ).scalars().all()
    for row in owned_rows:
        row.is_equipped = False
    db.commit()

    progress, _, _ = sync_student_rewards_and_progress(db, student_id, class_level)
    _, acc_items = _build_shop_catalog(db, student_id)
    return StudentShopCatalogResponse(
        coins_balance=progress.coins_balance,
        equipped_codes=[],
        equipped_accessories=[],
        items=acc_items,
    )


@router.post("/{game_type}/submit", response_model=GameSubmitResponse)
def submit_game_round(
    game_type: GameType,
    payload: GameSubmitRequest,
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
) -> GameSubmitResponse:
    student_id, class_level, _ = _student_ctx(student)

    challenge = CHALLENGES_BY_ID.get(payload.challenge_id)
    if not challenge or challenge.game_type != game_type:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Requested game challenge was not found.",
        )

    score_percent, correct_count, total_count, stars, points_earned, item_results = (
        grade_game_submission(challenge, payload.answers)
    )

    attempt = GameAttempt(
        student_id=student_id,
        class_level=class_level,
        game_type=game_type,
        challenge_id=challenge.id,
        challenge_title=challenge.title,
        score_percent=score_percent,
        correct_count=correct_count,
        total_count=total_count,
        points_earned=points_earned,
        stars_earned=stars,
        details={
            "results": [r.model_dump() for r in item_results],
        },
    )
    db.add(attempt)
    db.flush()

    progress, _, newly_unlocked = sync_student_rewards_and_progress(
        db, student_id, class_level
    )
    db.commit()
    db.refresh(attempt)

    if score_percent == 100:
        feedback_msg = f"Roar-some! Perfect {correct_count}/{total_count} score! You earned +{points_earned} XP and {stars} Dino Stars!"
    elif score_percent >= 70:
        feedback_msg = f"Great job! You got {correct_count}/{total_count} right (+{points_earned} XP, {stars} Dino Stars)."
    else:
        feedback_msg = f"Good try! You scored {correct_count}/{total_count} (+{points_earned} XP). Review Dino's tips and try again!"

    return GameSubmitResponse(
        attempt=RecentGameAttemptOut(
            id=attempt.id,
            game_type=attempt.game_type,
            challenge_title=attempt.challenge_title,
            score_percent=attempt.score_percent,
            correct_count=attempt.correct_count,
            total_count=attempt.total_count,
            points_earned=attempt.points_earned,
            stars_earned=attempt.stars_earned,
            created_at=attempt.created_at,
        ),
        feedback_message=feedback_msg,
        item_results=item_results,
        newly_unlocked_badges=newly_unlocked,
        progress=progress,
    )
