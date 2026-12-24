"""Admin Portal API endpoints for Dino Fun Zone content management & media uploads."""

from pathlib import Path
import mimetypes
from typing import Any
import uuid

from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile, status
from sqlalchemy import func, select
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
    FunStudentDrawingProgress,
    FunStudentRhymeProgress,
    FunStudentStoryProgress,
    FunStudentTracingProgress,
    FunTracingItem,
)
from app.models.student import Student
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
from app.services.youtube_utils import (
    extract_youtube_video_id,
    normalize_fun_video_url,
    probe_youtube_oembed,
    rhyme_to_out,
    story_to_summary_out,
    youtube_thumbnail_url,
)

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


@router.get("/youtube-preview")
def admin_youtube_preview(
    url: str = Query(..., min_length=5),
    _: dict[str, Any] = Depends(require_admin),
) -> dict[str, Any]:
    vid = extract_youtube_video_id(url)
    if not vid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid YouTube URL. Supported: youtube.com/watch?v=..., youtu.be/..., /embed/..., /shorts/...",
        )
    meta = probe_youtube_oembed(vid)
    return {
        "video_id": vid,
        "canonical_url": f"https://www.youtube.com/watch?v={vid}",
        "thumbnail_url": youtube_thumbnail_url(vid),
        "title": (meta or {}).get("title") or "",
        "author_name": (meta or {}).get("author_name") or "",
        "oembed_verified": meta is not None,
    }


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
    return [story_to_summary_out(r, page_count=pages_cnt.get(r.id, 0)) for r in rows]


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
        story=story_to_summary_out(st, page_count=len(pages)),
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
    try:
        norm_video = normalize_fun_video_url(payload.video_url)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    yt_id = extract_youtube_video_id(norm_video)
    cover_img = (payload.cover_image_url or "").strip() or youtube_thumbnail_url(yt_id)

    code = (payload.code or f"yt_{payload.language_mode}_story_{uuid.uuid4().hex[:8]}").strip()
    st = FunStory(
        code=code,
        category=payload.category.strip().lower(),
        title_en=payload.title_en.strip(),
        title_ta=payload.title_ta.strip() or payload.title_en.strip(),
        description=payload.description.strip(),
        cover_key=payload.cover_key.strip() or "kind_dino",
        cover_image_url=cover_img,
        video_url=norm_video,
        duration_seconds=payload.duration_seconds,
        subtitles_vtt=payload.subtitles_vtt,
        moral_en=payload.moral_en.strip(),
        moral_ta=payload.moral_ta.strip() or payload.moral_en.strip(),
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
    return story_to_summary_out(st, page_count=len(payload.pages))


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
    if "video_url" in payload and payload["video_url"] is not None:
        try:
            norm_video = normalize_fun_video_url(str(payload["video_url"]))
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
        st.video_url = norm_video
        yt_id = extract_youtube_video_id(norm_video)
        if yt_id and not payload.get("cover_image_url"):
            st.cover_image_url = youtube_thumbnail_url(yt_id)
    for field in ("title_en", "title_ta", "description", "category", "moral_en", "moral_ta", "cover_key", "cover_image_url", "subtitles_vtt", "language_mode"):
        if field in payload and payload[field] is not None:
            setattr(st, field, str(payload[field]).strip())
    if "duration_seconds" in payload and payload["duration_seconds"] is not None:
        st.duration_seconds = max(0, int(payload["duration_seconds"]))
    if "class_min" in payload and payload["class_min"] is not None:
        st.class_min = max(1, min(12, int(payload["class_min"])))
    if "class_max" in payload and payload["class_max"] is not None:
        st.class_max = max(st.class_min, min(12, int(payload["class_max"])))
    if "is_published" in payload and payload["is_published"] is not None:
        st.is_published = bool(payload["is_published"])
    if "quiz_questions" in payload and isinstance(payload["quiz_questions"], list):
        db.query(FunStoryQuizQuestion).filter(FunStoryQuizQuestion.story_id == st.id).delete()
        for q_idx, q in enumerate(payload["quiz_questions"], start=1):
            opts_en = list(q.get("options_en_json") or [])
            opts_ta = list(q.get("options_ta_json") or opts_en)
            db.add(
                FunStoryQuizQuestion(
                    story_id=st.id,
                    question_order=int(q.get("question_order") or q_idx),
                    question_en=str(q.get("question_en") or "").strip(),
                    question_ta=str(q.get("question_ta") or q.get("question_en") or "").strip(),
                    options_en_json=opts_en,
                    options_ta_json=opts_ta,
                    correct_index=max(0, min(max(0, len(opts_en) - 1), int(q.get("correct_index") or 0))),
                    explanation_en=str(q.get("explanation_en") or "").strip(),
                    explanation_ta=str(q.get("explanation_ta") or q.get("explanation_en") or "").strip(),
                )
            )
    db.commit()
    db.refresh(st)
    pc = db.query(FunStoryPage).filter(FunStoryPage.story_id == st.id).count()
    return story_to_summary_out(st, page_count=pc)


# ── Rhymes ───────────────────────────────────────────────────────────────────


@router.get("/rhymes", response_model=list[RhymeOut])
def admin_list_rhymes(
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> list[RhymeOut]:
    ensure_fun_zone_seeded(db)
    rows = db.execute(select(FunRhyme).order_by(FunRhyme.sort_order.asc(), FunRhyme.id.asc())).scalars().all()
    return [rhyme_to_out(r) for r in rows]


@router.post("/rhymes", response_model=RhymeOut, status_code=status.HTTP_201_CREATED)
def admin_create_rhyme(
    payload: AdminRhymeUpsertRequest,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> RhymeOut:
    try:
        norm_video = normalize_fun_video_url(payload.video_url)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    yt_id = extract_youtube_video_id(norm_video)
    thumb_img = (payload.illustration_image_url or "").strip() or youtube_thumbnail_url(yt_id)

    code = (payload.code or f"yt_{payload.language}_rhyme_{uuid.uuid4().hex[:8]}").strip()
    row = FunRhyme(
        code=code,
        category=payload.category.strip().lower(),
        language=payload.language,
        title=payload.title.strip(),
        tamil_title=payload.tamil_title.strip() or payload.title.strip(),
        description=payload.description.strip(),
        illustration_key=payload.illustration_key.strip() or "abc_song",
        illustration_image_url=thumb_img,
        audio_url=payload.audio_url,
        video_url=norm_video,
        has_vocal_track=payload.has_vocal_track or bool(norm_video),
        duration_seconds=payload.duration_seconds,
        lyrics_timed_json=payload.lyrics_timed_json,
        class_min=payload.class_min,
        class_max=max(payload.class_min, payload.class_max),
        is_published=payload.is_published,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return rhyme_to_out(row)


@router.get("/progress-summary")
def admin_fun_zone_student_progress(
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> list[dict[str, Any]]:
    """Return student-wise Fun Zone scores & completion counts across all 4 activities."""
    students = list(db.execute(select(Student).order_by(Student.id.desc()).limit(100)).scalars().all())
    if not students:
        return []
    sids = [s.id for s in students]

    draw_done = dict(
        db.execute(
            select(FunStudentDrawingProgress.student_id, func.count(FunStudentDrawingProgress.id))
            .where(FunStudentDrawingProgress.student_id.in_(sids), FunStudentDrawingProgress.completed.is_(True))
            .group_by(FunStudentDrawingProgress.student_id)
        ).all()
    )
    draw_avg = dict(
        db.execute(
            select(FunStudentDrawingProgress.student_id, func.avg(FunStudentDrawingProgress.best_score))
            .where(FunStudentDrawingProgress.student_id.in_(sids), FunStudentDrawingProgress.completed.is_(True))
            .group_by(FunStudentDrawingProgress.student_id)
        ).all()
    )
    trace_done = dict(
        db.execute(
            select(FunStudentTracingProgress.student_id, func.count(FunStudentTracingProgress.id))
            .where(FunStudentTracingProgress.student_id.in_(sids), FunStudentTracingProgress.completed.is_(True))
            .group_by(FunStudentTracingProgress.student_id)
        ).all()
    )
    story_done = dict(
        db.execute(
            select(FunStudentStoryProgress.student_id, func.count(FunStudentStoryProgress.id))
            .where(FunStudentStoryProgress.student_id.in_(sids), FunStudentStoryProgress.read_completed.is_(True))
            .group_by(FunStudentStoryProgress.student_id)
        ).all()
    )
    story_avg = dict(
        db.execute(
            select(FunStudentStoryProgress.student_id, func.avg(FunStudentStoryProgress.quiz_score_percent))
            .where(FunStudentStoryProgress.student_id.in_(sids), FunStudentStoryProgress.quiz_completed.is_(True))
            .group_by(FunStudentStoryProgress.student_id)
        ).all()
    )
    rhyme_done = dict(
        db.execute(
            select(FunStudentRhymeProgress.student_id, func.count(FunStudentRhymeProgress.id))
            .where(FunStudentRhymeProgress.student_id.in_(sids), FunStudentRhymeProgress.listened_completed.is_(True))
            .group_by(FunStudentRhymeProgress.student_id)
        ).all()
    )

    return [
        {
            "student_id": s.id,
            "student_name": s.full_name,
            "class_level": s.class_level,
            "drawing_completed": int(draw_done.get(s.id, 0)),
            "drawing_avg_score": round(float(draw_avg.get(s.id) or 0)),
            "tracing_completed": int(trace_done.get(s.id, 0)),
            "stories_completed": int(story_done.get(s.id, 0)),
            "story_quiz_avg": round(float(story_avg.get(s.id) or 0)),
            "rhymes_completed": int(rhyme_done.get(s.id, 0)),
        }
        for s in students
    ]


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
    if "video_url" in payload and payload["video_url"] is not None:
        try:
            norm_video = normalize_fun_video_url(str(payload["video_url"]))
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
        row.video_url = norm_video
        yt_id = extract_youtube_video_id(norm_video)
        if yt_id and not payload.get("illustration_image_url"):
            row.illustration_image_url = youtube_thumbnail_url(yt_id)
    for field in ("title", "tamil_title", "description", "category", "language", "illustration_key", "illustration_image_url", "audio_url"):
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
    return rhyme_to_out(row)


@router.get("/progress-summary")
def admin_fun_zone_student_progress(
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> list[dict[str, Any]]:
    """Return student-wise Fun Zone scores & completion counts across all 4 activities."""
    students = list(db.execute(select(Student).order_by(Student.id.desc()).limit(100)).scalars().all())
    if not students:
        return []
    sids = [s.id for s in students]

    draw_done = dict(
        db.execute(
            select(FunStudentDrawingProgress.student_id, func.count(FunStudentDrawingProgress.id))
            .where(FunStudentDrawingProgress.student_id.in_(sids), FunStudentDrawingProgress.completed.is_(True))
            .group_by(FunStudentDrawingProgress.student_id)
        ).all()
    )
    draw_avg = dict(
        db.execute(
            select(FunStudentDrawingProgress.student_id, func.avg(FunStudentDrawingProgress.best_score))
            .where(FunStudentDrawingProgress.student_id.in_(sids), FunStudentDrawingProgress.completed.is_(True))
            .group_by(FunStudentDrawingProgress.student_id)
        ).all()
    )
    trace_done = dict(
        db.execute(
            select(FunStudentTracingProgress.student_id, func.count(FunStudentTracingProgress.id))
            .where(FunStudentTracingProgress.student_id.in_(sids), FunStudentTracingProgress.completed.is_(True))
            .group_by(FunStudentTracingProgress.student_id)
        ).all()
    )
    story_done = dict(
        db.execute(
            select(FunStudentStoryProgress.student_id, func.count(FunStudentStoryProgress.id))
            .where(FunStudentStoryProgress.student_id.in_(sids), FunStudentStoryProgress.read_completed.is_(True))
            .group_by(FunStudentStoryProgress.student_id)
        ).all()
    )
    story_avg = dict(
        db.execute(
            select(FunStudentStoryProgress.student_id, func.avg(FunStudentStoryProgress.quiz_score_percent))
            .where(FunStudentStoryProgress.student_id.in_(sids), FunStudentStoryProgress.quiz_completed.is_(True))
            .group_by(FunStudentStoryProgress.student_id)
        ).all()
    )
    rhyme_done = dict(
        db.execute(
            select(FunStudentRhymeProgress.student_id, func.count(FunStudentRhymeProgress.id))
            .where(FunStudentRhymeProgress.student_id.in_(sids), FunStudentRhymeProgress.listened_completed.is_(True))
            .group_by(FunStudentRhymeProgress.student_id)
        ).all()
    )

    return [
        {
            "student_id": s.id,
            "student_name": s.full_name,
            "class_level": s.class_level,
            "drawing_completed": int(draw_done.get(s.id, 0)),
            "drawing_avg_score": round(float(draw_avg.get(s.id) or 0)),
            "tracing_completed": int(trace_done.get(s.id, 0)),
            "stories_completed": int(story_done.get(s.id, 0)),
            "story_quiz_avg": round(float(story_avg.get(s.id) or 0)),
            "rhymes_completed": int(rhyme_done.get(s.id, 0)),
        }
        for s in students
    ]
