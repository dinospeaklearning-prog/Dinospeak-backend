"""add accessory image_url and fit_config

Revision ID: 7c91f4d2b118
Revises: 68beaaa2a8c7
Create Date: 2026-12-15 16:05:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = '7c91f4d2b118'
down_revision: Union[str, Sequence[str], None] = '68beaaa2a8c7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('dino_accessories', sa.Column('image_url', sa.String(length=500), nullable=True))
    op.add_column(
        'dino_accessories',
        sa.Column(
            'fit_config',
            postgresql.JSONB(astext_type=sa.Text()),
            server_default='{}',
            nullable=False,
        ),
    )


def downgrade() -> None:
    op.drop_column('dino_accessories', 'fit_config')
    op.drop_column('dino_accessories', 'image_url')
