"""Student API endpoints for Dino Fun Zone (Drawing & Colouring, Trace with Dino, Storytelling, Rhymes)."""

from datetime import datetime, timezone
import mimetypes
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from fastapi.responses import FileResponse, StreamingResponse
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.config import get_runtime_storage_root
from app.core.security import require_student
from app.db.session import get_db
from app.models.fun_zone import (
    FunDrawingTemplate,
    FunMediaBlob,
    FunRhyme,
    FunStory,
    FunStoryPage,
    FunStoryQuizQuestion,
    FunStudentArtwork,
    FunStudentDrawingProgress,
    FunStudentLessonProgress,
    FunStudentRhymeProgress,
    FunStudentStoryProgress,
    FunStudentTracingProgress,
    FunTracingItem,
)
from app.schemas.fun_zone import (
    DrawingCatalogResponse,
    DrawingRoundCompleteRequest,
    DrawingRoundCompleteResponse,
    DrawingTemplateOut,
    FunRewardResult,
    FunZoneOverviewResponse,
    RhymeListResponse,
    RhymeOut,
    RhymeProgressRequest,
    SaveArtworkRequest,
    SaveArtworkResponse,
    StoryDetailResponse,
    StoryPageOut,
    StoryProgressRequest,
    StoryQuizQuestionOut,
    StoryQuizSubmitRequest,
    StoryQuizSubmitResponse,
    StorySummaryOut,
    StudentArtworkOut,
    TracingCatalogResponse,
    TracingCompleteRequest,
    TracingCompleteResponse,
    TracingItemOut,
)
from app.services.cartoon_video_generator import (
    RHYME_CARTOON_DIR,
    STORY_CARTOON_DIR,
    ensure_rhyme_cartoon_mp4,
    ensure_story_cartoon_mp4,
)
from app.services.fun_zone_seed import ensure_fun_zone_seeded
from app.services.games_service import sync_student_rewards_and_progress
from app.services.melody_generator import MELODY_STORAGE_DIR, ensure_rhyme_melody_wav
from app.services.youtube_utils import rhyme_to_out, story_to_summary_out

router = APIRouter(prefix="/student/fun-zone", tags=["student-fun-zone"])

FUN_UPLOADS_DIR = (get_runtime_storage_root() / "storage" / "fun_zone" / "uploads").resolve()


def _student_ctx(student: dict[str, Any]) -> tuple[int, int]:
    return int(student["student_id"]), int(student["class_level"])


def _range_media_response(file_path: Path, media_type: str, range_header: str | None) -> Response:
    file_size = file_path.stat().st_size
    headers = {
        "Accept-Ranges": "bytes",
        "Cache-Control": "public, max-age=86400",
    }
    if range_header and range_header.lower().startswith("bytes="):
        spec = range_header[6:].strip().split(",")[0]
        parts = spec.split("-", 1)
        try:
            start = int(parts[0]) if parts[0] else 0
            open_ended = len(parts) <= 1 or not parts[1]
            end = int(parts[1]) if not open_ended else file_size - 1
        except ValueError:
            raise HTTPException(status_code=status.HTTP_416_RANGE_NOT_SATISFIABLE, detail="Invalid Range header")
        if open_ended and (end - start + 1) > 2 * 1024 * 1024:
            # Cap single partial slice at 2 MB so multi-MB MP4s stream safely within serverless payload limits
            end = min(file_size - 1, start + 2 * 1024 * 1024 - 1)
        if start < 0 or end >= file_size or start > end:
            raise HTTPException(
                status_code=status.HTTP_416_RANGE_NOT_SATISFIABLE,
                detail="Requested range not satisfiable",
                headers={"Content-Range": f"bytes */{file_size}"},
            )
        chunk_len = end - start + 1

        def iter_slice():
            with open(file_path, "rb") as fp:
                fp.seek(start)
                remaining = chunk_len
                while remaining > 0:
                    buf = fp.read(min(65536, remaining))
                    if not buf:
                        break
                    remaining -= len(buf)
                    yield buf

        return StreamingResponse(
            iter_slice(),
            status_code=status.HTTP_206_PARTIAL_CONTENT,
            media_type=media_type,
            headers={
                **headers,
                "Content-Range": f"bytes {start}-{end}/{file_size}",
                "Content-Length": str(chunk_len),
            },
        )
    return FileResponse(file_path, media_type=media_type, headers=headers)


@router.get("/media/{kind}/{filename}")
def get_fun_zone_media(
    kind: str,
    filename: str,
    request: Request,
    db: Session = Depends(get_db),
) -> Response:
    """Serve Fun Zone cartoon MP4s, melody audio, or admin-uploaded media safely with Range seek."""
    safe_name = Path(filename).name
    if not safe_name or safe_name != filename or ".." in safe_name:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found.")

    range_hdr = request.headers.get("range")

    if kind == "melody":
        code = safe_name.removesuffix(".wav")
        path = (MELODY_STORAGE_DIR / safe_name).resolve()
        if not str(path).startswith(str(MELODY_STORAGE_DIR)):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found.")
        if not path.exists():
            path, _ = ensure_rhyme_melody_wav(code)
        return _range_media_response(path, "audio/wav", range_hdr)

    if kind == "story_cartoon" and safe_name.endswith(".mp4"):
        code = safe_name.removesuffix(".mp4")
        st = db.execute(select(FunStory).where(FunStory.code == code)).scalar_one_or_none()
        if st is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Story cartoon not found.")
        pages = db.execute(
            select(FunStoryPage).where(FunStoryPage.story_id == st.id).order_by(FunStoryPage.page_number.asc())
        ).scalars().all()
        try:
            mp4_path, _ = ensure_story_cartoon_mp4(
                st.code,
                st.title_en,
                st.title_ta,
                st.moral_en,
                st.category,
                [{"text_en": p.text_en, "text_ta": p.text_ta, "illustration_key": p.illustration_key} for p in pages],
            )
            return _range_media_response(mp4_path, "video/mp4", range_hdr)
        except Exception as exc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pre-rendered story video unavailable.") from exc

    if kind == "rhyme_cartoon" and safe_name.endswith(".mp4"):
        code = safe_name.removesuffix(".mp4")
        rh = db.execute(select(FunRhyme).where(FunRhyme.code == code)).scalar_one_or_none()
        if rh is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Rhyme cartoon not found.")
        try:
            mp4_path = ensure_rhyme_cartoon_mp4(
                rh.code,
                rh.title,
                rh.category,
                rh.duration_seconds,
                list(rh.lyrics_timed_json or []),
                language=rh.language,
            )
            return _range_media_response(mp4_path, "video/mp4", range_hdr)
        except Exception as exc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pre-rendered rhyme video unavailable.") from exc

    if kind == "uploads":
        path = (FUN_UPLOADS_DIR / safe_name).resolve()
        if not str(path).startswith(str(FUN_UPLOADS_DIR)):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found.")
        if not path.exists():
            blob = db.execute(
                select(FunMediaBlob).where(FunMediaBlob.filename == safe_name)
            ).scalar_one_or_none()
            if blob is None:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found.")
            FUN_UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
            path.write_bytes(blob.file_bytes)
        guessed, _ = mimetypes.guess_type(str(path))
        return _range_media_response(path, guessed or "application/octet-stream", range_hdr)

    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found.")


