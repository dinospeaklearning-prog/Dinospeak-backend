"""Private PDF binary persistence backed by PostgreSQL + local/tmp disk cache."""

from pathlib import Path
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.study import DirectPdfBlob, StudyMaterialBlob


def save_material_blob(
    db: Session,
    *,
    material_id: int,
    blob_kind: str,
    filename: str,
    file_bytes: bytes,
    local_dir: Path | None = None,
) -> None:
    """Persist PDF bytes locally (cache) and upsert into private study_material_blobs."""
    if local_dir is not None and filename:
        local_dir.mkdir(parents=True, exist_ok=True)
        (local_dir / filename).write_bytes(file_bytes)

    existing = db.execute(
        select(StudyMaterialBlob).where(
            StudyMaterialBlob.material_id == material_id,
            StudyMaterialBlob.blob_kind == blob_kind,
        )
    ).scalar_one_or_none()
    if existing is not None:
        existing.filename = filename
        existing.file_bytes = file_bytes
    else:
        db.add(
            StudyMaterialBlob(
                material_id=material_id,
                blob_kind=blob_kind,
                filename=filename,
                content_type="application/pdf",
                file_bytes=file_bytes,
            )
        )


def load_material_blob_bytes(
    db: Session | None,
    *,
    material_id: int,
    blob_kind: str,
    filename: str | None,
    local_dir: Path | None = None,
) -> bytes | None:
    """Load PDF bytes from disk/tmp cache first, falling back to PostgreSQL blob storage."""
    if local_dir is not None and filename:
        local_path = local_dir / filename
        if local_path.is_file():
            return local_path.read_bytes()

    if db is None:
        return None

    row = db.execute(
        select(StudyMaterialBlob).where(
            StudyMaterialBlob.material_id == material_id,
            StudyMaterialBlob.blob_kind == blob_kind,
        )
    ).scalar_one_or_none()
    if row is None or not row.file_bytes:
        return None

    data = bytes(row.file_bytes)
    cache_name = filename or row.filename
    if local_dir is not None and cache_name:
        try:
            local_dir.mkdir(parents=True, exist_ok=True)
            (local_dir / cache_name).write_bytes(data)
        except OSError:
            pass
    return data


def save_direct_pdf_blob(
    db: Session,
    *,
    direct_pdf_id: int,
    filename: str,
    file_bytes: bytes,
    local_dir: Path | None = None,
) -> None:
    """Persist direct PDF bytes cleanly in local/tmp cache and PostgreSQL direct_pdf_blobs."""
    if local_dir is not None and filename:
        try:
            local_dir.mkdir(parents=True, exist_ok=True)
            (local_dir / filename).write_bytes(file_bytes)
        except OSError:
            pass

    existing = db.execute(
        select(DirectPdfBlob).where(DirectPdfBlob.direct_pdf_id == direct_pdf_id)
    ).scalar_one_or_none()
    if existing is not None:
        existing.filename = filename
        existing.file_bytes = file_bytes
    else:
        db.add(
            DirectPdfBlob(
                direct_pdf_id=direct_pdf_id,
                filename=filename,
                content_type="application/pdf",
                file_bytes=file_bytes,
            )
        )


def load_direct_pdf_blob_bytes(
    db: Session | None,
    *,
    direct_pdf_id: int,
    filename: str | None,
    local_dir: Path | None = None,
) -> bytes | None:
    """Load direct PDF bytes from disk/tmp cache first, falling back to PostgreSQL blob storage."""
    if local_dir is not None and filename:
        local_path = local_dir / filename
        if local_path.is_file():
            return local_path.read_bytes()

    if db is None:
        return None

    row = db.execute(
        select(DirectPdfBlob).where(DirectPdfBlob.direct_pdf_id == direct_pdf_id)
    ).scalar_one_or_none()
    if row is None or not row.file_bytes:
        return None

    data = bytes(row.file_bytes)
    cache_name = filename or row.filename
    if local_dir is not None and cache_name:
        try:
            local_dir.mkdir(parents=True, exist_ok=True)
            (local_dir / cache_name).write_bytes(data)
        except OSError:
            pass
    return data
