"""SQLAlchemy ORM models for DinoSpeak UPI QR, Offline Payments, Coupons, Receipts, Settings & Audit History."""

from datetime import datetime

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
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
_JSON_DICT_TYPE = JSON().with_variant(JSONB, "postgresql")


class PaymentMediaBlob(Base):
    """Serverless-safe binary storage for Admin QR scanner images and Student payment proof uploads."""

    __tablename__ = "payment_media_blobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    blob_key: Mapped[str] = mapped_column(String(96), nullable=False, unique=True, index=True)
    kind: Mapped[str] = mapped_column(String(24), nullable=False, index=True)  # qr_scanner | payment_proof
    content_type: Mapped[str] = mapped_column(String(80), nullable=False)
    filename: Mapped[str] = mapped_column(String(255), nullable=False, server_default="")
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    sha256: Mapped[str] = mapped_column(String(64), nullable=False, server_default="")
    data: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    uploaded_by_role: Mapped[str] = mapped_column(String(24), nullable=False, server_default="admin")
    uploaded_by_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class PaymentSettings(Base):
    """Singleton Admin payment settings storing institutional UPI, QR scanner reference, and flags."""

    __tablename__ = "payment_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    institution_name: Mapped[str] = mapped_column(
        String(160), nullable=False, server_default="DinoSpeak Academy"
    )
    account_holder_name: Mapped[str] = mapped_column(String(160), nullable=False, server_default="")
    upi_id: Mapped[str] = mapped_column(String(160), nullable=False, server_default="")
    qr_image_blob_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("payment_media_blobs.id", ondelete="SET NULL"), nullable=True
    )
    qr_image_filename: Mapped[str] = mapped_column(String(255), nullable=False, server_default="")
    qr_detected_upi_id: Mapped[str] = mapped_column(String(160), nullable=False, server_default="")
    qr_detected_fixed_amount: Mapped[int | None] = mapped_column(Integer, nullable=True)
    qr_mismatch_warning: Mapped[str] = mapped_column(String(300), nullable=False, server_default="")
    online_upi_enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("true"), default=True
    )
    offline_payment_enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("true"), default=True
    )
    payment_instructions: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        server_default="Scan the official UPI QR or pay using your UPI app, then upload the payment screenshot and UTR reference for Admin verification.",
    )
    receipt_footer_note: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        server_default="Official payment receipt verified by DinoSpeak Administration.",
    )
    updated_by_admin: Mapped[str] = mapped_column(String(80), nullable=False, server_default="")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class DiscountCoupon(Base):
    """Admin-controlled course fee discount coupons with concurrency-safe reservation & redemption."""

    __tablename__ = "discount_coupons"
    __table_args__ = (
        CheckConstraint("discount_value >= 0", name="ck_dc_value_nonneg"),
        CheckConstraint("max_uses_per_student >= 1", name="ck_dc_student_limit_pos"),
        CheckConstraint("min_course_fee >= 0", name="ck_dc_min_fee_nonneg"),
        CheckConstraint("reserved_count >= 0", name="ck_dc_reserved_nonneg"),
        CheckConstraint("redeemed_count >= 0", name="ck_dc_redeemed_nonneg"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(48), nullable=False, unique=True, index=True)
    description: Mapped[str] = mapped_column(String(300), nullable=False, server_default="")
    discount_type: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default="fixed"
    )  # percentage | fixed
    discount_value: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    applicable_course_ids_json: Mapped[list[int]] = mapped_column(
        _JSON_LIST_TYPE, nullable=False, server_default="[]", default=list
    )
    starts_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    max_total_uses: Mapped[int | None] = mapped_column(Integer, nullable=True)
    max_uses_per_student: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")
    min_course_fee: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    allowed_student_ids_json: Mapped[list[int]] = mapped_column(
        _JSON_LIST_TYPE, nullable=False, server_default="[]", default=list
    )
    reserved_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    redeemed_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("true"), default=True, index=True
    )
    created_by_admin: Mapped[str] = mapped_column(String(80), nullable=False, server_default="admin")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class CoursePaymentSubmission(Base):
    """Authoritative student/admin-recorded payment submissions (Online UPI, Offline, ₹0 Coupon)."""

    __tablename__ = "course_payment_submissions"
    __table_args__ = (
        CheckConstraint("original_fee_inr >= 0", name="ck_cps_orig_nonneg"),
        CheckConstraint("discount_amount_inr >= 0", name="ck_cps_disc_nonneg"),
        CheckConstraint("final_payable_inr >= 0", name="ck_cps_final_nonneg"),
        CheckConstraint("reported_paid_inr >= 0", name="ck_cps_rep_nonneg"),
        Index(
            "uq_cps_active_utr",
            "upi_transaction_id_norm",
            unique=True,
            postgresql_where=text(
                "upi_transaction_id_norm IS NOT NULL AND verification_status IN ('pending_verification', 'verified')"
            ),
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    payment_reference: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(100), nullable=True, unique=True)
    student_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    course_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    registration_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("course_registrations.id", ondelete="SET NULL"), nullable=True, index=True
    )
    original_fee_inr: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    coupon_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("discount_coupons.id", ondelete="SET NULL"), nullable=True, index=True
    )
    coupon_code: Mapped[str | None] = mapped_column(String(48), nullable=True)
    discount_amount_inr: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    final_payable_inr: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    reported_paid_inr: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    verified_received_inr: Mapped[int | None] = mapped_column(Integer, nullable=True)
    payment_channel: Mapped[str] = mapped_column(
        String(24), nullable=False, index=True
    )  # online_upi | offline_institution | zero_fee_coupon
    payment_method: Mapped[str] = mapped_column(
        String(32), nullable=False
    )  # upi_qr | upi_app | cash | direct_upi | bank_transfer | coupon_100
    upi_transaction_id: Mapped[str | None] = mapped_column(String(120), nullable=True, index=True)
    upi_transaction_id_norm: Mapped[str | None] = mapped_column(String(120), nullable=True)
    payment_date: Mapped[str] = mapped_column(String(24), nullable=False, server_default="")
    paid_to_staff: Mapped[str] = mapped_column(String(120), nullable=False, server_default="")
    offline_receipt_number: Mapped[str] = mapped_column(String(80), nullable=False, server_default="")
    student_remarks: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
    proof_blob_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("payment_media_blobs.id", ondelete="SET NULL"), nullable=True
    )
    proof_filename: Mapped[str] = mapped_column(String(255), nullable=False, server_default="")
    verification_status: Mapped[str] = mapped_column(
        String(32), nullable=False, server_default="pending_verification", index=True
    )  # initiated | pending_verification | verified | rejected | cancelled
    checklist_json: Mapped[dict] = mapped_column(
        _JSON_DICT_TYPE, nullable=False, server_default="{}", default=dict
    )
    verified_by_admin: Mapped[str | None] = mapped_column(String(80), nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    admin_remarks: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
    rejection_reason: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
    receipt_number: Mapped[str | None] = mapped_column(String(64), nullable=True, unique=True, index=True)
    recorded_by_admin: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false"), default=False
    )
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class CouponReservation(Base):
    """Reservation & redemption ledger preventing concurrent submissions from exceeding coupon limits."""

    __tablename__ = "coupon_reservations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    coupon_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("discount_coupons.id", ondelete="CASCADE"), nullable=False, index=True
    )
    student_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    course_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    submission_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("course_payment_submissions.id", ondelete="SET NULL"), nullable=True, index=True
    )
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, server_default="reserved", index=True
    )  # reserved | redeemed | released | expired
    reserved_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class PaymentReceipt(Base):
    """Official immutable payment receipt generated strictly upon verified Admin approval."""

    __tablename__ = "payment_receipts"
    __table_args__ = (
        UniqueConstraint("submission_id", name="uq_pr_submission_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    receipt_number: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)
    submission_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("course_payment_submissions.id", ondelete="CASCADE"), nullable=False
    )
    student_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    course_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    registration_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("course_registrations.id", ondelete="SET NULL"), nullable=True
    )
    original_fee_inr: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    coupon_code: Mapped[str | None] = mapped_column(String(48), nullable=True)
    discount_amount_inr: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    final_payable_inr: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    verified_received_inr: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    payment_channel: Mapped[str] = mapped_column(String(24), nullable=False)
    payment_method: Mapped[str] = mapped_column(String(32), nullable=False)
    transaction_reference: Mapped[str] = mapped_column(String(120), nullable=False, server_default="")
    payment_date: Mapped[str] = mapped_column(String(24), nullable=False, server_default="")
    verified_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    verified_by_admin: Mapped[str] = mapped_column(String(80), nullable=False)
    institution_name: Mapped[str] = mapped_column(
        String(160), nullable=False, server_default="DinoSpeak Academy"
    )
    issued_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class PaymentAuditLog(Base):
    """Immutable audit log tracking payment submissions, verifications, coupons, fee edits, and exports."""

    __tablename__ = "payment_audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    submission_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("course_payment_submissions.id", ondelete="SET NULL"), nullable=True, index=True
    )
    actor_role: Mapped[str] = mapped_column(String(24), nullable=False)  # student | admin | system
    actor_id: Mapped[str] = mapped_column(String(80), nullable=False, server_default="")
    action: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    detail: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
    metadata_json: Mapped[dict] = mapped_column(
        _JSON_DICT_TYPE, nullable=False, server_default="{}", default=dict
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
