"""SQLAlchemy ORM models for the separate DinoSpeak Teacher Portal (Step 1 Foundation)."""

from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class TeacherAccount(Base):
    """Authorized DinoSpeak teacher account (created and assigned by Admin in Step 2)."""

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
    assigned_classes_label: Mapped[str] = mapped_column(
        String(140), nullable=False, server_default=""
    )
    board_preference: Mapped[str] = mapped_column(
        String(80), nullable=False, server_default=""
    )
    phone_number: Mapped[str | None] = mapped_column(String(24), nullable=True)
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
    """Admin-managed link mapping authorized teachers to Academy classes (populated in Step 2)."""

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
    assigned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
