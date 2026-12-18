"""Add system_runtime_secrets and study_material_blobs for serverless persistence.

Revision ID: a8e4b2d91f03
Revises: 402c0fc4ef88
Create Date: 2026-12-18 13:28:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "a8e4b2d91f03"
down_revision: Union[str, Sequence[str], None] = "402c0fc4ef88"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "system_runtime_secrets",
        sa.Column("secret_key", sa.String(length=64), nullable=False),
        sa.Column("secret_value", sa.String(length=255), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("secret_key"),
    )
    op.create_table(
        "study_material_blobs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("material_id", sa.Integer(), nullable=False),
        sa.Column("blob_kind", sa.String(length=32), nullable=False),
        sa.Column("filename", sa.String(length=255), nullable=False),
        sa.Column(
            "content_type",
            sa.String(length=80),
            server_default="application/pdf",
            nullable=False,
        ),
        sa.Column("file_bytes", sa.LargeBinary(), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["material_id"], ["study_materials.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "material_id",
            "blob_kind",
            name="uq_study_material_blobs_material_kind",
        ),
    )
    op.create_index(
        op.f("ix_study_material_blobs_material_id"),
        "study_material_blobs",
        ["material_id"],
        unique=False,
    )

    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute(sa.text("ALTER TABLE system_runtime_secrets ENABLE ROW LEVEL SECURITY"))
        op.execute(sa.text("ALTER TABLE study_material_blobs ENABLE ROW LEVEL SECURITY"))
        op.execute(
            sa.text(
                """
                DO $$
                BEGIN
                    REVOKE ALL ON TABLE system_runtime_secrets FROM PUBLIC;
                    REVOKE ALL ON TABLE study_material_blobs FROM PUBLIC;
                    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon') THEN
                        REVOKE ALL ON TABLE system_runtime_secrets FROM anon;
                        REVOKE ALL ON TABLE study_material_blobs FROM anon;
                    END IF;
                    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated') THEN
                        REVOKE ALL ON TABLE system_runtime_secrets FROM authenticated;
                        REVOKE ALL ON TABLE study_material_blobs FROM authenticated;
                    END IF;
                END
                $$;
                """
            )
        )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_study_material_blobs_material_id"),
        table_name="study_material_blobs",
    )
    op.drop_table("study_material_blobs")
    op.drop_table("system_runtime_secrets")
