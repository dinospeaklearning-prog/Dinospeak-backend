"""Service layer for DinoSpeak Admin-Controlled Random Skippable Advertisements."""

from datetime import datetime, timedelta, timezone
import hashlib
import io
import re
from threading import RLock
import time
from typing import Any
from urllib.parse import urlparse
import uuid

from fastapi import HTTPException, status
from PIL import Image
from sqlalchemy import delete, func, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.advertisements import (
    Advertisement,
    AdvertisementEventNonce,
    AdvertisementMediaBlob,
    AdvertisementSettings,
)
from app.models.courses import BatchStudentMembership, Course, CourseRegistration
from app.schemas.advertisements import (
    AdComputedStatus,
    AdMediaUploadResponse,
    AdvertisementAdminListResponse,
    AdvertisementAdminOut,
    AdvertisementAdminSummaryOut,
    AdvertisementCreateRequest,
    AdvertisementSettingsOut,
    AdvertisementSettingsUpdateRequest,
    AdvertisementUpdateRequest,
    StudentAdConfigOut,
    StudentAdItemOut,
    StudentEligibleAdsResponse,
)

# 4 MB max upload preserves headroom below Vercel's 4.5 MB serverless request body envelope
MAX_AD_UPLOAD_BYTES = 4 * 1024 * 1024
SUPPORTED_IMAGE_MIMES = {"image/jpeg", "image/png", "image/webp"}
SUPPORTED_VIDEO_MIMES = {"video/mp4", "video/webm"}
_CONTROL_OR_WHITESPACE_RE = re.compile(r"[\x00-\x1f\x7f\s]")

_AD_CACHE_LOCK = RLock()
_AD_CACHE_VERSION = 1
_AD_POOL_CACHE: dict[str, Any] = {"expires_at": 0.0, "version": 0, "settings": None, "ads": None}
_AD_CACHE_TTL_SEC = 15.0


def invalidate_advertisement_cache() -> int:
    """Immediately invalidate cached eligibility & settings after any admin mutation."""
    global _AD_CACHE_VERSION
    with _AD_CACHE_LOCK:
        _AD_CACHE_VERSION += 1
        _AD_POOL_CACHE["expires_at"] = 0.0
        _AD_POOL_CACHE["version"] = _AD_CACHE_VERSION
        _AD_POOL_CACHE["settings"] = None
        _AD_POOL_CACHE["ads"] = None
        return _AD_CACHE_VERSION


def current_ad_cache_version() -> int:
    with _AD_CACHE_LOCK:
        return _AD_CACHE_VERSION


def _as_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def ensure_ad_settings(db: Session) -> AdvertisementSettings:
    row = db.get(AdvertisementSettings, 1)
    if row is None:
        row = AdvertisementSettings(
            id=1,
            global_enabled=True,
            min_gap_seconds=300,
            display_probability_percent=25,
            max_ads_per_session=3,
            max_ads_per_day=5,
            avoid_consecutive_repeat=True,
            updated_by_admin="system",
        )
        db.add(row)
        try:
            db.commit()
            db.refresh(row)
        except IntegrityError:
            db.rollback()
            row = db.get(AdvertisementSettings, 1)
            assert row is not None
    return row


def compute_ad_status(ad: Advertisement, now: datetime | None = None) -> AdComputedStatus:
    cur = now or datetime.now(timezone.utc)
    ends = _as_utc(ad.ends_at)
    starts = _as_utc(ad.starts_at)
    if ends is not None and ends <= cur:
        return "expired"
    if not ad.is_active:
        return "inactive"
    if starts is not None and starts > cur:
        return "scheduled"
    return "active"


def ad_media_has_valid_source(ad: Advertisement) -> bool:
    if ad.media_source_type == "uploaded":
        return ad.media_blob_id is not None and int(ad.media_size_bytes or 0) > 0
    if ad.media_source_type == "external_https_url":
        return bool((ad.external_media_url or "").strip())
    return False


def validate_optional_redirect_url(raw_url: str | None) -> tuple[str | None, str]:
    clean = (raw_url or "").strip()
    if not clean:
        return None, "none"
    if _CONTROL_OR_WHITESPACE_RE.search(clean):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Redirect URL cannot contain spaces or control characters.",
        )
    lowered = clean.lower()
    if lowered.startswith(("javascript:", "data:", "vbscript:", "file:")):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Unsupported or unsafe redirect URL scheme.",
        )
    if clean.startswith("/"):
        if clean.startswith("//"):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Protocol-relative URLs (//...) are not allowed.",
            )
        return clean, "internal_route"

    parsed = urlparse(clean)
    host = (parsed.hostname or "").lower()
    is_local = host in {"localhost", "127.0.0.1"}
    if parsed.scheme == "https" or (parsed.scheme == "http" and is_local):
        if not parsed.netloc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Redirect URL must include a valid domain name.",
            )
        return clean, "external_https"

    raise HTTPException(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        detail="Redirect URL must start with https:// or an internal app route starting with '/'.",
    )


