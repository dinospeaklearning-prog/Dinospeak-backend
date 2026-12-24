"""step10_fun_zone_drawing_progress

Revision ID: f6a8b0d2e456
Revises: e5f7a9c1d345
Create Date: 2026-12-24 10:40:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "f6a8b0d2e456"
down_revision: Union[str, Sequence[str], None] = "e5f7a9c1d345"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "fun_student_drawing_progress",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("student_id", sa.Integer(), nullable=False),
        sa.Column("template_code", sa.String(length=80), nullable=False),
        sa.Column("completed", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("best_score", sa.SmallInteger(), server_default="0", nullable=False),
        sa.Column("interior_coverage_pct", sa.SmallInteger(), server_default="0", nullable=False),
        sa.Column("outside_spill_ratio", sa.Float(), server_default="0.0", nullable=False),
        sa.Column("attempts_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("xp_awarded", sa.Integer(), server_default="0", nullable=False),
        sa.Column("coins_awarded", sa.Integer(), server_default="0", nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("student_id", "template_code", name="uq_fun_student_draw_round"),
    )
    op.create_index(
        op.f("ix_fun_student_drawing_progress_student_id"),
        "fun_student_drawing_progress",
        ["student_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_fun_student_drawing_progress_template_code"),
        "fun_student_drawing_progress",
        ["template_code"],
        unique=False,
    )

    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute(sa.text("ALTER TABLE fun_student_drawing_progress ENABLE ROW LEVEL SECURITY;"))


def downgrade() -> None:
    op.drop_index(op.f("ix_fun_student_drawing_progress_template_code"), table_name="fun_student_drawing_progress")
    op.drop_index(op.f("ix_fun_student_drawing_progress_student_id"), table_name="fun_student_drawing_progress")
    op.drop_table("fun_student_drawing_progress")
