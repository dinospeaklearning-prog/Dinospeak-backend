from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import require_admin
from app.db.session import get_db
from app.models.adventure import AdventureRound, StudentAdventureRoundRecord
from app.models.module_rounds import ModuleRound, StudentModuleRoundRecord
from app.schemas.module_rounds import (
    AdminBulkPublishRoundsRequest,
    AdminModuleRoundCreateRequest,
    AdminModuleRoundOut,
    AdminModuleRoundUpdateRequest,
    ModuleSummaryOut,
)
from app.schemas.study import PublishToggleRequest
from app.services.adventure_service import ensure_adventure_world_seeded
from app.services.module_rounds_catalog import MODULE_DEFINITIONS, MODULE_META_BY_KEY
from app.services.module_rounds_service import ensure_module_rounds_seeded

router = APIRouter(prefix="/admin/rounds", tags=["admin-rounds"])


def _round_to_out(
    rnd: ModuleRound,
    comp_cnt: int = 0,
    att_cnt: int = 0,
    avg_score: int = 0,
) -> AdminModuleRoundOut:
    return AdminModuleRoundOut(
        id=rnd.id,
        module_key=rnd.module_key,
        class_scope=rnd.class_scope,
        round_number=rnd.round_number,
        title=rnd.title,
        description=rnd.description,
        difficulty=rnd.difficulty,
        min_pass_score=rnd.min_pass_score,
        xp_reward=rnd.xp_reward,
        coins_reward=rnd.coins_reward,
        is_published=rnd.is_published,
        is_mandatory=rnd.round_number <= 20,
        audio_text=rnd.audio_text,
        audio_url=rnd.audio_url,
        explanation=rnd.explanation,
        class_variants=dict(rnd.class_variants or {}),
        completed_students_count=comp_cnt,
        total_attempts_count=att_cnt,
        average_score_percent=avg_score,
    )


