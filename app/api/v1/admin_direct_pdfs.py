"""Admin Direct PDF Upload & Publishing endpoints (strictly zero-AI, lossless binary passthrough)."""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import logging
from pathlib import Path
import re
from typing import Any
import uuid

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Response,
    UploadFile,
    status,
)
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.rate_limit import enforce_rate_limit
from app.core.security import require_admin
from app.db.session import get_db
from app.models.study import Chapter, DirectStudyPdf, Subject
from app.schemas.study import (
    DirectPdfOut,
    DirectPdfPublishRequest,
    DirectPdfUpdateRequest,
    DirectPdfViewerInfoOut,
)
from app.services.blob_storage import load_direct_pdf_blob_bytes, save_direct_pdf_blob

logger = logging.getLogger("dinospeak.admin_direct_pdfs")
router = APIRouter(prefix="/admin/direct-pdfs", tags=["admin-direct-pdfs"])

_SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._-]+")
_ALLOWED_LANGUAGES = {"english", "tamil", "bilingual"}


def _sanitize_pdf_filename(raw_name: str | None) -> str:
    base = Path(raw_name or "study_material.pdf").name.strip() or "study_material.pdf"
    cleaned = _SAFE_FILENAME_RE.sub("_", base).strip("_")
    if not cleaned:
        cleaned = "study_material.pdf"
    if not cleaned.lower().endswith(".pdf"):
        cleaned = f"{cleaned}.pdf"
    return cleaned[:200]


def _normalize_language(raw_lang: str | None) -> str:
    norm = (raw_lang or "english").strip().lower()
    if norm in ("both", "english+tamil", "english + tamil", "tamil+english"):
        return "bilingual"
    if norm not in _ALLOWED_LANGUAGES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Language must be english, tamil, or bilingual.",
        )
    return norm


def _validate_and_count_direct_pdf(
    pdf_bytes: bytes,
    raw_filename: str | None,
    *,
    max_mb: int,
) -> int:
    if raw_filename and not raw_filename.strip().lower().endswith(".pdf"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only valid PDF (.pdf) files are allowed.",
        )
    if not pdf_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded PDF file is empty.",
        )
    max_bytes = max(1, max_mb) * 1024 * 1024
    if len(pdf_bytes) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"PDF exceeds the {max_mb} MB upload limit.",
        )
    if not pdf_bytes.lstrip().startswith(b"%PDF-"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File content is not a valid PDF document.",
        )

    import pymupdf as fitz

    try:
        with fitz.open(stream=pdf_bytes, filetype="pdf") as doc:
            if doc.needs_pass:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Password-protected PDFs cannot be displayed. Please upload an unlocked PDF.",
                )
            if doc.page_count < 1:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Uploaded PDF contains no pages.",
                )
            return int(doc.page_count)
    except HTTPException:
        raise
    except Exception as exc:
        logger.warning("Direct PDF validation failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Corrupted or unreadable PDF file. Please verify the PDF and try again.",
        ) from exc


def _resolve_subject_and_chapter(
    db: Session,
    *,
    class_level: int,
    subject_id: int,
    chapter_id: int,
) -> tuple[Subject, Chapter]:
    subject = db.execute(
        select(Subject).where(Subject.id == subject_id)
    ).scalar_one_or_none()
    if subject is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Selected Subject not found.",
        )
    if int(subject.class_level) != int(class_level):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Selected Subject belongs to Class {subject.class_level}, not Class {class_level}.",
        )

    chapter = db.execute(
        select(Chapter).where(Chapter.id == chapter_id)
    ).scalar_one_or_none()
    if chapter is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Selected Chapter not found.",
        )
    if int(chapter.subject_id) != int(subject.id):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Selected Chapter does not belong to the chosen Subject.",
        )
    return subject, chapter


def _serialize_direct_pdf(
    row: DirectStudyPdf,
    subject: Subject,
    chapter: Chapter,
) -> DirectPdfOut:
    return DirectPdfOut(
        id=row.id,
        class_level=row.class_level,
        education_board=row.education_board,
        subject_id=row.subject_id,
        subject_name=subject.name,
        chapter_id=row.chapter_id,
        chapter_number=chapter.chapter_number,
        chapter_title=chapter.title,
        title=row.title,
        language=row.language,  # type: ignore[arg-type]
        description=row.description,
        original_filename=row.original_filename,
        file_size_bytes=row.file_size_bytes,
        page_count=row.page_count,
        status=row.status,  # type: ignore[arg-type]
        is_published=bool(row.is_published),
        uploaded_by=row.uploaded_by,
        created_at=row.created_at,
        updated_at=row.updated_at,
        published_at=row.published_at,
    )