def validate_external_media_url(raw_url: str | None, media_type_hint: str | None) -> tuple[str, str, str]:
    clean = (raw_url or "").strip()
    if not clean:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="External HTTPS media URL is required when using URL media source.",
        )
    if _CONTROL_OR_WHITESPACE_RE.search(clean):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Media URL cannot contain spaces or control characters.",
        )
    parsed = urlparse(clean)
    host = (parsed.hostname or "").lower()
    is_local = host in {"localhost", "127.0.0.1"}
    if not ((parsed.scheme == "https" or (parsed.scheme == "http" and is_local)) and parsed.netloc):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="External media URL must be a valid https:// URL.",
        )
    path_lower = (parsed.path or "").lower()
    inferred_type = media_type_hint
    if inferred_type not in {"image", "video"}:
        if path_lower.endswith((".mp4", ".webm", ".m4v")):
            inferred_type = "video"
        else:
            inferred_type = "image"

    if inferred_type == "video":
        mime = "video/webm" if path_lower.endswith(".webm") else "video/mp4"
    else:
        if path_lower.endswith(".png"):
            mime = "image/png"
        elif path_lower.endswith(".webp"):
            mime = "image/webp"
        else:
            mime = "image/jpeg"
    return clean, inferred_type, mime


def normalize_target_classes(values: list[int] | None) -> list[int]:
    if not values:
        return []
    out: list[int] = []
    for v in values:
        iv = int(v)
        if iv < 1 or iv > 12:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Target school class levels must be between 1 and 12.",
            )
        if iv not in out:
            out.append(iv)
    return sorted(out)


def normalize_target_course_ids(db: Session, values: list[int] | None) -> list[int]:
    if not values:
        return []
    unique_ids = sorted({int(v) for v in values if int(v) > 0})
    if not unique_ids:
        return []
    existing = set(
        db.execute(select(Course.id).where(Course.id.in_(unique_ids))).scalars().all()
    )
    missing = [cid for cid in unique_ids if cid not in existing]
    if missing:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Unknown course IDs in target audience: {missing}",
        )
    return unique_ids


def validate_date_window(starts_at: datetime | None, ends_at: datetime | None) -> tuple[datetime | None, datetime | None]:
    s_utc = _as_utc(starts_at)
    e_utc = _as_utc(ends_at)
    if s_utc is not None and e_utc is not None and e_utc <= s_utc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="End date must be after start date.",
        )
    return s_utc, e_utc


