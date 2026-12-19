from datetime import datetime, timezone
import hashlib
import logging
from pathlib import Path
import shutil
import threading
import time
from typing import Any
from uuid import uuid4

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Response,
    UploadFile,
    status,
)
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.rate_limit import enforce_rate_limit
from app.core.security import require_admin
from app.db.session import SessionLocal, get_db
from app.models.study import AIStudyNote, Chapter, StudyMaterial, Subject
from app.schemas.study import (
    AIStudyNoteOut,
    AIStudyNoteUpdate,
    ChapterCreate,
    ChapterOut,
    DiagramSpec,
    DirectPdfUpdateRequest,
    ExamQAItem,
    FormulaItem,
    GenerateNotesResponse,
    GenerateSmartNotesRequest,
    HeadingInventoryItem,
    MaterialExtractedTextUpdate,
    MaterialStatusOut,
    MindMapSpec,
    PublishToggleRequest,
    QualityReportOut,
    RejectNoteRequest,
    StudyLanguage,
    StudyMaterialOut,
    SubjectCreate,
    SubjectOut,
)
from app.services.ai_notes import (
    GeminiQuotaPausedError,
    StickyNoteDraft,
    format_generation_method_label,
    run_smart_notes_pipeline,
    verify_heading_coverage,
)
from app.services.blob_storage import load_material_blob_bytes, save_material_blob
from app.services.study_catalog import ensure_board_subjects_seeded

logger = logging.getLogger("dinospeak.admin_study")
router = APIRouter(prefix="/admin", tags=["admin-study"])

_active_generation_lock = threading.Lock()
_active_material_jobs: set[int] = set()


def _count_pdf_pages(pdf_bytes: bytes) -> int:
    import pymupdf as fitz

    with fitz.open(stream=pdf_bytes, filetype="pdf") as doc:
        return max(1, int(doc.page_count))


def _save_pdf_bytes_and_count(
    pdf_bytes: bytes,
    directory: Path,
    filename: str,
    *,
    db: Session | None = None,
    material_id: int | None = None,
    blob_kind: str | None = None,
) -> int:
    if db is not None and material_id is not None and blob_kind:
        save_material_blob(
            db,
            material_id=material_id,
            blob_kind=blob_kind,
            filename=filename,
            file_bytes=pdf_bytes,
            local_dir=directory,
        )
    else:
        directory.mkdir(parents=True, exist_ok=True)
        target = directory / filename
        target.write_bytes(file_bytes := pdf_bytes)
        _ = file_bytes
    return _count_pdf_pages(pdf_bytes)


def _draft_from_note_model(note: AIStudyNote) -> StickyNoteDraft:
    return StickyNoteDraft(
        title=note.title,
        summary=note.summary,
        keywords=list(note.keywords or []),
        definitions=list(note.definitions or []),
        examples=list(note.examples or []),
        color_theme=note.color_theme,  # type: ignore[arg-type]
        section_type=note.section_type,  # type: ignore[arg-type]
        language=note.language,  # type: ignore[arg-type]
        source_pages=[int(p) for p in (note.source_pages or [])],
        formulas=[FormulaItem.model_validate(f) for f in (note.formulas or [])],
        exam_qas=[ExamQAItem.model_validate(q) for q in (note.exam_qas or [])],
        mind_map=MindMapSpec.model_validate(note.mind_map) if note.mind_map else None,
        diagram_spec=DiagramSpec.model_validate(note.diagram_spec) if note.diagram_spec else None,
    )


def _build_quality_report_out(material: StudyMaterial) -> QualityReportOut:
    raw = dict(material.quality_report or {})
    status_val = material.verification_status or "pending"
    raw.setdefault("status", status_val)
    raw.setdefault("overall_status", status_val)
    raw.setdefault("is_fallback_only", bool(material.is_fallback_only))
    try:
        return QualityReportOut.model_validate(raw)
    except Exception:
        return QualityReportOut(
            status=status_val,  # type: ignore[arg-type]
            overall_status=status_val,  # type: ignore[arg-type]
            summary=material.verification_summary or "",
            can_publish=(status_val in {"pass", "warning"}),
            is_fallback_only=bool(material.is_fallback_only),
        )


def _invalidate_verification(material: StudyMaterial, reason: str) -> None:
    material.verification_status = "pending"
    material.verified_at = None
    material.verified_generated_version = None
    material.verification_summary = reason
    rep = dict(material.quality_report or {})
    rep["status"] = "pending"
    rep["overall_status"] = "pending"
    rep["can_publish"] = False
    material.quality_report = rep


def _run_and_save_verification(
    *,
    material: StudyMaterial,
    subject: Subject,
    chapter: Chapter,
    notes: list[AIStudyNote],
    pdf_bytes: bytes | None,
    settings: Settings,
) -> tuple[dict[str, Any], str, str]:
    from app.services.notes_verifier import verify_smart_notes

    material.is_fallback_only = (material.ai_engine_used or "").lower().startswith("local")
    report, v_status, v_summary = verify_smart_notes(
        material=material,
        subject=subject,
        chapter=chapter,
        notes=notes,
        generated_pdf_bytes=pdf_bytes,
        settings=settings,
    )
    material.verification_status = v_status
    material.quality_report = report
    material.verification_summary = v_summary
    material.verified_at = datetime.now(timezone.utc)
    material.verified_generated_version = material.generated_pdf_filename
    return report, v_status, v_summary


def _refresh_generated_pdf_and_coverage(
    *,
    db: Session,
    material: StudyMaterial,
    subject: Subject,
    chapter: Chapter,
    settings: Settings,
) -> list[AIStudyNote]:
    notes = list(
        db.execute(
            select(AIStudyNote)
            .where(AIStudyNote.material_id == material.id)
            .order_by(AIStudyNote.note_order.asc())
        )
        .scalars()
        .all()
    )
    if not notes:
        material.generated_page_count = 0
        material.covered_headings_count = 0
        material.heading_coverage_percent = 0
        _invalidate_verification(material, "No Smart Notes remain for this material.")
        return []

    _invalidate_verification(material, "Refreshing verification after edits...")
    drafts = [_draft_from_note_model(n) for n in notes]
    updated_inv, covered_cnt, total_h, coverage_pct, missing_topics = verify_heading_coverage(
        list(material.heading_inventory or []),
        drafts,
    )
    material.heading_inventory = updated_inv
    material.total_headings_count = total_h
    material.covered_headings_count = covered_cnt
    material.heading_coverage_percent = coverage_pct
    material.missing_topics = missing_topics

    from app.services.pdf_exporter import render_handwritten_notebook_pdf

    pdf_bytes = render_handwritten_notebook_pdf(
        material=material,
        subject=subject,
        chapter=chapter,
        notes=notes,
    )
    old_generated = material.generated_pdf_filename
    new_filename = f"mat_{material.id}_v{int(time.time() * 1000)}.pdf"
    gen_dir = Path(settings.GENERATED_PDF_DIR)
    gen_pages = _save_pdf_bytes_and_count(
        pdf_bytes,
        gen_dir,
        new_filename,
        db=db,
        material_id=material.id,
        blob_kind="generated_pdf",
    )

    if old_generated and old_generated != new_filename:
        (gen_dir / old_generated).unlink(missing_ok=True)

    material.generated_pdf_filename = new_filename
    material.generated_page_count = gen_pages
    _run_and_save_verification(
        material=material,
        subject=subject,
        chapter=chapter,
        notes=notes,
        pdf_bytes=pdf_bytes,
        settings=settings,
    )
    return notes


