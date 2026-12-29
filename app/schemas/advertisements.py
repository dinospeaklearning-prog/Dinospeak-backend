"""Pydantic schemas for DinoSpeak Admin-Controlled Advertisement System."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

AdMediaSourceType = Literal["uploaded", "external_https_url"]
AdMediaType = Literal["image", "video"]
AdRedirectKind = Literal["none", "internal_route", "external_https"]
AdComputedStatus = Literal["active", "inactive", "scheduled", "expired"]
AdTrackEventType = Literal["impression", "click", "skip", "video_complete"]


class AdMediaUploadResponse(BaseModel):
    media_blob_id: int
    blob_key: str
    media_type: AdMediaType
    mime_type: str
    filename: str
    size_bytes: int
    width: int | None = None
    height: int | None = None
    aspect_ratio: float | None = None
    media_url: str
    deduplicated: bool = False


class AdvertisementCreateRequest(BaseModel):
    internal_name: str | None = Field(default=None, max_length=160)
    media_source_type: AdMediaSourceType = "uploaded"
    media_blob_id: int | None = None
    external_media_url: str | None = Field(default=None, max_length=700)
    external_media_type: AdMediaType | None = None
    redirect_url: str | None = Field(default=None, max_length=700)
    action_button_text: str | None = Field(default=None, max_length=60)
    starts_at: datetime | None = None
    ends_at: datetime | None = None
    target_classes: list[int] = Field(default_factory=list)
    target_course_ids: list[int] = Field(default_factory=list)
    is_active: bool = False


class AdvertisementUpdateRequest(BaseModel):
    internal_name: str | None = Field(default=None, max_length=160)
    media_source_type: AdMediaSourceType | None = None
    media_blob_id: int | None = None
    external_media_url: str | None = Field(default=None, max_length=700)
    external_media_type: AdMediaType | None = None
    redirect_url: str | None = Field(default=None, max_length=700)
    action_button_text: str | None = Field(default=None, max_length=60)
    starts_at: datetime | None = None
    ends_at: datetime | None = None
    target_classes: list[int] | None = None
    target_course_ids: list[int] | None = None
    is_active: bool | None = None


class AdvertisementStatusToggleRequest(BaseModel):
    is_active: bool


class AdvertisementAdminOut(BaseModel):
    id: int
    internal_code: str
    internal_name: str | None = None
    display_identifier: str
    media_source_type: AdMediaSourceType
    media_blob_id: int | None = None
    media_url: str
    external_media_url: str | None = None
    media_type: AdMediaType
    mime_type: str
    original_filename: str = ""
    media_size_bytes: int = 0
    aspect_ratio: float | None = None
    redirect_url: str | None = None
    redirect_kind: AdRedirectKind = "none"
    has_redirect_link: bool = False
    action_button_text: str | None = None
    starts_at: datetime | None = None
    ends_at: datetime | None = None
    target_classes: list[int] = Field(default_factory=list)
    target_course_ids: list[int] = Field(default_factory=list)
    is_active: bool
    computed_status: AdComputedStatus
    impressions_count: int = 0
    clicks_count: int = 0
    skips_count: int = 0
    video_completions_count: int = 0
    ctr_percent: float = 0.0
    created_by_admin: str = "admin"
    updated_by_admin: str = "admin"
    created_at: datetime
    updated_at: datetime


class AdvertisementSettingsOut(BaseModel):
    global_enabled: bool = True
    min_gap_seconds: int = 300
    display_probability_percent: int = 25
    max_ads_per_session: int = 3
    max_ads_per_day: int = 5
    avoid_consecutive_repeat: bool = True
    max_direct_upload_bytes: int = 4 * 1024 * 1024
    max_direct_upload_label: str = "4 MB (JPG, PNG, WebP images & MP4, WebM videos)"
    supported_image_mimes: list[str] = Field(default_factory=lambda: ["image/jpeg", "image/png", "image/webp"])
    supported_video_mimes: list[str] = Field(default_factory=lambda: ["video/mp4", "video/webm"])
    updated_at: datetime | None = None


class AdvertisementSettingsUpdateRequest(BaseModel):
    global_enabled: bool
    min_gap_seconds: int = Field(ge=0, le=86400)
    display_probability_percent: int = Field(ge=0, le=100)
    max_ads_per_session: int = Field(ge=0, le=100)
    max_ads_per_day: int = Field(ge=0, le=500)
    avoid_consecutive_repeat: bool


class AdvertisementAdminSummaryOut(BaseModel):
    total_ads: int = 0
    active_ads: int = 0
    inactive_ads: int = 0
    scheduled_ads: int = 0
    expired_ads: int = 0
    total_impressions: int = 0
    total_clicks: int = 0
    total_skips: int = 0
    total_video_completions: int = 0
    overall_ctr_percent: float = 0.0


class AdvertisementAdminListResponse(BaseModel):
    summary: AdvertisementAdminSummaryOut
    settings: AdvertisementSettingsOut
    courses: list[dict[str, object]] = Field(default_factory=list)
    items: list[AdvertisementAdminOut] = Field(default_factory=list)


class StudentAdConfigOut(BaseModel):
    global_enabled: bool = True
    min_gap_seconds: int = 300
    display_probability_percent: int = 25
    max_ads_per_session: int = 3
    max_ads_per_day: int = 5
    avoid_consecutive_repeat: bool = True


class StudentAdItemOut(BaseModel):
    id: int
    media_type: AdMediaType
    mime_type: str
    media_url: str
    aspect_ratio: float | None = None
    redirect_url: str | None = None
    redirect_kind: AdRedirectKind = "none"
    action_button_text: str | None = None


class StudentEligibleAdsResponse(BaseModel):
    config_version: int
    config: StudentAdConfigOut
    ads: list[StudentAdItemOut] = Field(default_factory=list)


class StudentAdActiveCheckResponse(BaseModel):
    ad_id: int
    still_eligible: bool
    global_enabled: bool
    config_version: int


class StudentAdTrackRequest(BaseModel):
    ad_id: int = Field(gt=0)
    display_instance_id: str = Field(min_length=6, max_length=96)
    event_type: AdTrackEventType


class StudentAdTrackResponse(BaseModel):
    recorded: bool
    duplicate: bool = False