def _get_direct_pdf_bundle(
    db: Session, direct_pdf_id: int
) -> tuple[DirectStudyPdf, Subject, Chapter]:
    pair = db.execute(
        select(DirectStudyPdf, Subject, Chapter)
        .join(Subject, DirectStudyPdf.subject_id == Subject.id)
        .join(Chapter, DirectStudyPdf.chapter_id == Chapter.id)
        .where(DirectStudyPdf.id == direct_pdf_id)
    ).first()
    if pair is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Direct PDF record not found.",
        )
    return pair[0], pair[1], pair[2]


@router.post(
    "/inspect-pdf",
    summary="Validate a selected PDF and return its exact page count without AI calls",
)
async def inspect_direct_pdf_file(
    file: UploadFile = File(...),
    settings: Settings = Depends(get_settings),
    _: dict[str, Any] = Depends(require_admin),
) -> dict[str, Any]:
    pdf_bytes = await file.read()
    page_count = _validate_and_count_direct_pdf(
        pdf_bytes,
        file.filename,
        max_mb=settings.MAX_PDF_SIZE_MB,
    )
    return {
        "valid": True,
        "filename": _sanitize_pdf_filename(file.filename),
        "file_size_bytes": len(pdf_bytes),
        "page_count": page_count,
    }


@router.post(
    "/upload",
    response_model=DirectPdfOut,
    status_code=status.HTTP_201_CREATED,
    summary="Upload a PDF directly for student access without AI processing",
    dependencies=[Depends(enforce_rate_limit("admin_direct_pdf_upload"))],
)
async def upload_direct_pdf(
    class_level: int = Form(..., ge=1, le=12),
    education_board: str = Form("CBSE", min_length=2, max_length=64),
    subject_id: int = Form(..., ge=1),
    chapter_id: int = Form(..., ge=1),
    title: str = Form(..., min_length=2, max_length=200),
    language: str = Form("english"),
    description: str | None = Form(None),
    publish_immediately: bool = Form(False),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    admin: dict[str, Any] = Depends(require_admin),
) -> DirectPdfOut:
    cleaned_title = title.strip()
    if len(cleaned_title) < 2:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Material title must be at least 2 characters.",
        )
    norm_board = education_board.strip() or "CBSE"
    norm_language = _normalize_language(language)
    cleaned_desc = (description or "").strip() or None
    if cleaned_desc and len(cleaned_desc) > 2000:
        cleaned_desc = cleaned_desc[:2000]

    subject, chapter = _resolve_subject_and_chapter(
        db,
        class_level=class_level,
        subject_id=subject_id,
        chapter_id=chapter_id,
    )

    pdf_bytes = await file.read()
    page_count = _validate_and_count_direct_pdf(
        pdf_bytes,
        file.filename,
        max_mb=settings.MAX_PDF_SIZE_MB,
    )
    safe_original_name = _sanitize_pdf_filename(file.filename)
    stored_filename = f"direct_c{class_level}_{uuid.uuid4().hex[:12]}.pdf"
    sha256_hex = hashlib.sha256(pdf_bytes).hexdigest()
    now_utc = datetime.now(timezone.utc)

    record = DirectStudyPdf(
        class_level=class_level,
        education_board=norm_board,
        subject_id=subject.id,
        chapter_id=chapter.id,
        title=cleaned_title,
        language=norm_language,
        description=cleaned_desc,
        original_filename=safe_original_name,
        stored_filename=stored_filename,
        file_size_bytes=len(pdf_bytes),
        page_count=page_count,
        file_sha256=sha256_hex,
        status="published" if publish_immediately else "draft",
        is_published=bool(publish_immediately),
        uploaded_by=str(admin.get("sub") or "admin"),
        published_at=now_utc if publish_immediately else None,
    )
    db.add(record)
    db.flush()

    save_direct_pdf_blob(
        db,
        direct_pdf_id=record.id,
        filename=stored_filename,
        file_bytes=pdf_bytes,
        local_dir=Path(settings.DIRECT_PDF_DIR),
    )
    db.commit()
    db.refresh(record)
    return _serialize_direct_pdf(record, subject, chapter)