@router.get("/overview", response_model=FunZoneOverviewResponse)
def get_fun_zone_overview(
    language: str | None = Query(default=None),
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
) -> FunZoneOverviewResponse:
    sid, cls = _student_ctx(student)

    def _run_overview_query() -> Any:
        story_filter = [
            FunStory.is_published.is_(True),
            FunStory.class_min <= cls,
            FunStory.class_max >= cls,
        ]
        if language in ("en", "ta"):
            story_filter.append(FunStory.language_mode == language)

        rhyme_filter = [
            FunRhyme.is_published.is_(True),
            FunRhyme.class_min <= cls,
            FunRhyme.class_max >= cls,
        ]
        if language in ("en", "ta"):
            rhyme_filter.append(FunRhyme.language == language)

        story_subq = select(FunStory.id).where(*story_filter)
        rhyme_subq = select(FunRhyme.id).where(*rhyme_filter)

        stmt = select(
            select(func.count(FunDrawingTemplate.id))
            .where(
                FunDrawingTemplate.is_published.is_(True),
                FunDrawingTemplate.mode == "colouring",
                FunDrawingTemplate.class_min <= cls,
                FunDrawingTemplate.class_max >= cls,
            )
            .scalar_subquery()
            .label("tpl_cnt"),
            select(func.count(FunStudentDrawingProgress.id))
            .where(
                FunStudentDrawingProgress.student_id == sid,
                FunStudentDrawingProgress.completed.is_(True),
            )
            .scalar_subquery()
            .label("draw_done"),
            select(func.count(FunDrawingTemplate.id))
            .where(
                FunDrawingTemplate.is_published.is_(True),
                FunDrawingTemplate.mode == "lesson",
                FunDrawingTemplate.class_min <= cls,
                FunDrawingTemplate.class_max >= cls,
            )
            .scalar_subquery()
            .label("lesson_cnt"),
            select(func.count(FunStudentArtwork.id))
            .where(
                FunStudentArtwork.student_id == sid,
                FunStudentArtwork.mode != "legacy_drawing_reset",
            )
            .scalar_subquery()
            .label("art_cnt"),
            select(func.count(FunStudentLessonProgress.id))
            .where(FunStudentLessonProgress.student_id == sid)
            .scalar_subquery()
            .label("lessons_done"),
            select(func.count(FunTracingItem.id))
            .where(
                FunTracingItem.is_published.is_(True),
                FunTracingItem.class_min <= cls,
                FunTracingItem.class_max >= cls,
            )
            .scalar_subquery()
            .label("trace_total"),
            select(func.count(FunStudentTracingProgress.id))
            .where(
                FunStudentTracingProgress.student_id == sid,
                FunStudentTracingProgress.completed.is_(True),
            )
            .scalar_subquery()
            .label("trace_done"),
            select(func.count(FunStory.id))
            .where(*story_filter)
            .scalar_subquery()
            .label("story_total"),
            select(func.count(FunStudentStoryProgress.id))
            .where(
                FunStudentStoryProgress.student_id == sid,
                FunStudentStoryProgress.story_id.in_(story_subq),
                FunStudentStoryProgress.read_completed.is_(True),
            )
            .scalar_subquery()
            .label("story_done"),
            select(func.count(FunRhyme.id))
            .where(*rhyme_filter)
            .scalar_subquery()
            .label("rhyme_total"),
            select(func.count(FunStudentRhymeProgress.id))
            .where(
                FunStudentRhymeProgress.student_id == sid,
                FunStudentRhymeProgress.rhyme_id.in_(rhyme_subq),
                FunStudentRhymeProgress.listened_completed.is_(True),
            )
            .scalar_subquery()
            .label("rhyme_done"),
        )
        return db.execute(stmt).one()

    row = _run_overview_query()
    if (
        int(row.tpl_cnt or 0) == 0
        or int(row.trace_total or 0) == 0
        or int(row.story_total or 0) == 0
        or int(row.rhyme_total or 0) == 0
    ):
        ensure_fun_zone_seeded(db)
        row = _run_overview_query()

    summary, _, _ = sync_student_rewards_and_progress(db, sid, cls)
    db.commit()

    return FunZoneOverviewResponse(
        drawing_templates_count=int(row.tpl_cnt or 0),
        drawing_completed_count=int(row.draw_done or 0),
        drawing_lessons_count=int(row.lesson_cnt or 0),
        my_artworks_count=int(row.art_cnt or 0),
        lessons_completed_count=int(row.lessons_done or 0),
        tracing_total_count=int(row.trace_total or 0),
        tracing_completed_count=int(row.trace_done or 0),
        stories_total_count=int(row.story_total or 0),
        stories_completed_count=int(row.story_done or 0),
        rhymes_total_count=int(row.rhyme_total or 0),
        rhymes_completed_count=int(row.rhyme_done or 0),
        coins_balance=summary.coins_balance,
        total_xp=summary.total_xp,
        level=summary.level,
    )