@router.get("/modules", response_model=list[ModuleSummaryOut])
def list_admin_round_modules(
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> list[ModuleSummaryOut]:
    ensure_module_rounds_seeded(db)
    ensure_adventure_world_seeded(db)

    rows = db.execute(
        select(
            ModuleRound.module_key,
            func.count(ModuleRound.id).filter(ModuleRound.is_published.is_(True)),
            func.count(ModuleRound.id).filter(ModuleRound.is_published.is_(False)),
        ).group_by(ModuleRound.module_key)
    ).all()
    counts = {str(mk): (int(pub), int(unpub)) for mk, pub, unpub in rows}

    comp_rows = db.execute(
        select(
            StudentModuleRoundRecord.module_key,
            func.count(StudentModuleRoundRecord.id).filter(StudentModuleRoundRecord.status == "completed"),
        ).group_by(StudentModuleRoundRecord.module_key)
    ).all()
    comps = {str(mk): int(cnt) for mk, cnt in comp_rows}

    out: list[ModuleSummaryOut] = []
    for meta in MODULE_DEFINITIONS:
        mk = meta["module_key"]
        pub, unpub = counts.get(mk, (20, 0))
        comp_cnt = comps.get(mk, 0)
        out.append(
            ModuleSummaryOut(
                module_key=mk,
                title=meta["title"],
                tamil_title=meta["tamil_title"],
                description=meta["description"],
                emoji=meta["emoji"],
                color_hex=meta["color_hex"],
                mandatory_rounds=20,
                published_rounds=pub,
                unpublished_additional_rounds=unpub,
                completed_rounds=comp_cnt,
                current_round_number=1,
                progress_percent=100 if pub >= 20 else int((pub / 20) * 100),
            )
        )

    adv_pub = int(db.execute(select(func.count(AdventureRound.id)).where(AdventureRound.is_published.is_(True))).scalar_one())
    adv_unpub = int(db.execute(select(func.count(AdventureRound.id)).where(AdventureRound.is_published.is_(False))).scalar_one())
    adv_comp = int(db.execute(select(func.count(StudentAdventureRoundRecord.id)).where(StudentAdventureRoundRecord.status == "completed")).scalar_one())
    out.append(
        ModuleSummaryOut(
            module_key="adventure_world",
            title="Dino Adventure World",
            tamil_title="டைனோ சாகச உலகம்",
            description="100+ round jungle adventure map managed via Adventure World tab.",
            emoji="🗺️",
            color_hex="#16A34A",
            mandatory_rounds=20,
            published_rounds=adv_pub,
            unpublished_additional_rounds=adv_unpub,
            completed_rounds=adv_comp,
            current_round_number=1,
            progress_percent=100,
        )
    )
    return out


@router.get("", response_model=list[AdminModuleRoundOut])
def list_admin_rounds(
    module_key: str | None = Query(default=None),
    class_scope: int | None = Query(default=None, ge=0, le=12),
    status_filter: str = Query(default="all", pattern="^(all|published|draft)$"),
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> list[AdminModuleRoundOut]:
    ensure_module_rounds_seeded(db)
    stmt = select(ModuleRound)
    if module_key:
        if module_key not in MODULE_META_BY_KEY:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Unknown module '{module_key}'.")
        stmt = stmt.where(ModuleRound.module_key == module_key)
    if class_scope is not None:
        if class_scope > 0:
            stmt = stmt.where(ModuleRound.class_scope.in_([0, class_scope]))
        else:
            stmt = stmt.where(ModuleRound.class_scope == 0)
    if status_filter == "published":
        stmt = stmt.where(ModuleRound.is_published.is_(True))
    elif status_filter == "draft":
        stmt = stmt.where(ModuleRound.is_published.is_(False))

    rows = db.execute(
        stmt.order_by(ModuleRound.module_key.asc(), ModuleRound.round_number.asc(), ModuleRound.class_scope.asc())
    ).scalars().all()

    stats_rows = db.execute(
        select(
            StudentModuleRoundRecord.module_key,
            StudentModuleRoundRecord.class_scope,
            StudentModuleRoundRecord.round_number,
            func.count(StudentModuleRoundRecord.id).filter(StudentModuleRoundRecord.status == "completed"),
            func.coalesce(func.sum(StudentModuleRoundRecord.attempts_count), 0),
            func.coalesce(func.avg(StudentModuleRoundRecord.best_score_percent), 0),
        ).group_by(
            StudentModuleRoundRecord.module_key,
            StudentModuleRoundRecord.class_scope,
            StudentModuleRoundRecord.round_number,
        )
    ).all()
    stats_map = {
        (str(mk), int(cs), int(rn)): (int(comp), int(att), round(float(avg)))
        for mk, cs, rn, comp, att, avg in stats_rows
    }

    return [
        _round_to_out(r, *stats_map.get((r.module_key, r.class_scope, r.round_number), (0, 0, 0)))
        for r in rows
    ]


@router.post("", response_model=AdminModuleRoundOut, status_code=status.HTTP_201_CREATED)
def create_admin_round(
    payload: AdminModuleRoundCreateRequest,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> AdminModuleRoundOut:
    ensure_module_rounds_seeded(db)
    max_num = int(
        db.execute(
            select(func.coalesce(func.max(ModuleRound.round_number), 20)).where(
                ModuleRound.module_key == payload.module_key,
                ModuleRound.class_scope == payload.class_scope,
            )
        ).scalar_one()
    )
    target_num = payload.round_number if payload.round_number is not None else max(21, max_num + 1)
    # Rounds 21+ strictly remain unpublished on creation unless published explicitly via publish endpoint
    initial_published = False if target_num >= 21 else bool(payload.is_published)

    rnd = ModuleRound(
        module_key=payload.module_key,
        class_scope=payload.class_scope,
        round_number=target_num,
        title=" ".join(payload.title.strip().split()),
        description=payload.description.strip(),
        difficulty=payload.difficulty.strip().lower(),
        min_pass_score=payload.min_pass_score,
        xp_reward=payload.xp_reward,
        coins_reward=payload.coins_reward,
        is_published=initial_published,
        audio_text=payload.audio_text.strip(),
        audio_url=payload.audio_url.strip() if payload.audio_url else None,
        explanation=payload.explanation.strip(),
        class_variants=dict(payload.class_variants or {}),
    )
    db.add(rnd)
    try:
        db.commit()
        db.refresh(rnd)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Round {target_num} already exists for {payload.module_key} (class scope {payload.class_scope}).",
        ) from exc
    return _round_to_out(rnd)


@router.patch("/{round_id}", response_model=AdminModuleRoundOut)
def update_admin_round(
    round_id: int,
    payload: AdminModuleRoundUpdateRequest,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> AdminModuleRoundOut:
    rnd = db.get(ModuleRound, round_id)
    if rnd is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Learning round not found.")
    if payload.title is not None:
        rnd.title = " ".join(payload.title.strip().split())
    if payload.description is not None:
        rnd.description = payload.description.strip()
    if payload.difficulty is not None:
        rnd.difficulty = payload.difficulty.strip().lower()
    if payload.min_pass_score is not None:
        rnd.min_pass_score = payload.min_pass_score
    if payload.xp_reward is not None:
        rnd.xp_reward = payload.xp_reward
    if payload.coins_reward is not None:
        rnd.coins_reward = payload.coins_reward
    if payload.audio_text is not None:
        rnd.audio_text = payload.audio_text.strip()
    if payload.audio_url is not None:
        rnd.audio_url = payload.audio_url.strip() or None
    if payload.explanation is not None:
        rnd.explanation = payload.explanation.strip()
    if payload.class_variants is not None:
        rnd.class_variants = dict(payload.class_variants)
    db.commit()
    db.refresh(rnd)
    return _round_to_out(rnd)


@router.post("/{round_id}/publish", response_model=AdminModuleRoundOut)
def publish_admin_round(
    round_id: int,
    payload: PublishToggleRequest,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> AdminModuleRoundOut:
    rnd = db.get(ModuleRound, round_id)
    if rnd is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Learning round not found.")
    if not payload.publish and rnd.round_number <= 20:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Mandatory Round {rnd.round_number} (Rounds 1–20) cannot be unpublished.",
        )
    rnd.is_published = payload.publish
    db.commit()
    db.refresh(rnd)
    return _round_to_out(rnd)


@router.post("/bulk-publish", response_model=list[AdminModuleRoundOut])
def bulk_publish_admin_rounds(
    payload: AdminBulkPublishRoundsRequest,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> list[AdminModuleRoundOut]:
    ensure_module_rounds_seeded(db)
    if not payload.publish and any(rn <= 20 for rn in payload.round_numbers):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Mandatory Rounds 1–20 cannot be unpublished.",
        )
    rows = list(
        db.execute(
            select(ModuleRound)
            .where(
                ModuleRound.module_key == payload.module_key,
                ModuleRound.class_scope == payload.class_scope,
                ModuleRound.round_number.in_(payload.round_numbers),
            )
            .order_by(ModuleRound.round_number.asc())
        ).scalars().all()
    )
    if not rows:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No matching rounds found.")
    for r in rows:
        r.is_published = payload.publish
    db.commit()
    for r in rows:
        db.refresh(r)
    return [_round_to_out(r) for r in rows]


@router.delete("/{round_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_admin_round(
    round_id: int,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> None:
    rnd = db.get(ModuleRound, round_id)
    if rnd is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Learning round not found.")
    if rnd.round_number <= 20:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Mandatory Round {rnd.round_number} (Rounds 1–20) is protected and cannot be deleted.",
        )
    db.delete(rnd)
    db.commit()
