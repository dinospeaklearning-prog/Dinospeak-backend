"""add_live_quiz_mastery_stars_and_trophies

Revision ID: j0e2f4a6b890
Revises: i9d1e3f5a789
Create Date: 2026-12-31 13:15:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "j0e2f4a6b890"
down_revision: Union[str, Sequence[str], None] = "i9d1e3f5a789"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_JSON_LIST_TYPE = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def upgrade() -> None:
    op.add_column(
        "academy_live_quizzes",
        sa.Column("topic", sa.String(length=180), server_default="", nullable=False),
    )
    op.add_column(
        "academy_live_quizzes",
        sa.Column("joined_student_ids_json", _JSON_LIST_TYPE, server_default="[]", nullable=False),
    )

    op.create_table(
        "student_mastery_quiz_records",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("student_id", sa.Integer(), nullable=False),
        sa.Column("live_quiz_id", sa.Integer(), nullable=False),
        sa.Column("class_id", sa.Integer(), nullable=True),
        sa.Column("course_id", sa.Integer(), nullable=True),
        sa.Column("batch_id", sa.Integer(), nullable=True),
        sa.Column("course_name", sa.String(length=180), server_default="", nullable=False),
        sa.Column("batch_name", sa.String(length=120), server_default="", nullable=False),
        sa.Column("quiz_title", sa.String(length=180), server_default="", nullable=False),
        sa.Column("topic", sa.String(length=180), server_default="", nullable=False),
        sa.Column("correct_answers", sa.Integer(), server_default="0", nullable=False),
        sa.Column("total_questions", sa.Integer(), server_default="0", nullable=False),
        sa.Column("accuracy_percent", sa.Integer(), server_default="0", nullable=False),
        sa.Column("stars_earned", sa.Integer(), server_default="0", nullable=False),
        sa.Column("xp_earned", sa.Integer(), server_default="0", nullable=False),
        sa.Column("answers_snapshot_json", _JSON_LIST_TYPE, server_default="[]", nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["class_id"], ["academy_classes.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["live_quiz_id"], ["academy_live_quizzes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("student_id", "live_quiz_id", name="uq_mastery_quiz_student"),
    )
    op.create_index("ix_student_mastery_quiz_records_student_id", "student_mastery_quiz_records", ["student_id"])
    op.create_index("ix_student_mastery_quiz_records_live_quiz_id", "student_mastery_quiz_records", ["live_quiz_id"])
    op.create_index("ix_student_mastery_quiz_records_class_id", "student_mastery_quiz_records", ["class_id"])
    op.create_index("ix_student_mastery_quiz_records_course_id", "student_mastery_quiz_records", ["course_id"])
    op.create_index("ix_student_mastery_quiz_records_batch_id", "student_mastery_quiz_records", ["batch_id"])
    op.create_index("ix_student_mastery_quiz_records_completed_at", "student_mastery_quiz_records", ["completed_at"])

    op.create_table(
        "student_trophy_milestones",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("student_id", sa.Integer(), nullable=False),
        sa.Column("milestone_code", sa.String(length=48), nullable=False),
        sa.Column("title_en", sa.String(length=100), nullable=False),
        sa.Column("title_ta", sa.String(length=140), server_default="", nullable=False),
        sa.Column("threshold_stars", sa.Integer(), server_default="30", nullable=False),
        sa.Column("total_stars_at_unlock", sa.Integer(), server_default="0", nullable=False),
        sa.Column("course_name", sa.String(length=180), server_default="", nullable=False),
        sa.Column("batch_name", sa.String(length=120), server_default="", nullable=False),
        sa.Column("achieved_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("celebrated_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("student_id", "milestone_code", name="uq_mastery_trophy_student_code"),
    )
    op.create_index("ix_student_trophy_milestones_student_id", "student_trophy_milestones", ["student_id"])
    op.create_index("ix_student_trophy_milestones_milestone_code", "student_trophy_milestones", ["milestone_code"])


def downgrade() -> None:
    op.drop_index("ix_student_trophy_milestones_milestone_code", table_name="student_trophy_milestones")
    op.drop_index("ix_student_trophy_milestones_student_id", table_name="student_trophy_milestones")
    op.drop_table("student_trophy_milestones")

    op.drop_index("ix_student_mastery_quiz_records_completed_at", table_name="student_mastery_quiz_records")
    op.drop_index("ix_student_mastery_quiz_records_batch_id", table_name="student_mastery_quiz_records")
    op.drop_index("ix_student_mastery_quiz_records_course_id", table_name="student_mastery_quiz_records")
    op.drop_index("ix_student_mastery_quiz_records_class_id", table_name="student_mastery_quiz_records")
    op.drop_index("ix_student_mastery_quiz_records_live_quiz_id", table_name="student_mastery_quiz_records")
    op.drop_index("ix_student_mastery_quiz_records_student_id", table_name="student_mastery_quiz_records")
    op.drop_table("student_mastery_quiz_records")

    op.drop_column("academy_live_quizzes", "joined_student_ids_json")
    op.drop_column("academy_live_quizzes", "topic")