def inspect_and_store_ad_media(
    db: Session,
    *,
    raw_bytes: bytes,
    filename: str,
    declared_mime: str | None,
    admin_username: str,
) -> AdMediaUploadResponse:
    if not raw_bytes:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Uploaded media file is empty.",
        )
    if len(raw_bytes) > MAX_AD_UPLOAD_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=(
                f"File is {len(raw_bytes) / (1024 * 1024):.2f} MB. "
                "Direct uploads are limited to 4 MB on free-tier serverless hosting. "
                "Please compress the file or use an optional authorized HTTPS media URL for larger videos."
            ),
        )

    lower_name = (filename or "").strip().lower()
    mime_clean = (declared_mime or "").split(";")[0].strip().lower()

    detected_media_type: str | None = None
    detected_mime: str | None = None
    width: int | None = None
    height: int | None = None

    # Magic byte inspection
    if raw_bytes.startswith(b"\xff\xd8\xff"):
        detected_media_type, detected_mime = "image", "image/jpeg"
    elif raw_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
        detected_media_type, detected_mime = "image", "image/png"
    elif len(raw_bytes) >= 12 and raw_bytes[:4] == b"RIFF" and raw_bytes[8:12] == b"WEBP":
        detected_media_type, detected_mime = "image", "image/webp"
    elif len(raw_bytes) >= 12 and raw_bytes[4:8] == b"ftyp":
        detected_media_type, detected_mime = "video", "video/mp4"
    elif raw_bytes.startswith(b"\x1a\x45\xdf\xa3") and (
        b"webm" in raw_bytes[:256].lower() or mime_clean == "video/webm" or lower_name.endswith(".webm")
    ):
        detected_media_type, detected_mime = "video", "video/webm"
    else:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Unsupported file format. Upload JPG, PNG, WebP images or MP4, WebM videos.",
        )

    if detected_media_type == "image":
        try:
            with Image.open(io.BytesIO(raw_bytes)) as img_verify:
                img_verify.verify()
            with Image.open(io.BytesIO(raw_bytes)) as img:
                width, height = img.size
                if width <= 0 or height <= 0:
                    raise ValueError("Invalid image dimensions")
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Uploaded image file appears corrupted or unreadable.",
            ) from exc

    digest = hashlib.sha256(raw_bytes).hexdigest()
    existing_blob = db.execute(
        select(AdvertisementMediaBlob).where(AdvertisementMediaBlob.sha256 == digest)
    ).scalar_one_or_none()
    if existing_blob is not None:
        aspect = (
            round(existing_blob.width / existing_blob.height, 4)
            if existing_blob.width and existing_blob.height
            else None
        )
        return AdMediaUploadResponse(
            media_blob_id=existing_blob.id,
            blob_key=existing_blob.blob_key,
            media_type=existing_blob.media_type,  # type: ignore[arg-type]
            mime_type=existing_blob.content_type,
            filename=existing_blob.filename or filename,
            size_bytes=existing_blob.size_bytes,
            width=existing_blob.width,
            height=existing_blob.height,
            aspect_ratio=aspect,
            media_url=f"/api/v1/ads/media/{existing_blob.blob_key}",
            deduplicated=True,
        )

    ext = {
        "image/jpeg": ".jpg",
        "image/png": ".png",
        "image/webp": ".webp",
        "video/mp4": ".mp4",
        "video/webm": ".webm",
    }.get(detected_mime, "")
    blob_key = f"ad_{uuid.uuid4().hex[:20]}{ext}"
    blob = AdvertisementMediaBlob(
        blob_key=blob_key,
        media_type=detected_media_type,
        content_type=detected_mime,
        filename=(filename or blob_key)[:255],
        size_bytes=len(raw_bytes),
        sha256=digest,
        width=width,
        height=height,
        data=raw_bytes,
        uploaded_by_admin=admin_username[:80],
    )
    db.add(blob)
    db.commit()
    db.refresh(blob)
    aspect = round(width / height, 4) if width and height else None
    return AdMediaUploadResponse(
        media_blob_id=blob.id,
        blob_key=blob.blob_key,
        media_type=blob.media_type,  # type: ignore[arg-type]
        mime_type=blob.content_type,
        filename=blob.filename,
        size_bytes=blob.size_bytes,
        width=blob.width,
        height=blob.height,
        aspect_ratio=aspect,
        media_url=f"/api/v1/ads/media/{blob.blob_key}",
        deduplicated=False,
    )


def _generate_internal_code() -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d")
    return f"AD-{stamp}-{uuid.uuid4().hex[:6].upper()}"


def _serialize_admin_ad(
    ad: Advertisement,
    blob_key_by_id: dict[int, str],
    now: datetime,
) -> AdvertisementAdminOut:
    impr = int(ad.impressions_count or 0)
    clicks = int(ad.clicks_count or 0)
    ctr = round((clicks / impr) * 100.0, 2) if impr > 0 else 0.0
    if ad.media_source_type == "uploaded" and ad.media_blob_id and ad.media_blob_id in blob_key_by_id:
        media_url = f"/api/v1/ads/media/{blob_key_by_id[ad.media_blob_id]}"
    else:
        media_url = str(ad.external_media_url or "")

    return AdvertisementAdminOut(
        id=ad.id,
        internal_code=ad.internal_code,
        internal_name=ad.internal_name,
        display_identifier=(ad.internal_name or "").strip() or ad.internal_code,
        media_source_type=ad.media_source_type,  # type: ignore[arg-type]
        media_blob_id=ad.media_blob_id,
        media_url=media_url,
        external_media_url=ad.external_media_url,
        media_type=ad.media_type,  # type: ignore[arg-type]
        mime_type=ad.mime_type,
        original_filename=ad.original_filename or "",
        media_size_bytes=int(ad.media_size_bytes or 0),
        aspect_ratio=ad.aspect_ratio,
        redirect_url=ad.redirect_url,
        redirect_kind=ad.redirect_kind,  # type: ignore[arg-type]
        has_redirect_link=bool(ad.redirect_url),
        action_button_text=ad.action_button_text if ad.redirect_url else None,
        starts_at=ad.starts_at,
        ends_at=ad.ends_at,
        target_classes=[int(c) for c in (ad.target_classes_json or [])],
        target_course_ids=[int(cid) for cid in (ad.target_course_ids_json or [])],
        is_active=bool(ad.is_active),
        computed_status=compute_ad_status(ad, now=now),
        impressions_count=impr,
        clicks_count=clicks,
        skips_count=int(ad.skips_count or 0),
        video_completions_count=int(ad.video_completions_count or 0),
        ctr_percent=ctr,
        created_by_admin=ad.created_by_admin,
        updated_by_admin=ad.updated_by_admin,
        created_at=ad.created_at,
        updated_at=ad.updated_at,
    )


