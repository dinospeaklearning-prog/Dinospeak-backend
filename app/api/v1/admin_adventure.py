from pathlib import Path
from typing import Any
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import require_admin
from app.db.session import get_db
from app.models.adventure import AdventureRound, StudentAdventureRoundRecord
from app.schemas.adventure import (
    AdminAdventurePublishRequest,
    AdminAdventureRoundCreateRequest,
    AdminAdventureRoundOut,
    AdminAdventureRoundUpdateRequest,
)
from app.services.adventure_content import world_for_round
from app.services.adventure_service import (
    admin_round_to_out,
    ensure_adventure_world_seeded,
    invalidate_adventure_rounds_cache,
)

router = APIRouter(prefix="/admin/adventure", tags=["admin-adventure"])

ALLOWED_MEDIA_EXTS = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".mp3": "audio/mpeg",
    ".wav": "audio/wav",
    ".ogg": "audio/ogg",
    ".m4a": "audio/mp4",
}
MAX_MEDIA_BYTES = 5 * 1024 * 1024


def _serialize_variants(raw_variants: dict[str, list[Any]]) -> dict[str, list[dict[str, Any]]]:
    cleaned: dict[str, list[dict[str, Any]]] = {"1-4": [], "5-8": [], "9-12": []}
    for band in ("1-4", "5-8", "9-12"):
        items = raw_variants.get(band) or []
        cleaned[band] = [
            item.model_dump() if hasattr(item, "model_dump") else dict(item)
            for item in items
        ]
    return cleaned


def _has_any_questions(class_variants: dict[str, Any]) -> bool:
    return any(bool(class_variants.get(band)) for band in ("1-4", "5-8", "9-12"))


@router.get("/rounds", response_model=list[AdminAdventureRoundOut])
def list_admin_adventure_rounds(
    world_number: int | None = Query(default=None, ge=1, le=50),
    status_filter: str = Query(default="all", pattern="^(all|published|draft)$"),
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> list[AdminAdventureRoundOut]:
    ensure_adventure_world_seeded(db)

    stmt = select(AdventureRound).order_by(AdventureRound.round_number.asc())
    if world_number is not None:
        stmt = stmt.where(AdventureRound.world_number == world_number)
    if status_filter == "published":
        stmt = stmt.where(AdventureRound.is_published.is_(True))
    elif status_filter == "draft":
        stmt = stmt.where(AdventureRound.is_published.is_(False))
    rounds = db.execute(stmt).scalars().all()

    stat_rows = db.execute(
        select(
            StudentAdventureRoundRecord.round_number,
            func.count(StudentAdventureRoundRecord.id).filter(
                StudentAdventureRoundRecord.status == "completed"
            ),
            func.coalesce(func.sum(StudentAdventureRoundRecord.attempts_count), 0),
            func.coalesce(func.avg(StudentAdventureRoundRecord.best_score_percent), 0),
        ).group_by(StudentAdventureRoundRecord.round_number)
    ).all()
    stats_map = {
        int(rn): (int(comp), int(att), round(float(avg)))
        for rn, comp, att, avg in stat_rows
    }

    return [
        admin_round_to_out(r, *stats_map.get(r.round_number, (0, 0, 0)))
        for r in rounds
    ]


@router.post("/rounds", response_model=AdminAdventureRoundOut, status_code=status.HTTP_201_CREATED)
def create_admin_adventure_round(
    payload: AdminAdventureRoundCreateRequest,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> AdminAdventureRoundOut:
    ensure_adventure_world_seeded(db)
    existing = db.execute(
        select(AdventureRound).where(AdventureRound.round_number == payload.round_number)
    ).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Round {payload.round_number} already exists. Use PATCH to update it.",
        )

    variants = _serialize_variants(payload.class_variants)
    if payload.is_published and not _has_any_questions(variants):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Add at least one activity question before publishing this round.",
        )

    w = world_for_round(payload.round_number)
    rnd = AdventureRound(
        round_number=payload.round_number,
        world_number=payload.world_number or w["world_number"],
        world_name=payload.world_name or w["world_name"],
        world_theme=payload.world_theme or w["world_theme"],
        title=" ".join(payload.title.strip().split()),
        description=payload.description.strip(),
        activity_type=payload.activity_type.strip(),
        min_pass_score=payload.min_pass_score,
        xp_reward=payload.xp_reward,
        points_reward=payload.points_reward,
        difficulty_mode=payload.difficulty_mode,
        is_published=payload.is_published,
        media_url=payload.media_url,
        audio_url=payload.audio_url,
        class_variants=variants,
    )
    db.add(rnd)
    db.commit()
    invalidate_adventure_rounds_cache()
    db.refresh(rnd)
    return admin_round_to_out(rnd)


