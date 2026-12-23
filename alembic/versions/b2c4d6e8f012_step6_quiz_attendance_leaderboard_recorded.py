"""step6_quiz_attendance_leaderboard_recorded

Revision ID: b2c4d6e8f012
Revises: 9a1b3c5d7e90
Create Date: 2026-12-23 11:20:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "b2c4d6e8f012"
down_revision: Union[str, Sequence[str], None] = "9a1b3c5d7e90"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Part A: Safely clear legacy mandatory first-login password change flags without altering passwords
    op.execute(sa.text("UPDATE teacher_accounts SET must_change_password = false WHERE must_change_password = true"))

    # Extend existing academy_classes for teacher-uploaded recordings & rejection review
    op.add_column("academy_classes", sa.Column("teacher_id", sa.Integer(), nullable=True))
    op.add_column("academy_classes", sa.Column("rejection_reason", sa.String(length=300), nullable=True))
    op.create_index(op.f("ix_academy_classes_teacher_id"), "academy_classes", ["teacher_id"], unique=False)
    op.create_foreign_key(
        "fk_academy_classes_teacher_id",
        "academy_classes",
        "teacher_accounts",
        ["teacher_id"],
        ["id"],
        ondelete="SET NULL",
    )

    # Extend academy_live_attendance for automatic session-based percentages & thresholds
    op.add_column("academy_live_attendance", sa.Column("live_session_id", sa.Integer(), nullable=True))
    op.add_column(
        "academy_live_attendance",
        sa.Column("class_duration_sec", sa.Integer(), server_default="0", nullable=False),
    )
    op.add_column(
        "academy_live_attendance",
        sa.Column("attendance_percent", sa.SmallInteger(), server_default="0", nullable=False),
    )
    op.add_column(
        "academy_live_attendance",
        sa.Column("attendance_status", sa.String(length=24), server_default="absent", nullable=False),
    )
    op.add_column(
        "academy_live_attendance",
        sa.Column("is_late", sa.Boolean(), server_default="false", nullable=False),
    )
    op.create_index(
        op.f("ix_academy_live_attendance_live_session_id"),
        "academy_live_attendance",
        ["live_session_id"],
        unique=False,
    )
    op.create_foreign_key(
        "fk_academy_live_att_session_id",
        "academy_live_attendance",
        "academy_live_sessions",
        ["live_session_id"],
        ["id"],
        ondelete="SET NULL",
    )

    # Extend academy_assignments for Teacher Quiz & Homework creation
    op.add_column("academy_assignments", sa.Column("teacher_id", sa.Integer(), nullable=True))
    op.add_column(
        "academy_assignments",
        sa.Column("board", sa.String(length=80), server_default="All Boards", nullable=False),
    )
    op.add_column(
        "academy_assignments",
        sa.Column("topic", sa.String(length=140), server_default="", nullable=False),
    )
    op.add_column(
        "academy_assignments",
        sa.Column("points_per_question", sa.Integer(), server_default="10", nullable=False),
    )
    op.add_column(
        "academy_assignments",
        sa.Column("time_limit_sec", sa.Integer(), server_default="30", nullable=False),
    )
    op.add_column(
        "academy_assignments",
        sa.Column("status", sa.String(length=20), server_default="published", nullable=False),
    )
    op.create_index(op.f("ix_academy_assignments_teacher_id"), "academy_assignments", ["teacher_id"], unique=False)
    op.create_foreign_key(
        "fk_academy_assign_teacher_id",
        "academy_assignments",
        "teacher_accounts",
        ["teacher_id"],
        ["id"],
        ondelete="SET NULL",
    )

    # Serverless media blob persistence
    op.create_table(
        "academy_media_blobs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("storage_key", sa.String(length=255), nullable=False),
        sa.Column("mime_type", sa.String(length=80), nullable=False),
        sa.Column("content_bytes", sa.LargeBinary(), nullable=False),
        sa.Column("size_bytes", sa.Integer(), server_default="0", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_academy_media_blobs_storage_key"), "academy_media_blobs", ["storage_key"], unique=True)

    # Admin-configurable attendance policy
    op.create_table(
        "academy_attendance_policies",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("present_min_percent", sa.Integer(), server_default="75", nullable=False),
        sa.Column("late_join_grace_minutes", sa.Integer(), server_default="10", nullable=False),
        sa.Column("min_duration_minutes", sa.Integer(), server_default="5", nullable=False),
        sa.Column("updated_by_admin", sa.String(length=80), server_default="system", nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )

    # Live Classroom Quizzes
    op.create_table(
        "academy_live_quizzes",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("live_session_id", sa.Integer(), nullable=False),
        sa.Column("class_id", sa.Integer(), nullable=False),
        sa.Column("assignment_id", sa.Integer(), nullable=True),
        sa.Column("teacher_id", sa.Integer(), nullable=True),
        sa.Column("title", sa.String(length=180), nullable=False),
        sa.Column("status", sa.String(length=20), server_default="active", nullable=False),
        sa.Column("current_question_index", sa.Integer(), server_default="0", nullable=False),
        sa.Column("question_status", sa.String(length=20), server_default="idle", nullable=False),
        sa.Column("question_started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("question_deadline_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("question_duration_sec", sa.Integer(), server_default="30", nullable=False),
        sa.Column("questions_snapshot_json", postgresql.JSONB(astext_type=sa.Text()), server_default="[]", nullable=False),
        sa.Column("launched_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["assignment_id"], ["academy_assignments.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["class_id"], ["academy_classes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["live_session_id"], ["academy_live_sessions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["teacher_id"], ["teacher_accounts.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_academy_live_quizzes_assignment_id"), "academy_live_quizzes", ["assignment_id"], unique=False)
    op.create_index(op.f("ix_academy_live_quizzes_class_id"), "academy_live_quizzes", ["class_id"], unique=False)
    op.create_index(op.f("ix_academy_live_quizzes_live_session_id"), "academy_live_quizzes", ["live_session_id"], unique=False)
    op.create_index(op.f("ix_academy_live_quizzes_status"), "academy_live_quizzes", ["status"], unique=False)
    op.create_index(op.f("ix_academy_live_quizzes_teacher_id"), "academy_live_quizzes", ["teacher_id"], unique=False)

    # Single-submission Live Quiz Responses
    op.create_table(
        "academy_live_quiz_responses",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("live_quiz_id", sa.Integer(), nullable=False),
        sa.Column("class_id", sa.Integer(), nullable=False),
        sa.Column("question_index", sa.Integer(), nullable=False),
        sa.Column("student_id", sa.Integer(), nullable=False),
        sa.Column("student_name", sa.String(length=120), nullable=False),
        sa.Column("selected_index", sa.Integer(), nullable=False),
        sa.Column("is_correct", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("points_earned", sa.Integer(), server_default="0", nullable=False),
        sa.Column("response_ms", sa.Integer(), server_default="0", nullable=False),
        sa.Column("submitted_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["class_id"], ["academy_classes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["live_quiz_id"], ["academy_live_quizzes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("live_quiz_id", "question_index", "student_id", name="uq_live_quiz_q_student"),
    )
    op.create_index(op.f("ix_academy_live_quiz_responses_class_id"), "academy_live_quiz_responses", ["class_id"], unique=False)
    op.create_index(op.f("ix_academy_live_quiz_responses_live_quiz_id"), "academy_live_quiz_responses", ["live_quiz_id"], unique=False)
    op.create_index(op.f("ix_academy_live_quiz_responses_student_id"), "academy_live_quiz_responses", ["student_id"], unique=False)


def downgrade() -> None:
    op.drop_table("academy_live_quiz_responses")
    op.drop_table("academy_live_quizzes")
    op.drop_table("academy_attendance_policies")
    op.drop_table("academy_media_blobs")
    op.drop_constraint("fk_academy_assign_teacher_id", "academy_assignments", type_="foreignkey")
    op.drop_index(op.f("ix_academy_assignments_teacher_id"), table_name="academy_assignments")
    op.drop_column("academy_assignments", "status")
    op.drop_column("academy_assignments", "time_limit_sec")
    op.drop_column("academy_assignments", "points_per_question")
    op.drop_column("academy_assignments", "topic")
    op.drop_column("academy_assignments", "board")
    op.drop_column("academy_assignments", "teacher_id")
    op.drop_constraint("fk_academy_live_att_session_id", "academy_live_attendance", type_="foreignkey")
    op.drop_index(op.f("ix_academy_live_attendance_live_session_id"), table_name="academy_live_attendance")
    op.drop_column("academy_live_attendance", "is_late")
    op.drop_column("academy_live_attendance", "attendance_status")
    op.drop_column("academy_live_attendance", "attendance_percent")
    op.drop_column("academy_live_attendance", "class_duration_sec")
    op.drop_column("academy_live_attendance", "live_session_id")
    op.drop_constraint("fk_academy_classes_teacher_id", "academy_classes", type_="foreignkey")
    op.drop_index(op.f("ix_academy_classes_teacher_id"), table_name="academy_classes")
    op.drop_column("academy_classes", "rejection_reason")
    op.drop_column("academy_classes", "teacher_id")
