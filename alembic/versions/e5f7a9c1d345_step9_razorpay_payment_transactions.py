"""step9_razorpay_payment_transactions

Revision ID: e5f7a9c1d345
Revises: d4e6f8a0b234
Create Date: 2026-12-23 16:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "e5f7a9c1d345"
down_revision: Union[str, Sequence[str], None] = "d4e6f8a0b234"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_JSON_DICT_TYPE = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def upgrade() -> None:
    # Preserve all existing manual enrollments cleanly as unpaid/deferred (never auto-mark Paid)
    op.add_column(
        "course_registrations",
        sa.Column("payment_verified", sa.Boolean(), server_default=sa.text("false"), nullable=False),
    )
    op.add_column(
        "course_registrations",
        sa.Column("enrollment_mode", sa.String(length=32), server_default="manual_unpaid", nullable=False),
    )
    op.add_column(
        "course_registrations",
        sa.Column("refund_status", sa.String(length=32), server_default="none", nullable=False),
    )
    op.add_column(
        "course_registrations",
        sa.Column("latest_order_id", sa.String(length=120), nullable=True),
    )
    op.add_column(
        "course_registrations",
        sa.Column("latest_payment_id", sa.String(length=120), nullable=True),
    )

    op.create_table(
        "course_payment_transactions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("student_id", sa.Integer(), nullable=False),
        sa.Column("course_id", sa.Integer(), nullable=False),
        sa.Column("registration_id", sa.Integer(), nullable=True),
        sa.Column("razorpay_order_id", sa.String(length=120), nullable=True),
        sa.Column("razorpay_payment_id", sa.String(length=120), nullable=True),
        sa.Column("razorpay_signature", sa.String(length=256), nullable=True),
        sa.Column("receipt", sa.String(length=120), server_default="", nullable=False),
        sa.Column("amount_paise", sa.Integer(), server_default="0", nullable=False),
        sa.Column("currency", sa.String(length=12), server_default="INR", nullable=False),
        sa.Column("payment_method", sa.String(length=40), nullable=True),
        sa.Column("payment_status", sa.String(length=32), server_default="created", nullable=False),
        sa.Column("verification_status", sa.String(length=32), server_default="unverified", nullable=False),
        sa.Column("refund_status", sa.String(length=32), server_default="none", nullable=False),
        sa.Column("refund_id", sa.String(length=120), nullable=True),
        sa.Column("webhook_event_id", sa.String(length=140), nullable=True),
        sa.Column("gateway_error", sa.Text(), server_default="", nullable=False),
        sa.Column("raw_metadata_json", _JSON_DICT_TYPE, server_default="{}", nullable=False),
        sa.Column("paid_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("refunded_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("amount_paise >= 0", name="ck_cpt_amount_nonneg"),
        sa.ForeignKeyConstraint(["course_id"], ["courses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["registration_id"], ["course_registrations.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_course_payment_transactions_course_id"), "course_payment_transactions", ["course_id"], unique=False)
    op.create_index(op.f("ix_course_payment_transactions_payment_status"), "course_payment_transactions", ["payment_status"], unique=False)
    op.create_index(op.f("ix_course_payment_transactions_razorpay_order_id"), "course_payment_transactions", ["razorpay_order_id"], unique=True)
    op.create_index(op.f("ix_course_payment_transactions_razorpay_payment_id"), "course_payment_transactions", ["razorpay_payment_id"], unique=True)
    op.create_index(op.f("ix_course_payment_transactions_registration_id"), "course_payment_transactions", ["registration_id"], unique=False)
    op.create_index(op.f("ix_course_payment_transactions_student_id"), "course_payment_transactions", ["student_id"], unique=False)
    op.create_index(op.f("ix_course_payment_transactions_verification_status"), "course_payment_transactions", ["verification_status"], unique=False)
    op.create_unique_constraint(
        "uq_course_payment_transactions_webhook_event_id",
        "course_payment_transactions",
        ["webhook_event_id"],
    )

    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute(sa.text("ALTER TABLE course_payment_transactions ENABLE ROW LEVEL SECURITY;"))


def downgrade() -> None:
    op.drop_constraint(
        "uq_course_payment_transactions_webhook_event_id",
        "course_payment_transactions",
        type_="unique",
    )
    op.drop_index(op.f("ix_course_payment_transactions_verification_status"), table_name="course_payment_transactions")
    op.drop_index(op.f("ix_course_payment_transactions_student_id"), table_name="course_payment_transactions")
    op.drop_index(op.f("ix_course_payment_transactions_registration_id"), table_name="course_payment_transactions")
    op.drop_index(op.f("ix_course_payment_transactions_razorpay_payment_id"), table_name="course_payment_transactions")
    op.drop_index(op.f("ix_course_payment_transactions_razorpay_order_id"), table_name="course_payment_transactions")
    op.drop_index(op.f("ix_course_payment_transactions_payment_status"), table_name="course_payment_transactions")
    op.drop_index(op.f("ix_course_payment_transactions_course_id"), table_name="course_payment_transactions")
    op.drop_table("course_payment_transactions")

    op.drop_column("course_registrations", "latest_payment_id")
    op.drop_column("course_registrations", "latest_order_id")
    op.drop_column("course_registrations", "refund_status")
    op.drop_column("course_registrations", "enrollment_mode")
    op.drop_column("course_registrations", "payment_verified")