# ── 1. DRAWING & COLOURING ───────────────────────────────────────────────────


@router.get("/drawing/catalog", response_model=DrawingCatalogResponse)
def get_drawing_catalog(
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
) -> DrawingCatalogResponse:
    ensure_fun_zone_seeded(db)
    sid, cls = _student_ctx(student)

    all_items = db.execute(
        select(FunDrawingTemplate)
        .where(
            FunDrawingTemplate.is_published.is_(True),
            FunDrawingTemplate.class_min <= cls,
            FunDrawingTemplate.class_max >= cls,
        )
        .order_by(FunDrawingTemplate.sort_order.asc(), FunDrawingTemplate.id.asc())
    ).scalars().all()

    completed_lessons = {
        r[0]
        for r in db.execute(
            select(FunStudentLessonProgress.template_code).where(
                FunStudentLessonProgress.student_id == sid
            )
        ).all()
    }
    draw_prog_by_code = {
        p.template_code: p
        for p in db.execute(
            select(FunStudentDrawingProgress).where(FunStudentDrawingProgress.student_id == sid)
        ).scalars().all()
    }

    artworks = db.execute(
        select(FunStudentArtwork)
        .where(
            FunStudentArtwork.student_id == sid,
            FunStudentArtwork.mode != "legacy_drawing_reset",
        )
        .order_by(FunStudentArtwork.updated_at.desc(), FunStudentArtwork.id.desc())
    ).scalars().all()

    templates: list[DrawingTemplateOut] = []
    lessons: list[DrawingTemplateOut] = []
    colour_round_idx = 0
    prev_round_done = True
    for it in all_items:
        if it.mode == "lesson":
            lessons.append(
                DrawingTemplateOut(
                    id=it.id,
                    code=it.code,
                    round_number=len(lessons) + 1,
                    mode=it.mode,
                    category=it.category,
                    title=it.title,
                    tamil_title=it.tamil_title,
                    description=it.description,
                    svg_paths_json=dict(it.svg_paths_json or {}),
                    image_url=it.image_url,
                    language=it.language,
                    class_min=it.class_min,
                    class_max=it.class_max,
                    is_published=it.is_published,
                    completed=it.code in completed_lessons,
                    unlocked=True,
                    best_score=100 if it.code in completed_lessons else 0,
                )
            )
        else:
            colour_round_idx += 1
            pr = draw_prog_by_code.get(it.code)
            is_done = bool(pr and pr.completed)
            unlocked = colour_round_idx == 1 or prev_round_done
            best_sc = int(pr.best_score if pr else 0)
            templates.append(
                DrawingTemplateOut(
                    id=it.id,
                    code=it.code,
                    round_number=colour_round_idx,
                    mode=it.mode,
                    category=it.category,
                    title=it.title,
                    tamil_title=it.tamil_title,
                    description=it.description,
                    svg_paths_json=dict(it.svg_paths_json or {}),
                    image_url=it.image_url,
                    language=it.language,
                    class_min=it.class_min,
                    class_max=it.class_max,
                    is_published=it.is_published,
                    completed=is_done,
                    unlocked=unlocked,
                    best_score=best_sc,
                    attempts_count=int(pr.attempts_count if pr else 0),
                )
            )
            prev_round_done = bool(prev_round_done and is_done)

    return DrawingCatalogResponse(
        templates=templates,
        lessons=lessons,
        artworks=[
            StudentArtworkOut(
                id=a.id,
                title=a.title,
                mode=a.mode,
                template_code=a.template_code,
                canvas_data=a.canvas_data,
                thumbnail_url=a.thumbnail_url,
                xp_awarded=a.xp_awarded,
                coins_awarded=a.coins_awarded,
                created_at=a.created_at,
                updated_at=a.updated_at,
            )
            for a in artworks
        ],
        completed_lesson_codes=sorted(completed_lessons),
    )


@router.post("/drawing/artworks", response_model=SaveArtworkResponse)
def save_student_artwork(
    payload: SaveArtworkRequest,
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
) -> SaveArtworkResponse:
    sid, cls = _student_ctx(student)

    xp_delta = 0
    coins_delta = 0
    if payload.artwork_id is not None:
        art = db.get(FunStudentArtwork, payload.artwork_id)
        if art is None or art.student_id != sid:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Artwork not found.")
        art.title = payload.title.strip()
        art.mode = payload.mode
        art.template_code = payload.template_code
        art.canvas_data = payload.canvas_data
        art.thumbnail_url = payload.thumbnail_url
        msg = "Artwork updated cleanly in My Art Gallery!"
    else:
        existing_cnt = int(
            db.execute(
                select(func.count(FunStudentArtwork.id)).where(
                    FunStudentArtwork.student_id == sid,
                    FunStudentArtwork.mode != "legacy_drawing_reset",
                )
            ).scalar_one()
        )
        # Meaningful creative reward without spamming infinite coins (first 15 artworks earn XP/Coins)
        if existing_cnt < 15:
            xp_delta = 15
            coins_delta = 5
        art = FunStudentArtwork(
            student_id=sid,
            title=payload.title.strip(),
            mode=payload.mode,
            template_code=payload.template_code,
            canvas_data=payload.canvas_data,
            thumbnail_url=payload.thumbnail_url,
            xp_awarded=xp_delta,
            coins_awarded=coins_delta,
        )
        db.add(art)
        db.flush()
        msg = (
            f"Saved to My Art Gallery! +{xp_delta} XP & +{coins_delta} Dino Coins!"
            if xp_delta > 0
            else "Saved cleanly to My Art Gallery!"
        )

    summary, _, _ = sync_student_rewards_and_progress(db, sid, cls)
    db.commit()
    db.refresh(art)

    return SaveArtworkResponse(
        artwork=StudentArtworkOut(
            id=art.id,
            title=art.title,
            mode=art.mode,
            template_code=art.template_code,
            canvas_data=art.canvas_data,
            thumbnail_url=art.thumbnail_url,
            xp_awarded=art.xp_awarded,
            coins_awarded=art.coins_awarded,
            created_at=art.created_at,
            updated_at=art.updated_at,
        ),
        reward=FunRewardResult(
            xp_earned=xp_delta,
            coins_earned=coins_delta,
            coins_balance=summary.coins_balance,
            total_xp=summary.total_xp,
            level=summary.level,
            message=msg,
        ),
    )


