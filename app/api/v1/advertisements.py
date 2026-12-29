"""FastAPI router for Admin Advertisement Management, Student Random Eligibility & Aggregate Tracking."""

import re
from typing import Any

from fastapi import APIRouter, Depends, File, Header, HTTPException, Query, Request, Response, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import require_admin, require_student
from app.db.session import get_db
from app.models.advertisements import AdvertisementMediaBlob
from app.schemas.advertisements import (
    AdMediaUploadResponse,
    AdvertisementAdminListResponse,
    AdvertisementAdminOut,
    AdvertisementCreateRequest,
    AdvertisementSettingsOut,
    AdvertisementSettingsUpdateRequest,
    AdvertisementStatusToggleRequest,
    AdvertisementUpdateRequest,
    StudentAdActiveCheckResponse,
    StudentAdTrackRequest,
    StudentAdTrackResponse,
    StudentEligibleAdsResponse,
)
from app.services.advertisement_service import (
    MAX_AD_UPLOAD_BYTES,
    check_student_ad_still_eligible,
    create_advertisement,
    delete_advertisement,
    ensure_ad_settings,
    get_student_eligible_ads,
    inspect_and_store_ad_media,
    list_admin_advertisements,
    set_advertisement_status,
    track_advertisement_event,
    update_ad_settings,
    update_advertisement,
)

router = APIRouter(tags=["advertisements"])


def _admin_name(admin: dict[str, Any]) -> str:
    return str(admin.get("username") or "admin")


# ── ADMIN ADVERTISEMENT MANAGEMENT (Admin-Only Auth) ─────────────────────────


