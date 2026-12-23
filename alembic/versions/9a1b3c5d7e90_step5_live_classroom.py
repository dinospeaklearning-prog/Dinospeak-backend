"""step5_live_classroom

Revision ID: 9a1b3c5d7e90
Revises: 7c2d4e9b10a8
Create Date: 2026-12-23 11:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "9a1b3c5d7e90"
down_revision: Union[str, Sequence[str], None] = "7c2d4e9b10a8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "academy_live_sessions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("class_id", sa.Integer(), nullable=False),
        sa.Column("teacher_id", sa.Integer(), nullable=True),
        sa.Column("teacher_name", sa.String(length=120), server_default="Teacher", nullable=False),
        sa.Column("teacher_peer_id", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=24), server_default="live", nullable=False),
        sa.Column("actual_started_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("actual_ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ended_by_role", sa.String(length=24), nullable=True),
        sa.Column("end_reason", sa.String(length=255), server_default="", nullable=False),
        sa.Column("camera_active", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("mic_active", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("screen_sharing_active", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("max_live_capacity", sa.Integer(), server_default="12", nullable=False),
        sa.Column("peak_participants_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("teacher_heartbeat_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("quiz_enabled", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("class_points_awarded", sa.Integer(), server_default="0", nullable=False),
        sa.Column("recording_status", sa.String(length=24), server_default="disabled", nullable=False),
        sa.ForeignKeyConstraint(["class_id"], ["academy_classes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["teacher_id"], ["teacher_accounts.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_academy_live_sessions_class_id"), "academy_live_sessions", ["class_id"], unique=False)
    op.create_index(op.f("ix_academy_live_sessions_status"), "academy_live_sessions", ["status"], unique=False)
    op.create_index(op.f("ix_academy_live_sessions_teacher_id"), "academy_live_sessions", ["teacher_id"], unique=False)

    op.create_table(
        "academy_live_participants",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("session_id", sa.Integer(), nullable=False),
        sa.Column("class_id", sa.Integer(), nullable=False),
        sa.Column("peer_id", sa.String(length=64), nullable=False),
        sa.Column("role", sa.String(length=20), server_default="student", nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("display_name", sa.String(length=120), nullable=False),
        sa.Column("is_online", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("hand_raised", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("hand_raised_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("mic_permitted", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("is_muted_by_teacher", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("is_removed", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("joined_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("left_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_heartbeat_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("total_connected_seconds", sa.Integer(), server_default="0", nullable=False),
        sa.Column("participation_points", sa.Integer(), server_default="0", nullable=False),
        sa.ForeignKeyConstraint(["class_id"], ["academy_classes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["session_id"], ["academy_live_sessions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("session_id", "peer_id", name="uq_live_sess_peer"),
    )
    op.create_index(op.f("ix_academy_live_participants_class_id"), "academy_live_participants", ["class_id"], unique=False)
    op.create_index(op.f("ix_academy_live_participants_is_online"), "academy_live_participants", ["is_online"], unique=False)
    op.create_index(op.f("ix_academy_live_participants_peer_id"), "academy_live_participants", ["peer_id"], unique=False)
    op.create_index(op.f("ix_academy_live_participants_session_id"), "academy_live_participants", ["session_id"], unique=False)
    op.create_index(op.f("ix_academy_live_participants_user_id"), "academy_live_participants", ["user_id"], unique=False)

    op.create_table(
        "academy_live_chat_messages",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("session_id", sa.Integer(), nullable=False),
        sa.Column("class_id", sa.Integer(), nullable=False),
        sa.Column("sender_role", sa.String(length=20), nullable=False),
        sa.Column("sender_user_id", sa.Integer(), nullable=False),
        sa.Column("sender_name", sa.String(length=120), nullable=False),
        sa.Column("message_text", sa.Text(), nullable=False),
        sa.Column("is_pinned", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("is_deleted", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["class_id"], ["academy_classes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["session_id"], ["academy_live_sessions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_academy_live_chat_messages_class_id"), "academy_live_chat_messages", ["class_id"], unique=False)
    op.create_index(op.f("ix_academy_live_chat_messages_session_id"), "academy_live_chat_messages", ["session_id"], unique=False)

    op.create_table(
        "academy_live_signals",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("session_id", sa.Integer(), nullable=False),
        sa.Column("from_peer_id", sa.String(length=64), nullable=False),
        sa.Column("to_peer_id", sa.String(length=64), nullable=False),
        sa.Column("signal_type", sa.String(length=40), nullable=False),
        sa.Column("payload_json", postgresql.JSONB(astext_type=sa.Text()), server_default="{}", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["session_id"], ["academy_live_sessions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_academy_live_signals_from_peer_id"), "academy_live_signals", ["from_peer_id"], unique=False)
    op.create_index(op.f("ix_academy_live_signals_session_id"), "academy_live_signals", ["session_id"], unique=False)
    op.create_index(op.f("ix_academy_live_signals_to_peer_id"), "academy_live_signals", ["to_peer_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_academy_live_signals_to_peer_id"), table_name="academy_live_signals")
    op.drop_index(op.f("ix_academy_live_signals_session_id"), table_name="academy_live_signals")
    op.drop_index(op.f("ix_academy_live_signals_from_peer_id"), table_name="academy_live_signals")
    op.drop_table("academy_live_signals")
    op.drop_index(op.f("ix_academy_live_chat_messages_session_id"), table_name="academy_live_chat_messages")
    op.drop_index(op.f("ix_academy_live_chat_messages_class_id"), table_name="academy_live_chat_messages")
    op.drop_table("academy_live_chat_messages")
    op.drop_index(op.f("ix_academy_live_participants_user_id"), table_name="academy_live_participants")
    op.drop_index(op.f("ix_academy_live_participants_session_id"), table_name="academy_live_participants")
    op.drop_index(op.f("ix_academy_live_participants_peer_id"), table_name="academy_live_participants")
    op.drop_index(op.f("ix_academy_live_participants_is_online"), table_name="academy_live_participants")
    op.drop_index(op.f("ix_academy_live_participants_class_id"), table_name="academy_live_participants")
    op.drop_table("academy_live_participants")
    op.drop_index(op.f("ix_academy_live_sessions_teacher_id"), table_name="academy_live_sessions")
    op.drop_index(op.f("ix_academy_live_sessions_status"), table_name="academy_live_sessions")
    op.drop_index(op.f("ix_academy_live_sessions_class_id"), table_name="academy_live_sessions")
    op.drop_table("academy_live_sessions")