def _sync_published_snapshot(
    *,
    db: Session,
    material: StudyMaterial,
    subject: Subject,
    chapter: Chapter,
    settings: Settings,
) -> None:
    published_notes = list(
        db.execute(
            select(AIStudyNote)
            .where(
                AIStudyNote.material_id == material.id,
                AIStudyNote.is_published.is_(True),
                AIStudyNote.approval_status != "rejected",
            )
            .order_by(AIStudyNote.note_order.asc())
        )
        .scalars()
        .all()
    )
    if not published_notes:
        material.is_published = False
        material.published_at = None
        return

    from app.services.pdf_exporter import render_handwritten_notebook_pdf

    pdf_bytes = render_handwritten_notebook_pdf(
        material=material,
        subject=subject,
        chapter=chapter,
        notes=published_notes,
    )
    next_version = (material.published_version or 0) + 1
    pub_filename = f"mat_{material.id}_pub_v{next_version}.pdf"
    pub_dir = Path(settings.PUBLISHED_PDF_DIR)
    pub_pages = _save_pdf_bytes_and_count(
        pdf_bytes,
        pub_dir,
        pub_filename,
        db=db,
        material_id=material.id,
        blob_kind="published_pdf",
    )

    old_pub = material.published_pdf_filename
    if old_pub and old_pub != pub_filename:
        (pub_dir / old_pub).unlink(missing_ok=True)

    material.published_pdf_filename = pub_filename
    material.published_page_count = pub_pages
    material.published_version = next_version
    material.is_published = True
    if material.published_at is None:
        material.published_at = datetime.now(timezone.utc)


def _material_to_out(
    material: StudyMaterial,
    subject: Subject,
    chapter: Chapter,
    notes_count: int,
    published_count: int,
) -> StudyMaterialOut:
    preview = material.extracted_text[:450]
    if len(material.extracted_text) > 450:
        preview = f"{preview}..."
    inventory = [
        HeadingInventoryItem.model_validate(item)
        for item in (material.heading_inventory or [])
        if isinstance(item, dict) and item.get("heading")
    ]
    return StudyMaterialOut(
        id=material.id,
        class_level=material.class_level,
        subject_id=material.subject_id,
        subject_name=subject.name,
        chapter_id=material.chapter_id,
        chapter_number=chapter.chapter_number,
        chapter_title=chapter.title,
        title=material.title,
        original_filename=material.original_filename,
        file_size_bytes=material.file_size_bytes,
        page_count=material.page_count,
        extracted_text_preview=preview,
        extracted_text=material.extracted_text[:60000],
        education_board=material.education_board,
        language=material.language,  # type: ignore[arg-type]
        processing_stage=material.processing_stage,  # type: ignore[arg-type]
        processing_error=material.processing_error,
        ai_engine_used=material.ai_engine_used,
        is_scanned_pdf=material.is_scanned_pdf,
        rendered_page_count=material.rendered_page_count,
        processed_page_count=material.processed_page_count,
        generated_page_count=material.generated_page_count,
        published_page_count=material.published_page_count,
        published_version=material.published_version,
        heading_inventory=inventory,
        total_headings_count=material.total_headings_count,
        covered_headings_count=material.covered_headings_count,
        heading_coverage_percent=material.heading_coverage_percent,
        missing_topics=list(material.missing_topics or []),
        progress_percent=material.progress_percent,
        generation_status=material.generation_status,
        generation_stage_label=material.generation_stage_label,
        generation_method_label=format_generation_method_label(material.ai_engine_used),
        is_published=material.is_published,
        published_at=material.published_at,
        verification_status=material.verification_status,  # type: ignore[arg-type]
        verification_summary=material.verification_summary,
        verified_at=material.verified_at,
        is_fallback_only=material.is_fallback_only,
        quality_report=_build_quality_report_out(material),
        notes_count=notes_count,
        published_notes_count=published_count,
        uploaded_by=material.uploaded_by,
        created_at=material.created_at,
    )


def _note_to_out(
    note: AIStudyNote,
    subject: Subject,
    chapter: Chapter,
) -> AIStudyNoteOut:
    return AIStudyNoteOut(
        id=note.id,
        material_id=note.material_id,
        class_level=note.class_level,
        subject_id=note.subject_id,
        subject_name=subject.name,
        chapter_id=note.chapter_id,
        chapter_number=chapter.chapter_number,
        chapter_title=chapter.title,
        note_order=note.note_order,
        title=note.title,
        summary=note.summary,
        keywords=list(note.keywords or []),
        definitions=list(note.definitions or []),
        examples=list(note.examples or []),
        color_theme=note.color_theme,  # type: ignore[arg-type]
        section_type=note.section_type,  # type: ignore[arg-type]
        language=note.language,  # type: ignore[arg-type]
        source_pages=[int(p) for p in (note.source_pages or [])],
        formulas=[FormulaItem.model_validate(f) for f in (note.formulas or [])],
        exam_qas=[ExamQAItem.model_validate(q) for q in (note.exam_qas or [])],
        mind_map=MindMapSpec.model_validate(note.mind_map) if note.mind_map else None,
        diagram_spec=DiagramSpec.model_validate(note.diagram_spec) if note.diagram_spec else None,
        approval_status=note.approval_status,  # type: ignore[arg-type]
        review_feedback=note.review_feedback,
        ai_provider=note.ai_provider,
        is_published=note.is_published,
        published_at=note.published_at,
        created_at=note.created_at,
        updated_at=note.updated_at,
    )


