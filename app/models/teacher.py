"""SQLAlchemy ORM models for the DinoSpeak Teacher Portal & Admin Teacher Management."""

from datetime import datetime

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    LargeBinary,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

_JSON_LIST_TYPE = JSON().with_variant(JSONB, "postgresql")


class TeacherAccount(Base):
    """Authorized DinoSpeak teacher account created and managed by Admin."""

    __tablename__ = "teacher_accounts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(
        String(64), nullable=False, unique=True, index=True
    )
    email: Mapped[str] = mapped_column(
        String(255), nullable=False, unique=True, index=True
    )
    full_name: Mapped[str] = mapped_column(String(140), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    subject_specialty: Mapped[str] = mapped_column(
        String(120), nullable=False, server_default=""
    )
    eligible_classes_json: Mapped[list[int]] = mapped_column(
        _JSON_LIST_TYPE, nullable=False, server_default="[]", default=list
    )
    assigned_classes_label: Mapped[str] = mapped_column(
        String(140), nullable=False, server_default=""
    )
    board_preference: Mapped[str] = mapped_column(
        String(80), nullable=False, server_default=""
    )
    phone_number: Mapped[str | None] = mapped_column(String(24), nullable=True)
    photo_filename: Mapped[str | None] = mapped_column(String(255), nullable=True)
    bio: Mapped[str] = mapped_column(String(500), nullable=False, server_default="")
    preferred_language: Mapped[str] = mapped_column(
        String(8), nullable=False, server_default="en"
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("true"), default=True, index=True
    )
    must_change_password: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false"), default=False
    )
    created_by_admin: Mapped[str] = mapped_column(
        String(80), nullable=False, server_default="admin"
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
    last_login_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    sessions: Mapped[list["TeacherSession"]] = relationship(
        back_populates="teacher",
        cascade="all, delete-orphan",
    )


class TeacherSession(Base):
    """Persisted teacher session JTI records supporting persistent login and instant revocation."""

    __tablename__ = "teacher_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    teacher_id: Mapped[int] = mapped_column(
        ForeignKey("teacher_accounts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    jti: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)
    remember_me: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false"), default=False
    )
    is_revoked: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false"), default=False, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    revoked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    teacher: Mapped[TeacherAccount] = relationship(back_populates="sessions")


class TeacherClassAssignment(Base):
    """Admin-managed link mapping authorized teachers to Academy classes (populated in Step 4)."""

    __tablename__ = "teacher_class_assignments"
    __table_args__ = (
        UniqueConstraint("teacher_id", "academy_class_id", name="uq_teacher_academy_class"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    teacher_id: Mapped[int] = mapped_column(
        ForeignKey("teacher_accounts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    academy_class_id: Mapped[int] = mapped_column(
        ForeignKey("academy_classes.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    role_label: Mapped[str] = mapped_column(
        String(40), nullable=False, server_default="primary"
    )
    assigned_by_admin: Mapped[str] = mapped_column(
        String(80), nullable=False, server_default="admin"
    )
    assigned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class AcademyClassHistory(Base):
    """Audit & schedule change history for assigned/scheduled classes (never permanently deleted)."""

    __tablename__ = "academy_class_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    class_id: Mapped[int] = mapped_column(
        ForeignKey("academy_classes.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    teacher_id: Mapped[int | None] = mapped_column(
        ForeignKey("teacher_accounts.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    admin_username: Mapped[str] = mapped_column(String(80), nullable=False)
    action: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    detail: Mapped[str] = mapped_column(String(400), nullable=False, server_default="")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class TeacherPhotoBlob(Base):
    """PostgreSQL-backed profile image storage for serverless durability across Vercel."""

    __tablename__ = "teacher_photo_blobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    teacher_id: Mapped[int] = mapped_column(
        ForeignKey("teacher_accounts.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    filename: Mapped[str] = mapped_column(
        String(255), nullable=False, unique=True, index=True
    )
    content_type: Mapped[str] = mapped_column(String(80), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    data: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class TeacherAuditLog(Base):
    """Administrative audit trail for teacher account creation, edits, status toggles, and password resets."""

    __tablename__ = "teacher_audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    teacher_id: Mapped[int] = mapped_column(
        ForeignKey("teacher_accounts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    admin_username: Mapped[str] = mapped_column(String(80), nullable=False)
    action: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    detail: Mapped[str] = mapped_column(String(400), nullable=False, server_default="")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
