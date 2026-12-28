"""step11_complete_upi_offline_payment_system

Revision ID: g7b9c1d3e567
Revises: f6a8b0d2e456
Create Date: 2026-12-28 11:55:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "g7b9c1d3e567"
down_revision: Union[str, Sequence[str], None] = "f6a8b0d2e456"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_JSON_LIST_TYPE = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")
_JSON_DICT_TYPE = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def upgrade() -> None:
    op.create_table(
        "payment_media_blobs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("blob_key", sa.String(length=96), nullable=False),
        sa.Column("kind", sa.String(length=24), nullable=False),
        sa.Column("content_type", sa.String(length=80), nullable=False),
        sa.Column("filename", sa.String(length=255), server_default="", nullable=False),
        sa.Column("size_bytes", sa.Integer(), server_default="0", nullable=False),
        sa.Column("sha256", sa.String(length=64), server_default="", nullable=False),
        sa.Column("data", sa.LargeBinary(), nullable=False),
        sa.Column("uploaded_by_role", sa.String(length=24), server_default="admin", nullable=False),
        sa.Column("uploaded_by_id", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_payment_media_blobs_blob_key", "payment_media_blobs", ["blob_key"], unique=True)
    op.create_index("ix_payment_media_blobs_kind", "payment_media_blobs", ["kind"], unique=False)

    op.create_table(
        "payment_settings",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("institution_name", sa.String(length=160), server_default="DinoSpeak Academy", nullable=False),
        sa.Column("account_holder_name", sa.String(length=160), server_default="", nullable=False),
        sa.Column("upi_id", sa.String(length=160), server_default="", nullable=False),
        sa.Column("qr_image_blob_id", sa.Integer(), nullable=True),
        sa.Column("qr_image_filename", sa.String(length=255), server_default="", nullable=False),
        sa.Column("qr_detected_upi_id", sa.String(length=160), server_default="", nullable=False),
        sa.Column("qr_detected_fixed_amount", sa.Integer(), nullable=True),
        sa.Column("qr_mismatch_warning", sa.String(length=300), server_default="", nullable=False),
        sa.Column("online_upi_enabled", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("offline_payment_enabled", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column(
            "payment_instructions",
            sa.Text(),
            server_default="Scan the official UPI QR or pay using your UPI app, then upload the payment screenshot and UTR reference for Admin verification.",
            nullable=False,
        ),
        sa.Column(
            "receipt_footer_note",
            sa.Text(),
            server_default="Official payment receipt verified by DinoSpeak Administration.",
            nullable=False,
        ),
        sa.Column("updated_by_admin", sa.String(length=80), server_default="", nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["qr_image_blob_id"], ["payment_media_blobs.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "discount_coupons",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("code", sa.String(length=48), nullable=False),
        sa.Column("description", sa.String(length=300), server_default="", nullable=False),
        sa.Column("discount_type", sa.String(length=20), server_default="fixed", nullable=False),
        sa.Column("discount_value", sa.Integer(), server_default="0", nullable=False),
        sa.Column("applicable_course_ids_json", _JSON_LIST_TYPE, server_default="[]", nullable=False),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("max_total_uses", sa.Integer(), nullable=True),
        sa.Column("max_uses_per_student", sa.Integer(), server_default="1", nullable=False),
        sa.Column("min_course_fee", sa.Integer(), server_default="0", nullable=False),
        sa.Column("allowed_student_ids_json", _JSON_LIST_TYPE, server_default="[]", nullable=False),
        sa.Column("reserved_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("redeemed_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("created_by_admin", sa.String(length=80), server_default="admin", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("discount_value >= 0", name="ck_dc_value_nonneg"),
        sa.CheckConstraint("max_uses_per_student >= 1", name="ck_dc_student_limit_pos"),
        sa.CheckConstraint("min_course_fee >= 0", name="ck_dc_min_fee_nonneg"),
        sa.CheckConstraint("reserved_count >= 0", name="ck_dc_reserved_nonneg"),
        sa.CheckConstraint("redeemed_count >= 0", name="ck_dc_redeemed_nonneg"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_discount_coupons_code", "discount_coupons", ["code"], unique=True)
    op.create_index("ix_discount_coupons_is_active", "discount_coupons", ["is_active"], unique=False)

    op.create_table(
        "course_payment_submissions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("payment_reference", sa.String(length=64), nullable=False),
        sa.Column("idempotency_key", sa.String(length=100), nullable=True),
        sa.Column("student_id", sa.Integer(), nullable=False),
        sa.Column("course_id", sa.Integer(), nullable=False),
        sa.Column("registration_id", sa.Integer(), nullable=True),
        sa.Column("original_fee_inr", sa.Integer(), server_default="0", nullable=False),
        sa.Column("coupon_id", sa.Integer(), nullable=True),
        sa.Column("coupon_code", sa.String(length=48), nullable=True),
        sa.Column("discount_amount_inr", sa.Integer(), server_default="0", nullable=False),
        sa.Column("final_payable_inr", sa.Integer(), server_default="0", nullable=False),
        sa.Column("reported_paid_inr", sa.Integer(), server_default="0", nullable=False),
        sa.Column("verified_received_inr", sa.Integer(), nullable=True),
        sa.Column("payment_channel", sa.String(length=24), nullable=False),
        sa.Column("payment_method", sa.String(length=32), nullable=False),
        sa.Column("upi_transaction_id", sa.String(length=120), nullable=True),
        sa.Column("upi_transaction_id_norm", sa.String(length=120), nullable=True),
        sa.Column("payment_date", sa.String(length=24), server_default="", nullable=False),
        sa.Column("paid_to_staff", sa.String(length=120), server_default="", nullable=False),
        sa.Column("offline_receipt_number", sa.String(length=80), server_default="", nullable=False),
        sa.Column("student_remarks", sa.Text(), server_default="", nullable=False),
        sa.Column("proof_blob_id", sa.Integer(), nullable=True),
        sa.Column("proof_filename", sa.String(length=255), server_default="", nullable=False),
        sa.Column("verification_status", sa.String(length=32), server_default="pending_verification", nullable=False),
        sa.Column("checklist_json", _JSON_DICT_TYPE, server_default="{}", nullable=False),
        sa.Column("verified_by_admin", sa.String(length=80), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("admin_remarks", sa.Text(), server_default="", nullable=False),
        sa.Column("rejection_reason", sa.Text(), server_default="", nullable=False),
        sa.Column("receipt_number", sa.String(length=64), nullable=True),
        sa.Column("recorded_by_admin", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("original_fee_inr >= 0", name="ck_cps_orig_nonneg"),
        sa.CheckConstraint("discount_amount_inr >= 0", name="ck_cps_disc_nonneg"),
        sa.CheckConstraint("final_payable_inr >= 0", name="ck_cps_final_nonneg"),
        sa.CheckConstraint("reported_paid_inr >= 0", name="ck_cps_rep_nonneg"),
        sa.ForeignKeyConstraint(["coupon_id"], ["discount_coupons.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["course_id"], ["courses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["proof_blob_id"], ["payment_media_blobs.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["registration_id"], ["course_registrations.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("idempotency_key"),
    )
    op.create_index("ix_course_payment_submissions_coupon_id", "course_payment_submissions", ["coupon_id"], unique=False)
    op.create_index("ix_course_payment_submissions_course_id", "course_payment_submissions", ["course_id"], unique=False)
    op.create_index("ix_course_payment_submissions_payment_channel", "course_payment_submissions", ["payment_channel"], unique=False)
    op.create_index("ix_course_payment_submissions_payment_reference", "course_payment_submissions", ["payment_reference"], unique=True)
    op.create_index("ix_course_payment_submissions_receipt_number", "course_payment_submissions", ["receipt_number"], unique=True)
    op.create_index("ix_course_payment_submissions_registration_id", "course_payment_submissions", ["registration_id"], unique=False)
    op.create_index("ix_course_payment_submissions_student_id", "course_payment_submissions", ["student_id"], unique=False)
    op.create_index("ix_course_payment_submissions_upi_transaction_id", "course_payment_submissions", ["upi_transaction_id"], unique=False)
    op.create_index("ix_course_payment_submissions_verification_status", "course_payment_submissions", ["verification_status"], unique=False)
    op.create_index(
        "uq_cps_active_utr",
        "course_payment_submissions",
        ["upi_transaction_id_norm"],
        unique=True,
        postgresql_where=sa.text(
            "upi_transaction_id_norm IS NOT NULL AND verification_status IN ('pending_verification', 'verified')"
        ),
    )

    op.create_table(
        "coupon_reservations",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("coupon_id", sa.Integer(), nullable=False),
        sa.Column("student_id", sa.Integer(), nullable=False),
        sa.Column("course_id", sa.Integer(), nullable=False),
        sa.Column("submission_id", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(length=24), server_default="reserved", nullable=False),
        sa.Column("reserved_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["coupon_id"], ["discount_coupons.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["course_id"], ["courses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["submission_id"], ["course_payment_submissions.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_coupon_reservations_coupon_id", "coupon_reservations", ["coupon_id"], unique=False)
    op.create_index("ix_coupon_reservations_course_id", "coupon_reservations", ["course_id"], unique=False)
    op.create_index("ix_coupon_reservations_status", "coupon_reservations", ["status"], unique=False)
    op.create_index("ix_coupon_reservations_student_id", "coupon_reservations", ["student_id"], unique=False)
    op.create_index("ix_coupon_reservations_submission_id", "coupon_reservations", ["submission_id"], unique=False)

    op.create_table(
        "payment_receipts",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("receipt_number", sa.String(length=64), nullable=False),
        sa.Column("submission_id", sa.Integer(), nullable=False),
        sa.Column("student_id", sa.Integer(), nullable=False),
        sa.Column("course_id", sa.Integer(), nullable=False),
        sa.Column("registration_id", sa.Integer(), nullable=True),
        sa.Column("original_fee_inr", sa.Integer(), server_default="0", nullable=False),
        sa.Column("coupon_code", sa.String(length=48), nullable=True),
        sa.Column("discount_amount_inr", sa.Integer(), server_default="0", nullable=False),
        sa.Column("final_payable_inr", sa.Integer(), server_default="0", nullable=False),
        sa.Column("verified_received_inr", sa.Integer(), server_default="0", nullable=False),
        sa.Column("payment_channel", sa.String(length=24), nullable=False),
        sa.Column("payment_method", sa.String(length=32), nullable=False),
        sa.Column("transaction_reference", sa.String(length=120), server_default="", nullable=False),
        sa.Column("payment_date", sa.String(length=24), server_default="", nullable=False),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("verified_by_admin", sa.String(length=80), nullable=False),
        sa.Column("institution_name", sa.String(length=160), server_default="DinoSpeak Academy", nullable=False),
        sa.Column("issued_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["course_id"], ["courses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["registration_id"], ["course_registrations.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["submission_id"], ["course_payment_submissions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("submission_id", name="uq_pr_submission_id"),
    )
    op.create_index("ix_payment_receipts_course_id", "payment_receipts", ["course_id"], unique=False)
    op.create_index("ix_payment_receipts_receipt_number", "payment_receipts", ["receipt_number"], unique=True)
    op.create_index("ix_payment_receipts_student_id", "payment_receipts", ["student_id"], unique=False)

    op.create_table(
        "payment_audit_logs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("submission_id", sa.Integer(), nullable=True),
        sa.Column("actor_role", sa.String(length=24), nullable=False),
        sa.Column("actor_id", sa.String(length=80), server_default="", nullable=False),
        sa.Column("action", sa.String(length=48), nullable=False),
        sa.Column("detail", sa.Text(), server_default="", nullable=False),
        sa.Column("metadata_json", _JSON_DICT_TYPE, server_default="{}", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["submission_id"], ["course_payment_submissions.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_payment_audit_logs_action", "payment_audit_logs", ["action"], unique=False)
    op.create_index("ix_payment_audit_logs_submission_id", "payment_audit_logs", ["submission_id"], unique=False)

    # Seed singleton default payment_settings row safely + initialize 4 initial course fees to INR 1
    op.execute(
        sa.text(
            "INSERT INTO payment_settings (id, institution_name, account_holder_name, upi_id, online_upi_enabled, offline_payment_enabled) "
            "VALUES (1, 'DinoSpeak Academy', '', '', true, true) ON CONFLICT (id) DO NOTHING;"
        )
        if op.get_bind().dialect.name == "postgresql"
        else sa.text(
            "INSERT OR IGNORE INTO payment_settings (id, institution_name, account_holder_name, upi_id, online_upi_enabled, offline_payment_enabled) "
            "VALUES (1, 'DinoSpeak Academy', '', '', 1, 1);"
        )
    )
    op.execute(
        sa.text(
            "UPDATE courses SET fee_amount = 1 WHERE code IN ('vedic_maths', 'abacus', 'phonics', 'chess');"
        )
    )

    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        for tbl in (
            "payment_media_blobs",
            "payment_settings",
            "discount_coupons",
            "course_payment_submissions",
            "coupon_reservations",
            "payment_receipts",
            "payment_audit_logs",
        ):
            op.execute(sa.text(f"ALTER TABLE {tbl} ENABLE ROW LEVEL SECURITY;"))


def downgrade() -> None:
    op.drop_index("ix_payment_audit_logs_submission_id", table_name="payment_audit_logs")
    op.drop_index("ix_payment_audit_logs_action", table_name="payment_audit_logs")
    op.drop_table("payment_audit_logs")

    op.drop_index("ix_payment_receipts_student_id", table_name="payment_receipts")
    op.drop_index("ix_payment_receipts_receipt_number", table_name="payment_receipts")
    op.drop_index("ix_payment_receipts_course_id", table_name="payment_receipts")
    op.drop_table("payment_receipts")

    op.drop_index("ix_coupon_reservations_submission_id", table_name="coupon_reservations")
    op.drop_index("ix_coupon_reservations_student_id", table_name="coupon_reservations")
    op.drop_index("ix_coupon_reservations_status", table_name="coupon_reservations")
    op.drop_index("ix_coupon_reservations_course_id", table_name="coupon_reservations")
    op.drop_index("ix_coupon_reservations_coupon_id", table_name="coupon_reservations")
    op.drop_table("coupon_reservations")

    op.drop_index("uq_cps_active_utr", table_name="course_payment_submissions")
    op.drop_index("ix_course_payment_submissions_verification_status", table_name="course_payment_submissions")
    op.drop_index("ix_course_payment_submissions_upi_transaction_id", table_name="course_payment_submissions")
    op.drop_index("ix_course_payment_submissions_student_id", table_name="course_payment_submissions")
    op.drop_index("ix_course_payment_submissions_registration_id", table_name="course_payment_submissions")
    op.drop_index("ix_course_payment_submissions_receipt_number", table_name="course_payment_submissions")
    op.drop_index("ix_course_payment_submissions_payment_reference", table_name="course_payment_submissions")
    op.drop_index("ix_course_payment_submissions_payment_channel", table_name="course_payment_submissions")
    op.drop_index("ix_course_payment_submissions_coupon_id", table_name="course_payment_submissions")
    op.drop_index("ix_course_payment_submissions_course_id", table_name="course_payment_submissions")
    op.drop_table("course_payment_submissions")

    op.drop_index("ix_discount_coupons_is_active", table_name="discount_coupons")
    op.drop_index("ix_discount_coupons_code", table_name="discount_coupons")
    op.drop_table("discount_coupons")

    op.drop_table("payment_settings")

    op.drop_index("ix_payment_media_blobs_kind", table_name="payment_media_blobs")
    op.drop_index("ix_payment_media_blobs_blob_key", table_name="payment_media_blobs")
    op.drop_table("payment_media_blobs")
