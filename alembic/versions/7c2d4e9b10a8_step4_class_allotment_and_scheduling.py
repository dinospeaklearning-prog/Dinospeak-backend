"""step4_class_allotment_and_scheduling

Revision ID: 7c2d4e9b10a8
Revises: 3d9f1a82e4b0
Create Date: 2026-12-22 17:15:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "7c2d4e9b10a8"
down_revision: Union[str, Sequence[str], None] = "3d9f1a82e4b0"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("academy_classes", sa.Column("end_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        "academy_classes",
        sa.Column("max_participants", sa.Integer(), server_default="40", nullable=False),
    )
    op.add_column(
        "academy_classes",
        sa.Column("timezone_name", sa.String(length=64), server_default="Asia/Kolkata", nullable=False),
    )
    op.add_column("academy_classes", sa.Column("cancel_reason", sa.String(length=300), nullable=True))
    op.add_column("academy_classes", sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        "teacher_class_assignments",
        sa.Column("assigned_by_admin", sa.String(length=80), server_default="admin", nullable=False),
    )

    op.create_table(
        "academy_class_history",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("class_id", sa.Integer(), nullable=False),
        sa.Column("teacher_id", sa.Integer(), nullable=True),
        sa.Column("admin_username", sa.String(length=80), nullable=False),
        sa.Column("action", sa.String(length=48), nullable=False),
        sa.Column("detail", sa.String(length=400), server_default="", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["class_id"], ["academy_classes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["teacher_id"], ["teacher_accounts.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_academy_class_history_action", "academy_class_history", ["action"], unique=False)
    op.create_index("ix_academy_class_history_class_id", "academy_class_history", ["class_id"], unique=False)
    op.create_index("ix_academy_class_history_teacher_id", "academy_class_history", ["teacher_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_academy_class_history_teacher_id", table_name="academy_class_history")
    op.drop_index("ix_academy_class_history_class_id", table_name="academy_class_history")
    op.drop_index("ix_academy_class_history_action", table_name="academy_class_history")
    op.drop_table("academy_class_history")
    op.drop_column("teacher_class_assignments", "assigned_by_admin")
    op.drop_column("academy_classes", "cancelled_at")
    op.drop_column("academy_classes", "cancel_reason")
    op.drop_column("academy_classes", "timezone_name")
    op.drop_column("academy_classes", "max_participants")
    op.drop_column("academy_classes", "end_at")