@router.get("/subjects", response_model=list[SubjectOut])
def list_subjects(
    class_level: int | None = Query(default=None, ge=1, le=12),
    education_board: str | None = Query(default=None, max_length=64),
    seed_defaults: bool = Query(default=False),
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> list[SubjectOut]:
    if seed_defaults and class_level is not None and education_board:
        ensure_board_subjects_seeded(
            db,
            class_level=class_level,
            education_board=education_board,
        )

    stmt = select(Subject)
    if class_level is not None:
        stmt = stmt.where(Subject.class_level == class_level)
    if education_board:
        stmt = stmt.where(Subject.education_board == education_board.strip())
    stmt = stmt.order_by(Subject.class_level.asc(), Subject.name.asc())
    return [SubjectOut.model_validate(s) for s in db.execute(stmt).scalars().all()]


@router.post("/subjects/seed-board", response_model=list[SubjectOut])
def seed_board_subjects(
    class_level: int = Query(..., ge=1, le=12),
    education_board: str = Query(default="Tamil Nadu State Board", min_length=2, max_length=64),
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> list[SubjectOut]:
    """Idempotently populate standard Class 1-12 board subjects into PostgreSQL."""
    rows = ensure_board_subjects_seeded(
        db,
        class_level=class_level,
        education_board=education_board,
    )
    return [SubjectOut.model_validate(s) for s in rows]


@router.post(
    "/subjects",
    response_model=SubjectOut,
    status_code=status.HTTP_201_CREATED,
)
def create_subject(
    payload: SubjectCreate,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> SubjectOut:
    subject = Subject(
        class_level=payload.class_level,
        name=payload.name,
        education_board=payload.education_board,
        description=payload.description.strip() if payload.description else None,
    )
    db.add(subject)
    try:
        db.commit()
        db.refresh(subject)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Subject '{payload.name}' already exists for Class {payload.class_level} ({payload.education_board}).",
        ) from exc
    return SubjectOut.model_validate(subject)


@router.get("/chapters", response_model=list[ChapterOut])
def list_chapters(
    subject_id: int = Query(..., ge=1),
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> list[ChapterOut]:
    stmt = (
        select(Chapter)
        .where(Chapter.subject_id == subject_id)
        .order_by(Chapter.chapter_number.asc())
    )
    return [ChapterOut.model_validate(c) for c in db.execute(stmt).scalars().all()]


@router.post(
    "/chapters",
    response_model=ChapterOut,
    status_code=status.HTTP_201_CREATED,
)
def create_chapter(
    payload: ChapterCreate,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> ChapterOut:
    subject = db.get(Subject, payload.subject_id)
    if subject is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Subject not found.",
        )

    chapter = Chapter(
        subject_id=payload.subject_id,
        chapter_number=payload.chapter_number,
        title=payload.title,
    )
    db.add(chapter)
    try:
        db.commit()
        db.refresh(chapter)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Chapter {payload.chapter_number} already exists for this subject.",
        ) from exc
    return ChapterOut.model_validate(chapter)


def _generate_and_persist_notes(
    *,
    db: Session,
    material: StudyMaterial,
    subject: Subject,
    chapter: Chapter,
    settings: Settings,
    reuse_chunk_cache: bool = True,
    allow_fallback: bool = True,
) -> tuple[list[AIStudyNote], str]:
    material.processing_stage = "analyzing"
    material.generation_status = "running"
    material.generation_stage_label = "Stage 3/10: Analyzing full PDF & building heading map..."
    material.progress_percent = 22
    material.processing_error = None
    db.commit()

    rendered_dir = Path(settings.RENDERED_PAGES_DIR) / f"material_{material.id}"
    scanned_dir = rendered_dir if rendered_dir.exists() else None
    stored_path = Path(settings.UPLOAD_DIR) / material.stored_filename

    # Refresh headings cleanly from source PDF when regenerating OR upgrading noisy legacy headings
    uploaded_bytes = load_material_blob_bytes(
        db,
        material_id=material.id,
        blob_kind="uploaded_pdf",
        filename=material.stored_filename,
        local_dir=Path(settings.UPLOAD_DIR),
    )
    if uploaded_bytes and (
        not reuse_chunk_cache
        or not material.extracted_pages
        or (material.total_headings_count or 0) > 60
    ):
        from app.services.pdf_extractor import extract_pdf_with_pymupdf

        extraction = extract_pdf_with_pymupdf(uploaded_bytes)
        material.page_count = extraction.page_count
        material.extracted_text = extraction.combined_text
        material.is_scanned_pdf = extraction.is_scanned_pdf
        material.rendered_page_count = extraction.rendered_page_count
        material.extracted_pages = [p.to_metadata_dict() for p in extraction.pages]
        material.heading_inventory = extraction.heading_inventory
        material.total_headings_count = len(extraction.heading_inventory)
        db.commit()

    existing_cache = dict(material.chunk_cache or {}) if reuse_chunk_cache else None

    def _on_stage(
        stage: str,
        label: str,
        pct: int,
        proc_pages: int,
        cache: dict[str, Any],
    ) -> None:
        material.processing_stage = stage
        material.generation_stage_label = label
        material.progress_percent = max(0, min(98, int(pct)))
        material.processed_page_count = max(material.processed_page_count or 0, int(proc_pages))
        material.chunk_cache = dict(cache)
        db.commit()

    try:
        pipeline_out = run_smart_notes_pipeline(
            extracted_text=material.extracted_text,
            subject_name=subject.name,
            chapter_title=chapter.title,
            class_level=material.class_level,
            settings=settings,
            education_board=material.education_board,
            language=material.language,  # type: ignore[arg-type]
            pages_metadata=list(material.extracted_pages or []),
            existing_inventory=list(material.heading_inventory or []),
            existing_chunk_cache=existing_cache,
            is_scanned_pdf=material.is_scanned_pdf,
            rendered_page_count=material.rendered_page_count,
            scanned_dir=scanned_dir,
            allow_fallback=allow_fallback,
            on_stage=_on_stage,
        )
    except GeminiQuotaPausedError as paused:
        material.processing_stage = "paused_quota"
        material.generation_status = "paused_quota"
        material.processing_error = str(paused)
        material.generation_stage_label = (
            f"Paused (Free-Tier Limit) at {paused.processed_pages}/{paused.total_pages} pages — "
            f"Resume or use Local Fallback"
        )
        material.processed_page_count = paused.processed_pages
        material.progress_percent = max(
            15,
            min(90, int((paused.completed_chunks / max(1, paused.total_chunks)) * 80)),
        )
        material.chunk_cache = dict(paused.chunk_cache)
        db.commit()
        raise

    material.processing_stage = "rendering"
    material.generation_stage_label = "Stage 9/10: Rendering colourful handwritten Smart Notes PDF..."
    material.progress_percent = 92
    material.ai_engine_used = pipeline_out.engine
    material.processed_page_count = pipeline_out.processed_page_count
    material.heading_inventory = pipeline_out.heading_inventory
    material.total_headings_count = pipeline_out.total_headings_count
    material.covered_headings_count = pipeline_out.covered_headings_count
    material.heading_coverage_percent = pipeline_out.heading_coverage_percent
    material.missing_topics = pipeline_out.missing_topics
    material.chunk_cache = pipeline_out.chunk_cache
    db.execute(delete(AIStudyNote).where(AIStudyNote.material_id == material.id))

    created_notes: list[AIStudyNote] = []
    for idx, draft in enumerate(pipeline_out.drafts, start=1):
        note = AIStudyNote(
            material_id=material.id,
            class_level=material.class_level,
            subject_id=material.subject_id,
            chapter_id=material.chapter_id,
            note_order=idx,
            title=draft.title,
            summary=draft.summary,
            keywords=draft.keywords,
            definitions=draft.definitions,
            examples=draft.examples,
            color_theme=draft.color_theme,
            section_type=draft.section_type,
            language=draft.language,
            source_pages=draft.source_pages,
            formulas=[f.model_dump() for f in draft.formulas],
            exam_qas=[q.model_dump() for q in draft.exam_qas],
            mind_map=draft.mind_map.model_dump() if draft.mind_map else None,
            diagram_spec=draft.diagram_spec.model_dump() if draft.diagram_spec else None,
            approval_status="pending_review",
            review_feedback=None,
            ai_provider=pipeline_out.engine,
            is_published=False,
            published_at=None,
        )
        db.add(note)
        created_notes.append(note)

    db.flush()

    from app.services.pdf_exporter import render_handwritten_notebook_pdf

    pdf_bytes = render_handwritten_notebook_pdf(
        material=material,
        subject=subject,
        chapter=chapter,
        notes=created_notes,
    )
    old_generated = material.generated_pdf_filename
    new_filename = f"mat_{material.id}_v{int(time.time() * 1000)}.pdf"
    gen_dir = Path(settings.GENERATED_PDF_DIR)
    gen_pages = _save_pdf_bytes_and_count(
        pdf_bytes,
        gen_dir,
        new_filename,
        db=db,
        material_id=material.id,
        blob_kind="generated_pdf",
    )
    if old_generated and old_generated != new_filename:
        (gen_dir / old_generated).unlink(missing_ok=True)

    material.generated_pdf_filename = new_filename
    material.generated_page_count = gen_pages
    _run_and_save_verification(
        material=material,
        subject=subject,
        chapter=chapter,
        notes=created_notes,
        pdf_bytes=pdf_bytes,
        settings=settings,
    )
    material.is_published = False
    material.published_at = None
    material.processing_stage = "completed"
    material.generation_status = "ready"
    material.progress_percent = 100
    material.generation_stage_label = f"Stage 10/10: Verified ({material.verification_status.upper()}) & Ready"
    material.processing_error = None
    db.commit()
    for note in created_notes:
        db.refresh(note)
    return created_notes, pipeline_out.engine


def _run_generation_background(
    material_id: int,
    *,
    reuse_chunk_cache: bool,
    allow_fallback: bool,
) -> None:
    """Execute Smart Notes generation inside an isolated DB session safely."""
    settings = get_settings()
    try:
        with SessionLocal() as bg_db:
            row = bg_db.execute(
                select(StudyMaterial, Subject, Chapter)
                .join(Subject, StudyMaterial.subject_id == Subject.id)
                .join(Chapter, StudyMaterial.chapter_id == Chapter.id)
                .where(StudyMaterial.id == material_id)
            ).first()
            if row is None:
                return
            material, subject, chapter = row
            try:
                _generate_and_persist_notes(
                    db=bg_db,
                    material=material,
                    subject=subject,
                    chapter=chapter,
                    settings=settings,
                    reuse_chunk_cache=reuse_chunk_cache,
                    allow_fallback=allow_fallback,
                )
            except GeminiQuotaPausedError:
                pass
            except Exception as exc:
                logger.exception("Background generation failed for material_id=%s", material_id)
                bg_db.rollback()
                mat = bg_db.get(StudyMaterial, material_id)
                if mat is not None:
                    mat.processing_stage = "failed"
                    mat.generation_status = "failed"
                    mat.processing_error = str(exc)
                    mat.generation_stage_label = f"Generation failed: {str(exc)[:180]}"
                    bg_db.commit()
    finally:
        with _active_generation_lock:
            _active_material_jobs.discard(material_id)


@router.post(
    "/materials/upload",
    response_model=StudyMaterialOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(enforce_rate_limit("admin_upload", 30))],
)
async def upload_study_material(
    class_level: int = Form(..., ge=1, le=12),
    subject_id: int = Form(..., ge=1),
    chapter_id: int = Form(..., ge=1),
    title: str = Form(..., min_length=2, max_length=200),
    education_board: str = Form(default="CBSE", max_length=64),
    language: StudyLanguage = Form(default="english"),
    auto_generate: bool = Form(default=True),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    admin: dict[str, Any] = Depends(require_admin),
    settings: Settings = Depends(get_settings),
) -> StudyMaterialOut:
    subject = db.get(Subject, subject_id)
    if subject is None or subject.class_level != class_level:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Selected subject does not belong to the chosen class.",
        )

    chapter = db.get(Chapter, chapter_id)
    if chapter is None or chapter.subject_id != subject_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Selected chapter does not belong to the chosen subject.",
        )

    original_name = Path(file.filename or "study-material.pdf").name
    if not original_name.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only PDF files (.pdf) are allowed.",
        )

    allowed_mimes = {
        "application/pdf",
        "application/x-pdf",
        "application/octet-stream",
        "binary/octet-stream",
    }
    content_type = (file.content_type or "").split(";", 1)[0].strip().lower()
    if content_type and content_type not in allowed_mimes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid file type. Only valid PDF documents are supported.",
        )

    max_bytes = settings.MAX_PDF_SIZE_MB * 1024 * 1024
    file_bytes = await file.read()
    if not file_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded PDF file is empty.",
        )
    if len(file_bytes) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"PDF file exceeds maximum size of {settings.MAX_PDF_SIZE_MB} MB.",
        )

    try:
        from app.services.pdf_extractor import extract_pdf_with_pymupdf, save_rendered_page_images

        extraction = extract_pdf_with_pymupdf(file_bytes)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    upload_dir = Path(settings.UPLOAD_DIR)
    upload_dir.mkdir(parents=True, exist_ok=True)
    stored_filename = f"{uuid4().hex}.pdf"
    target_path = upload_dir / stored_filename
    target_path.write_bytes(file_bytes)

    file_sha256 = hashlib.sha256(file_bytes).hexdigest()
    clean_board = " ".join(education_board.strip().split()) or subject.education_board
    material = StudyMaterial(
        class_level=class_level,
        subject_id=subject_id,
        chapter_id=chapter_id,
        title=" ".join(title.strip().split()),
        original_filename=original_name,
        stored_filename=stored_filename,
        file_size_bytes=len(file_bytes),
        page_count=extraction.page_count,
        file_sha256=file_sha256,
        extracted_text=extraction.combined_text,
        education_board=clean_board,
        language=language,
        processing_stage="extracting" if auto_generate else "completed",
        is_scanned_pdf=extraction.is_scanned_pdf,
        rendered_page_count=extraction.rendered_page_count,
        processed_page_count=extraction.page_count if not auto_generate else 0,
        heading_inventory=extraction.heading_inventory,
        total_headings_count=len(extraction.heading_inventory),
        covered_headings_count=0,
        heading_coverage_percent=0,
        missing_topics=[],
        progress_percent=18,
        generation_status="running" if auto_generate else "idle",
        generation_stage_label=(
            "Stage 2/10: Extracted PDF text & headings..."
            if auto_generate
            else "PDF uploaded & extracted. Ready to generate Smart Notes."
        ),
        extracted_pages=[p.to_metadata_dict() for p in extraction.pages],
        uploaded_by=str(admin.get("sub", "admin")),
    )
    db.add(material)
    db.commit()
    db.refresh(material)

    save_material_blob(
        db,
        material_id=material.id,
        blob_kind="uploaded_pdf",
        filename=stored_filename,
        file_bytes=file_bytes,
        local_dir=upload_dir,
    )
    db.commit()

    if extraction.rendered_page_count > 0:
        save_rendered_page_images(
            extraction.pages,
            rendered_dir=Path(settings.RENDERED_PAGES_DIR),
            material_id=material.id,
        )

    notes_count = 0
    if auto_generate:
        try:
            created, _ = _generate_and_persist_notes(
                db=db,
                material=material,
                subject=subject,
                chapter=chapter,
                settings=settings,
            )
            notes_count = len(created)
        except GeminiQuotaPausedError:
            pass
        except Exception as exc:
            db.rollback()
            material.processing_stage = "failed"
            material.generation_status = "failed"
            material.processing_error = f"Note generation failed: {exc}"
            material.generation_stage_label = f"Generation failed: {str(exc)[:180]}"
            db.add(material)
            db.commit()

    db.refresh(material)
    logger.info(
        "Admin uploaded PDF id=%s (Class %s, pages=%s, scanned=%s, auto_notes=%s)",
        material.id,
        material.class_level,
        material.page_count,
        material.is_scanned_pdf,
        notes_count,
    )
    return _material_to_out(material, subject, chapter, notes_count, 0)