@router.delete("/drawing/artworks/{artwork_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_student_artwork(
    artwork_id: int,
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
) -> Response:
    sid, _ = _student_ctx(student)
    art = db.get(FunStudentArtwork, artwork_id)
    if art is None or art.student_id != sid:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Artwork not found.")
    db.delete(art)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/drawing/lessons/{code}/complete", response_model=FunRewardResult)
def complete_drawing_lesson(
    code: str,
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
) -> FunRewardResult:
    sid, cls = _student_ctx(student)
    tpl = db.execute(
        select(FunDrawingTemplate).where(
            FunDrawingTemplate.code == code,
            FunDrawingTemplate.mode == "lesson",
            FunDrawingTemplate.is_published.is_(True),
        )
    ).scalar_one_or_none()
    if tpl is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Drawing lesson not found.")

    existing = db.execute(
        select(FunStudentLessonProgress).where(
            FunStudentLessonProgress.student_id == sid,
            FunStudentLessonProgress.template_code == code,
        )
    ).scalar_one_or_none()

    xp_earned = 0
    coins_earned = 0
    if existing is None:
        xp_earned = 25
        coins_earned = 10
        db.add(
            FunStudentLessonProgress(
                student_id=sid,
                template_code=code,
                completed=True,
                xp_awarded=xp_earned,
                coins_awarded=coins_earned,
            )
        )
        msg = f"Lesson '{tpl.title}' completed! +{xp_earned} XP & +{coins_earned} Dino Coins!"
    else:
        msg = f"Great practice on '{tpl.title}'!"

    summary, _, _ = sync_student_rewards_and_progress(db, sid, cls)
    db.commit()
    return FunRewardResult(
        xp_earned=xp_earned,
        coins_earned=coins_earned,
        coins_balance=summary.coins_balance,
        total_xp=summary.total_xp,
        level=summary.level,
        message=msg,
    )


@router.post("/drawing/rounds/{code}/complete", response_model=DrawingRoundCompleteResponse)
def evaluate_and_complete_drawing_round(
    code: str,
    payload: DrawingRoundCompleteRequest,
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
) -> DrawingRoundCompleteResponse:
    """
    Deterministic evaluation & auto-save for round-based Drawing & Colouring.
    Rejects blank/untouched canvases and prevents duplicate XP/Coin rewards.
    """
    sid, cls = _student_ctx(student)
    tpl_list = list(
        db.execute(
            select(FunDrawingTemplate)
            .where(
                FunDrawingTemplate.mode == "colouring",
                FunDrawingTemplate.is_published.is_(True),
                FunDrawingTemplate.class_min <= cls,
                FunDrawingTemplate.class_max >= cls,
            )
            .order_by(FunDrawingTemplate.sort_order.asc(), FunDrawingTemplate.id.asc())
        ).scalars().all()
    )
    tpl_idx = next((idx for idx, row in enumerate(tpl_list) if row.code == code), -1)
    if tpl_idx < 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Drawing round not found.")
    tpl = tpl_list[tpl_idx]
    next_round_code = tpl_list[tpl_idx + 1].code if tpl_idx + 1 < len(tpl_list) else None

    pr = db.execute(
        select(FunStudentDrawingProgress).where(
            FunStudentDrawingProgress.student_id == sid,
            FunStudentDrawingProgress.template_code == tpl.code,
        )
    ).scalar_one_or_none()
    if pr is None:
        pr = FunStudentDrawingProgress(
            student_id=sid,
            template_code=tpl.code,
            completed=False,
            best_score=0,
            interior_coverage_pct=0,
            outside_spill_ratio=0.0,
            attempts_count=0,
            xp_awarded=0,
            coins_awarded=0,
        )
        db.add(pr)

    # Reject blank, sparse, or excessive random outside scribbling deterministically
    not_blank = payload.colored_pixels_count >= 350 or payload.interior_coverage_pct >= 20
    accepted = (
        not_blank
        and payload.interior_coverage_pct >= 25
        and payload.outside_spill_ratio <= 0.65
        and payload.score >= 60
    )
    effective_score = int(payload.score) if not_blank else 0

    pr.attempts_count += 1
    pr.interior_coverage_pct = max(int(pr.interior_coverage_pct or 0), int(payload.interior_coverage_pct))
    pr.outside_spill_ratio = float(payload.outside_spill_ratio)
    if accepted:
        pr.best_score = max(int(pr.best_score or 0), effective_score)

    saved_art_out: StudentArtworkOut | None = None
    xp_earned = 0
    coins_earned = 0

    if accepted:
        existing_art = db.execute(
            select(FunStudentArtwork)
            .where(
                FunStudentArtwork.student_id == sid,
                FunStudentArtwork.template_code == tpl.code,
                FunStudentArtwork.mode == "colouring",
            )
            .order_by(FunStudentArtwork.id.desc())
            .limit(1)
        ).scalar_one_or_none()

        if not pr.completed:
            pr.completed = True
            pr.completed_at = datetime.now(timezone.utc)
            xp_earned = 20
            coins_earned = 10
            pr.xp_awarded += xp_earned
            pr.coins_awarded += coins_earned
            msg = f"Round completed ({effective_score}/100)! +{xp_earned} XP & +{coins_earned} Dino Coins!"
        else:
            msg = f"Awesome colouring ({effective_score}/100)! Artwork updated."

        if existing_art is None:
            existing_art = FunStudentArtwork(
                student_id=sid,
                title=tpl.title,
                mode="colouring",
                template_code=tpl.code,
                canvas_data=payload.canvas_data,
                thumbnail_url=payload.thumbnail_url,
                xp_awarded=0,
                coins_awarded=0,
            )
            db.add(existing_art)
            db.flush()
        else:
            existing_art.canvas_data = payload.canvas_data
            existing_art.thumbnail_url = payload.thumbnail_url

        saved_art_out = StudentArtworkOut(
            id=existing_art.id,
            title=existing_art.title,
            mode=existing_art.mode,
            template_code=existing_art.template_code,
            canvas_data=existing_art.canvas_data,
            thumbnail_url=existing_art.thumbnail_url,
            xp_awarded=existing_art.xp_awarded,
            coins_awarded=existing_art.coins_awarded,
            created_at=existing_art.created_at,
            updated_at=existing_art.updated_at,
        )
    else:
        if not not_blank:
            msg = "Your canvas looks empty! Fill colours inside the picture before tapping Done."
        elif payload.outside_spill_ratio > 0.65:
            msg = "Try keeping most of your colours neatly inside the outline shapes!"
        else:
            msg = f"Nice start ({effective_score}/100)! Colour a few more parts inside to complete this round."

    summary, _, _ = sync_student_rewards_and_progress(db, sid, cls)
    db.commit()

    return DrawingRoundCompleteResponse(
        accepted=accepted,
        completed=bool(pr.completed),
        score=effective_score,
        best_score=int(pr.best_score or 0),
        next_round_code=next_round_code if accepted else None,
        artwork=saved_art_out,
        reward=FunRewardResult(
            xp_earned=xp_earned,
            coins_earned=coins_earned,
            coins_balance=summary.coins_balance,
            total_xp=summary.total_xp,
            level=summary.level,
            message=msg,
        ),
    )