def _serialize_settings_out(row: AdvertisementSettings) -> AdvertisementSettingsOut:
    return AdvertisementSettingsOut(
        global_enabled=bool(row.global_enabled),
        min_gap_seconds=int(row.min_gap_seconds),
        display_probability_percent=int(row.display_probability_percent),
        max_ads_per_session=int(row.max_ads_per_session),
        max_ads_per_day=int(row.max_ads_per_day),
        avoid_consecutive_repeat=bool(row.avoid_consecutive_repeat),
        max_direct_upload_bytes=MAX_AD_UPLOAD_BYTES,
        updated_at=row.updated_at,
    )


def _blob_keys_map(db: Session, blob_ids: list[int]) -> dict[int, str]:
    clean_ids = sorted({int(b) for b in blob_ids if b})
    if not clean_ids:
        return {}
    rows = db.execute(
        select(AdvertisementMediaBlob.id, AdvertisementMediaBlob.blob_key).where(
            AdvertisementMediaBlob.id.in_(clean_ids)
        )
    ).all()
    return {int(r[0]): str(r[1]) for r in rows}


def list_admin_advertisements(
    db: Session,
    *,
    search: str = "",
    status_filter: str = "all",
) -> AdvertisementAdminListResponse:
    now = datetime.now(timezone.utc)
    cfg = ensure_ad_settings(db)
    ads = list(
        db.execute(
            select(Advertisement)
            .where(Advertisement.is_deleted.is_(False))
            .order_by(Advertisement.created_at.desc(), Advertisement.id.desc())
        )
        .scalars()
        .all()
    )
    blob_map = _blob_keys_map(db, [ad.media_blob_id for ad in ads if ad.media_blob_id])

    active_cnt = 0
    inactive_cnt = 0
    scheduled_cnt = 0
    expired_cnt = 0
    tot_impr = 0
    tot_clicks = 0
    tot_skips = 0
    tot_vid_comp = 0

    serialized_all: list[AdvertisementAdminOut] = []
    for ad in ads:
        item = _serialize_admin_ad(ad, blob_map, now)
        serialized_all.append(item)
        if item.computed_status == "active":
            active_cnt += 1
        elif item.computed_status == "scheduled":
            scheduled_cnt += 1
        elif item.computed_status == "expired":
            expired_cnt += 1
        else:
            inactive_cnt += 1
        tot_impr += item.impressions_count
        tot_clicks += item.clicks_count
        tot_skips += item.skips_count
        tot_vid_comp += item.video_completions_count

    q = search.strip().lower()
    sf = status_filter.strip().lower()
    filtered: list[AdvertisementAdminOut] = []
    for item in serialized_all:
        if sf != "all" and item.computed_status != sf:
            continue
        if q:
            hay = " ".join(
                [
                    item.internal_code,
                    item.internal_name or "",
                    item.redirect_url or "",
                    item.original_filename or "",
                    item.media_type,
                ]
            ).lower()
            if q not in hay:
                continue
        filtered.append(item)

    course_rows = db.execute(
        select(Course.id, Course.name, Course.code).where(Course.is_active.is_(True)).order_by(Course.sort_order.asc(), Course.name.asc())
    ).all()
    courses_out = [
        {"id": int(cid), "title": str(name), "code": str(code)}
        for cid, name, code in course_rows
    ]

    overall_ctr = round((tot_clicks / tot_impr) * 100.0, 2) if tot_impr > 0 else 0.0
    summary = AdvertisementAdminSummaryOut(
        total_ads=len(serialized_all),
        active_ads=active_cnt,
        inactive_ads=inactive_cnt,
        scheduled_ads=scheduled_cnt,
        expired_ads=expired_cnt,
        total_impressions=tot_impr,
        total_clicks=tot_clicks,
        total_skips=tot_skips,
        total_video_completions=tot_vid_comp,
        overall_ctr_percent=overall_ctr,
    )
    return AdvertisementAdminListResponse(
        summary=summary,
        settings=_serialize_settings_out(cfg),
        courses=courses_out,
        items=filtered,
    )


