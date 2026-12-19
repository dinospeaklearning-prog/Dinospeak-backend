"""Admin Portal API endpoints for Dino Fun Zone content management & media uploads."""

from pathlib import Path
import mimetypes
from typing import Any
import uuid

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_runtime_storage_root
from app.core.security import require_admin
from app.db.session import get_db
from app.models.fun_zone import (
    FunDrawingTemplate,
    FunMediaBlob,
    FunRhyme,
    FunStory,
    FunStoryPage,
    FunStoryQuizQuestion,
    FunTracingItem,
)
from app.schemas.fun_zone import (
    AdminRhymeUpsertRequest,
    AdminStoryUpsertRequest,
    AdminTemplateUpsertRequest,
    AdminTracingUpsertRequest,
    DrawingTemplateOut,
    RhymeOut,
    StoryDetailResponse,
    StoryPageOut,
    StoryQuizQuestionOut,
    StorySummaryOut,
    TracingItemOut,
)
from app.services.fun_zone_seed import ensure_fun_zone_seeded

router = APIRouter(prefix="/admin/fun-zone", tags=["admin-fun-zone"])

FUN_UPLOADS_DIR = (get_runtime_storage_root() / "storage" / "fun_zone" / "uploads").resolve()
_ALLOWED_IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".svg"}
_ALLOWED_AUDIO_EXT = {".mp3", ".wav", ".ogg", ".m4a"}
_ALLOWED_VIDEO_EXT = {".mp4", ".webm"}


@router.post("/upload-media")
async def admin_upload_fun_media(
    file: UploadFile = File(...),
    media_type: str = "image",
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> dict[str, str]:
    raw_name = Path(file.filename or "asset").name
    ext = Path(raw_name).suffix.lower()
    if media_type == "audio":
        allowed, max_bytes = _ALLOWED_AUDIO_EXT, 15 * 1024 * 1024
    elif media_type == "video":
        allowed, max_bytes = _ALLOWED_VIDEO_EXT, 120 * 1024 * 1024
    else:
        allowed, max_bytes = _ALLOWED_IMAGE_EXT, 5 * 1024 * 1024

    if ext not in allowed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file type '{ext}'. Allowed: {', '.join(sorted(allowed))}",
        )
    content = await file.read()
    if not content or len(content) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File must be non-empty and under {max_bytes // (1024 * 1024)} MB.",
        )
    FUN_UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    saved_name = f"fz_{media_type}_{uuid.uuid4().hex[:12]}{ext}"
    (FUN_UPLOADS_DIR / saved_name).write_bytes(content)

    guessed_mime, _ = mimetypes.guess_type(saved_name)
    content_type = file.content_type or guessed_mime or "application/octet-stream"
    db.add(
        FunMediaBlob(
            filename=saved_name,
            media_type=media_type,
            content_type=content_type,
            file_size=len(content),
            file_bytes=content,
        )
    )
    db.commit()
    return {"url": f"/student/fun-zone/media/uploads/{saved_name}"}


# ── Drawing Templates & Lessons ──────────────────────────────────────────────