@router.get("/admin/ads", response_model=AdvertisementAdminListResponse)
def admin_list_ads(
    search: str = Query(default="", max_length=120),
    status_filter: str = Query(default="all", pattern="^(all|active|inactive|scheduled|expired)$"),
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> AdvertisementAdminListResponse:
    return list_admin_advertisements(db, search=search, status_filter=status_filter)


@router.post("/admin/ads/upload-media", response_model=AdMediaUploadResponse, status_code=status.HTTP_201_CREATED)
async def admin_upload_ad_media(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    admin: dict[str, Any] = Depends(require_admin),
) -> AdMediaUploadResponse:
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await file.read(512 * 1024)
        if not chunk:
            break
        total += len(chunk)
        if total > MAX_AD_UPLOAD_BYTES:
            raise HTTPException(
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                detail=(
                    "File exceeds the 4 MB serverless direct upload limit. "
                    "Please compress the media or provide an authorized HTTPS media URL for larger videos."
                ),
            )
        chunks.append(chunk)
    raw_bytes = b"".join(chunks)
    return inspect_and_store_ad_media(
        db,
        raw_bytes=raw_bytes,
        filename=file.filename or "ad-media",
        declared_mime=file.content_type,
        admin_username=_admin_name(admin),
    )


@router.post("/admin/ads", response_model=AdvertisementAdminOut, status_code=status.HTTP_201_CREATED)
def admin_create_ad(
    payload: AdvertisementCreateRequest,
    db: Session = Depends(get_db),
    admin: dict[str, Any] = Depends(require_admin),
) -> AdvertisementAdminOut:
    return create_advertisement(db, payload, admin_username=_admin_name(admin))


@router.get("/admin/ads/settings", response_model=AdvertisementSettingsOut)
def admin_get_ad_settings(
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> AdvertisementSettingsOut:
    row = ensure_ad_settings(db)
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


@router.put("/admin/ads/settings", response_model=AdvertisementSettingsOut)
def admin_update_ad_settings(
    payload: AdvertisementSettingsUpdateRequest,
    db: Session = Depends(get_db),
    admin: dict[str, Any] = Depends(require_admin),
) -> AdvertisementSettingsOut:
    return update_ad_settings(db, payload, admin_username=_admin_name(admin))


@router.put("/admin/ads/{ad_id}", response_model=AdvertisementAdminOut)
@router.patch("/admin/ads/{ad_id}", response_model=AdvertisementAdminOut)
def admin_update_ad(
    ad_id: int,
    payload: AdvertisementUpdateRequest,
    db: Session = Depends(get_db),
    admin: dict[str, Any] = Depends(require_admin),
) -> AdvertisementAdminOut:
    return update_advertisement(db, ad_id, payload, admin_username=_admin_name(admin))


@router.post("/admin/ads/{ad_id}/status", response_model=AdvertisementAdminOut)
def admin_toggle_ad_status(
    ad_id: int,
    payload: AdvertisementStatusToggleRequest,
    db: Session = Depends(get_db),
    admin: dict[str, Any] = Depends(require_admin),
) -> AdvertisementAdminOut:
    return set_advertisement_status(
        db,
        ad_id,
        is_active=payload.is_active,
        admin_username=_admin_name(admin),
    )


@router.delete("/admin/ads/{ad_id}")
def admin_delete_ad(
    ad_id: int,
    db: Session = Depends(get_db),
    admin: dict[str, Any] = Depends(require_admin),
) -> dict[str, Any]:
    return delete_advertisement(db, ad_id, admin_username=_admin_name(admin))


# ── RANGE-SUPPORTED MEDIA SERVING FOR UPLOADED AD IMAGES & VIDEOS ──────────


@router.get("/ads/media/{blob_key}")
@router.head("/ads/media/{blob_key}")
def serve_ad_media_blob(
    blob_key: str,
    request: Request,
    range_header: str | None = Header(default=None, alias="Range"),
    db: Session = Depends(get_db),
) -> Response:
    blob = db.execute(
        select(AdvertisementMediaBlob).where(AdvertisementMediaBlob.blob_key == blob_key)
    ).scalar_one_or_none()
    if blob is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Advertisement media not found.")

    raw_bytes = bytes(blob.data or b"")
    total_len = len(raw_bytes)
    media_type = blob.content_type or "application/octet-stream"
    eff_range = range_header or request.headers.get("range")

    if request.method == "HEAD":
        return Response(
            status_code=status.HTTP_200_OK,
            media_type=media_type,
            headers={
                "Accept-Ranges": "bytes",
                "Content-Length": str(total_len),
                "Cache-Control": "public, max-age=300",
            },
        )

    if eff_range:
        m = re.match(r"bytes=(\d+)-(\d*)", eff_range.strip())
        if not m:
            raise HTTPException(status_code=status.HTTP_416_RANGE_NOT_SATISFIABLE, detail="Invalid Range header.")
        start = int(m.group(1))
        # Cap partial chunks at 2 MB so serverless streaming stays cleanly under response limits
        end = int(m.group(2)) if m.group(2) else min(total_len - 1, start + 2 * 1024 * 1024 - 1)
        if start >= total_len or end < start:
            raise HTTPException(
                status_code=status.HTTP_416_RANGE_NOT_SATISFIABLE,
                detail="Requested range not satisfiable.",
                headers={"Content-Range": f"bytes */{total_len}"},
            )
        end = min(end, total_len - 1)
        slice_bytes = raw_bytes[start : end + 1]
        return Response(
            content=slice_bytes,
            status_code=status.HTTP_206_PARTIAL_CONTENT,
            media_type=media_type,
            headers={
                "Content-Range": f"bytes {start}-{end}/{total_len}",
                "Accept-Ranges": "bytes",
                "Content-Length": str(len(slice_bytes)),
                "Cache-Control": "public, max-age=300",
            },
        )

    return Response(
        content=raw_bytes,
        media_type=media_type,
        headers={
            "Accept-Ranges": "bytes",
            "Content-Length": str(total_len),
            "Cache-Control": "public, max-age=300",
        },
    )


# ── STUDENT AD ELIGIBILITY, LIVE STATUS CHECK & AGGREGATE TRACKING ───────────


@router.get("/student/ads/eligible", response_model=StudentEligibleAdsResponse)
def student_get_eligible_ads(
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
) -> StudentEligibleAdsResponse:
    return get_student_eligible_ads(
        db,
        student_id=int(student["student_id"]),
        class_level=int(student["class_level"]),
    )


@router.get("/student/ads/{ad_id}/status", response_model=StudentAdActiveCheckResponse)
def student_check_ad_active(
    ad_id: int,
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
) -> StudentAdActiveCheckResponse:
    still_ok, global_on, ver = check_student_ad_still_eligible(
        db,
        ad_id=ad_id,
        student_id=int(student["student_id"]),
        class_level=int(student["class_level"]),
    )
    return StudentAdActiveCheckResponse(
        ad_id=ad_id,
        still_eligible=still_ok,
        global_enabled=global_on,
        config_version=ver,
    )


@router.post("/student/ads/track", response_model=StudentAdTrackResponse)
def student_track_ad_event(
    payload: StudentAdTrackRequest,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_student),
) -> StudentAdTrackResponse:
    recorded, duplicate = track_advertisement_event(
        db,
        ad_id=payload.ad_id,
        display_instance_id=payload.display_instance_id,
        event_type=payload.event_type,
    )
    return StudentAdTrackResponse(recorded=recorded, duplicate=duplicate)