def create_advertisement(
    db: Session,
    payload: AdvertisementCreateRequest,
    *,
    admin_username: str,
) -> AdvertisementAdminOut:
    starts_utc, ends_utc = validate_date_window(payload.starts_at, payload.ends_at)
    redirect_url, redirect_kind = validate_optional_redirect_url(payload.redirect_url)
    action_text = (payload.action_button_text or "").strip()[:60] or None
    if not redirect_url:
        action_text = None

    target_classes = normalize_target_classes(payload.target_classes)
    target_course_ids = normalize_target_course_ids(db, payload.target_course_ids)
    internal_name = (payload.internal_name or "").strip()[:160] or None

    media_blob_id: int | None = None
    external_media_url: str | None = None
    media_type: str
    mime_type: str
    original_filename: str
    media_size_bytes: int
    aspect_ratio: float | None = None

    if payload.media_source_type == "uploaded":
        if not payload.media_blob_id:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Please upload an image or video before creating the advertisement.",
            )
        blob = db.get(AdvertisementMediaBlob, int(payload.media_blob_id))
        if blob is None or int(blob.size_bytes or 0) <= 0:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Uploaded media record is missing or incomplete. Please re-upload the file.",
            )
        media_blob_id = blob.id
        media_type = blob.media_type
        mime_type = blob.content_type
        original_filename = blob.filename or blob.blob_key
        media_size_bytes = int(blob.size_bytes)
        aspect_ratio = round(blob.width / blob.height, 4) if blob.width and blob.height else None
    else:
        ext_url, media_type, mime_type = validate_external_media_url(
            payload.external_media_url, payload.external_media_type
        )
        external_media_url = ext_url
        original_filename = ext_url.rsplit("/", 1)[-1][:255] or "external-media"
        media_size_bytes = 0

    now = datetime.now(timezone.utc)
    ad = Advertisement(
        internal_code=_generate_internal_code(),
        internal_name=internal_name,
        media_source_type=payload.media_source_type,
        media_blob_id=media_blob_id,
        external_media_url=external_media_url,
        media_type=media_type,
        mime_type=mime_type,
        original_filename=original_filename,
        media_size_bytes=media_size_bytes,
        aspect_ratio=aspect_ratio,
        redirect_url=redirect_url,
        redirect_kind=redirect_kind,
        action_button_text=action_text,
        starts_at=starts_utc,
        ends_at=ends_utc,
        target_classes_json=target_classes,
        target_course_ids_json=target_course_ids,
        is_active=bool(payload.is_active),
        created_by_admin=admin_username[:80],
        updated_by_admin=admin_username[:80],
    )
    if ad.is_active and not ad_media_has_valid_source(ad):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Cannot publish an advertisement without valid uploaded media or HTTPS media URL.",
        )

    db.add(ad)
    db.commit()
    db.refresh(ad)
    invalidate_advertisement_cache()
    blob_map = _blob_keys_map(db, [ad.media_blob_id] if ad.media_blob_id else [])
    return _serialize_admin_ad(ad, blob_map, now)


def _cleanup_orphan_blob_if_unused(db: Session, blob_id: int | None) -> None:
    if not blob_id:
        return
    in_use = db.execute(
        select(func.count(Advertisement.id)).where(
            Advertisement.media_blob_id == blob_id,
            Advertisement.is_deleted.is_(False),
        )
    ).scalar_one()
    if int(in_use or 0) == 0:
        db.execute(delete(AdvertisementMediaBlob).where(AdvertisementMediaBlob.id == blob_id))