@router.get("/templates", response_model=list[DrawingTemplateOut])
def admin_list_templates(
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> list[DrawingTemplateOut]:
    ensure_fun_zone_seeded(db)
    rows = db.execute(
        select(FunDrawingTemplate).order_by(FunDrawingTemplate.sort_order.asc(), FunDrawingTemplate.id.asc())
    ).scalars().all()
    return [
        DrawingTemplateOut(
            id=r.id,
            code=r.code,
            mode=r.mode,
            category=r.category,
            title=r.title,
            tamil_title=r.tamil_title,
            description=r.description,
            svg_paths_json=dict(r.svg_paths_json or {}),
            image_url=r.image_url,
            language=r.language,
            class_min=r.class_min,
            class_max=r.class_max,
            is_published=r.is_published,
        )
        for r in rows
    ]


@router.post("/templates", response_model=DrawingTemplateOut, status_code=status.HTTP_201_CREATED)
def admin_create_template(
    payload: AdminTemplateUpsertRequest,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> DrawingTemplateOut:
    code = (payload.code or f"tpl_{uuid.uuid4().hex[:10]}").strip()
    row = FunDrawingTemplate(
        code=code,
        mode=payload.mode,
        category=payload.category.strip().lower(),
        title=payload.title.strip(),
        tamil_title=payload.tamil_title.strip(),
        description=payload.description.strip(),
        svg_paths_json=dict(payload.svg_paths_json or {}),
        image_url=payload.image_url,
        language=payload.language,
        class_min=payload.class_min,
        class_max=max(payload.class_min, payload.class_max),
        is_published=payload.is_published,
    )
    db.add(row)
    try:
        db.commit()
        db.refresh(row)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Template code already exists.") from exc
    return DrawingTemplateOut(
        id=row.id,
        code=row.code,
        mode=row.mode,
        category=row.category,
        title=row.title,
        tamil_title=row.tamil_title,
        description=row.description,
        svg_paths_json=dict(row.svg_paths_json or {}),
        image_url=row.image_url,
        language=row.language,
        class_min=row.class_min,
        class_max=row.class_max,
        is_published=row.is_published,
    )


@router.patch("/templates/{template_id}", response_model=DrawingTemplateOut)
def admin_update_template(
    template_id: int,
    payload: dict[str, Any],
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> DrawingTemplateOut:
    row = db.get(FunDrawingTemplate, template_id)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Template not found.")
    for field in ("title", "tamil_title", "description", "category", "mode", "language", "image_url"):
        if field in payload and payload[field] is not None:
            setattr(row, field, str(payload[field]).strip())
    if "class_min" in payload and payload["class_min"] is not None:
        row.class_min = max(1, min(12, int(payload["class_min"])))
    if "class_max" in payload and payload["class_max"] is not None:
        row.class_max = max(row.class_min, min(12, int(payload["class_max"])))
    if "is_published" in payload and payload["is_published"] is not None:
        row.is_published = bool(payload["is_published"])
    if "svg_paths_json" in payload and isinstance(payload["svg_paths_json"], dict):
        row.svg_paths_json = payload["svg_paths_json"]
    db.commit()
    db.refresh(row)
    return DrawingTemplateOut(
        id=row.id,
        code=row.code,
        mode=row.mode,
        category=row.category,
        title=row.title,
        tamil_title=row.tamil_title,
        description=row.description,
        svg_paths_json=dict(row.svg_paths_json or {}),
        image_url=row.image_url,
        language=row.language,
        class_min=row.class_min,
        class_max=row.class_max,
        is_published=row.is_published,
    )


@router.delete("/templates/{template_id}", status_code=status.HTTP_204_NO_CONTENT)
def admin_delete_template(
    template_id: int,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> Response:
    row = db.get(FunDrawingTemplate, template_id)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Template not found.")
    db.delete(row)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ── Tracing Items ────────────────────────────────────────────────────────────


@router.get("/tracing", response_model=list[TracingItemOut])
def admin_list_tracing(
    category: str | None = None,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> list[TracingItemOut]:
    ensure_fun_zone_seeded(db)
    q = select(FunTracingItem)
    if category and category != "all":
        q = q.where(FunTracingItem.category == category)
    rows = db.execute(q.order_by(FunTracingItem.sort_order.asc(), FunTracingItem.id.asc())).scalars().all()
    return [
        TracingItemOut(
            id=r.id,
            code=r.code,
            category=r.category,
            label=r.label,
            word_hint=r.word_hint,
            tamil_hint=r.tamil_hint,
            illustration_key=r.illustration_key,
            stroke_guides_json=dict(r.stroke_guides_json or {}),
            difficulty=r.difficulty,
            language=r.language,
            class_min=r.class_min,
            class_max=r.class_max,
            is_published=r.is_published,
        )
        for r in rows
    ]


@router.post("/tracing", response_model=TracingItemOut, status_code=status.HTTP_201_CREATED)
def admin_create_tracing(
    payload: AdminTracingUpsertRequest,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> TracingItemOut:
    code = (payload.code or f"trace_{uuid.uuid4().hex[:10]}").strip()
    row = FunTracingItem(
        code=code,
        category=payload.category.strip().lower(),
        label=payload.label.strip(),
        word_hint=payload.word_hint.strip(),
        tamil_hint=payload.tamil_hint.strip(),
        illustration_key=payload.illustration_key.strip() or "star",
        stroke_guides_json=dict(payload.stroke_guides_json or {"strokes": [], "display_char": payload.label.strip()}),
        difficulty=payload.difficulty,
        language=payload.language,
        class_min=payload.class_min,
        class_max=max(payload.class_min, payload.class_max),
        is_published=payload.is_published,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return TracingItemOut(
        id=row.id,
        code=row.code,
        category=row.category,
        label=row.label,
        word_hint=row.word_hint,
        tamil_hint=row.tamil_hint,
        illustration_key=row.illustration_key,
        stroke_guides_json=dict(row.stroke_guides_json or {}),
        difficulty=row.difficulty,
        language=row.language,
        class_min=row.class_min,
        class_max=row.class_max,
        is_published=row.is_published,
    )


@router.patch("/tracing/{item_id}", response_model=TracingItemOut)
def admin_update_tracing(
    item_id: int,
    payload: dict[str, Any],
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> TracingItemOut:
    row = db.get(FunTracingItem, item_id)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tracing item not found.")
    for field in ("label", "word_hint", "tamil_hint", "category", "illustration_key", "language"):
        if field in payload and payload[field] is not None:
            setattr(row, field, str(payload[field]).strip())
    if "difficulty" in payload and payload["difficulty"] is not None:
        row.difficulty = max(1, min(3, int(payload["difficulty"])))
    if "class_min" in payload and payload["class_min"] is not None:
        row.class_min = max(1, min(12, int(payload["class_min"])))
    if "class_max" in payload and payload["class_max"] is not None:
        row.class_max = max(row.class_min, min(12, int(payload["class_max"])))
    if "is_published" in payload and payload["is_published"] is not None:
        row.is_published = bool(payload["is_published"])
    db.commit()
    db.refresh(row)
    return TracingItemOut(
        id=row.id,
        code=row.code,
        category=row.category,
        label=row.label,
        word_hint=row.word_hint,
        tamil_hint=row.tamil_hint,
        illustration_key=row.illustration_key,
        stroke_guides_json=dict(row.stroke_guides_json or {}),
        difficulty=row.difficulty,
        language=row.language,
        class_min=row.class_min,
        class_max=row.class_max,
        is_published=row.is_published,
    )


# ── Stories & Quizzes ────────────────────────────────────────────────────────


@router.get("/stories", response_model=list[StorySummaryOut])
def admin_list_stories(
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> list[StorySummaryOut]:
    ensure_fun_zone_seeded(db)
    rows = db.execute(select(FunStory).order_by(FunStory.sort_order.asc(), FunStory.id.asc())).scalars().all()
    pages_cnt = {
        r.id: db.query(FunStoryPage).filter(FunStoryPage.story_id == r.id).count()
        for r in rows
    }
    return [
        StorySummaryOut(
            id=r.id,
            code=r.code,
            category=r.category,
            title_en=r.title_en,
            title_ta=r.title_ta,
            cover_key=r.cover_key,
            cover_image_url=r.cover_image_url,
            video_url=r.video_url,
            subtitles_vtt=r.subtitles_vtt,
            moral_en=r.moral_en,
            moral_ta=r.moral_ta,
            language_mode=r.language_mode,
            class_min=r.class_min,
            class_max=r.class_max,
            is_published=r.is_published,
            page_count=pages_cnt.get(r.id, 0),
        )
        for r in rows
    ]


@router.get("/stories/{story_id}", response_model=StoryDetailResponse)
def admin_get_story(
    story_id: int,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> StoryDetailResponse:
    st = db.get(FunStory, story_id)
    if st is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Story not found.")
    pages = db.execute(
        select(FunStoryPage).where(FunStoryPage.story_id == story_id).order_by(FunStoryPage.page_number.asc())
    ).scalars().all()
    quizzes = db.execute(
        select(FunStoryQuizQuestion)
        .where(FunStoryQuizQuestion.story_id == story_id)
        .order_by(FunStoryQuizQuestion.question_order.asc())
    ).scalars().all()
    return StoryDetailResponse(
        story=StorySummaryOut(
            id=st.id,
            code=st.code,
            category=st.category,
            title_en=st.title_en,
            title_ta=st.title_ta,
            cover_key=st.cover_key,
            cover_image_url=st.cover_image_url,
            video_url=st.video_url,
            subtitles_vtt=st.subtitles_vtt,
            moral_en=st.moral_en,
            moral_ta=st.moral_ta,
            language_mode=st.language_mode,
            class_min=st.class_min,
            class_max=st.class_max,
            is_published=st.is_published,
            page_count=len(pages),
        ),
        pages=[
            StoryPageOut(
                id=p.id,
                page_number=p.page_number,
                text_en=p.text_en,
                text_ta=p.text_ta,
                illustration_key=p.illustration_key,
                illustration_image_url=p.illustration_image_url,
                audio_en_url=p.audio_en_url,
                audio_ta_url=p.audio_ta_url,
            )
            for p in pages
        ],
        quiz_questions=[
            StoryQuizQuestionOut(
                id=q.id,
                question_order=q.question_order,
                question_en=q.question_en,
                question_ta=q.question_ta,
                options_en_json=list(q.options_en_json or []),
                options_ta_json=list(q.options_ta_json or []),
                correct_index=q.correct_index,
                explanation_en=q.explanation_en,
                explanation_ta=q.explanation_ta,
            )
            for q in quizzes
        ],
    )


@router.post("/stories", response_model=StorySummaryOut, status_code=status.HTTP_201_CREATED)
def admin_create_story(
    payload: AdminStoryUpsertRequest,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> StorySummaryOut:
    code = (payload.code or f"story_{uuid.uuid4().hex[:10]}").strip()
    st = FunStory(
        code=code,
        category=payload.category.strip().lower(),
        title_en=payload.title_en.strip(),
        title_ta=payload.title_ta.strip(),
        cover_key=payload.cover_key.strip() or "kind_dino",
        cover_image_url=payload.cover_image_url,
        video_url=payload.video_url,
        subtitles_vtt=payload.subtitles_vtt,
        moral_en=payload.moral_en.strip(),
        moral_ta=payload.moral_ta.strip(),
        language_mode=payload.language_mode,
        class_min=payload.class_min,
        class_max=max(payload.class_min, payload.class_max),
        is_published=payload.is_published,
    )
    db.add(st)
    db.flush()
    for p in payload.pages:
        db.add(
            FunStoryPage(
                story_id=st.id,
                page_number=p.page_number,
                text_en=p.text_en.strip(),
                text_ta=p.text_ta.strip(),
                illustration_key=p.illustration_key,
                illustration_image_url=p.illustration_image_url,
                audio_en_url=p.audio_en_url,
                audio_ta_url=p.audio_ta_url,
            )
        )
    for q in payload.quiz_questions:
        db.add(
            FunStoryQuizQuestion(
                story_id=st.id,
                question_order=q.question_order,
                question_en=q.question_en.strip(),
                question_ta=q.question_ta.strip(),
                options_en_json=q.options_en_json,
                options_ta_json=q.options_ta_json,
                correct_index=q.correct_index,
                explanation_en=q.explanation_en,
                explanation_ta=q.explanation_ta,
            )
        )
    db.commit()
    db.refresh(st)
    return StorySummaryOut(
        id=st.id,
        code=st.code,
        category=st.category,
        title_en=st.title_en,
        title_ta=st.title_ta,
        cover_key=st.cover_key,
        cover_image_url=st.cover_image_url,
        video_url=st.video_url,
        subtitles_vtt=st.subtitles_vtt,
        moral_en=st.moral_en,
        moral_ta=st.moral_ta,
        language_mode=st.language_mode,
        class_min=st.class_min,
        class_max=st.class_max,
        is_published=st.is_published,
        page_count=len(payload.pages),
    )


@router.patch("/stories/{story_id}", response_model=StorySummaryOut)
def admin_update_story(
    story_id: int,
    payload: dict[str, Any],
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> StorySummaryOut:
    st = db.get(FunStory, story_id)
    if st is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Story not found.")
    for field in ("title_en", "title_ta", "category", "moral_en", "moral_ta", "cover_key", "cover_image_url", "video_url", "subtitles_vtt", "language_mode"):
        if field in payload and payload[field] is not None:
            setattr(st, field, str(payload[field]).strip())
    if "class_min" in payload and payload["class_min"] is not None:
        st.class_min = max(1, min(12, int(payload["class_min"])))
    if "class_max" in payload and payload["class_max"] is not None:
        st.class_max = max(st.class_min, min(12, int(payload["class_max"])))
    if "is_published" in payload and payload["is_published"] is not None:
        st.is_published = bool(payload["is_published"])
    db.commit()
    db.refresh(st)
    pc = db.query(FunStoryPage).filter(FunStoryPage.story_id == st.id).count()
    return StorySummaryOut(
        id=st.id,
        code=st.code,
        category=st.category,
        title_en=st.title_en,
        title_ta=st.title_ta,
        cover_key=st.cover_key,
        cover_image_url=st.cover_image_url,
        video_url=st.video_url,
        subtitles_vtt=st.subtitles_vtt,
        moral_en=st.moral_en,
        moral_ta=st.moral_ta,
        language_mode=st.language_mode,
        class_min=st.class_min,
        class_max=st.class_max,
        is_published=st.is_published,
        page_count=pc,
    )


# ── Rhymes ───────────────────────────────────────────────────────────────────


@router.get("/rhymes", response_model=list[RhymeOut])
def admin_list_rhymes(
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> list[RhymeOut]:
    ensure_fun_zone_seeded(db)
    rows = db.execute(select(FunRhyme).order_by(FunRhyme.sort_order.asc(), FunRhyme.id.asc())).scalars().all()
    return [
        RhymeOut(
            id=r.id,
            code=r.code,
            category=r.category,
            language=r.language,
            title=r.title,
            tamil_title=r.tamil_title,
            illustration_key=r.illustration_key,
            illustration_image_url=r.illustration_image_url,
            audio_url=r.audio_url,
            video_url=r.video_url,
            has_vocal_track=r.has_vocal_track,
            duration_seconds=r.duration_seconds,
            lyrics_timed_json=list(r.lyrics_timed_json or []),
            class_min=r.class_min,
            class_max=r.class_max,
            is_published=r.is_published,
        )
        for r in rows
    ]


@router.post("/rhymes", response_model=RhymeOut, status_code=status.HTTP_201_CREATED)
def admin_create_rhyme(
    payload: AdminRhymeUpsertRequest,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> RhymeOut:
    code = (payload.code or f"rhyme_{uuid.uuid4().hex[:10]}").strip()
    row = FunRhyme(
        code=code,
        category=payload.category.strip().lower(),
        language=payload.language,
        title=payload.title.strip(),
        tamil_title=payload.tamil_title.strip(),
        illustration_key=payload.illustration_key.strip() or "abc_song",
        illustration_image_url=payload.illustration_image_url,
        audio_url=payload.audio_url,
        video_url=payload.video_url,
        has_vocal_track=payload.has_vocal_track,
        duration_seconds=payload.duration_seconds,
        lyrics_timed_json=payload.lyrics_timed_json,
        class_min=payload.class_min,
        class_max=max(payload.class_min, payload.class_max),
        is_published=payload.is_published,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return RhymeOut(
        id=row.id,
        code=row.code,
        category=row.category,
        language=row.language,
        title=row.title,
        tamil_title=row.tamil_title,
        illustration_key=row.illustration_key,
        illustration_image_url=row.illustration_image_url,
        audio_url=row.audio_url,
        video_url=row.video_url,
        has_vocal_track=row.has_vocal_track,
        duration_seconds=row.duration_seconds,
        lyrics_timed_json=list(row.lyrics_timed_json or []),
        class_min=row.class_min,
        class_max=row.class_max,
        is_published=row.is_published,
    )


@router.patch("/rhymes/{rhyme_id}", response_model=RhymeOut)
def admin_update_rhyme(
    rhyme_id: int,
    payload: dict[str, Any],
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> RhymeOut:
    row = db.get(FunRhyme, rhyme_id)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Rhyme not found.")
    for field in ("title", "tamil_title", "category", "language", "illustration_key", "illustration_image_url", "audio_url", "video_url"):
        if field in payload and payload[field] is not None:
            setattr(row, field, str(payload[field]).strip())
    if "has_vocal_track" in payload and payload["has_vocal_track"] is not None:
        row.has_vocal_track = bool(payload["has_vocal_track"])
    if "is_published" in payload and payload["is_published"] is not None:
        row.is_published = bool(payload["is_published"])
    if "duration_seconds" in payload and payload["duration_seconds"] is not None:
        row.duration_seconds = float(payload["duration_seconds"])
    if "lyrics_timed_json" in payload and isinstance(payload["lyrics_timed_json"], list):
        row.lyrics_timed_json = payload["lyrics_timed_json"]
    if "class_min" in payload and payload["class_min"] is not None:
        row.class_min = max(1, min(12, int(payload["class_min"])))
    if "class_max" in payload and payload["class_max"] is not None:
        row.class_max = max(row.class_min, min(12, int(payload["class_max"])))
    db.commit()
    db.refresh(row)
    return RhymeOut(
        id=row.id,
        code=row.code,
        category=row.category,
        language=row.language,
        title=row.title,
        tamil_title=row.tamil_title,
        illustration_key=row.illustration_key,
        illustration_image_url=row.illustration_image_url,
        audio_url=row.audio_url,
        video_url=row.video_url,
        has_vocal_track=row.has_vocal_track,
        duration_seconds=row.duration_seconds,
        lyrics_timed_json=list(row.lyrics_timed_json or []),
        class_min=row.class_min,
        class_max=row.class_max,
        is_published=row.is_published,
    )