@router.get(
    "",
    response_model=list[DirectPdfOut],
    summary="List all direct PDF uploads with optional class/board/subject/chapter/status filters",
)
def list_direct_pdfs(
    class_level: int | None = Query(default=None, ge=1, le=12),
    education_board: str | None = Query(default=None, max_length=64),
    subject_id: int | None = Query(default=None, ge=1),
    chapter_id: int | None = Query(default=None, ge=1),
    status_filter: str | None = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> list[DirectPdfOut]:
    stmt = (
        select(DirectStudyPdf, Subject, Chapter)
        .join(Subject, DirectStudyPdf.subject_id == Subject.id)
        .join(Chapter, DirectStudyPdf.chapter_id == Chapter.id)
    )
    if class_level is not None:
        stmt = stmt.where(DirectStudyPdf.class_level == class_level)
    if education_board:
        stmt = stmt.where(DirectStudyPdf.education_board == education_board.strip())
    if subject_id is not None:
        stmt = stmt.where(DirectStudyPdf.subject_id == subject_id)
    if chapter_id is not None:
        stmt = stmt.where(DirectStudyPdf.chapter_id == chapter_id)
    if status_filter and status_filter.strip().lower() in ("draft", "published", "unpublished"):
        stmt = stmt.where(DirectStudyPdf.status == status_filter.strip().lower())

    rows = db.execute(stmt.order_by(DirectStudyPdf.created_at.desc())).all()
    return [_serialize_direct_pdf(row, subj, chap) for row, subj, chap in rows]


@router.get(
    "/{direct_pdf_id}/pdf",
    summary="Stream raw Direct PDF bytes for admin verification/preview",
)
def get_admin_direct_pdf_file(
    direct_pdf_id: int,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    _: dict[str, Any] = Depends(require_admin),
) -> Response:
    row, _, _ = _get_direct_pdf_bundle(db, direct_pdf_id)
    pdf_bytes = load_direct_pdf_blob_bytes(
        db,
        direct_pdf_id=row.id,
        filename=row.stored_filename,
        local_dir=Path(settings.DIRECT_PDF_DIR),
    )
    if pdf_bytes is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Stored Direct PDF binary was not found.",
        )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'inline; filename="{row.original_filename}"',
            "Cache-Control": "no-store, private",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get(
    "/{direct_pdf_id}/viewer-info",
    response_model=DirectPdfViewerInfoOut,
    summary="Metadata & page count for admin in-portal multi-page preview",
)
def get_admin_direct_pdf_viewer_info(
    direct_pdf_id: int,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    _: dict[str, Any] = Depends(require_admin),
) -> DirectPdfViewerInfoOut:
    row, subject, chapter = _get_direct_pdf_bundle(db, direct_pdf_id)
    pdf_bytes = load_direct_pdf_blob_bytes(
        db,
        direct_pdf_id=row.id,
        filename=row.stored_filename,
        local_dir=Path(settings.DIRECT_PDF_DIR),
    )
    if pdf_bytes is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Stored Direct PDF binary was not found.",
        )
    return DirectPdfViewerInfoOut(
        direct_pdf_id=row.id,
        title=row.title,
        class_level=row.class_level,
        education_board=row.education_board,
        subject_name=subject.name,
        chapter_number=chapter.chapter_number,
        chapter_title=chapter.title,
        language=row.language,  # type: ignore[arg-type]
        description=row.description,
        original_filename=row.original_filename,
        page_count=row.page_count,
        published_at=row.published_at,
    )


