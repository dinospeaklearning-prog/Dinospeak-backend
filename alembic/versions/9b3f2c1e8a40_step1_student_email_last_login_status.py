"""step1_student_email_last_login_status

Revision ID: 9b3f2c1e8a40
Revises: 14ceae741bff
Create Date: 2026-12-11 10:38:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '9b3f2c1e8a40'
down_revision: Union[str, Sequence[str], None] = '14ceae741bff'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('students', sa.Column('email', sa.String(length=255), nullable=True))
    op.add_column(
        'students',
        sa.Column(
            'account_status',
            sa.String(length=32),
            server_default='active',
            nullable=False,
        ),
    )
    op.add_column(
        'students',
        sa.Column('last_login_at', sa.DateTime(timezone=True), nullable=True),
    )
    op.alter_column(
        'students',
        'location',
        existing_type=sa.String(length=160),
        nullable=True,
        server_default='',
    )
    op.create_index(op.f('ix_students_email'), 'students', ['email'], unique=True)


def downgrade() -> None:
    op.drop_index(op.f('ix_students_email'), table_name='students')
    op.alter_column(
        'students',
        'location',
        existing_type=sa.String(length=160),
        nullable=False,
        server_default=None,
    )
    op.drop_column('students', 'last_login_at')
    op.drop_column('students', 'account_status')
    op.drop_column('students', 'email')
