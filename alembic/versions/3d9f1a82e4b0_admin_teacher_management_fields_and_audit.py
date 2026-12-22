"""admin_teacher_management_fields_and_audit

Revision ID: 3d9f1a82e4b0
Revises: f8a3c1d94b21
Create Date: 2026-12-22 16:40:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "3d9f1a82e4b0"
down_revision: Union[str, Sequence[str], None] = "f8a3c1d94b21"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "teacher_accounts",
        sa.Column(
            "eligible_classes_json",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            server_default="[]",
            nullable=False,
        ),
    )
    op.add_column(
        "teacher_accounts",
        sa.Column("photo_filename", sa.String(length=255), nullable=True),
    )

    op.create_table(
        "teacher_photo_blobs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("teacher_id", sa.Integer(), nullable=False),
        sa.Column("filename", sa.String(length=255), nullable=False),
        sa.Column("content_type", sa.String(length=80), nullable=False),
        sa.Column("file_size_bytes", sa.Integer(), nullable=False),
        sa.Column("data", sa.LargeBinary(), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["teacher_id"], ["teacher_accounts.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_teacher_photo_blobs_filename",
        "teacher_photo_blobs",
        ["filename"],
        unique=True,
    )
    op.create_index(
        "ix_teacher_photo_blobs_teacher_id",
        "teacher_photo_blobs",
        ["teacher_id"],
        unique=True,
    )

    op.create_table(
        "teacher_audit_logs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("teacher_id", sa.Integer(), nullable=False),
        sa.Column("admin_username", sa.String(length=80), nullable=False),
        sa.Column("action", sa.String(length=64), nullable=False),
        sa.Column("detail", sa.String(length=400), server_default="", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["teacher_id"], ["teacher_accounts.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_teacher_audit_logs_action",
        "teacher_audit_logs",
        ["action"],
        unique=False,
    )
    op.create_index(
        "ix_teacher_audit_logs_teacher_id",
        "teacher_audit_logs",
        ["teacher_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_teacher_audit_logs_teacher_id", table_name="teacher_audit_logs")
    op.drop_index("ix_teacher_audit_logs_action", table_name="teacher_audit_logs")
    op.drop_table("teacher_audit_logs")
    op.drop_index("ix_teacher_photo_blobs_teacher_id", table_name="teacher_photo_blobs")
    op.drop_index("ix_teacher_photo_blobs_filename", table_name="teacher_photo_blobs")
    op.drop_table("teacher_photo_blobs")
    op.drop_column("teacher_accounts", "photo_filename")
    op.drop_column("teacher_accounts", "eligible_classes_json")