@router.get("/materials", response_model=list[StudyMaterialOut])
def list_materials(
    class_level: int | None = Query(default=None, ge=1, le=12),
    subject_id: int | None = Query(default=None, ge=1),
    chapter_id: int | None = Query(default=None, ge=1),
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> list[StudyMaterialOut]:
    stmt = (
        select(StudyMaterial, Subject, Chapter)
        .join(Subject, StudyMaterial.subject_id == Subject.id)
        .join(Chapter, StudyMaterial.chapter_id == Chapter.id)
    )
    if class_level is not None:
        stmt = stmt.where(StudyMaterial.class_level == class_level)
    if subject_id is not None:
        stmt = stmt.where(StudyMaterial.subject_id == subject_id)
    if chapter_id is not None:
        stmt = stmt.where(StudyMaterial.chapter_id == chapter_id)

    stmt = stmt.order_by(StudyMaterial.created_at.desc(), StudyMaterial.id.desc())
    rows = db.execute(stmt).all()
    if not rows:
        return []

    material_ids = [mat.id for mat, _, _ in rows]
    note_counts_rows = db.execute(
        select(
            AIStudyNote.material_id,
            func.count(AIStudyNote.id),
            func.count(AIStudyNote.id).filter(AIStudyNote.is_published.is_(True)),
        )
        .where(AIStudyNote.material_id.in_(material_ids))
        .group_by(AIStudyNote.material_id)
    ).all()
    counts_map = {
        int(mid): (int(total), int(pub)) for mid, total, pub in note_counts_rows
    }

    return [
        _material_to_out(
            mat,
            subj,
            chap,
            counts_map.get(mat.id, (0, 0))[0],
            counts_map.get(mat.id, (0, 0))[1],
        )
        for mat, subj, chap in rows
    ]


@router.patch("/materials/{material_id}", response_model=StudyMaterialOut)
def update_material_metadata(
    material_id: int,
    payload: DirectPdfUpdateRequest,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
    settings: Settings = Depends(get_settings),
) -> StudyMaterialOut:
    material = db.get(StudyMaterial, material_id)
    if material is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Study material not found.")

    next_class = payload.class_level if payload.class_level is not None else material.class_level
    next_subject_id = payload.subject_id if payload.subject_id is not None else material.subject_id
    next_chapter_id = payload.chapter_id if payload.chapter_id is not None else material.chapter_id

    subject = db.get(Subject, next_subject_id)
    if subject is None or subject.class_level != next_class:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Selected subject does not match the chosen class level.",
        )
    chapter = db.get(Chapter, next_chapter_id)
    if chapter is None or chapter.subject_id != subject.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Selected chapter does not belong to the chosen subject.",
        )

    material.class_level = next_class
    material.subject_id = subject.id
    material.chapter_id = chapter.id
    if payload.education_board is not None:
        material.education_board = payload.education_board.strip() or material.education_board
    if payload.title is not None and len(payload.title.strip()) >= 2:
        material.title = payload.title.strip()
    if payload.language is not None:
        material.language = payload.language

    notes = list(
        db.execute(select(AIStudyNote).where(AIStudyNote.material_id == material.id))
        .scalars()
        .all()
    )
    for note in notes:
        note.class_level = next_class
        note.subject_id = subject.id
        note.chapter_id = chapter.id
        if payload.language is not None:
            note.language = payload.language

    if material.is_published and notes:
        _sync_published_snapshot(
            db=db,
            material=material,
            subject=subject,
            chapter=chapter,
            settings=settings,
        )

    db.commit()
    db.refresh(material)
    pub_cnt = sum(1 for n in notes if n.is_published)
    return _material_to_out(material, subject, chapter, len(notes), pub_cnt)