@router.patch("/rounds/{round_number}", response_model=AdminAdventureRoundOut)
def update_admin_adventure_round(
    round_number: int,
    payload: AdminAdventureRoundUpdateRequest,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> AdminAdventureRoundOut:
    ensure_adventure_world_seeded(db)
    rnd = db.execute(
        select(AdventureRound).where(AdventureRound.round_number == round_number)
    ).scalar_one_or_none()
    if rnd is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Adventure Round {round_number} not found.",
        )

    if payload.title is not None:
        rnd.title = " ".join(payload.title.strip().split())
    if payload.description is not None:
        rnd.description = payload.description.strip()
    if payload.activity_type is not None:
        rnd.activity_type = payload.activity_type.strip()
    if payload.min_pass_score is not None:
        rnd.min_pass_score = payload.min_pass_score
    if payload.xp_reward is not None:
        rnd.xp_reward = payload.xp_reward
    if payload.points_reward is not None:
        rnd.points_reward = payload.points_reward
    if payload.difficulty_mode is not None:
        rnd.difficulty_mode = payload.difficulty_mode
    if payload.media_url is not None:
        rnd.media_url = payload.media_url or None
    if payload.audio_url is not None:
        rnd.audio_url = payload.audio_url or None
    if payload.class_variants is not None:
        rnd.class_variants = _serialize_variants(payload.class_variants)

    db.commit()
    invalidate_adventure_rounds_cache()
    db.refresh(rnd)
    return admin_round_to_out(rnd)


@router.post("/rounds/{round_number}/publish", response_model=AdminAdventureRoundOut)
def publish_admin_adventure_round(
    round_number: int,
    payload: AdminAdventurePublishRequest,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> AdminAdventureRoundOut:
    ensure_adventure_world_seeded(db)
    rnd = db.execute(
        select(AdventureRound).where(AdventureRound.round_number == round_number)
    ).scalar_one_or_none()
    if rnd is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Adventure Round {round_number} not found.",
        )

    if not payload.publish and round_number <= 20:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Mandatory Adventure Round {round_number} (Rounds 1–20) cannot be unpublished.",
        )

    if payload.publish and not _has_any_questions(rnd.class_variants or {}):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot publish Round {round_number} without at least one question.",
        )

    rnd.is_published = payload.publish
    db.commit()
    invalidate_adventure_rounds_cache()
    db.refresh(rnd)
    return admin_round_to_out(rnd)


@router.post("/rounds/{round_number}/upload-media", response_model=AdminAdventureRoundOut)
async def upload_adventure_round_media(
    round_number: int,
    media_kind: str = Form("image"),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    _: dict[str, Any] = Depends(require_admin),
) -> AdminAdventureRoundOut:
    ensure_adventure_world_seeded(db)
    rnd = db.execute(
        select(AdventureRound).where(AdventureRound.round_number == round_number)
    ).scalar_one_or_none()
    if rnd is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Adventure Round {round_number} not found.",
        )

    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED_MEDIA_EXTS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported media format. Upload PNG, JPG, WEBP, MP3, WAV, OGG, or M4A.",
        )

    raw = await file.read()
    if not raw or len(raw) > MAX_MEDIA_BYTES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded media must be between 1 byte and 5 MB.",
        )

    media_dir = Path(settings.UPLOAD_DIR).parent / "adventure_media"
    media_dir.mkdir(parents=True, exist_ok=True)
    stored_name = f"round_{round_number}_{uuid4().hex[:10]}{ext}"
    (media_dir / stored_name).write_bytes(raw)

    rel_url = f"/api/v1/student/adventure/media/{stored_name}"
    if media_kind == "audio" or ext in (".mp3", ".wav", ".ogg", ".m4a"):
        rnd.audio_url = rel_url
    else:
        rnd.media_url = rel_url

    db.commit()
    db.refresh(rnd)
    return admin_round_to_out(rnd)


@router.get("/media/{filename}")
def get_admin_adventure_media(
    filename: str,
    settings: Settings = Depends(get_settings),
    _: dict[str, Any] = Depends(require_admin),
) -> Response:
    safe_name = Path(filename).name
    if safe_name != filename or ".." in filename:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid filename.")
    target = Path(settings.UPLOAD_DIR).parent / "adventure_media" / safe_name
    if not target.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Media file not found.")
    return Response(
        content=target.read_bytes(),
        media_type=ALLOWED_MEDIA_EXTS.get(target.suffix.lower(), "application/octet-stream"),
    )
