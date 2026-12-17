"""add dino academy tables

Revision ID: c7f19d3e82b4
Revises: a4b8e2f190c3
Create Date: 2026-12-16 12:10:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "c7f19d3e82b4"
down_revision: Union[str, Sequence[str], None] = "a4b8e2f190c3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "academy_classes",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("code", sa.String(length=80), nullable=False),
        sa.Column("class_type", sa.String(length=20), nullable=False),
        sa.Column("class_level", sa.SmallInteger(), nullable=False),
        sa.Column("board", sa.String(length=80), server_default="All Boards", nullable=False),
        sa.Column("subject", sa.String(length=60), nullable=False),
        sa.Column("chapter", sa.String(length=120), server_default="", nullable=False),
        sa.Column("topic", sa.String(length=140), server_default="", nullable=False),
        sa.Column("title", sa.String(length=180), nullable=False),
        sa.Column("tamil_title", sa.String(length=200), server_default="", nullable=False),
        sa.Column("description", sa.Text(), server_default="", nullable=False),
        sa.Column("tamil_description", sa.Text(), server_default="", nullable=False),
        sa.Column("teacher_name", sa.String(length=120), nullable=False),
        sa.Column("language", sa.String(length=16), server_default="en", nullable=False),
        sa.Column("thumbnail_url", sa.String(length=500), nullable=True),
        sa.Column("video_url", sa.String(length=500), nullable=True),
        sa.Column("materials_json", postgresql.JSONB(astext_type=sa.Text()), server_default="[]", nullable=False),
        sa.Column("scheduled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("duration_minutes", sa.Integer(), server_default="30", nullable=False),
        sa.Column("required_xp", sa.Integer(), server_default="0", nullable=False),
        sa.Column("reward_xp", sa.Integer(), server_default="50", nullable=False),
        sa.Column("status", sa.String(length=24), server_default="draft", nullable=False),
        sa.Column("is_published", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("class_level >= 1 AND class_level <= 12", name="acad_cls_level_range"),
        sa.CheckConstraint("required_xp >= 0", name="acad_req_xp_nonneg"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_academy_classes_class_level", "academy_classes", ["class_level"])
    op.create_index("ix_academy_classes_class_type", "academy_classes", ["class_type"])
    op.create_index("ix_academy_classes_code", "academy_classes", ["code"], unique=True)
    op.create_index("ix_academy_classes_is_published", "academy_classes", ["is_published"])
    op.create_index("ix_academy_classes_scheduled_at", "academy_classes", ["scheduled_at"])
    op.create_index("ix_academy_classes_status", "academy_classes", ["status"])
    op.create_index("ix_academy_classes_subject", "academy_classes", ["subject"])

    op.create_table(
        "academy_entitlements",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("student_id", sa.Integer(), nullable=False),
        sa.Column("class_id", sa.Integer(), nullable=False),
        sa.Column("xp_paid", sa.Integer(), server_default="0", nullable=False),
        sa.Column("status", sa.String(length=20), server_default="active", nullable=False),
        sa.Column("unlocked_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["class_id"], ["academy_classes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("student_id", "class_id", name="uq_acad_student_class_ent"),
    )
    op.create_index("ix_academy_entitlements_class_id", "academy_entitlements", ["class_id"])
    op.create_index("ix_academy_entitlements_student_id", "academy_entitlements", ["student_id"])

    op.create_table(
        "academy_xp_transactions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("student_id", sa.Integer(), nullable=False),
        sa.Column("class_id", sa.Integer(), nullable=True),
        sa.Column("tx_type", sa.String(length=20), nullable=False),
        sa.Column("amount", sa.Integer(), nullable=False),
        sa.Column("description", sa.String(length=240), server_default="", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["class_id"], ["academy_classes.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_academy_xp_transactions_class_id", "academy_xp_transactions", ["class_id"])
    op.create_index("ix_academy_xp_transactions_student_id", "academy_xp_transactions", ["student_id"])
    op.create_index("ix_academy_xp_transactions_tx_type", "academy_xp_transactions", ["tx_type"])

    op.create_table(
        "academy_video_progress",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("student_id", sa.Integer(), nullable=False),
        sa.Column("class_id", sa.Integer(), nullable=False),
        sa.Column("last_position_sec", sa.Float(), server_default="0", nullable=False),
        sa.Column("duration_sec", sa.Float(), server_default="0", nullable=False),
        sa.Column("progress_percent", sa.SmallInteger(), server_default="0", nullable=False),
        sa.Column("completed", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["class_id"], ["academy_classes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("student_id", "class_id", name="uq_acad_student_video_prog"),
    )
    op.create_index("ix_academy_video_progress_class_id", "academy_video_progress", ["class_id"])
    op.create_index("ix_academy_video_progress_student_id", "academy_video_progress", ["student_id"])

    op.create_table(
        "academy_live_attendance",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("student_id", sa.Integer(), nullable=False),
        sa.Column("class_id", sa.Integer(), nullable=False),
        sa.Column("joined_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("left_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("hand_raised", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("mic_permitted", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("attended_minutes", sa.Integer(), server_default="1", nullable=False),
        sa.ForeignKeyConstraint(["class_id"], ["academy_classes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("student_id", "class_id", name="uq_acad_student_live_att"),
    )
    op.create_index("ix_academy_live_attendance_class_id", "academy_live_attendance", ["class_id"])
    op.create_index("ix_academy_live_attendance_student_id", "academy_live_attendance", ["student_id"])

    op.create_table(
        "academy_live_doubts",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("class_id", sa.Integer(), nullable=False),
        sa.Column("student_id", sa.Integer(), nullable=False),
        sa.Column("student_name", sa.String(length=120), nullable=False),
        sa.Column("question_text", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=20), server_default="pending", nullable=False),
        sa.Column("teacher_reply", sa.Text(), server_default="", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["class_id"], ["academy_classes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_academy_live_doubts_class_id", "academy_live_doubts", ["class_id"])
    op.create_index("ix_academy_live_doubts_student_id", "academy_live_doubts", ["student_id"])

    op.create_table(
        "academy_assignments",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("academy_class_id", sa.Integer(), nullable=True),
        sa.Column("kind", sa.String(length=20), nullable=False),
        sa.Column("class_level", sa.SmallInteger(), nullable=False),
        sa.Column("subject", sa.String(length=60), nullable=False),
        sa.Column("chapter", sa.String(length=120), server_default="", nullable=False),
        sa.Column("title", sa.String(length=180), nullable=False),
        sa.Column("tamil_title", sa.String(length=200), server_default="", nullable=False),
        sa.Column("instructions", sa.Text(), server_default="", nullable=False),
        sa.Column("due_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("max_marks", sa.Integer(), server_default="10", nullable=False),
        sa.Column("xp_reward", sa.Integer(), server_default="40", nullable=False),
        sa.Column("attachment_url", sa.String(length=500), nullable=True),
        sa.Column("questions_json", postgresql.JSONB(astext_type=sa.Text()), server_default="[]", nullable=False),
        sa.Column("is_published", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("class_level >= 1 AND class_level <= 12", name="acad_assign_cls_range"),
        sa.ForeignKeyConstraint(["academy_class_id"], ["academy_classes.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_academy_assignments_academy_class_id", "academy_assignments", ["academy_class_id"])
    op.create_index("ix_academy_assignments_class_level", "academy_assignments", ["class_level"])
    op.create_index("ix_academy_assignments_is_published", "academy_assignments", ["is_published"])
    op.create_index("ix_academy_assignments_kind", "academy_assignments", ["kind"])
    op.create_index("ix_academy_assignments_subject", "academy_assignments", ["subject"])

    op.create_table(
        "academy_submissions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("assignment_id", sa.Integer(), nullable=False),
        sa.Column("student_id", sa.Integer(), nullable=False),
        sa.Column("answers_json", postgresql.JSONB(astext_type=sa.Text()), server_default="[]", nullable=False),
        sa.Column("text_answer", sa.Text(), server_default="", nullable=False),
        sa.Column("attachment_url", sa.String(length=500), nullable=True),
        sa.Column("auto_score", sa.Integer(), nullable=True),
        sa.Column("teacher_marks", sa.Integer(), nullable=True),
        sa.Column("teacher_feedback", sa.Text(), server_default="", nullable=False),
        sa.Column("status", sa.String(length=20), server_default="submitted", nullable=False),
        sa.Column("xp_awarded", sa.Integer(), server_default="0", nullable=False),
        sa.Column("submitted_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("graded_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["assignment_id"], ["academy_assignments.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("assignment_id", "student_id", name="uq_acad_assign_student"),
    )
    op.create_index("ix_academy_submissions_assignment_id", "academy_submissions", ["assignment_id"])
    op.create_index("ix_academy_submissions_student_id", "academy_submissions", ["student_id"])


def downgrade() -> None:
    op.drop_table("academy_submissions")
    op.drop_table("academy_assignments")
    op.drop_table("academy_live_doubts")
    op.drop_table("academy_live_attendance")
    op.drop_table("academy_video_progress")
    op.drop_table("academy_xp_transactions")
    op.drop_table("academy_entitlements")
    op.drop_table("academy_classes")
