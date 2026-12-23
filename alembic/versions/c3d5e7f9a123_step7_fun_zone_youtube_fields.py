"""step7_fun_zone_youtube_fields

Revision ID: c3d5e7f9a123
Revises: b2c4d6e8f012
Create Date: 2026-12-23 13:15:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c3d5e7f9a123"
down_revision: Union[str, Sequence[str], None] = "b2c4d6e8f012"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("fun_stories", sa.Column("description", sa.Text(), server_default="", nullable=False))
    op.add_column("fun_stories", sa.Column("duration_seconds", sa.Integer(), server_default="180", nullable=False))
    op.add_column("fun_rhymes", sa.Column("description", sa.Text(), server_default="", nullable=False))


def downgrade() -> None:
    op.drop_column("fun_rhymes", "description")
    op.drop_column("fun_stories", "duration_seconds")
    op.drop_column("fun_stories", "description")