# ── 2. TRACE WITH DINO ───────────────────────────────────────────────────────


@router.get("/tracing/catalog", response_model=TracingCatalogResponse)
def get_tracing_catalog(
    category: str | None = Query(default=None),
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
) -> TracingCatalogResponse:
    ensure_fun_zone_seeded(db)
    sid, cls = _student_ctx(student)

    q = select(FunTracingItem).where(
        FunTracingItem.is_published.is_(True),
        FunTracingItem.class_min <= cls,
        FunTracingItem.class_max >= cls,
    )
    if category and category != "all":
        q = q.where(FunTracingItem.category == category)
    items = db.execute(
        q.order_by(FunTracingItem.sort_order.asc(), FunTracingItem.id.asc())
    ).scalars().all()

    prog_rows = db.execute(
        select(FunStudentTracingProgress).where(FunStudentTracingProgress.student_id == sid)
    ).scalars().all()
    prog_by_code = {p.item_code: p for p in prog_rows}

    last_row = max(
        (p for p in prog_rows if not category or category == "all" or p.category == category),
        key=lambda p: p.updated_at,
        default=None,
    )

    out_items: list[TracingItemOut] = []
    done_cnt = 0
    for it in items:
        pr = prog_by_code.get(it.code)
        is_done = bool(pr and pr.completed)
        if is_done:
            done_cnt += 1
        out_items.append(
            TracingItemOut(
                id=it.id,
                code=it.code,
                category=it.category,
                label=it.label,
                word_hint=it.word_hint,
                tamil_hint=it.tamil_hint,
                illustration_key=it.illustration_key,
                stroke_guides_json=dict(it.stroke_guides_json or {}),
                difficulty=it.difficulty,
                language=it.language,
                class_min=it.class_min,
                class_max=it.class_max,
                is_published=it.is_published,
                completed=is_done,
                best_coverage=pr.best_coverage if pr else 0,
                attempts_count=pr.attempts_count if pr else 0,
            )
        )

    summary, _, _ = sync_student_rewards_and_progress(db, sid, cls)
    db.commit()

    return TracingCatalogResponse(
        items=out_items,
        completed_count=done_cnt,
        total_count=len(out_items),
        last_item_code=last_row.item_code if last_row else (out_items[0].code if out_items else None),
        coins_balance=summary.coins_balance,
        total_xp=summary.total_xp,
        level=summary.level,
    )


@router.post("/tracing/complete", response_model=TracingCompleteResponse)
def complete_tracing_item(
    payload: TracingCompleteRequest,
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
) -> TracingCompleteResponse:
    sid, cls = _student_ctx(student)
    item = db.execute(
        select(FunTracingItem).where(
            FunTracingItem.code == payload.item_code,
            FunTracingItem.is_published.is_(True),
        )
    ).scalar_one_or_none()
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tracing item not found.")

    # Genuine tracing verification: path coverage + stroke accuracy + low off-path scribbling
    accepted = (
        payload.points_drawn >= 12
        and payload.coverage_percent >= 55
        and payload.accuracy_percent >= 55
        and payload.off_path_ratio <= 0.45
    )
    pr = db.execute(
        select(FunStudentTracingProgress).where(
            FunStudentTracingProgress.student_id == sid,
            FunStudentTracingProgress.item_code == item.code,
        )
    ).scalar_one_or_none()

    if pr is None:
        pr = FunStudentTracingProgress(
            student_id=sid,
            item_code=item.code,
            category=item.category,
            completed=False,
            attempts_count=0,
            best_coverage=0,
            xp_awarded=0,
            coins_awarded=0,
        )
        db.add(pr)

    pr.attempts_count += 1
    pr.best_coverage = max(pr.best_coverage, payload.coverage_percent)

    xp_earned = 0
    coins_earned = 0
    if accepted:
        if not pr.completed:
            pr.completed = True
            pr.completed_at = datetime.now(timezone.utc)
            xp_earned = 15
            coins_earned = 5
            pr.xp_awarded += xp_earned
            pr.coins_awarded += coins_earned
            msg = f"Great! You traced '{item.label}'! +{xp_earned} XP & +{coins_earned} Dino Coins!"
        else:
            msg = f"Awesome tracing practice on '{item.label}'!"
    else:
        msg = "Follow the dotted guide carefully from the green dot and try again!"

    summary, _, _ = sync_student_rewards_and_progress(db, sid, cls)
    db.commit()

    return TracingCompleteResponse(
        accepted=accepted,
        completed=pr.completed,
        best_coverage=pr.best_coverage,
        reward=FunRewardResult(
            xp_earned=xp_earned,
            coins_earned=coins_earned,
            coins_balance=summary.coins_balance,
            total_xp=summary.total_xp,
            level=summary.level,
            message=msg,
        ),
    )