@router.delete("/materials/{material_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_material(
    material_id: int,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
    settings: Settings = Depends(get_settings),
) -> None:
    material = db.get(StudyMaterial, material_id)
    if material is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Study material not found.")

    stored_path = Path(settings.UPLOAD_DIR) / material.stored_filename
    gen_path = (
        Path(settings.GENERATED_PDF_DIR) / material.generated_pdf_filename
        if material.generated_pdf_filename
        else None
    )
    pub_path = (
        Path(settings.PUBLISHED_PDF_DIR) / material.published_pdf_filename
        if material.published_pdf_filename
        else None
    )
    rendered_dir = Path(settings.RENDERED_PAGES_DIR) / f"material_{material.id}"
    db.delete(material)
    db.commit()
    if stored_path.exists():
        stored_path.unlink(missing_ok=True)
    if gen_path and gen_path.exists():
        gen_path.unlink(missing_ok=True)
    if pub_path and pub_path.exists():
        pub_path.unlink(missing_ok=True)
    if rendered_dir.exists():
        shutil.rmtree(rendered_dir, ignore_errors=True)


@router.get("/materials/{material_id}/status", response_model=MaterialStatusOut)
def get_material_processing_status(
    material_id: int,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> MaterialStatusOut:
    material = db.get(StudyMaterial, material_id)
    if material is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Study material not found.")
    counts = db.execute(
        select(
            func.count(AIStudyNote.id),
            func.count(AIStudyNote.id).filter(AIStudyNote.is_published.is_(True)),
        ).where(AIStudyNote.material_id == material_id)
    ).one()
    return MaterialStatusOut(
        material_id=material.id,
        processing_stage=material.processing_stage,  # type: ignore[arg-type]
        processing_error=material.processing_error,
        ai_engine_used=material.ai_engine_used,
        is_scanned_pdf=material.is_scanned_pdf,
        page_count=material.page_count,
        rendered_page_count=material.rendered_page_count,
        processed_page_count=material.processed_page_count,
        generated_page_count=material.generated_page_count,
        published_page_count=material.published_page_count,
        published_version=material.published_version,
        total_headings_count=material.total_headings_count,
        covered_headings_count=material.covered_headings_count,
        heading_coverage_percent=material.heading_coverage_percent,
        missing_topics=list(material.missing_topics or []),
        progress_percent=material.progress_percent,
        generation_status=material.generation_status,
        generation_stage_label=material.generation_stage_label,
        generation_method_label=format_generation_method_label(material.ai_engine_used),
        is_published=material.is_published,
        published_at=material.published_at,
        verification_status=material.verification_status,  # type: ignore[arg-type]
        verification_summary=material.verification_summary,
        verified_at=material.verified_at,
        is_fallback_only=material.is_fallback_only,
        quality_report=_build_quality_report_out(material),
        notes_count=int(counts[0]),
        published_notes_count=int(counts[1]),
    )


def _execute_generation_endpoint(
    *,
    material_id: int,
    payload: GenerateSmartNotesRequest | None,
    force_full_regenerate: bool,
    background_tasks: BackgroundTasks,
    db: Session,
    settings: Settings,
) -> GenerateNotesResponse:
    row = db.execute(
        select(StudyMaterial, Subject, Chapter)
        .join(Subject, StudyMaterial.subject_id == Subject.id)
        .join(Chapter, StudyMaterial.chapter_id == Chapter.id)
        .where(StudyMaterial.id == material_id)
    ).first()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Study material not found.",
        )

    material, subject, chapter = row
    if payload is not None:
        if payload.language is not None:
            material.language = payload.language
        if payload.education_board is not None and payload.education_board.strip():
            material.education_board = " ".join(payload.education_board.strip().split())

    reuse_cache = False if force_full_regenerate else (payload.resume if payload else True)
    allow_fallback = payload.allow_fallback if payload is not None else True
    run_bg = bool(payload and payload.background)

    if run_bg:
        with _active_generation_lock:
            if material_id in _active_material_jobs:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Smart Notes generation is already running for this document.",
                )
            _active_material_jobs.add(material_id)

        material.processing_stage = "queued"
        material.generation_status = "queued"
        material.progress_percent = 20
        material.generation_stage_label = "Stage 1/10: Queued Smart Notes generation..."
        material.processing_error = None
        db.commit()
        background_tasks.add_task(
            _run_generation_background,
            material_id,
            reuse_chunk_cache=reuse_cache,
            allow_fallback=allow_fallback,
        )
        return GenerateNotesResponse(
            material_id=material.id,
            engine=material.ai_engine_used,
            generation_method_label=format_generation_method_label(material.ai_engine_used),
            generation_status="queued",
            generation_stage_label=material.generation_stage_label,
            progress_percent=material.progress_percent,
            generated_count=0,
            processed_page_count=material.processed_page_count,
            generated_page_count=material.generated_page_count,
            total_headings_count=material.total_headings_count,
            covered_headings_count=material.covered_headings_count,
            heading_coverage_percent=material.heading_coverage_percent,
            missing_topics=list(material.missing_topics or []),
            verification_status=material.verification_status,  # type: ignore[arg-type]
            verification_summary=material.verification_summary,
            is_fallback_only=material.is_fallback_only,
            quality_report=_build_quality_report_out(material),
            notes=[],
        )

    try:
        created_notes, engine = _generate_and_persist_notes(
            db=db,
            material=material,
            subject=subject,
            chapter=chapter,
            settings=settings,
            reuse_chunk_cache=reuse_cache,
            allow_fallback=allow_fallback,
        )
    except GeminiQuotaPausedError as paused:
        return GenerateNotesResponse(
            material_id=material.id,
            engine=material.ai_engine_used,
            generation_method_label=format_generation_method_label(material.ai_engine_used),
            generation_status="paused_quota",
            generation_stage_label=material.generation_stage_label,
            progress_percent=material.progress_percent,
            generated_count=0,
            processed_page_count=paused.processed_pages,
            generated_page_count=material.generated_page_count,
            total_headings_count=material.total_headings_count,
            covered_headings_count=material.covered_headings_count,
            heading_coverage_percent=material.heading_coverage_percent,
            missing_topics=list(material.missing_topics or []),
            verification_status="pending",
            verification_summary="Paused due to quota limit — resume before verification.",
            is_fallback_only=material.is_fallback_only,
            quality_report=_build_quality_report_out(material),
            notes=[],
        )

    return GenerateNotesResponse(
        material_id=material.id,
        engine=engine,
        generation_method_label=format_generation_method_label(engine),
        generation_status=material.generation_status,
        generation_stage_label=material.generation_stage_label,
        progress_percent=material.progress_percent,
        generated_count=len(created_notes),
        processed_page_count=material.processed_page_count,
        generated_page_count=material.generated_page_count,
        total_headings_count=material.total_headings_count,
        covered_headings_count=material.covered_headings_count,
        heading_coverage_percent=material.heading_coverage_percent,
        missing_topics=list(material.missing_topics or []),
        verification_status=material.verification_status,  # type: ignore[arg-type]
        verification_summary=material.verification_summary,
        is_fallback_only=material.is_fallback_only,
        quality_report=_build_quality_report_out(material),
        notes=[_note_to_out(n, subject, chapter) for n in created_notes],
    )


