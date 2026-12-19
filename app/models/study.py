from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    LargeBinary,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Subject(Base):
    """Academic subject belonging to a specific class level (1 to 12)."""

    __tablename__ = "subjects"
    __table_args__ = (
        CheckConstraint("class_level >= 1 AND class_level <= 12", name="class_level_range"),
        UniqueConstraint(
            "class_level",
            "education_board",
            "name",
            name="uq_subjects_class_board_name",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    class_level: Mapped[int] = mapped_column(SmallInteger, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    education_board: Mapped[str] = mapped_column(
        String(64), nullable=False, server_default="CBSE", default="CBSE"
    )
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    chapters: Mapped[list["Chapter"]] = relationship(
        back_populates="subject", cascade="all, delete-orphan"
    )


class Chapter(Base):
    """Ordered chapter inside a subject."""

    __tablename__ = "chapters"
    __table_args__ = (
        CheckConstraint("chapter_number > 0", name="chapter_number_positive"),
        UniqueConstraint("subject_id", "chapter_number", name="uq_chapters_subject_number"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    subject_id: Mapped[int] = mapped_column(
        ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    chapter_number: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    subject: Mapped["Subject"] = relationship(back_populates="chapters")
    materials: Mapped[list["StudyMaterial"]] = relationship(
        back_populates="chapter", cascade="all, delete-orphan"
    )


class StudyMaterial(Base):
    """Admin-uploaded PDF study material and extracted text."""

    __tablename__ = "study_materials"
    __table_args__ = (
        CheckConstraint("class_level >= 1 AND class_level <= 12", name="class_level_range"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    class_level: Mapped[int] = mapped_column(SmallInteger, nullable=False, index=True)
    subject_id: Mapped[int] = mapped_column(
        ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    chapter_id: Mapped[int] = mapped_column(
        ForeignKey("chapters.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_filename: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    page_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    file_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    extracted_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    education_board: Mapped[str] = mapped_column(
        String(64), nullable=False, server_default="CBSE", default="CBSE"
    )
    language: Mapped[str] = mapped_column(
        String(24), nullable=False, server_default="english", default="english"
    )
    processing_stage: Mapped[str] = mapped_column(
        String(32), nullable=False, server_default="completed", default="completed"
    )
    processing_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    ai_engine_used: Mapped[str] = mapped_column(
        String(120),
        nullable=False,
        server_default="local-extractive-fallback",
        default="local-extractive-fallback",
    )
    is_scanned_pdf: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="false", default=False
    )
    rendered_page_count: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default="0", default=0
    )
    extracted_pages: Mapped[list[dict]] = mapped_column(
        JSONB, nullable=False, server_default="[]", default=list
    )
    processed_page_count: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default="0", default=0
    )
    generated_pdf_filename: Mapped[str | None] = mapped_column(
        String(255), nullable=True
    )
    generated_page_count: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default="0", default=0
    )
    published_pdf_filename: Mapped[str | None] = mapped_column(
        String(255), nullable=True
    )
    published_page_count: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default="0", default=0
    )
    published_version: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default="0", default=0
    )
    heading_inventory: Mapped[list[dict]] = mapped_column(
        JSONB, nullable=False, server_default="[]", default=list
    )
    total_headings_count: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default="0", default=0
    )
    covered_headings_count: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default="0", default=0
    )
    heading_coverage_percent: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default="0", default=0
    )
    missing_topics: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, server_default="[]", default=list
    )
    progress_percent: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default="0", default=0
    )
    generation_status: Mapped[str] = mapped_column(
        String(32), nullable=False, server_default="idle", default="idle"
    )
    generation_stage_label: Mapped[str] = mapped_column(
        String(200), nullable=False, server_default="", default=""
    )
    chunk_cache: Mapped[dict] = mapped_column(
        JSONB, nullable=False, server_default="{}", default=dict
    )
    is_published: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="false", default=False
    )
    published_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    verification_status: Mapped[str] = mapped_column(
        String(24), nullable=False, server_default="pending", default="pending"
    )
    quality_report: Mapped[dict] = mapped_column(
        JSONB, nullable=False, server_default="{}", default=dict
    )
    verification_summary: Mapped[str] = mapped_column(
        Text, nullable=False, server_default="", default=""
    )
    verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    verified_generated_version: Mapped[str | None] = mapped_column(
        String(255), nullable=True
    )
    is_fallback_only: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="false", default=False
    )
    uploaded_by: Mapped[str] = mapped_column(String(100), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    chapter: Mapped["Chapter"] = relationship(back_populates="materials")
    notes: Mapped[list["AIStudyNote"]] = relationship(
        back_populates="material", cascade="all, delete-orphan"
    )


class AIStudyNote(Base):
    """Colourful AI-generated sticky note linked to class, subject, chapter, and PDF."""

    __tablename__ = "ai_study_notes"
    __table_args__ = (
        CheckConstraint("class_level >= 1 AND class_level <= 12", name="class_level_range"),
        CheckConstraint("note_order > 0", name="note_order_positive"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    material_id: Mapped[int] = mapped_column(
        ForeignKey("study_materials.id", ondelete="CASCADE"), nullable=False, index=True
    )
    class_level: Mapped[int] = mapped_column(SmallInteger, nullable=False, index=True)
    subject_id: Mapped[int] = mapped_column(
        ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    chapter_id: Mapped[int] = mapped_column(
        ForeignKey("chapters.id", ondelete="CASCADE"), nullable=False, index=True
    )
    note_order: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    keywords: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    definitions: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    examples: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    color_theme: Mapped[str] = mapped_column(
        String(24), nullable=False, default="sunny_amber"
    )
    section_type: Mapped[str] = mapped_column(
        String(32), nullable=False, server_default="sticky_note", default="sticky_note"
    )
    language: Mapped[str] = mapped_column(
        String(24), nullable=False, server_default="english", default="english"
    )
    source_pages: Mapped[list[int]] = mapped_column(
        JSONB, nullable=False, server_default="[]", default=list
    )
    formulas: Mapped[list[dict]] = mapped_column(
        JSONB, nullable=False, server_default="[]", default=list
    )
    exam_qas: Mapped[list[dict]] = mapped_column(
        JSONB, nullable=False, server_default="[]", default=list
    )
    mind_map: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    diagram_spec: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    approval_status: Mapped[str] = mapped_column(
        String(24), nullable=False, server_default="approved", default="approved"
    )
    review_feedback: Mapped[str | None] = mapped_column(Text, nullable=True)
    ai_provider: Mapped[str] = mapped_column(
        String(120),
        nullable=False,
        server_default="local-extractive-fallback",
        default="local-extractive-fallback",
    )
    is_published: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, index=True
    )
    published_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    material: Mapped["StudyMaterial"] = relationship(back_populates="notes")


class StudyMaterialBlob(Base):
    """Private PostgreSQL binary storage for uploaded, generated, and published PDFs across serverless hosts."""

    __tablename__ = "study_material_blobs"
    __table_args__ = (
        UniqueConstraint(
            "material_id",
            "blob_kind",
            name="uq_study_material_blobs_material_kind",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    material_id: Mapped[int] = mapped_column(
        ForeignKey("study_materials.id", ondelete="CASCADE"), nullable=False, index=True
    )
    blob_kind: Mapped[str] = mapped_column(String(32), nullable=False)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    content_type: Mapped[str] = mapped_column(
        String(80), nullable=False, server_default="application/pdf", default="application/pdf"
    )
    file_bytes: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class DirectStudyPdf(Base):
    """Admin-uploaded study PDFs published directly to students without AI transformation."""

    __tablename__ = "direct_study_pdfs"
    __table_args__ = (
        CheckConstraint(
            "class_level >= 1 AND class_level <= 12",
            name="direct_pdf_class_level_range",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    class_level: Mapped[int] = mapped_column(SmallInteger, nullable=False, index=True)
    education_board: Mapped[str] = mapped_column(
        String(64), nullable=False, server_default="CBSE", default="CBSE"
    )
    subject_id: Mapped[int] = mapped_column(
        ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    chapter_id: Mapped[int] = mapped_column(
        ForeignKey("chapters.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    language: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default="english", default="english"
    )
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_filename: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    page_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    file_sha256: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, server_default="draft", default="draft", index=True
    )
    is_published: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="false", default=False, index=True
    )
    uploaded_by: Mapped[str] = mapped_column(String(120), nullable=False, default="admin")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
    published_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    blob: Mapped["DirectPdfBlob | None"] = relationship(
        back_populates="direct_pdf",
        cascade="all, delete-orphan",
        uselist=False,
    )


class DirectPdfBlob(Base):
    """Persistent PostgreSQL binary storage for directly uploaded study PDFs."""

    __tablename__ = "direct_pdf_blobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    direct_pdf_id: Mapped[int] = mapped_column(
        ForeignKey("direct_study_pdfs.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    content_type: Mapped[str] = mapped_column(
        String(80), nullable=False, server_default="application/pdf", default="application/pdf"
    )
    file_bytes: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    direct_pdf: Mapped["DirectStudyPdf"] = relationship(back_populates="blob")