# ── 3. DINO STORYTELLING ─────────────────────────────────────────────────────


@router.get("/stories", response_model=list[StorySummaryOut])
def list_fun_stories(
    category: str | None = Query(default=None),
    language: str | None = Query(default=None),
    q: str | None = Query(default=None),
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
) -> list[StorySummaryOut]:
    ensure_fun_zone_seeded(db)
    sid, cls = _student_ctx(student)

    stmt = select(FunStory).where(
        FunStory.is_published.is_(True),
        FunStory.class_min <= cls,
        FunStory.class_max >= cls,
    )
    if category and category != "all":
        stmt = stmt.where(FunStory.category == category)
    if language and language in ("en", "ta"):
        stmt = stmt.where(FunStory.language_mode == language)
    if q and q.strip():
        pat = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                FunStory.title_en.ilike(pat),
                FunStory.title_ta.ilike(pat),
                FunStory.description.ilike(pat),
                FunStory.category.ilike(pat),
            )
        )
    stories = db.execute(stmt.order_by(FunStory.sort_order.asc(), FunStory.id.asc())).scalars().all()

    page_counts = dict(
        db.execute(
            select(FunStoryPage.story_id, func.count(FunStoryPage.id)).group_by(FunStoryPage.story_id)
        ).all()
    )
    prog_by_story = {
        p.story_id: p
        for p in db.execute(
            select(FunStudentStoryProgress).where(FunStudentStoryProgress.student_id == sid)
        ).scalars().all()
    }

    return [
        story_to_summary_out(
            st,
            page_count=int(page_counts.get(st.id, 0)),
            pr=prog_by_story.get(st.id),
            effective_video_url=st.video_url or f"/student/fun-zone/media/story_cartoon/{st.code}.mp4",
        )
        for st in stories
    ]