@router.post(
    "/materials/{material_id}/generate-notes",
    response_model=GenerateNotesResponse,
    dependencies=[Depends(enforce_rate_limit("admin_ai_notes", limit_override=20))],
)
def generate_notes_for_material(
    material_id: int,
    background_tasks: BackgroundTasks,
    payload: GenerateSmartNotesRequest | None = None,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
    settings: Settings = Depends(get_settings),
) -> GenerateNotesResponse:
    return _execute_generation_endpoint(
        material_id=material_id,
        payload=payload,
        force_full_regenerate=False,
        background_tasks=background_tasks,
        db=db,
        settings=settings,
    )


@router.post(
    "/materials/{material_id}/regenerate",
    response_model=GenerateNotesResponse,
    dependencies=[Depends(enforce_rate_limit("admin_ai_notes", limit_override=20))],
)
def regenerate_notes_for_material(
    material_id: int,
    background_tasks: BackgroundTasks,
    payload: GenerateSmartNotesRequest | None = None,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
    settings: Settings = Depends(get_settings),
) -> GenerateNotesResponse:
    return _execute_generation_endpoint(
        material_id=material_id,
        payload=payload,
        force_full_regenerate=not bool(payload and payload.regenerate_missing_only),
        background_tasks=background_tasks,
        db=db,
        settings=settings,
    )


@router.post("/materials/{material_id}/retry", response_model=GenerateNotesResponse)
def retry_material_pipeline(
    material_id: int,
    background_tasks: BackgroundTasks,
    payload: GenerateSmartNotesRequest | None = None,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
    settings: Settings = Depends(get_settings),
) -> GenerateNotesResponse:
    row = db.execute(
        select(StudyMaterial, Subject, Chapter)
        .join(Subject, StudyMaterial.subject_id == Subject.id)
        .join(Chapter, StudyMaterial.chapter_id == Chapter.id)
        .where(StudyMaterial.id == material_id)
    ).first()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Study material not found.")

    material, _, _ = row
    uploaded_bytes = load_material_blob_bytes(
        db,
        material_id=material.id,
        blob_kind="uploaded_pdf",
        filename=material.stored_filename,
        local_dir=Path(settings.UPLOAD_DIR),
    )
    if uploaded_bytes:
        from app.services.pdf_extractor import extract_pdf_with_pymupdf, save_rendered_page_images

        extraction = extract_pdf_with_pymupdf(uploaded_bytes)
        material.page_count = extraction.page_count
        material.extracted_text = extraction.combined_text
        material.is_scanned_pdf = extraction.is_scanned_pdf
        material.rendered_page_count = extraction.rendered_page_count
        material.extracted_pages = [p.to_metadata_dict() for p in extraction.pages]
        material.heading_inventory = extraction.heading_inventory
        material.total_headings_count = len(extraction.heading_inventory)
        if extraction.rendered_page_count > 0:
            save_rendered_page_images(
                extraction.pages,
                rendered_dir=Path(settings.RENDERED_PAGES_DIR),
                material_id=material.id,
            )
        db.commit()

    return _execute_generation_endpoint(
        material_id=material_id,
        payload=payload,
        force_full_regenerate=False,
        background_tasks=background_tasks,
        db=db,
        settings=settings,
    )


