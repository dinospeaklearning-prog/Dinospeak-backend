"""step12_admin_advertisement_system

Revision ID: h8c0d2e4f678
Revises: g7b9c1d3e567
Create Date: 2026-12-29 12:10:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "h8c0d2e4f678"
down_revision: Union[str, Sequence[str], None] = "g7b9c1d3e567"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_JSON_LIST_TYPE = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def upgrade() -> None:
    op.create_table(
        "advertisement_media_blobs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("blob_key", sa.String(length=96), nullable=False),
        sa.Column("media_type", sa.String(length=16), nullable=False),
        sa.Column("content_type", sa.String(length=80), nullable=False),
        sa.Column("filename", sa.String(length=255), server_default="", nullable=False),
        sa.Column("size_bytes", sa.Integer(), server_default="0", nullable=False),
        sa.Column("sha256", sa.String(length=64), server_default="", nullable=False),
        sa.Column("width", sa.Integer(), nullable=True),
        sa.Column("height", sa.Integer(), nullable=True),
        sa.Column("data", sa.LargeBinary(), nullable=False),
        sa.Column("uploaded_by_admin", sa.String(length=80), server_default="admin", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_advertisement_media_blobs_blob_key", "advertisement_media_blobs", ["blob_key"], unique=True)
    op.create_index("ix_advertisement_media_blobs_media_type", "advertisement_media_blobs", ["media_type"], unique=False)
    op.create_index("ix_advertisement_media_blobs_sha256", "advertisement_media_blobs", ["sha256"], unique=False)

    op.create_table(
        "advertisements",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("internal_code", sa.String(length=48), nullable=False),
        sa.Column("internal_name", sa.String(length=160), nullable=True),
        sa.Column("media_source_type", sa.String(length=24), server_default="uploaded", nullable=False),
        sa.Column("media_blob_id", sa.Integer(), nullable=True),
        sa.Column("external_media_url", sa.String(length=700), nullable=True),
        sa.Column("media_type", sa.String(length=16), nullable=False),
        sa.Column("mime_type", sa.String(length=80), server_default="image/jpeg", nullable=False),
        sa.Column("original_filename", sa.String(length=255), server_default="", nullable=False),
        sa.Column("media_size_bytes", sa.Integer(), server_default="0", nullable=False),
        sa.Column("aspect_ratio", sa.Float(), nullable=True),
        sa.Column("redirect_url", sa.String(length=700), nullable=True),
        sa.Column("redirect_kind", sa.String(length=24), server_default="none", nullable=False),
        sa.Column("action_button_text", sa.String(length=60), nullable=True),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ends_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("target_classes_json", _JSON_LIST_TYPE, server_default="[]", nullable=False),
        sa.Column("target_course_ids_json", _JSON_LIST_TYPE, server_default="[]", nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("is_deleted", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("impressions_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("clicks_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("skips_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("video_completions_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("created_by_admin", sa.String(length=80), server_default="admin", nullable=False),
        sa.Column("updated_by_admin", sa.String(length=80), server_default="admin", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("impressions_count >= 0", name="ck_ads_impr_nonneg"),
        sa.CheckConstraint("clicks_count >= 0", name="ck_ads_clicks_nonneg"),
        sa.CheckConstraint("skips_count >= 0", name="ck_ads_skips_nonneg"),
        sa.CheckConstraint("video_completions_count >= 0", name="ck_ads_vid_comp_nonneg"),
        sa.ForeignKeyConstraint(["media_blob_id"], ["advertisement_media_blobs.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_advertisements_internal_code", "advertisements", ["internal_code"], unique=True)
    op.create_index("ix_advertisements_media_blob_id", "advertisements", ["media_blob_id"], unique=False)
    op.create_index("ix_advertisements_media_type", "advertisements", ["media_type"], unique=False)
    op.create_index("ix_advertisements_starts_at", "advertisements", ["starts_at"], unique=False)
    op.create_index("ix_advertisements_ends_at", "advertisements", ["ends_at"], unique=False)
    op.create_index("ix_advertisements_is_active", "advertisements", ["is_active"], unique=False)
    op.create_index("ix_advertisements_is_deleted", "advertisements", ["is_deleted"], unique=False)
    op.create_index("ix_advertisements_created_at", "advertisements", ["created_at"], unique=False)

    op.create_table(
        "advertisement_settings",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("global_enabled", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("min_gap_seconds", sa.Integer(), server_default="300", nullable=False),
        sa.Column("display_probability_percent", sa.SmallInteger(), server_default="25", nullable=False),
        sa.Column("max_ads_per_session", sa.Integer(), server_default="3", nullable=False),
        sa.Column("max_ads_per_day", sa.Integer(), server_default="5", nullable=False),
        sa.Column("avoid_consecutive_repeat", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("updated_by_admin", sa.String(length=80), server_default="", nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("min_gap_seconds >= 0", name="ck_ad_set_gap_nonneg"),
        sa.CheckConstraint("display_probability_percent >= 0 AND display_probability_percent <= 100", name="ck_ad_set_prob_range"),
        sa.CheckConstraint("max_ads_per_session >= 0", name="ck_ad_set_sess_nonneg"),
        sa.CheckConstraint("max_ads_per_day >= 0", name="ck_ad_set_day_nonneg"),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "advertisement_event_nonces",
        sa.Column("nonce_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("nonce_hash"),
    )
    op.create_index(
        "ix_advertisement_event_nonces_created_at", "advertisement_event_nonces", ["created_at"], unique=False
    )


def downgrade() -> None:
    op.drop_index("ix_advertisement_event_nonces_created_at", table_name="advertisement_event_nonces")
    op.drop_table("advertisement_event_nonces")
    op.drop_table("advertisement_settings")
    op.drop_index("ix_advertisements_created_at", table_name="advertisements")
    op.drop_index("ix_advertisements_is_deleted", table_name="advertisements")
    op.drop_index("ix_advertisements_is_active", table_name="advertisements")
    op.drop_index("ix_advertisements_ends_at", table_name="advertisements")
    op.drop_index("ix_advertisements_starts_at", table_name="advertisements")
    op.drop_index("ix_advertisements_media_type", table_name="advertisements")
    op.drop_index("ix_advertisements_media_blob_id", table_name="advertisements")
    op.drop_index("ix_advertisements_internal_code", table_name="advertisements")
    op.drop_table("advertisements")
    op.drop_index("ix_advertisement_media_blobs_sha256", table_name="advertisement_media_blobs")
    op.drop_index("ix_advertisement_media_blobs_media_type", table_name="advertisement_media_blobs")
    op.drop_index("ix_advertisement_media_blobs_blob_key", table_name="advertisement_media_blobs")
    op.drop_table("advertisement_media_blobs")
