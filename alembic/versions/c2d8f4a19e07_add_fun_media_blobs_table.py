"""add fun_media_blobs table for persistent Fun Zone uploads

Revision ID: c2d8f4a19e07
Revises: b14cea5db2ef
Create Date: 2026-12-19 15:40:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c2d8f4a19e07'
down_revision: Union[str, Sequence[str], None] = 'b14cea5db2ef'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'fun_media_blobs',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('filename', sa.String(length=160), nullable=False),
        sa.Column('media_type', sa.String(length=24), server_default='image', nullable=False),
        sa.Column('content_type', sa.String(length=80), server_default='application/octet-stream', nullable=False),
        sa.Column('file_size', sa.Integer(), server_default='0', nullable=False),
        sa.Column('file_bytes', sa.LargeBinary(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_fun_media_blobs')),
    )
    op.create_index(op.f('ix_fun_media_blobs_filename'), 'fun_media_blobs', ['filename'], unique=True)


def downgrade() -> None:
    op.drop_index(op.f('ix_fun_media_blobs_filename'), table_name='fun_media_blobs')
    op.drop_table('fun_media_blobs')
