"""step8_courses_batches_live_access

Revision ID: d4e6f8a0b234
Revises: c3d5e7f9a123
Create Date: 2026-12-23 15:10:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "d4e6f8a0b234"
down_revision: Union[str, Sequence[str], None] = "c3d5e7f9a123"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_JSON_LIST_TYPE = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def upgrade() -> None:
    op.create_table(
        "courses",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("tamil_name", sa.String(length=200), server_default="", nullable=False),
        sa.Column("description", sa.Text(), server_default="", nullable=False),
        sa.Column("tamil_description", sa.Text(), server_default="", nullable=False),
        sa.Column("benefits_json", _JSON_LIST_TYPE, server_default="[]", nullable=False),
        sa.Column("tamil_benefits_json", _JSON_LIST_TYPE, server_default="[]", nullable=False),
        sa.Column("illustration_key", sa.String(length=64), server_default="vedic_maths", nullable=False),
        sa.Column("image_url", sa.String(length=500), nullable=True),
        sa.Column("duration_label", sa.String(length=80), server_default="8 Weeks", nullable=False),
        sa.Column("fee_amount", sa.Integer(), server_default="0", nullable=False),
        sa.Column("currency", sa.String(length=12), server_default="INR", nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("sort_order", sa.Integer(), server_default="1", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("fee_amount >= 0", name="ck_course_fee_nonneg"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_courses_code"), "courses", ["code"], unique=True)
    op.create_index(op.f("ix_courses_is_active"), "courses", ["is_active"], unique=False)

    op.create_table(
        "course_batches",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("course_id", sa.Integer(), nullable=False),
        sa.Column("batch_code", sa.String(length=64), nullable=False),
        sa.Column("batch_name", sa.String(length=140), nullable=False),
        sa.Column("teacher_id", sa.Integer(), nullable=True),
        sa.Column("capacity", sa.Integer(), server_default="20", nullable=False),
        sa.Column("start_date", sa.String(length=24), server_default="", nullable=False),
        sa.Column("end_date", sa.String(length=24), server_default="", nullable=False),
        sa.Column("class_days", sa.String(length=120), server_default="Mon, Wed, Fri", nullable=False),
        sa.Column("class_timing", sa.String(length=100), server_default="04:00 PM - 05:00 PM", nullable=False),
        sa.Column("status", sa.String(length=24), server_default="active", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("capacity >= 1 AND capacity <= 500", name="ck_course_batch_cap"),
        sa.ForeignKeyConstraint(["course_id"], ["courses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["teacher_id"], ["teacher_accounts.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_course_batches_batch_code"), "course_batches", ["batch_code"], unique=True)
    op.create_index(op.f("ix_course_batches_course_id"), "course_batches", ["course_id"], unique=False)
    op.create_index(op.f("ix_course_batches_status"), "course_batches", ["status"], unique=False)
    op.create_index(op.f("ix_course_batches_teacher_id"), "course_batches", ["teacher_id"], unique=False)

    op.create_table(
        "course_registrations",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("student_id", sa.Integer(), nullable=False),
        sa.Column("course_id", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=24), server_default="waiting_batch", nullable=False),
        sa.Column("batch_id", sa.Integer(), nullable=True),
        sa.Column("authorized_by_admin", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("payment_required", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("payment_status", sa.String(length=24), server_default="deferred", nullable=False),
        sa.Column("fee_amount_snapshot", sa.Integer(), server_default="0", nullable=False),
        sa.Column("payment_reference", sa.String(length=120), nullable=True),
        sa.Column("paid_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("registered_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["batch_id"], ["course_batches.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["course_id"], ["courses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("student_id", "course_id", name="uq_course_reg_student_course"),
    )
    op.create_index(op.f("ix_course_registrations_batch_id"), "course_registrations", ["batch_id"], unique=False)
    op.create_index(op.f("ix_course_registrations_course_id"), "course_registrations", ["course_id"], unique=False)
    op.create_index(op.f("ix_course_registrations_status"), "course_registrations", ["status"], unique=False)
    op.create_index(op.f("ix_course_registrations_student_id"), "course_registrations", ["student_id"], unique=False)

    op.create_table(
        "batch_student_memberships",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("batch_id", sa.Integer(), nullable=False),
        sa.Column("course_id", sa.Integer(), nullable=False),
        sa.Column("student_id", sa.Integer(), nullable=False),
        sa.Column("registration_id", sa.Integer(), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("joined_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("left_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("transfer_note", sa.String(length=240), server_default="", nullable=False),
        sa.ForeignKeyConstraint(["batch_id"], ["course_batches.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["course_id"], ["courses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["registration_id"], ["course_registrations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_batch_student_memberships_batch_id"), "batch_student_memberships", ["batch_id"], unique=False)
    op.create_index(op.f("ix_batch_student_memberships_course_id"), "batch_student_memberships", ["course_id"], unique=False)
    op.create_index(op.f("ix_batch_student_memberships_is_active"), "batch_student_memberships", ["is_active"], unique=False)
    op.create_index(op.f("ix_batch_student_memberships_registration_id"), "batch_student_memberships", ["registration_id"], unique=False)
    op.create_index(op.f("ix_batch_student_memberships_student_id"), "batch_student_memberships", ["student_id"], unique=False)

    # Non-destructive foreign-key linkage columns on existing Academy tables
    op.add_column("academy_classes", sa.Column("course_id", sa.Integer(), nullable=True))
    op.add_column("academy_classes", sa.Column("batch_id", sa.Integer(), nullable=True))
    op.add_column("academy_classes", sa.Column("is_course_batch_class", sa.Boolean(), server_default="false", nullable=False))
    op.create_index(op.f("ix_academy_classes_batch_id"), "academy_classes", ["batch_id"], unique=False)
    op.create_index(op.f("ix_academy_classes_course_id"), "academy_classes", ["course_id"], unique=False)
    op.create_index(op.f("ix_academy_classes_is_course_batch_class"), "academy_classes", ["is_course_batch_class"], unique=False)
    op.create_foreign_key("fk_academy_classes_course_id", "academy_classes", "courses", ["course_id"], ["id"], ondelete="SET NULL")
    op.create_foreign_key("fk_academy_classes_batch_id", "academy_classes", "course_batches", ["batch_id"], ["id"], ondelete="SET NULL")

    op.add_column("academy_live_attendance", sa.Column("course_id", sa.Integer(), nullable=True))
    op.add_column("academy_live_attendance", sa.Column("batch_id", sa.Integer(), nullable=True))
    op.create_index(op.f("ix_academy_live_attendance_batch_id"), "academy_live_attendance", ["batch_id"], unique=False)
    op.create_index(op.f("ix_academy_live_attendance_course_id"), "academy_live_attendance", ["course_id"], unique=False)
    op.create_foreign_key("fk_academy_live_att_course_id", "academy_live_attendance", "courses", ["course_id"], ["id"], ondelete="SET NULL")
    op.create_foreign_key("fk_academy_live_att_batch_id", "academy_live_attendance", "course_batches", ["batch_id"], ["id"], ondelete="SET NULL")

    op.add_column("academy_live_sessions", sa.Column("course_id", sa.Integer(), nullable=True))
    op.add_column("academy_live_sessions", sa.Column("batch_id", sa.Integer(), nullable=True))
    op.create_index(op.f("ix_academy_live_sessions_batch_id"), "academy_live_sessions", ["batch_id"], unique=False)
    op.create_index(op.f("ix_academy_live_sessions_course_id"), "academy_live_sessions", ["course_id"], unique=False)
    op.create_foreign_key("fk_academy_live_sess_course_id", "academy_live_sessions", "courses", ["course_id"], ["id"], ondelete="SET NULL")
    op.create_foreign_key("fk_academy_live_sess_batch_id", "academy_live_sessions", "course_batches", ["batch_id"], ["id"], ondelete="SET NULL")

    # Enable Row Level Security on new public tables in Postgres
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        for tbl in ("courses", "course_batches", "course_registrations", "batch_student_memberships"):
            op.execute(sa.text(f"ALTER TABLE {tbl} ENABLE ROW LEVEL SECURITY;"))


def downgrade() -> None:
    op.drop_constraint("fk_academy_live_sess_batch_id", "academy_live_sessions", type_="foreignkey")
    op.drop_constraint("fk_academy_live_sess_course_id", "academy_live_sessions", type_="foreignkey")
    op.drop_index(op.f("ix_academy_live_sessions_course_id"), table_name="academy_live_sessions")
    op.drop_index(op.f("ix_academy_live_sessions_batch_id"), table_name="academy_live_sessions")
    op.drop_column("academy_live_sessions", "batch_id")
    op.drop_column("academy_live_sessions", "course_id")

    op.drop_constraint("fk_academy_live_att_batch_id", "academy_live_attendance", type_="foreignkey")
    op.drop_constraint("fk_academy_live_att_course_id", "academy_live_attendance", type_="foreignkey")
    op.drop_index(op.f("ix_academy_live_attendance_course_id"), table_name="academy_live_attendance")
    op.drop_index(op.f("ix_academy_live_attendance_batch_id"), table_name="academy_live_attendance")
    op.drop_column("academy_live_attendance", "batch_id")
    op.drop_column("academy_live_attendance", "course_id")

    op.drop_constraint("fk_academy_classes_batch_id", "academy_classes", type_="foreignkey")
    op.drop_constraint("fk_academy_classes_course_id", "academy_classes", type_="foreignkey")
    op.drop_index(op.f("ix_academy_classes_is_course_batch_class"), table_name="academy_classes")
    op.drop_index(op.f("ix_academy_classes_course_id"), table_name="academy_classes")
    op.drop_index(op.f("ix_academy_classes_batch_id"), table_name="academy_classes")
    op.drop_column("academy_classes", "is_course_batch_class")
    op.drop_column("academy_classes", "batch_id")
    op.drop_column("academy_classes", "course_id")

    op.drop_index(op.f("ix_batch_student_memberships_student_id"), table_name="batch_student_memberships")
    op.drop_index(op.f("ix_batch_student_memberships_registration_id"), table_name="batch_student_memberships")
    op.drop_index(op.f("ix_batch_student_memberships_is_active"), table_name="batch_student_memberships")
    op.drop_index(op.f("ix_batch_student_memberships_course_id"), table_name="batch_student_memberships")
    op.drop_index(op.f("ix_batch_student_memberships_batch_id"), table_name="batch_student_memberships")
    op.drop_table("batch_student_memberships")

    op.drop_index(op.f("ix_course_registrations_student_id"), table_name="course_registrations")
    op.drop_index(op.f("ix_course_registrations_status"), table_name="course_registrations")
    op.drop_index(op.f("ix_course_registrations_course_id"), table_name="course_registrations")
    op.drop_index(op.f("ix_course_registrations_batch_id"), table_name="course_registrations")
    op.drop_table("course_registrations")

    op.drop_index(op.f("ix_course_batches_teacher_id"), table_name="course_batches")
    op.drop_index(op.f("ix_course_batches_status"), table_name="course_batches")
    op.drop_index(op.f("ix_course_batches_course_id"), table_name="course_batches")
    op.drop_index(op.f("ix_course_batches_batch_code"), table_name="course_batches")
    op.drop_table("course_batches")

    op.drop_index(op.f("ix_courses_is_active"), table_name="courses")
    op.drop_index(op.f("ix_courses_code"), table_name="courses")
    op.drop_table("courses")
