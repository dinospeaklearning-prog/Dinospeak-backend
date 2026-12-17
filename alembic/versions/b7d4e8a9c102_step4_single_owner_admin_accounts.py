"""step4_single_owner_admin_accounts

Revision ID: b7d4e8a9c102
Revises: 9b3f2c1e8a40
Create Date: 2026-12-11 11:38:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b7d4e8a9c102'
down_revision: Union[str, Sequence[str], None] = '9b3f2c1e8a40'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'admin_accounts',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('username', sa.String(length=64), nullable=False),
        sa.Column('password_hash', sa.String(length=255), nullable=False),
        sa.Column(
            'is_active',
            sa.Boolean(),
            server_default=sa.text('true'),
            nullable=False,
        ),
        sa.Column(
            'created_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('now()'),
            nullable=False,
        ),
        sa.Column(
            'updated_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('now()'),
            nullable=False,
        ),
        sa.Column('last_login_at', sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_admin_accounts_username'), 'admin_accounts', ['username'], unique=True)
    op.create_index(op.f('ix_admin_accounts_is_active'), 'admin_accounts', ['is_active'], unique=False)
    op.create_index(
        'uq_admin_accounts_single_active',
        'admin_accounts',
        ['is_active'],
        unique=True,
        postgresql_where=sa.text('is_active = true'),
        sqlite_where=sa.text('is_active = 1'),
    )

    op.create_table(
        'admin_sessions',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('admin_id', sa.Integer(), nullable=False),
        sa.Column('jti', sa.String(length=64), nullable=False),
        sa.Column(
            'is_revoked',
            sa.Boolean(),
            server_default=sa.text('false'),
            nullable=False,
        ),
        sa.Column(
            'created_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('now()'),
            nullable=False,
        ),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('revoked_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['admin_id'], ['admin_accounts.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_admin_sessions_admin_id'), 'admin_sessions', ['admin_id'], unique=False)
    op.create_index(op.f('ix_admin_sessions_jti'), 'admin_sessions', ['jti'], unique=True)
    op.create_index(op.f('ix_admin_sessions_is_revoked'), 'admin_sessions', ['is_revoked'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_admin_sessions_is_revoked'), table_name='admin_sessions')
    op.drop_index(op.f('ix_admin_sessions_jti'), table_name='admin_sessions')
    op.drop_index(op.f('ix_admin_sessions_admin_id'), table_name='admin_sessions')
    op.drop_table('admin_sessions')
    op.drop_index('uq_admin_accounts_single_active', table_name='admin_accounts')
    op.drop_index(op.f('ix_admin_accounts_is_active'), table_name='admin_accounts')
    op.drop_index(op.f('ix_admin_accounts_username'), table_name='admin_accounts')
    op.drop_table('admin_accounts')