def update_advertisement(
    db: Session,
    ad_id: int,
    payload: AdvertisementUpdateRequest,
    *,
    admin_username: str,
) -> AdvertisementAdminOut:
    ad = db.execute(
        select(Advertisement).where(Advertisement.id == ad_id, Advertisement.is_deleted.is_(False))
    ).scalar_one_or_none()
    if ad is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Advertisement not found.")

    fields_set = payload.model_fields_set
    previous_blob_id = ad.media_blob_id

    if "internal_name" in fields_set:
        ad.internal_name = (payload.internal_name or "").strip()[:160] or None

    next_source = payload.media_source_type or ad.media_source_type
    if next_source == "uploaded":
        target_blob_id = payload.media_blob_id if "media_blob_id" in fields_set else ad.media_blob_id
        if "media_source_type" in fields_set or "media_blob_id" in fields_set:
            if not target_blob_id:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail="Please upload a valid media file.",
                )
            blob = db.get(AdvertisementMediaBlob, int(target_blob_id))
            if blob is None or int(blob.size_bytes or 0) <= 0:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail="Uploaded media file not found or incomplete.",
                )
            ad.media_source_type = "uploaded"
            ad.media_blob_id = blob.id
            ad.external_media_url = None
            ad.media_type = blob.media_type
            ad.mime_type = blob.content_type
            ad.original_filename = blob.filename or blob.blob_key
            ad.media_size_bytes = int(blob.size_bytes)
            ad.aspect_ratio = round(blob.width / blob.height, 4) if blob.width and blob.height else None
    else:
        ext_url_in = payload.external_media_url if "external_media_url" in fields_set else ad.external_media_url
        ext_url, m_type, m_mime = validate_external_media_url(
            ext_url_in, payload.external_media_type or ad.media_type
        )
        ad.media_source_type = "external_https_url"
        ad.media_blob_id = None
        ad.external_media_url = ext_url
        ad.media_type = m_type
        ad.mime_type = m_mime
        ad.original_filename = ext_url.rsplit("/", 1)[-1][:255] or "external-media"
        ad.media_size_bytes = 0
        ad.aspect_ratio = None

    if "redirect_url" in fields_set:
        r_url, r_kind = validate_optional_redirect_url(payload.redirect_url)
        ad.redirect_url = r_url
        ad.redirect_kind = r_kind
        if not r_url:
            ad.action_button_text = None

    if "action_button_text" in fields_set:
        if ad.redirect_url:
            ad.action_button_text = (payload.action_button_text or "").strip()[:60] or None
        else:
            ad.action_button_text = None

    next_starts = payload.starts_at if "starts_at" in fields_set else ad.starts_at
    next_ends = payload.ends_at if "ends_at" in fields_set else ad.ends_at
    s_utc, e_utc = validate_date_window(next_starts, next_ends)
    ad.starts_at = s_utc
    ad.ends_at = e_utc

    if "target_classes" in fields_set:
        ad.target_classes_json = normalize_target_classes(payload.target_classes)
    if "target_course_ids" in fields_set:
        ad.target_course_ids_json = normalize_target_course_ids(db, payload.target_course_ids)
    if "is_active" in fields_set and payload.is_active is not None:
        if payload.is_active and not ad_media_has_valid_source(ad):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Cannot activate advertisement with missing or incomplete media.",
            )
        ad.is_active = bool(payload.is_active)

    ad.updated_by_admin = admin_username[:80]
    db.flush()
    if previous_blob_id and previous_blob_id != ad.media_blob_id:
        _cleanup_orphan_blob_if_unused(db, previous_blob_id)

    db.commit()
    db.refresh(ad)
    invalidate_advertisement_cache()
    now = datetime.now(timezone.utc)
    blob_map = _blob_keys_map(db, [ad.media_blob_id] if ad.media_blob_id else [])
    return _serialize_admin_ad(ad, blob_map, now)


def set_advertisement_status(
    db: Session,
    ad_id: int,
    *,
    is_active: bool,
    admin_username: str,
) -> AdvertisementAdminOut:
    ad = db.execute(
        select(Advertisement).where(Advertisement.id == ad_id, Advertisement.is_deleted.is_(False))
    ).scalar_one_or_none()
    if ad is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Advertisement not found.")

    if is_active and not ad_media_has_valid_source(ad):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Cannot activate advertisement without valid media.",
        )

    ad.is_active = bool(is_active)
    ad.updated_by_admin = admin_username[:80]
    db.commit()
    db.refresh(ad)
    invalidate_advertisement_cache()
    now = datetime.now(timezone.utc)
    blob_map = _blob_keys_map(db, [ad.media_blob_id] if ad.media_blob_id else [])
    return _serialize_admin_ad(ad, blob_map, now)


def delete_advertisement(db: Session, ad_id: int, *, admin_username: str) -> dict[str, Any]:
    ad = db.execute(
        select(Advertisement).where(Advertisement.id == ad_id, Advertisement.is_deleted.is_(False))
    ).scalar_one_or_none()
    if ad is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Advertisement not found.")

    old_blob_id = ad.media_blob_id
    now = datetime.now(timezone.utc)
    ad.is_deleted = True
    ad.is_active = False
    ad.deleted_at = now
    ad.updated_by_admin = admin_username[:80]
    # Unlink blob before orphan check so unused blobs can be reclaimed while keeping ad analytics
    ad.media_blob_id = None
    db.flush()
    _cleanup_orphan_blob_if_unused(db, old_blob_id)
    db.commit()
    invalidate_advertisement_cache()
    return {"deleted": True, "ad_id": ad_id}