@router.get("/stories/{story_id}", response_model=StoryDetailResponse)
def get_fun_story_detail(
    story_id: int,
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
) -> StoryDetailResponse:
    ensure_fun_zone_seeded(db)
    sid, cls = _student_ctx(student)

    st = db.get(FunStory, story_id)
    if st is None or not st.is_published or st.class_min > cls or st.class_max < cls:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Story not found.")

    pages = db.execute(
        select(FunStoryPage)
        .where(FunStoryPage.story_id == st.id)
        .order_by(FunStoryPage.page_number.asc())
    ).scalars().all()
    quizzes = db.execute(
        select(FunStoryQuizQuestion)
        .where(FunStoryQuizQuestion.story_id == st.id)
        .order_by(FunStoryQuizQuestion.question_order.asc())
    ).scalars().all()
    pr = db.execute(
        select(FunStudentStoryProgress).where(
            FunStudentStoryProgress.student_id == sid,
            FunStudentStoryProgress.story_id == st.id,
        )
    ).scalar_one_or_none()

    effective_video_url = st.video_url or f"/student/fun-zone/media/story_cartoon/{st.code}.mp4"
    effective_vtt = st.subtitles_vtt
    if not st.video_url and not effective_vtt:
        try:
            _, effective_vtt = ensure_story_cartoon_mp4(
                st.code,
                st.title_en,
                st.title_ta,
                st.moral_en,
                st.category,
                [{"text_en": p.text_en, "text_ta": p.text_ta, "illustration_key": p.illustration_key} for p in pages],
            )
        except Exception:
            # Build clean WebVTT cues from story pages when local MP4 renderer is unavailable (e.g. serverless)
            vtt_lines = ["WEBVTT", ""]
            cur_sec = 0.0
            for idx_p, pg in enumerate(pages, start=1):
                end_sec = cur_sec + 6.0
                vtt_lines.append(f"SCENE {idx_p}")
                vtt_lines.append(f"00:00:{int(cur_sec):02d}.000 --> 00:00:{int(end_sec):02d}.000")
                vtt_lines.append(f"EN: {pg.text_en}")
                vtt_lines.append(f"TA: {pg.text_ta}")
                vtt_lines.append("")
                cur_sec = end_sec
            effective_vtt = "\n".join(vtt_lines)

    return StoryDetailResponse(
        story=story_to_summary_out(
            st,
            page_count=len(pages),
            pr=pr,
            effective_video_url=effective_video_url,
            effective_vtt=effective_vtt,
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


@router.post("/stories/{story_id}/progress", response_model=FunRewardResult)
def save_story_reading_progress(
    story_id: int,
    payload: StoryProgressRequest,
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
) -> FunRewardResult:
    sid, cls = _student_ctx(student)
    st = db.get(FunStory, story_id)
    if st is None or not st.is_published:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Story not found.")

    pr = db.execute(
        select(FunStudentStoryProgress).where(
            FunStudentStoryProgress.student_id == sid,
            FunStudentStoryProgress.story_id == story_id,
        )
    ).scalar_one_or_none()

    if pr is None:
        pr = FunStudentStoryProgress(
            student_id=sid,
            story_id=story_id,
            last_page_number=payload.last_page_number,
            read_completed=False,
            quiz_completed=False,
            quiz_score_percent=0,
            xp_awarded=0,
            coins_awarded=0,
        )
        db.add(pr)
    else:
        pr.last_page_number = max(1, payload.last_page_number)

    xp_earned = 0
    coins_earned = 0
    msg = "Reading progress saved."
    if payload.mark_read_completed and not pr.read_completed:
        pr.read_completed = True
        xp_earned = 25
        coins_earned = 10
        pr.xp_awarded += xp_earned
        pr.coins_awarded += coins_earned
        msg = f"Finished reading '{st.title_en}'! +{xp_earned} XP & +{coins_earned} Dino Coins!"
    elif payload.mark_read_completed:
        msg = f"Re-reading '{st.title_en}'! Ready for the Story Quiz!"

    summary, _, _ = sync_student_rewards_and_progress(db, sid, cls)
    db.commit()
    return FunRewardResult(
        xp_earned=xp_earned,
        coins_earned=coins_earned,
        coins_balance=summary.coins_balance,
        total_xp=summary.total_xp,
        level=summary.level,
        message=msg,
    )


@router.post("/drawing/rounds/{code}/complete", response_model=DrawingRoundCompleteResponse)
def evaluate_and_complete_drawing_round(
    code: str,
    payload: DrawingRoundCompleteRequest,
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
) -> DrawingRoundCompleteResponse:
    """
    Deterministic evaluation & auto-save for round-based Drawing & Colouring.
    Rejects blank/untouched canvases and prevents duplicate XP/Coin rewards.
    """
    sid, cls = _student_ctx(student)
    tpl_list = list(
        db.execute(
            select(FunDrawingTemplate)
            .where(
                FunDrawingTemplate.mode == "colouring",
                FunDrawingTemplate.is_published.is_(True),
                FunDrawingTemplate.class_min <= cls,
                FunDrawingTemplate.class_max >= cls,
            )
            .order_by(FunDrawingTemplate.sort_order.asc(), FunDrawingTemplate.id.asc())
        ).scalars().all()
    )
    tpl_idx = next((idx for idx, row in enumerate(tpl_list) if row.code == code), -1)
    if tpl_idx < 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Drawing round not found.")
    tpl = tpl_list[tpl_idx]
    next_round_code = tpl_list[tpl_idx + 1].code if tpl_idx + 1 < len(tpl_list) else None

    pr = db.execute(
        select(FunStudentDrawingProgress).where(
            FunStudentDrawingProgress.student_id == sid,
            FunStudentDrawingProgress.template_code == tpl.code,
        )
    ).scalar_one_or_none()
    if pr is None:
        pr = FunStudentDrawingProgress(
            student_id=sid,
            template_code=tpl.code,
            completed=False,
            best_score=0,
            interior_coverage_pct=0,
            outside_spill_ratio=0.0,
            attempts_count=0,
            xp_awarded=0,
            coins_awarded=0,
        )
        db.add(pr)

    # Reject blank, sparse, or excessive random outside scribbling deterministically
    not_blank = payload.colored_pixels_count >= 350 or payload.interior_coverage_pct >= 20
    accepted = (
        not_blank
        and payload.interior_coverage_pct >= 25
        and payload.outside_spill_ratio <= 0.65
        and payload.score >= 60
    )
    effective_score = int(payload.score) if not_blank else 0

    pr.attempts_count += 1
    pr.interior_coverage_pct = max(int(pr.interior_coverage_pct or 0), int(payload.interior_coverage_pct))
    pr.outside_spill_ratio = float(payload.outside_spill_ratio)
    if accepted:
        pr.best_score = max(int(pr.best_score or 0), effective_score)

    saved_art_out: StudentArtworkOut | None = None
    xp_earned = 0
    coins_earned = 0

    if accepted:
        existing_art = db.execute(
            select(FunStudentArtwork)
            .where(
                FunStudentArtwork.student_id == sid,
                FunStudentArtwork.template_code == tpl.code,
                FunStudentArtwork.mode == "colouring",
            )
            .order_by(FunStudentArtwork.id.desc())
            .limit(1)
        ).scalar_one_or_none()

        if not pr.completed:
            pr.completed = True
            pr.completed_at = datetime.now(timezone.utc)
            xp_earned = 20
            coins_earned = 10
            pr.xp_awarded += xp_earned
            pr.coins_awarded += coins_earned
            msg = f"Round completed ({effective_score}/100)! +{xp_earned} XP & +{coins_earned} Dino Coins!"
        else:
            msg = f"Awesome colouring ({effective_score}/100)! Artwork updated."

        if existing_art is None:
            existing_art = FunStudentArtwork(
                student_id=sid,
                title=tpl.title,
                mode="colouring",
                template_code=tpl.code,
                canvas_data=payload.canvas_data,
                thumbnail_url=payload.thumbnail_url,
                xp_awarded=0,
                coins_awarded=0,
            )
            db.add(existing_art)
            db.flush()
        else:
            existing_art.canvas_data = payload.canvas_data
            existing_art.thumbnail_url = payload.thumbnail_url

        saved_art_out = StudentArtworkOut(
            id=existing_art.id,
            title=existing_art.title,
            mode=existing_art.mode,
            template_code=existing_art.template_code,
            canvas_data=existing_art.canvas_data,
            thumbnail_url=existing_art.thumbnail_url,
            xp_awarded=existing_art.xp_awarded,
            coins_awarded=existing_art.coins_awarded,
            created_at=existing_art.created_at,
            updated_at=existing_art.updated_at,
        )
    else:
        if not not_blank:
            msg = "Your canvas looks empty! Fill colours inside the picture before tapping Done."
        elif payload.outside_spill_ratio > 0.65:
            msg = "Try keeping most of your colours neatly inside the outline shapes!"
        else:
            msg = f"Nice start ({effective_score}/100)! Colour a few more parts inside to complete this round."

    summary, _, _ = sync_student_rewards_and_progress(db, sid, cls)
    db.commit()

    return DrawingRoundCompleteResponse(
        accepted=accepted,
        completed=bool(pr.completed),
        score=effective_score,
        best_score=int(pr.best_score or 0),
        next_round_code=next_round_code if accepted else None,
        artwork=saved_art_out,
        reward=FunRewardResult(
            xp_earned=xp_earned,
            coins_earned=coins_earned,
            coins_balance=summary.coins_balance,
            total_xp=summary.total_xp,
            level=summary.level,
            message=msg,
        ),
    )


@router.post("/stories/{story_id}/quiz", response_model=StoryQuizSubmitResponse)
def submit_story_quiz(
    story_id: int,
    payload: StoryQuizSubmitRequest,
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
) -> StoryQuizSubmitResponse:
    sid, cls = _student_ctx(student)
    st = db.get(FunStory, story_id)
    if st is None or not st.is_published:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Story not found.")

    questions = db.execute(
        select(FunStoryQuizQuestion)
        .where(FunStoryQuizQuestion.story_id == story_id)
        .order_by(FunStoryQuizQuestion.question_order.asc())
    ).scalars().all()
    if not questions:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No quiz questions found.")

    correct = 0
    for idx, q in enumerate(questions):
        sel = payload.selected_indices[idx] if idx < len(payload.selected_indices) else -1
        if sel == q.correct_index:
            correct += 1

    total = len(questions)
    score_pct = round((correct / total) * 100)
    passed = score_pct >= 60

    pr = db.execute(
        select(FunStudentStoryProgress).where(
            FunStudentStoryProgress.student_id == sid,
            FunStudentStoryProgress.story_id == story_id,
        )
    ).scalar_one_or_none()
    if pr is None:
        pr = FunStudentStoryProgress(
            student_id=sid,
            story_id=story_id,
            last_page_number=1,
            read_completed=True,
            quiz_completed=False,
            quiz_score_percent=0,
            xp_awarded=0,
            coins_awarded=0,
        )
        db.add(pr)

    pr.read_completed = True
    pr.quiz_score_percent = max(pr.quiz_score_percent, score_pct)
    xp_earned = 0
    coins_earned = 0
    if passed and not pr.quiz_completed:
        pr.quiz_completed = True
        xp_earned = 30
        coins_earned = 15
        pr.xp_awarded += xp_earned
        pr.coins_awarded += coins_earned
        msg = f"Story Quiz Passed ({score_pct}%)! +{xp_earned} XP & +{coins_earned} Dino Coins!"
    elif passed:
        msg = f"Story Quiz completed again with {score_pct}%!"
    else:
        msg = f"You scored {score_pct}%. Review the story pages and retry for 60%+!"

    summary, _, _ = sync_student_rewards_and_progress(db, sid, cls)
    db.commit()

    return StoryQuizSubmitResponse(
        score_percent=score_pct,
        correct_count=correct,
        total_questions=total,
        passed=passed,
        reward=FunRewardResult(
            xp_earned=xp_earned,
            coins_earned=coins_earned,
            coins_balance=summary.coins_balance,
            total_xp=summary.total_xp,
            level=summary.level,
            message=msg,
        ),
    )


# ── 4. DINO RHYMES ───────────────────────────────────────────────────────────


@router.get("/rhymes", response_model=RhymeListResponse)
def list_fun_rhymes(
    category: str | None = Query(default=None),
    language: str | None = Query(default=None),
    q: str | None = Query(default=None),
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
) -> RhymeListResponse:
    ensure_fun_zone_seeded(db)
    sid, cls = _student_ctx(student)

    stmt = select(FunRhyme).where(
        FunRhyme.is_published.is_(True),
        FunRhyme.class_min <= cls,
        FunRhyme.class_max >= cls,
    )
    if category and category != "all":
        stmt = stmt.where(FunRhyme.category == category)
    if language and language in ("en", "ta"):
        stmt = stmt.where(FunRhyme.language == language)
    if q and q.strip():
        pat = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                FunRhyme.title.ilike(pat),
                FunRhyme.tamil_title.ilike(pat),
                FunRhyme.description.ilike(pat),
                FunRhyme.category.ilike(pat),
            )
        )

    rhymes = db.execute(stmt.order_by(FunRhyme.sort_order.asc(), FunRhyme.id.asc())).scalars().all()
    prog_by_id = {
        p.rhyme_id: p
        for p in db.execute(
            select(FunStudentRhymeProgress).where(FunStudentRhymeProgress.student_id == sid)
        ).scalars().all()
    }

    out: list[RhymeOut] = []
    completed_cnt = 0
    for rh in rhymes:
        pr = prog_by_id.get(rh.id)
        if pr and pr.listened_completed:
            completed_cnt += 1
        out.append(
            rhyme_to_out(
                rh,
                pr=pr,
                effective_video_url=rh.video_url or f"/student/fun-zone/media/rhyme_cartoon/{rh.code}.mp4",
            )
        )

    summary, _, _ = sync_student_rewards_and_progress(db, sid, cls)
    db.commit()

    return RhymeListResponse(
        rhymes=out,
        completed_count=completed_cnt,
        coins_balance=summary.coins_balance,
        total_xp=summary.total_xp,
        level=summary.level,
    )


