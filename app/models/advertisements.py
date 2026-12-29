"""SQLAlchemy ORM models for the Admin-Controlled DinoSpeak Advertisement System."""

from datetime import datetime

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    LargeBinary,
    SmallInteger,
    String,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

_JSON_LIST_TYPE = JSON().with_variant(JSONB, "postgresql")


class AdvertisementMediaBlob(Base):
    """Serverless-safe PostgreSQL binary storage for admin-uploaded promotional images and videos."""

    __tablename__ = "advertisement_media_blobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    blob_key: Mapped[str] = mapped_column(String(96), nullable=False, unique=True, index=True)
    media_type: Mapped[str] = mapped_column(String(16), nullable=False, index=True)  # image | video
    content_type: Mapped[str] = mapped_column(String(80), nullable=False)
    filename: Mapped[str] = mapped_column(String(255), nullable=False, server_default="")
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    sha256: Mapped[str] = mapped_column(String(64), nullable=False, index=True, server_default="")
    width: Mapped[int | None] = mapped_column(Integer, nullable=True)
    height: Mapped[int | None] = mapped_column(Integer, nullable=True)
    data: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    uploaded_by_admin: Mapped[str] = mapped_column(String(80), nullable=False, server_default="admin")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class Advertisement(Base):
    """Admin-managed promotional image/video advertisements with scheduling, audience & analytics."""

    __tablename__ = "advertisements"
    __table_args__ = (
        CheckConstraint("impressions_count >= 0", name="ck_ads_impr_nonneg"),
        CheckConstraint("clicks_count >= 0", name="ck_ads_clicks_nonneg"),
        CheckConstraint("skips_count >= 0", name="ck_ads_skips_nonneg"),
        CheckConstraint("video_completions_count >= 0", name="ck_ads_vid_comp_nonneg"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    internal_code: Mapped[str] = mapped_column(String(48), nullable=False, unique=True, index=True)
    internal_name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    media_source_type: Mapped[str] = mapped_column(
        String(24), nullable=False, server_default="uploaded"
    )  # uploaded | external_https_url
    media_blob_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("advertisement_media_blobs.id", ondelete="SET NULL"), nullable=True, index=True
    )
    external_media_url: Mapped[str | None] = mapped_column(String(700), nullable=True)
    media_type: Mapped[str] = mapped_column(String(16), nullable=False, index=True)  # image | video
    mime_type: Mapped[str] = mapped_column(String(80), nullable=False, server_default="image/jpeg")
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False, server_default="")
    media_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    aspect_ratio: Mapped[float | None] = mapped_column(Float, nullable=True)

    redirect_url: Mapped[str | None] = mapped_column(String(700), nullable=True)
    redirect_kind: Mapped[str] = mapped_column(
        String(24), nullable=False, server_default="none"
    )  # none | internal_route | external_https
    action_button_text: Mapped[str | None] = mapped_column(String(60), nullable=True)

    starts_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)

    target_classes_json: Mapped[list[int]] = mapped_column(
        _JSON_LIST_TYPE, nullable=False, server_default="[]", default=list
    )
    target_course_ids_json: Mapped[list[int]] = mapped_column(
        _JSON_LIST_TYPE, nullable=False, server_default="[]", default=list
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false"), default=False, index=True
    )
    is_deleted: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false"), default=False, index=True
    )

    impressions_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    clicks_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    skips_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    video_completions_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")

    created_by_admin: Mapped[str] = mapped_column(String(80), nullable=False, server_default="admin")
    updated_by_admin: Mapped[str] = mapped_column(String(80), nullable=False, server_default="admin")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AdvertisementSettings(Base):
    """Singleton global frequency, probability, and enable/disable controls for advertisements."""

    __tablename__ = "advertisement_settings"
    __table_args__ = (
        CheckConstraint("min_gap_seconds >= 0", name="ck_ad_set_gap_nonneg"),
        CheckConstraint("display_probability_percent >= 0 AND display_probability_percent <= 100", name="ck_ad_set_prob_range"),
        CheckConstraint("max_ads_per_session >= 0", name="ck_ad_set_sess_nonneg"),
        CheckConstraint("max_ads_per_day >= 0", name="ck_ad_set_day_nonneg"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    global_enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("true"), default=True
    )
    min_gap_seconds: Mapped[int] = mapped_column(Integer, nullable=False, server_default="300")
    display_probability_percent: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, server_default="25"
    )
    max_ads_per_session: Mapped[int] = mapped_column(Integer, nullable=False, server_default="3")
    max_ads_per_day: Mapped[int] = mapped_column(Integer, nullable=False, server_default="5")
    avoid_consecutive_repeat: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("true"), default=True
    )
    updated_by_admin: Mapped[str] = mapped_column(String(80), nullable=False, server_default="")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class AdvertisementEventNonce(Base):
    """Short-lived deduplication keys (zero student PII) preventing duplicate impression/click counts."""

    __tablename__ = "advertisement_event_nonces"

    nonce_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )
