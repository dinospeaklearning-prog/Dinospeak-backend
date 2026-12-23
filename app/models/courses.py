"""SQLAlchemy ORM models for DinoSpeak Courses, Manual Batches, Registrations & Live Access Control."""

from datetime import datetime

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

_JSON_LIST_TYPE = JSON().with_variant(JSONB, "postgresql")


class Course(Base):
    """Admin-configurable skill & learning courses (Vedic Maths, Abacus, Phonics, Chess, etc.)."""

    __tablename__ = "courses"
    __table_args__ = (
        CheckConstraint("fee_amount >= 0", name="ck_course_fee_nonneg"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    tamil_name: Mapped[str] = mapped_column(String(200), nullable=False, server_default="")
    description: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
    tamil_description: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
    benefits_json: Mapped[list[str]] = mapped_column(
        _JSON_LIST_TYPE, nullable=False, server_default="[]", default=list
    )
    tamil_benefits_json: Mapped[list[str]] = mapped_column(
        _JSON_LIST_TYPE, nullable=False, server_default="[]", default=list
    )
    illustration_key: Mapped[str] = mapped_column(String(64), nullable=False, server_default="vedic_maths")
    image_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    duration_label: Mapped[str] = mapped_column(String(80), nullable=False, server_default="8 Weeks")
    fee_amount: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    currency: Mapped[str] = mapped_column(String(12), nullable=False, server_default="INR")
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("true"), default=True, index=True
    )
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class CourseBatch(Base):
    """Manually Admin-created batch for a course with an assigned teacher and timing."""

    __tablename__ = "course_batches"
    __table_args__ = (
        CheckConstraint("capacity >= 1 AND capacity <= 500", name="ck_course_batch_cap"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    course_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    batch_code: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)
    batch_name: Mapped[str] = mapped_column(String(140), nullable=False)
    teacher_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("teacher_accounts.id", ondelete="SET NULL"), nullable=True, index=True
    )
    capacity: Mapped[int] = mapped_column(Integer, nullable=False, server_default="20")
    start_date: Mapped[str] = mapped_column(String(24), nullable=False, server_default="")
    end_date: Mapped[str] = mapped_column(String(24), nullable=False, server_default="")
    class_days: Mapped[str] = mapped_column(String(120), nullable=False, server_default="Mon, Wed, Fri")
    class_timing: Mapped[str] = mapped_column(String(100), nullable=False, server_default="04:00 PM - 05:00 PM")
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, server_default="active", index=True
    )  # active | inactive | completed
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class CourseRegistration(Base):
    """Student registration record for a course (with future payment fields deferred)."""

    __tablename__ = "course_registrations"
    __table_args__ = (
        UniqueConstraint("student_id", "course_id", name="uq_course_reg_student_course"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    course_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, server_default="waiting_batch", index=True
    )  # waiting_batch | enrolled | inactive
    batch_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("course_batches.id", ondelete="SET NULL"), nullable=True, index=True
    )
    authorized_by_admin: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false"), default=False
    )
    payment_required: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false"), default=False
    )
    payment_verified: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false"), default=False
    )
    enrollment_mode: Mapped[str] = mapped_column(
        String(32), nullable=False, server_default="manual_unpaid", default="manual_unpaid"
    )  # manual_unpaid | paid_online | manual_migrated
    payment_status: Mapped[str] = mapped_column(
        String(24), nullable=False, server_default="deferred"
    )  # deferred | pending | paid | failed | cancelled | refunded | waived
    refund_status: Mapped[str] = mapped_column(
        String(32), nullable=False, server_default="none", default="none"
    )  # none | initiated | processed | failed
    fee_amount_snapshot: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    latest_order_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    latest_payment_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    payment_reference: Mapped[str | None] = mapped_column(String(120), nullable=True)
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    registered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class BatchStudentMembership(Base):
    """Active and historical student memberships inside course batches (preserves transfer history)."""

    __tablename__ = "batch_student_memberships"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    batch_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("course_batches.id", ondelete="CASCADE"), nullable=False, index=True
    )
    course_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    student_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    registration_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("course_registrations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("true"), default=True, index=True
    )
    joined_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    left_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    transfer_note: Mapped[str] = mapped_column(String(240), nullable=False, server_default="")


class CoursePaymentTransaction(Base):
    """Auditable server-side Razorpay order, checkout verification, webhook & refund log."""

    __tablename__ = "course_payment_transactions"
    __table_args__ = (
        CheckConstraint("amount_paise >= 0", name="ck_cpt_amount_nonneg"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    course_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    registration_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("course_registrations.id", ondelete="SET NULL"), nullable=True, index=True
    )
    razorpay_order_id: Mapped[str | None] = mapped_column(String(120), nullable=True, unique=True, index=True)
    razorpay_payment_id: Mapped[str | None] = mapped_column(String(120), nullable=True, unique=True, index=True)
    razorpay_signature: Mapped[str | None] = mapped_column(String(256), nullable=True)
    receipt: Mapped[str] = mapped_column(String(120), nullable=False, server_default="")
    amount_paise: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    currency: Mapped[str] = mapped_column(String(12), nullable=False, server_default="INR")
    payment_method: Mapped[str | None] = mapped_column(String(40), nullable=True)
    payment_status: Mapped[str] = mapped_column(
        String(32), nullable=False, server_default="created", index=True
    )  # created | pending | authorized | captured | failed | cancelled | refunded
    verification_status: Mapped[str] = mapped_column(
        String(32), nullable=False, server_default="unverified", index=True
    )  # unverified | verified | signature_failed
    refund_status: Mapped[str] = mapped_column(
        String(32), nullable=False, server_default="none"
    )  # none | initiated | processed | failed
    refund_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    webhook_event_id: Mapped[str | None] = mapped_column(String(140), nullable=True, unique=True)
    gateway_error: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
    raw_metadata_json: Mapped[dict] = mapped_column(
        _JSON_LIST_TYPE, nullable=False, server_default="{}", default=dict
    )
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    refunded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