@router.post("/rhymes/{rhyme_id}/progress", response_model=FunRewardResult)
def save_rhyme_progress(
    rhyme_id: int,
    payload: RhymeProgressRequest,
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
) -> FunRewardResult:
    sid, cls = _student_ctx(student)
    rh = db.get(FunRhyme, rhyme_id)
    if rh is None or not rh.is_published:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Rhyme not found.")

    pr = db.execute(
        select(FunStudentRhymeProgress).where(
            FunStudentRhymeProgress.student_id == sid,
            FunStudentRhymeProgress.rhyme_id == rhyme_id,
        )
    ).scalar_one_or_none()
    if pr is None:
        pr = FunStudentRhymeProgress(
            student_id=sid,
            rhyme_id=rhyme_id,
            listened_completed=False,
            sing_along_completed=False,
            play_count=0,
            xp_awarded=0,
            coins_awarded=0,
        )
        db.add(pr)

    pr.play_count += 1
    xp_earned = 0
    coins_earned = 0
    msg = f"Enjoyed '{rh.title}'!"

    if payload.listened_completed and not pr.listened_completed:
        pr.listened_completed = True
        xp_earned += 20
        coins_earned += 10
    if payload.sing_along_completed and not pr.sing_along_completed:
        pr.sing_along_completed = True
        xp_earned += 10
        coins_earned += 5

    if xp_earned > 0:
        pr.xp_awarded += xp_earned
        pr.coins_awarded += coins_earned
        msg = f"Completed rhyme '{rh.title}'! +{xp_earned} XP & +{coins_earned} Dino Coins!"

    summary, _, _ = sync_student_rewards_and_progress(db, sid, cls)
    db.commit()

    return FunRewardResult(
        xp_earned=xp_earned,
        coins_earned=coins_earned,
        coins_balance=summary.coins_balance,
        total_xp=summary.total_xp,
        level=summary.level,
        message=msg,
    )