def update_ad_settings(
    db: Session,
    payload: AdvertisementSettingsUpdateRequest,
    *,
    admin_username: str,
) -> AdvertisementSettingsOut:
    cfg = ensure_ad_settings(db)
    cfg.global_enabled = bool(payload.global_enabled)
    cfg.min_gap_seconds = int(payload.min_gap_seconds)
    cfg.display_probability_percent = int(payload.display_probability_percent)
    cfg.max_ads_per_session = int(payload.max_ads_per_session)
    cfg.max_ads_per_day = int(payload.max_ads_per_day)
    cfg.avoid_consecutive_repeat = bool(payload.avoid_consecutive_repeat)
    cfg.updated_by_admin = admin_username[:80]
    db.commit()
    db.refresh(cfg)
    invalidate_advertisement_cache()
    return _serialize_settings_out(cfg)


def _get_cached_pool(db: Session) -> tuple[int, StudentAdConfigOut, list[dict[str, Any]]]:
    now_mono = time.monotonic()
    with _AD_CACHE_LOCK:
        cur_ver = _AD_CACHE_VERSION
        if (
            _AD_POOL_CACHE["version"] == cur_ver
            and now_mono < float(_AD_POOL_CACHE["expires_at"])
            and _AD_POOL_CACHE["settings"] is not None
            and _AD_POOL_CACHE["ads"] is not None
        ):
            return cur_ver, _AD_POOL_CACHE["settings"], _AD_POOL_CACHE["ads"]

    cfg_row = ensure_ad_settings(db)
    cfg_out = StudentAdConfigOut(
        global_enabled=bool(cfg_row.global_enabled),
        min_gap_seconds=int(cfg_row.min_gap_seconds),
        display_probability_percent=int(cfg_row.display_probability_percent),
        max_ads_per_session=int(cfg_row.max_ads_per_session),
        max_ads_per_day=int(cfg_row.max_ads_per_day),
        avoid_consecutive_repeat=bool(cfg_row.avoid_consecutive_repeat),
    )
    if not cfg_out.global_enabled:
        snapshot: list[dict[str, Any]] = []
    else:
        rows = list(
            db.execute(
                select(Advertisement).where(
                    Advertisement.is_deleted.is_(False),
                    Advertisement.is_active.is_(True),
                )
            )
            .scalars()
            .all()
        )
        blob_map = _blob_keys_map(db, [r.media_blob_id for r in rows if r.media_blob_id])
        snapshot = []
        for ad in rows:
            if not ad_media_has_valid_source(ad):
                continue
            if ad.media_source_type == "uploaded":
                bkey = blob_map.get(int(ad.media_blob_id or 0))
                if not bkey:
                    continue
                m_url = f"/api/v1/ads/media/{bkey}"
            else:
                m_url = str(ad.external_media_url or "")
            snapshot.append(
                {
                    "id": int(ad.id),
                    "media_type": ad.media_type,
                    "mime_type": ad.mime_type,
                    "media_url": m_url,
                    "aspect_ratio": ad.aspect_ratio,
                    "redirect_url": ad.redirect_url,
                    "redirect_kind": ad.redirect_kind,
                    "action_button_text": ad.action_button_text if ad.redirect_url else None,
                    "starts_at": _as_utc(ad.starts_at),
                    "ends_at": _as_utc(ad.ends_at),
                    "target_classes": [int(c) for c in (ad.target_classes_json or [])],
                    "target_course_ids": [int(cid) for cid in (ad.target_course_ids_json or [])],
                }
            )

    with _AD_CACHE_LOCK:
        cur_ver = _AD_CACHE_VERSION
        _AD_POOL_CACHE["version"] = cur_ver
        _AD_POOL_CACHE["expires_at"] = time.monotonic() + _AD_CACHE_TTL_SEC
        _AD_POOL_CACHE["settings"] = cfg_out
        _AD_POOL_CACHE["ads"] = snapshot
    return cur_ver, cfg_out, snapshot


def _student_enrolled_course_ids(db: Session, student_id: int) -> set[int]:
    reg_cids = db.execute(
        select(CourseRegistration.course_id).where(
            CourseRegistration.student_id == student_id,
            CourseRegistration.status.in_(["enrolled", "waiting_batch", "completed"]),
        )
    ).scalars().all()
    batch_cids = db.execute(
        select(BatchStudentMembership.course_id).where(
            BatchStudentMembership.student_id == student_id,
            BatchStudentMembership.is_active.is_(True),
        )
    ).scalars().all()
    return {int(c) for c in [*reg_cids, *batch_cids] if c is not None}