@router.get(
    "/{direct_pdf_id}/viewer-page/{page_number}",
    summary="Render a single Direct PDF page as PNG for responsive admin preview",
)
def get_admin_direct_pdf_viewer_page(
    direct_pdf_id: int,
    page_number: int,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    _: dict[str, Any] = Depends(require_admin),
) -> Response:
    row, _, _ = _get_direct_pdf_bundle(db, direct_pdf_id)
    pdf_bytes = load_direct_pdf_blob_bytes(
        db,
        direct_pdf_id=row.id,
        filename=row.stored_filename,
        local_dir=Path(settings.DIRECT_PDF_DIR),
    )
    if pdf_bytes is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Stored Direct PDF binary was not found.",
        )

    import pymupdf as fitz

    with fitz.open(stream=pdf_bytes, filetype="pdf") as doc:
        if page_number < 1 or page_number > doc.page_count:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Page {page_number} is out of range (1–{doc.page_count}).",
            )
        pixmap = doc[page_number - 1].get_pixmap(dpi=150, alpha=False)
        png_bytes = pixmap.tobytes("png")

    return Response(
        content=png_bytes,
        media_type="image/png",
        headers={
            "Cache-Control": "no-store, private",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.patch(
    "/{direct_pdf_id}",
    response_model=DirectPdfOut,
    summary="Edit metadata (title, class, board, subject, chapter, language, description) of a Direct PDF",
)
def update_direct_pdf_metadata(
    direct_pdf_id: int,
    payload: DirectPdfUpdateRequest,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> DirectPdfOut:
    row, _, _ = _get_direct_pdf_bundle(db, direct_pdf_id)

    target_class = payload.class_level if payload.class_level is not None else row.class_level
    target_subject = payload.subject_id if payload.subject_id is not None else row.subject_id
    target_chapter = payload.chapter_id if payload.chapter_id is not None else row.chapter_id

    subject, chapter = _resolve_subject_and_chapter(
        db,
        class_level=target_class,
        subject_id=target_subject,
        chapter_id=target_chapter,
    )

    if payload.title is not None:
        cleaned = payload.title.strip()
        if len(cleaned) < 2:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Title must be at least 2 characters.",
            )
        row.title = cleaned
    if payload.education_board is not None:
        row.education_board = payload.education_board.strip() or row.education_board
    if payload.language is not None:
        row.language = _normalize_language(payload.language)
    if payload.description is not None:
        row.description = payload.description.strip() or None

    row.class_level = target_class
    row.subject_id = subject.id
    row.chapter_id = chapter.id

    db.commit()
    db.refresh(row)
    return _serialize_direct_pdf(row, subject, chapter)


@router.post(
    "/{direct_pdf_id}/replace-file",
    response_model=DirectPdfOut,
    summary="Validate and atomically replace the uploaded PDF file while preserving metadata & status",
    dependencies=[Depends(enforce_rate_limit("admin_direct_pdf_replace"))],
)
async def replace_direct_pdf_file(
    direct_pdf_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    _: dict[str, Any] = Depends(require_admin),
) -> DirectPdfOut:
    row, subject, chapter = _get_direct_pdf_bundle(db, direct_pdf_id)
    new_bytes = await file.read()
    new_page_count = _validate_and_count_direct_pdf(
        new_bytes,
        file.filename,
        max_mb=settings.MAX_PDF_SIZE_MB,
    )
    safe_original_name = _sanitize_pdf_filename(file.filename)
    new_sha256 = hashlib.sha256(new_bytes).hexdigest()

    row.original_filename = safe_original_name
    row.file_size_bytes = len(new_bytes)
    row.page_count = new_page_count
    row.file_sha256 = new_sha256

    save_direct_pdf_blob(
        db,
        direct_pdf_id=row.id,
        filename=row.stored_filename,
        file_bytes=new_bytes,
        local_dir=Path(settings.DIRECT_PDF_DIR),
    )
    db.commit()
    db.refresh(row)
    return _serialize_direct_pdf(row, subject, chapter)


@router.post(
    "/{direct_pdf_id}/publish",
    response_model=DirectPdfOut,
    summary="Publish or unpublish a Direct PDF for students",
)
def publish_or_unpublish_direct_pdf(
    direct_pdf_id: int,
    payload: DirectPdfPublishRequest,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> DirectPdfOut:
    row, subject, chapter = _get_direct_pdf_bundle(db, direct_pdf_id)
    if payload.publish:
        row.is_published = True
        row.status = "published"
        row.published_at = datetime.now(timezone.utc)
    else:
        row.is_published = False
        row.status = "unpublished" if row.published_at is not None else "draft"

    db.commit()
    db.refresh(row)
    return _serialize_direct_pdf(row, subject, chapter)


@router.delete(
    "/{direct_pdf_id}",
    summary="Delete a Direct PDF and its stored binary without affecting AI Smart Notes",
)
def delete_direct_pdf(
    direct_pdf_id: int,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    _: dict[str, Any] = Depends(require_admin),
) -> dict[str, Any]:
    row = db.execute(
        select(DirectStudyPdf).where(DirectStudyPdf.id == direct_pdf_id)
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Direct PDF record not found.",
        )

    cache_path = Path(settings.DIRECT_PDF_DIR) / row.stored_filename
    if cache_path.is_file():
        try:
            cache_path.unlink()
        except OSError:
            pass

    deleted_id = row.id
    db.delete(row)
    db.commit()
    return {"status": "deleted", "id": deleted_id}