@router.patch("/materials/{material_id}/extracted-text", response_model=StudyMaterialOut)
def update_material_extracted_text(
    material_id: int,
    payload: MaterialExtractedTextUpdate,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> StudyMaterialOut:
    """Allow authorized admin to edit extracted PDF notes before regenerating Smart Notes."""
    row = db.execute(
        select(StudyMaterial, Subject, Chapter)
        .join(Subject, StudyMaterial.subject_id == Subject.id)
        .join(Chapter, StudyMaterial.chapter_id == Chapter.id)
        .where(StudyMaterial.id == material_id)
    ).first()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Study material not found.")
    material, subject, chapter = row
    cleaned_text = payload.extracted_text.strip()
    material.extracted_text = cleaned_text

    from app.services.ai_notes import _parse_page_blocks, extract_heading_inventory_from_metadata

    page_blocks = _parse_page_blocks(cleaned_text, None)
    material.extracted_pages = page_blocks
    material.page_count = max(1, len(page_blocks))
    inventory = extract_heading_inventory_from_metadata(cleaned_text, page_blocks, None)
    material.heading_inventory = inventory
    material.total_headings_count = len(inventory)
    material.chunk_cache = {}
    _invalidate_verification(
        material,
        "Source extracted text edited — regenerate or Verify Again before publishing.",
    )
    db.commit()
    db.refresh(material)
    counts = db.execute(
        select(
            func.count(AIStudyNote.id),
            func.count(AIStudyNote.id).filter(AIStudyNote.is_published.is_(True)),
        ).where(AIStudyNote.material_id == material_id)
    ).one()
    return _material_to_out(material, subject, chapter, int(counts[0]), int(counts[1]))


@router.post("/materials/{material_id}/verify", response_model=MaterialStatusOut)
def verify_material_notes_endpoint(
    material_id: int,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
    settings: Settings = Depends(get_settings),
) -> MaterialStatusOut:
    """Re-run automatic content, math & PDF rendering verification without modifying published snapshots."""
    row = db.execute(
        select(StudyMaterial, Subject, Chapter)
        .join(Subject, StudyMaterial.subject_id == Subject.id)
        .join(Chapter, StudyMaterial.chapter_id == Chapter.id)
        .where(StudyMaterial.id == material_id)
    ).first()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Study material not found.")
    material, subject, chapter = row
    _refresh_generated_pdf_and_coverage(
        db=db,
        material=material,
        subject=subject,
        chapter=chapter,
        settings=settings,
    )
    db.commit()
    db.refresh(material)
    return get_material_processing_status(material_id=material_id, db=db, _=_)


@router.post(
    "/materials/{material_id}/fix-issues",
    response_model=GenerateNotesResponse,
    dependencies=[Depends(enforce_rate_limit("admin_ai_notes", limit_override=20))],
)
def fix_material_issues_endpoint(
    material_id: int,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
    settings: Settings = Depends(get_settings),
) -> GenerateNotesResponse:
    """Repair detected ordering, math, symbol, ambiguity-flag, and missing content gaps in draft notes."""
    row = db.execute(
        select(StudyMaterial, Subject, Chapter)
        .join(Subject, StudyMaterial.subject_id == Subject.id)
        .join(Chapter, StudyMaterial.chapter_id == Chapter.id)
        .where(StudyMaterial.id == material_id)
    ).first()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Study material not found.")
    material, subject, chapter = row
    try:
        from app.services.notes_verifier import auto_fix_detected_issues

        updated_notes, _, _, _ = auto_fix_detected_issues(
            db=db,
            material=material,
            subject=subject,
            chapter=chapter,
            settings=settings,
            generated_pdf_dir=Path(settings.GENERATED_PDF_DIR),
            uploaded_pdf_dir=Path(settings.UPLOAD_DIR),
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    db.refresh(material)
    for note in updated_notes:
        db.refresh(note)
    return GenerateNotesResponse(
        material_id=material.id,
        engine=material.ai_engine_used,
        generation_method_label=format_generation_method_label(material.ai_engine_used),
        generation_status=material.generation_status,
        generation_stage_label=material.generation_stage_label,
        progress_percent=material.progress_percent,
        generated_count=len(updated_notes),
        processed_page_count=material.processed_page_count,
        generated_page_count=material.generated_page_count,
        total_headings_count=material.total_headings_count,
        covered_headings_count=material.covered_headings_count,
        heading_coverage_percent=material.heading_coverage_percent,
        missing_topics=list(material.missing_topics or []),
        verification_status=material.verification_status,  # type: ignore[arg-type]
        verification_summary=material.verification_summary,
        is_fallback_only=material.is_fallback_only,
        quality_report=_build_quality_report_out(material),
        notes=[_note_to_out(n, subject, chapter) for n in updated_notes],
    )


@router.post("/materials/{material_id}/save-draft", response_model=list[AIStudyNoteOut])
def save_material_notes_as_draft(
    material_id: int,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> list[AIStudyNoteOut]:
    """Save generated Smart Notes strictly as Draft (unpublished and hidden from students)."""
    material = db.get(StudyMaterial, material_id)
    if material is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Study material not found.")

    rows = db.execute(
        select(AIStudyNote, Subject, Chapter)
        .join(Subject, AIStudyNote.subject_id == Subject.id)
        .join(Chapter, AIStudyNote.chapter_id == Chapter.id)
        .where(AIStudyNote.material_id == material_id)
        .order_by(AIStudyNote.note_order.asc())
    ).all()
    if not rows:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No generated notes found for this study material.",
        )
    for note, _, _ in rows:
        note.is_published = False
        note.published_at = None
        note.approval_status = "pending_review"
    material.is_published = False
    material.published_at = None
    db.commit()
    return [_note_to_out(n, s, c) for n, s, c in rows]


@router.get("/materials/{material_id}/export-pdf")
def export_admin_handwritten_pdf(
    material_id: int,
    published_only: bool = Query(default=False),
    inline: bool = Query(default=False),
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
    settings: Settings = Depends(get_settings),
) -> Response:
    row = db.execute(
        select(StudyMaterial, Subject, Chapter)
        .join(Subject, StudyMaterial.subject_id == Subject.id)
        .join(Chapter, StudyMaterial.chapter_id == Chapter.id)
        .where(StudyMaterial.id == material_id)
    ).first()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Study material not found.")

    material, subject, chapter = row
    safe_name = f"DinoSpeak_Class{material.class_level}_Ch{chapter.chapter_number}_SmartNotes.pdf"
    disposition = "inline" if inline else "attachment"

    if published_only:
        pub_bytes = load_material_blob_bytes(
            db,
            material_id=material.id,
            blob_kind="published_pdf",
            filename=material.published_pdf_filename,
            local_dir=Path(settings.PUBLISHED_PDF_DIR),
        )
        if pub_bytes:
            return Response(
                content=pub_bytes,
                media_type="application/pdf",
                headers={"Content-Disposition": f'{disposition}; filename="{safe_name}"'},
            )

    if not published_only:
        gen_bytes = load_material_blob_bytes(
            db,
            material_id=material.id,
            blob_kind="generated_pdf",
            filename=material.generated_pdf_filename,
            local_dir=Path(settings.GENERATED_PDF_DIR),
        )
        if gen_bytes:
            return Response(
                content=gen_bytes,
                media_type="application/pdf",
                headers={"Content-Disposition": f'{disposition}; filename="{safe_name}"'},
            )

    stmt = (
        select(AIStudyNote)
        .where(AIStudyNote.material_id == material_id)
        .order_by(AIStudyNote.note_order.asc())
    )
    if published_only:
        stmt = stmt.where(AIStudyNote.is_published.is_(True))
    notes = list(db.execute(stmt).scalars().all())
    if not notes:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No notes available to export for this study material.",
        )

    from app.services.pdf_exporter import render_handwritten_notebook_pdf

    pdf_bytes = render_handwritten_notebook_pdf(
        material=material,
        subject=subject,
        chapter=chapter,
        notes=notes,
    )
    if not published_only:
        new_name = f"mat_{material.id}_v{int(time.time() * 1000)}.pdf"
        pages = _save_pdf_bytes_and_count(
            pdf_bytes,
            Path(settings.GENERATED_PDF_DIR),
            new_name,
            db=db,
            material_id=material.id,
            blob_kind="generated_pdf",
        )
        material.generated_pdf_filename = new_name
        material.generated_page_count = pages
        db.commit()

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'{disposition}; filename="{safe_name}"'},
    )