def _ad_matches_student(
    ad_snap: dict[str, Any],
    *,
    class_level: int,
    student_course_ids: set[int],
    now: datetime,
) -> bool:
    starts = ad_snap["starts_at"]
    ends = ad_snap["ends_at"]
    if starts is not None and starts > now:
        return False
    if ends is not None and ends <= now:
        return False

    t_classes: list[int] = ad_snap["target_classes"]
    t_courses: list[int] = ad_snap["target_course_ids"]
    if not t_classes and not t_courses:
        return True
    class_ok = class_level in t_classes if t_classes else False
    course_ok = bool(student_course_ids.intersection(t_courses)) if t_courses else False
    return class_ok or course_ok


def get_student_eligible_ads(
    db: Session,
    *,
    student_id: int,
    class_level: int,
) -> StudentEligibleAdsResponse:
    ver, cfg_out, snapshot = _get_cached_pool(db)
    if not cfg_out.global_enabled or not snapshot:
        return StudentEligibleAdsResponse(config_version=ver, config=cfg_out, ads=[])

    now = datetime.now(timezone.utc)
    needs_course_lookup = any(bool(item["target_course_ids"]) for item in snapshot)
    stu_courses = _student_enrolled_course_ids(db, student_id) if needs_course_lookup else set()

    eligible: list[StudentAdItemOut] = []
    for item in snapshot:
        if not _ad_matches_student(item, class_level=class_level, student_course_ids=stu_courses, now=now):
            continue
        eligible.append(
            StudentAdItemOut(
                id=item["id"],
                media_type=item["media_type"],
                mime_type=item["mime_type"],
                media_url=item["media_url"],
                aspect_ratio=item["aspect_ratio"],
                redirect_url=item["redirect_url"],
                redirect_kind=item["redirect_kind"],
                action_button_text=item["action_button_text"],
            )
        )
    return StudentEligibleAdsResponse(config_version=ver, config=cfg_out, ads=eligible)


def check_student_ad_still_eligible(
    db: Session,
    *,
    ad_id: int,
    student_id: int,
    class_level: int,
) -> tuple[bool, bool, int]:
    ver, cfg_out, snapshot = _get_cached_pool(db)
    if not cfg_out.global_enabled:
        return False, False, ver
    match = next((item for item in snapshot if int(item["id"]) == ad_id), None)
    if match is None:
        return False, True, ver
    now = datetime.now(timezone.utc)
    stu_courses = _student_enrolled_course_ids(db, student_id) if match["target_course_ids"] else set()
    ok = _ad_matches_student(match, class_level=class_level, student_course_ids=stu_courses, now=now)
    return ok, True, ver


def track_advertisement_event(
    db: Session,
    *,
    ad_id: int,
    display_instance_id: str,
    event_type: str,
) -> tuple[bool, bool]:
    ad = db.execute(
        select(Advertisement).where(Advertisement.id == ad_id, Advertisement.is_deleted.is_(False))
    ).scalar_one_or_none()
    if ad is None:
        return False, False

    if event_type == "click" and not ad.redirect_url:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Cannot record click for an advertisement without a redirect link.",
        )

    clean_instance = display_instance_id.strip()[:96]
    nonce_hash = hashlib.sha256(f"{ad_id}:{clean_instance}:{event_type}".encode("utf-8")).hexdigest()

    inserted = False
    dialect_name = db.bind.dialect.name if db.bind is not None else "postgresql"
    if dialect_name == "postgresql":
        stmt = (
            pg_insert(AdvertisementEventNonce)
            .values(nonce_hash=nonce_hash)
            .on_conflict_do_nothing(index_elements=["nonce_hash"])
            .returning(AdvertisementEventNonce.nonce_hash)
        )
        inserted_key = db.execute(stmt).scalar_one_or_none()
        inserted = inserted_key is not None
    else:
        exists = db.get(AdvertisementEventNonce, nonce_hash)
        if exists is None:
            db.add(AdvertisementEventNonce(nonce_hash=nonce_hash))
            try:
                db.flush()
                inserted = True
            except IntegrityError:
                db.rollback()
                inserted = False

    if not inserted:
        db.commit()
        return False, True

    col_map = {
        "impression": Advertisement.impressions_count,
        "click": Advertisement.clicks_count,
        "skip": Advertisement.skips_count,
        "video_complete": Advertisement.video_completions_count,
    }
    target_col = col_map[event_type]
    db.execute(
        update(Advertisement)
        .where(Advertisement.id == ad_id)
        .values({target_col: target_col + 1})
    )
    # Periodic lightweight cleanup of old nonces (> 2 hours)
    cutoff = datetime.now(timezone.utc) - timedelta(hours=2)
    db.execute(delete(AdvertisementEventNonce).where(AdvertisementEventNonce.created_at < cutoff))
    db.commit()
    return True, False
