"""add_teacher_portal_foundation_tables

Revision ID: f8a3c1d94b21
Revises: c2d8f4a19e07
Create Date: 2026-12-22 16:15:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "f8a3c1d94b21"
down_revision: Union[str, Sequence[str], None] = "c2d8f4a19e07"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "teacher_accounts",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("username", sa.String(length=64), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("full_name", sa.String(length=140), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("subject_specialty", sa.String(length=120), server_default="", nullable=False),
        sa.Column("assigned_classes_label", sa.String(length=140), server_default="", nullable=False),
        sa.Column("board_preference", sa.String(length=80), server_default="", nullable=False),
        sa.Column("phone_number", sa.String(length=24), nullable=True),
        sa.Column("bio", sa.String(length=500), server_default="", nullable=False),
        sa.Column("preferred_language", sa.String(length=8), server_default="en", nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("must_change_password", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("created_by_admin", sa.String(length=80), server_default="admin", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_teacher_accounts_email", "teacher_accounts", ["email"], unique=True)
    op.create_index("ix_teacher_accounts_is_active", "teacher_accounts", ["is_active"], unique=False)
    op.create_index("ix_teacher_accounts_username", "teacher_accounts", ["username"], unique=True)

    op.create_table(
        "teacher_sessions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("teacher_id", sa.Integer(), nullable=False),
        sa.Column("jti", sa.String(length=64), nullable=False),
        sa.Column("remember_me", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("is_revoked", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["teacher_id"], ["teacher_accounts.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_teacher_sessions_is_revoked", "teacher_sessions", ["is_revoked"], unique=False)
    op.create_index("ix_teacher_sessions_jti", "teacher_sessions", ["jti"], unique=True)
    op.create_index("ix_teacher_sessions_teacher_id", "teacher_sessions", ["teacher_id"], unique=False)

    op.create_table(
        "teacher_class_assignments",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("teacher_id", sa.Integer(), nullable=False),
        sa.Column("academy_class_id", sa.Integer(), nullable=False),
        sa.Column("role_label", sa.String(length=40), server_default="primary", nullable=False),
        sa.Column("assigned_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["academy_class_id"], ["academy_classes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["teacher_id"], ["teacher_accounts.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("teacher_id", "academy_class_id", name="uq_teacher_academy_class"),
    )
    op.create_index("ix_teacher_class_assignments_academy_class_id", "teacher_class_assignments", ["academy_class_id"], unique=False)
    op.create_index("ix_teacher_class_assignments_teacher_id", "teacher_class_assignments", ["teacher_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_teacher_class_assignments_teacher_id", table_name="teacher_class_assignments")
    op.drop_index("ix_teacher_class_assignments_academy_class_id", table_name="teacher_class_assignments")
    op.drop_table("teacher_class_assignments")
    op.drop_index("ix_teacher_sessions_teacher_id", table_name="teacher_sessions")
    op.drop_index("ix_teacher_sessions_jti", table_name="teacher_sessions")
    op.drop_index("ix_teacher_sessions_is_revoked", table_name="teacher_sessions")
    op.drop_table("teacher_sessions")
    op.drop_index("ix_teacher_accounts_username", table_name="teacher_accounts")
    op.drop_index("ix_teacher_accounts_is_active", table_name="teacher_accounts")
    op.drop_index("ix_teacher_accounts_email", table_name="teacher_accounts")
    op.drop_table("teacher_accounts")