@router.get("/notes", response_model=list[AIStudyNoteOut])
def list_admin_notes(
    class_level: int | None = Query(default=None, ge=1, le=12),
    subject_id: int | None = Query(default=None, ge=1),
    chapter_id: int | None = Query(default=None, ge=1),
    material_id: int | None = Query(default=None, ge=1),
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> list[AIStudyNoteOut]:
    stmt = (
        select(AIStudyNote, Subject, Chapter)
        .join(Subject, AIStudyNote.subject_id == Subject.id)
        .join(Chapter, AIStudyNote.chapter_id == Chapter.id)
    )
    if class_level is not None:
        stmt = stmt.where(AIStudyNote.class_level == class_level)
    if subject_id is not None:
        stmt = stmt.where(AIStudyNote.subject_id == subject_id)
    if chapter_id is not None:
        stmt = stmt.where(AIStudyNote.chapter_id == chapter_id)
    if material_id is not None:
        stmt = stmt.where(AIStudyNote.material_id == material_id)

    stmt = stmt.order_by(
        AIStudyNote.class_level.asc(),
        Subject.name.asc(),
        Chapter.chapter_number.asc(),
        AIStudyNote.note_order.asc(),
    )
    rows = db.execute(stmt).all()
    return [_note_to_out(n, s, c) for n, s, c in rows]


@router.patch("/notes/{note_id}", response_model=AIStudyNoteOut)
def update_admin_note(
    note_id: int,
    payload: AIStudyNoteUpdate,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
    settings: Settings = Depends(get_settings),
) -> AIStudyNoteOut:
    row = db.execute(
        select(AIStudyNote, Subject, Chapter)
        .join(Subject, AIStudyNote.subject_id == Subject.id)
        .join(Chapter, AIStudyNote.chapter_id == Chapter.id)
        .where(AIStudyNote.id == note_id)
    ).first()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Study note not found.")

    note, subject, chapter = row
    if payload.title is not None:
        note.title = " ".join(payload.title.strip().split())
    if payload.summary is not None:
        note.summary = payload.summary.strip()
    if payload.keywords is not None:
        note.keywords = payload.keywords
    if payload.definitions is not None:
        note.definitions = payload.definitions
    if payload.examples is not None:
        note.examples = payload.examples
    if payload.color_theme is not None:
        note.color_theme = payload.color_theme
    if payload.section_type is not None:
        note.section_type = payload.section_type
    if payload.language is not None:
        note.language = payload.language
    if payload.source_pages is not None:
        note.source_pages = payload.source_pages
    if payload.formulas is not None:
        note.formulas = [f.model_dump() for f in payload.formulas]
    if payload.exam_qas is not None:
        note.exam_qas = [q.model_dump() for q in payload.exam_qas]
    if payload.mind_map is not None:
        note.mind_map = payload.mind_map.model_dump()
    if payload.diagram_spec is not None:
        note.diagram_spec = payload.diagram_spec.model_dump()

    db.flush()
    material = db.get(StudyMaterial, note.material_id)
    if material is not None:
        _refresh_generated_pdf_and_coverage(
            db=db,
            material=material,
            subject=subject,
            chapter=chapter,
            settings=settings,
        )

    db.commit()
    db.refresh(note)
    return _note_to_out(note, subject, chapter)


@router.post("/notes/{note_id}/approve", response_model=AIStudyNoteOut)
def approve_admin_note(
    note_id: int,
    payload: PublishToggleRequest | None = None,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
    settings: Settings = Depends(get_settings),
) -> AIStudyNoteOut:
    row = db.execute(
        select(AIStudyNote, Subject, Chapter)
        .join(Subject, AIStudyNote.subject_id == Subject.id)
        .join(Chapter, AIStudyNote.chapter_id == Chapter.id)
        .where(AIStudyNote.id == note_id)
    ).first()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Study note not found.")

    note, subject, chapter = row
    publish = True if payload is None else payload.publish
    material = db.get(StudyMaterial, note.material_id)
    if publish and material is not None and material.verification_status in ("fail", "pending"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot publish note while quality verification is {material.verification_status.upper()}. Click Fix Detected Issues or Verify Again first.",
        )
    note.approval_status = "approved"
    note.review_feedback = None
    note.is_published = publish
    note.published_at = datetime.now(timezone.utc) if publish else None
    db.flush()

    if material is not None:
        _sync_published_snapshot(
            db=db,
            material=material,
            subject=subject,
            chapter=chapter,
            settings=settings,
        )

    db.commit()
    db.refresh(note)
    return _note_to_out(note, subject, chapter)


@router.post("/notes/{note_id}/reject", response_model=AIStudyNoteOut)
def reject_admin_note(
    note_id: int,
    payload: RejectNoteRequest,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
    settings: Settings = Depends(get_settings),
) -> AIStudyNoteOut:
    row = db.execute(
        select(AIStudyNote, Subject, Chapter)
        .join(Subject, AIStudyNote.subject_id == Subject.id)
        .join(Chapter, AIStudyNote.chapter_id == Chapter.id)
        .where(AIStudyNote.id == note_id)
    ).first()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Study note not found.")

    note, subject, chapter = row
    note.approval_status = "rejected"
    note.review_feedback = payload.reason.strip()
    note.is_published = False
    note.published_at = None
    db.flush()

    material = db.get(StudyMaterial, note.material_id)
    if material is not None:
        _sync_published_snapshot(
            db=db,
            material=material,
            subject=subject,
            chapter=chapter,
            settings=settings,
        )

    db.commit()
    db.refresh(note)
    return _note_to_out(note, subject, chapter)


@router.post("/notes/{note_id}/publish", response_model=AIStudyNoteOut)
def toggle_publish_note(
    note_id: int,
    payload: PublishToggleRequest | None = None,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
    settings: Settings = Depends(get_settings),
) -> AIStudyNoteOut:
    row = db.execute(
        select(AIStudyNote, Subject, Chapter)
        .join(Subject, AIStudyNote.subject_id == Subject.id)
        .join(Chapter, AIStudyNote.chapter_id == Chapter.id)
        .where(AIStudyNote.id == note_id)
    ).first()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Study note not found.")

    note, subject, chapter = row
    publish = True if payload is None else payload.publish
    material = db.get(StudyMaterial, note.material_id)
    if publish and material is not None and material.verification_status in ("fail", "pending"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot publish note while quality verification is {material.verification_status.upper()}. Click Fix Detected Issues or Verify Again first.",
        )
    if publish:
        note.approval_status = "approved"
        note.review_feedback = None
    note.is_published = publish
    note.published_at = datetime.now(timezone.utc) if publish else None
    db.flush()

    if material is not None:
        _sync_published_snapshot(
            db=db,
            material=material,
            subject=subject,
            chapter=chapter,
            settings=settings,
        )

    db.commit()
    db.refresh(note)
    return _note_to_out(note, subject, chapter)


@router.post("/materials/{material_id}/publish-all", response_model=list[AIStudyNoteOut])
def publish_all_material_notes(
    material_id: int,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
    settings: Settings = Depends(get_settings),
) -> list[AIStudyNoteOut]:
    material = db.get(StudyMaterial, material_id)
    if material is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Study material not found.")

    if material.generation_status in ("paused_quota", "failed"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Smart Notes generation is incomplete. Complete or resume generation before publishing.",
        )

    if material.verification_status in ("fail", "pending"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot publish Smart Notes while quality verification is {material.verification_status.upper()}. Click Fix Detected Issues or Verify Again first.",
        )

    rows = db.execute(
        select(AIStudyNote, Subject, Chapter)
        .join(Subject, AIStudyNote.subject_id == Subject.id)
        .join(Chapter, AIStudyNote.chapter_id == Chapter.id)
        .where(AIStudyNote.material_id == material_id)
        .order_by(AIStudyNote.note_order.asc())
    ).all()
    if not rows:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No generated notes found for this PDF material.",
        )

    non_rejected = [r for r in rows if r[0].approval_status != "rejected"]
    targets = non_rejected if non_rejected else rows
    now = datetime.now(timezone.utc)
    for note, _, _ in targets:
        note.approval_status = "approved"
        note.review_feedback = None
        note.is_published = True
        if note.published_at is None:
            note.published_at = now
    db.flush()

    _, subject, chapter = targets[0]
    _refresh_generated_pdf_and_coverage(
        db=db,
        material=material,
        subject=subject,
        chapter=chapter,
        settings=settings,
    )
    _sync_published_snapshot(
        db=db,
        material=material,
        subject=subject,
        chapter=chapter,
        settings=settings,
    )
    material.published_at = now
    db.commit()

    return [_note_to_out(note, subj, chap) for note, subj, chap in targets]


@router.delete("/notes/{note_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_admin_note(
    note_id: int,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
    settings: Settings = Depends(get_settings),
) -> None:
    row = db.execute(
        select(AIStudyNote, Subject, Chapter)
        .join(Subject, AIStudyNote.subject_id == Subject.id)
        .join(Chapter, AIStudyNote.chapter_id == Chapter.id)
        .where(AIStudyNote.id == note_id)
    ).first()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Study note not found.")
    note, subject, chapter = row
    material_id = note.material_id
    db.delete(note)
    db.flush()
    material = db.get(StudyMaterial, material_id)
    if material is not None:
        _refresh_generated_pdf_and_coverage(
            db=db,
            material=material,
            subject=subject,
            chapter=chapter,
            settings=settings,
        )
        _sync_published_snapshot(
            db=db,
            material=material,
            subject=subject,
            chapter=chapter,
            settings=settings,
        )
    db.commit()
