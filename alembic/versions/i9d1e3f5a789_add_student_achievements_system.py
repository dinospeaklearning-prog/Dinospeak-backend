"""step13_add_student_achievements_system

Revision ID: i9d1e3f5a789
Revises: h8c0d2e4f678
Create Date: 2026-12-29 12:55:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "i9d1e3f5a789"
down_revision: Union[str, Sequence[str], None] = "h8c0d2e4f678"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_JSON_DICT_TYPE = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def upgrade() -> None:
    op.create_table(
        "student_achievements",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("student_id", sa.Integer(), nullable=False),
        sa.Column("achievement_key", sa.String(length=120), nullable=False),
        sa.Column("category", sa.String(length=48), nullable=False),
        sa.Column("template_key", sa.String(length=64), nullable=False),
        sa.Column("title_en", sa.String(length=160), nullable=False),
        sa.Column("title_ta", sa.String(length=200), server_default="", nullable=False),
        sa.Column("subtitle_en", sa.String(length=200), server_default="", nullable=False),
        sa.Column("subtitle_ta", sa.String(length=240), server_default="", nullable=False),
        sa.Column("description_en", sa.Text(), server_default="", nullable=False),
        sa.Column("description_ta", sa.Text(), server_default="", nullable=False),
        sa.Column("congrats_en", sa.String(length=120), server_default="Congratulations!", nullable=False),
        sa.Column("congrats_ta", sa.String(length=140), server_default="வாழ்த்துக்கள்!", nullable=False),
        sa.Column("source_type", sa.String(length=48), server_default="system", nullable=False),
        sa.Column("source_id", sa.String(length=80), server_default="", nullable=False),
        sa.Column("course_name", sa.String(length=160), nullable=True),
        sa.Column("module_key", sa.String(length=48), nullable=True),
        sa.Column("world_number", sa.Integer(), nullable=True),
        sa.Column("world_name", sa.String(length=100), nullable=True),
        sa.Column("badge_code", sa.String(length=48), nullable=True),
        sa.Column("rank_position", sa.SmallInteger(), nullable=True),
        sa.Column("score_correct", sa.Integer(), nullable=True),
        sa.Column("score_total", sa.Integer(), nullable=True),
        sa.Column("score_percent", sa.Integer(), nullable=True),
        sa.Column("streak_days", sa.Integer(), nullable=True),
        sa.Column("rounds_completed", sa.Integer(), nullable=True),
        sa.Column("rounds_total", sa.Integer(), nullable=True),
        sa.Column("level_number", sa.Integer(), nullable=True),
        sa.Column("level_title", sa.String(length=100), nullable=True),
        sa.Column("xp_earned", sa.Integer(), server_default="0", nullable=False),
        sa.Column("coins_earned", sa.Integer(), server_default="0", nullable=False),
        sa.Column("metadata_json", _JSON_DICT_TYPE, server_default="{}", nullable=False),
        sa.Column("achieved_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("celebrated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("shared_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("last_shared_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("xp_earned >= 0", name="ck_student_ach_xp_nonneg"),
        sa.CheckConstraint("coins_earned >= 0", name="ck_student_ach_coins_nonneg"),
        sa.CheckConstraint("shared_count >= 0", name="ck_student_ach_shared_nonneg"),
        sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("student_id", "achievement_key", name="uq_student_achievement_key"),
    )
    op.create_index("ix_student_achievements_student_id", "student_achievements", ["student_id"], unique=False)
    op.create_index("ix_student_achievements_category", "student_achievements", ["category"], unique=False)
    op.create_index("ix_student_achievements_achieved_at", "student_achievements", ["achieved_at"], unique=False)
    op.create_index("ix_student_achievements_celebrated_at", "student_achievements", ["celebrated_at"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_student_achievements_celebrated_at", table_name="student_achievements")
    op.drop_index("ix_student_achievements_achieved_at", table_name="student_achievements")
    op.drop_index("ix_student_achievements_category", table_name="student_achievements")
    op.drop_index("ix_student_achievements_student_id", table_name="student_achievements")
    op.drop_table("student_achievements")
