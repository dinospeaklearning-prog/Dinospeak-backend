"""End-to-end backend tests for Admin-Controlled Random Skippable Advertisement System."""

from datetime import datetime, timedelta, timezone
import io

from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import delete, select

from app.core.config import get_settings
from app.core.security import create_student_access_token
from app.db.session import SessionLocal
from app.main import app
from app.models.advertisements import (
    Advertisement,
    AdvertisementEventNonce,
    AdvertisementMediaBlob,
    AdvertisementSettings,
)
from app.models.student import Student
from app.services.advertisement_service import MAX_AD_UPLOAD_BYTES, invalidate_advertisement_cache

TEST_PHONES = ["9777111001", "9777111002"]
TEST_AD_PREFIX = "__pytest_ad_"


def _make_png_bytes(width: int = 120, height: int = 80, color: tuple[int, int, int] = (22, 163, 74)) -> bytes:
    img = Image.new("RGB", (width, height), color)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _make_jpeg_bytes(width: int = 100, height: int = 100, color: tuple[int, int, int] = (249, 115, 22)) -> bytes:
    img = Image.new("RGB", (width, height), color)
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue()


def _make_minimal_mp4_bytes() -> bytes:
    # Valid ftyp header + minimal padding (passes magic-byte MP4 check and Range test)
    return b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom" + (b"\x00" * 512)


def _cleanup(created_ad_ids: list[int], created_blob_ids: list[int], saved_settings: dict[str, object] | None) -> None:
    with SessionLocal() as db:
        if created_ad_ids:
            db.execute(delete(Advertisement).where(Advertisement.id.in_(created_ad_ids)))
        db.execute(delete(Advertisement).where(Advertisement.internal_name.like(f"{TEST_AD_PREFIX}%")))
        if created_blob_ids:
            db.execute(delete(AdvertisementMediaBlob).where(AdvertisementMediaBlob.id.in_(created_blob_ids)))
        db.execute(delete(AdvertisementMediaBlob).where(AdvertisementMediaBlob.filename.like(f"{TEST_AD_PREFIX}%")))
        db.execute(delete(AdvertisementEventNonce))
        db.execute(delete(Student).where(Student.phone_number.in_(TEST_PHONES)))
        if saved_settings is not None:
            cfg = db.get(AdvertisementSettings, 1)
            if cfg is not None:
                cfg.global_enabled = bool(saved_settings["global_enabled"])
                cfg.min_gap_seconds = int(saved_settings["min_gap_seconds"])  # type: ignore[arg-type]
                cfg.display_probability_percent = int(saved_settings["display_probability_percent"])  # type: ignore[arg-type]
                cfg.max_ads_per_session = int(saved_settings["max_ads_per_session"])  # type: ignore[arg-type]
                cfg.max_ads_per_day = int(saved_settings["max_ads_per_day"])  # type: ignore[arg-type]
                cfg.avoid_consecutive_repeat = bool(saved_settings["avoid_consecutive_repeat"])
        db.commit()
    invalidate_advertisement_cache()


def test_admin_advertisement_lifecycle_targeting_security_and_analytics() -> None:
    settings = get_settings()
    created_ad_ids: list[int] = []
    created_blob_ids: list[int] = []
    saved_settings: dict[str, object] | None = None

    with SessionLocal() as db:
        existing_cfg = db.get(AdvertisementSettings, 1)
        if existing_cfg is not None:
            saved_settings = {
                "global_enabled": existing_cfg.global_enabled,
                "min_gap_seconds": existing_cfg.min_gap_seconds,
                "display_probability_percent": existing_cfg.display_probability_percent,
                "max_ads_per_session": existing_cfg.max_ads_per_session,
                "max_ads_per_day": existing_cfg.max_ads_per_day,
                "avoid_consecutive_repeat": existing_cfg.avoid_consecutive_repeat,
            }
        db.execute(delete(Student).where(Student.phone_number.in_(TEST_PHONES)))
        db.commit()

    _cleanup([], [], None)

    try:
        with TestClient(app) as client:
            # 1. Create Class 8 and Class 5 test students
            with SessionLocal() as db:
                s8 = Student(full_name="Ad Stu Class8", email="ad.c8@dinospeak.test", phone_number=TEST_PHONES[0], class_level=8)
                s5 = Student(full_name="Ad Stu Class5", email="ad.c5@dinospeak.test", phone_number=TEST_PHONES[1], class_level=5)
                db.add_all([s8, s5])
                db.commit()
                db.refresh(s8)
                db.refresh(s5)
                t8, _ = create_student_access_token(student_id=s8.id, full_name=s8.full_name, class_level=8, settings=settings)
                t5, _ = create_student_access_token(student_id=s5.id, full_name=s5.full_name, class_level=5, settings=settings)

            hdr_s8 = {"Authorization": f"Bearer {t8}"}
            hdr_s5 = {"Authorization": f"Bearer {t5}"}

            # 2. Unauthorized access checks (unauthenticated & student token blocked from admin ads APIs)
            assert client.get("/api/v1/admin/ads").status_code == 401
            assert client.get("/api/v1/student/ads/eligible").status_code == 401
            assert client.get("/api/v1/admin/ads", headers=hdr_s8).status_code == 403
            assert client.post("/api/v1/admin/ads", headers=hdr_s8, json={}).status_code == 403
            assert client.put("/api/v1/admin/ads/settings", headers=hdr_s8, json={}).status_code == 403

            # 3. Admin login
            adm_login = client.post(
                "/api/v1/admin/login",
                json={"username": settings.ADMIN_USERNAME, "password": settings.ADMIN_PASSWORD},
            )
            assert adm_login.status_code == 200, adm_login.text
            hdr_adm = {"Authorization": f"Bearer {adm_login.json()['access_token']}"}

            # Ensure global ads enabled for tests
            set_on = client.put(
                "/api/v1/admin/ads/settings",
                headers=hdr_adm,
                json={
                    "global_enabled": True,
                    "min_gap_seconds": 180,
                    "display_probability_percent": 30,
                    "max_ads_per_session": 4,
                    "max_ads_per_day": 6,
                    "avoid_consecutive_repeat": True,
                },
            )
            assert set_on.status_code == 200

            # 4. Upload validation: invalid file type & oversize > 4 MB rejected cleanly
            bad_mime = client.post(
                "/api/v1/admin/ads/upload-media",
                headers=hdr_adm,
                files={"file": (f"{TEST_AD_PREFIX}bad.txt", b"hello not an image", "text/plain")},
            )
            assert bad_mime.status_code == 422

            oversize = client.post(
                "/api/v1/admin/ads/upload-media",
                headers=hdr_adm,
                files={"file": (f"{TEST_AD_PREFIX}big.png", b"\x89PNG\r\n\x1a\n" + b"0" * (MAX_AD_UPLOAD_BYTES + 10), "image/png")},
            )
            assert oversize.status_code == 413

            # 5. Upload PNG + JPEG + MP4 successfully
            up_png = client.post(
                "/api/v1/admin/ads/upload-media",
                headers=hdr_adm,
                files={"file": (f"{TEST_AD_PREFIX}banner.png", _make_png_bytes(240, 120), "image/png")},
            )
            assert up_png.status_code == 201, up_png.text
            png_blob_id = int(up_png.json()["media_blob_id"])
            created_blob_ids.append(png_blob_id)
            assert up_png.json()["media_type"] == "image"
            assert up_png.json()["width"] == 240
            assert up_png.json()["height"] == 120

            up_mp4 = client.post(
                "/api/v1/admin/ads/upload-media",
                headers=hdr_adm,
                files={"file": (f"{TEST_AD_PREFIX}promo.mp4", _make_minimal_mp4_bytes(), "video/mp4")},
            )
            assert up_mp4.status_code == 201, up_mp4.text
            mp4_blob_id = int(up_mp4.json()["media_blob_id"])
            created_blob_ids.append(mp4_blob_id)
            assert up_mp4.json()["media_type"] == "video"

            # Verify HTTP 206 Partial Content streaming works on video blob
            mp4_url = up_mp4.json()["media_url"]
            rng_res = client.get(mp4_url, headers={"Range": "bytes=0-15"})
            assert rng_res.status_code == 206
            assert rng_res.headers["accept-ranges"] == "bytes"
            assert len(rng_res.content) == 16

            # 6. Cannot create active ad without media, nor unsafe redirect link
            no_media = client.post(
                "/api/v1/admin/ads",
                headers=hdr_adm,
                json={"internal_name": f"{TEST_AD_PREFIX}broken", "media_source_type": "uploaded", "is_active": True},
            )
            assert no_media.status_code == 422

            bad_redir = client.post(
                "/api/v1/admin/ads",
                headers=hdr_adm,
                json={
                    "internal_name": f"{TEST_AD_PREFIX}xss",
                    "media_source_type": "uploaded",
                    "media_blob_id": png_blob_id,
                    "redirect_url": "javascript:alert(1)",
                    "is_active": True,
                },
            )
            assert bad_redir.status_code == 422

            # 7. Ad 1: Image WITHOUT redirect link (active, targets ALL students, empty internal_name -> auto ID)
            ad1_res = client.post(
                "/api/v1/admin/ads",
                headers=hdr_adm,
                json={
                    "internal_name": None,
                    "media_source_type": "uploaded",
                    "media_blob_id": png_blob_id,
                    "redirect_url": "",
                    "action_button_text": "Should Be Stripped",
                    "is_active": True,
                },
            )
            assert ad1_res.status_code == 201, ad1_res.text
            ad1 = ad1_res.json()
            created_ad_ids.append(int(ad1["id"]))
            assert ad1["internal_code"].startswith("AD-")
            assert ad1["has_redirect_link"] is False
            assert ad1["action_button_text"] is None
            assert ad1["computed_status"] == "active"

            # 8. Ad 2: MP4 WITH redirect link (targets Class 8 only, active)
            ad2_res = client.post(
                "/api/v1/admin/ads",
                headers=hdr_adm,
                json={
                    "internal_name": f"{TEST_AD_PREFIX}VideoPromo",
                    "media_source_type": "uploaded",
                    "media_blob_id": mp4_blob_id,
                    "redirect_url": "https://dinospeak.example.com/courses",
                    "action_button_text": "Explore Course",
                    "target_classes": [8],
                    "is_active": True,
                },
            )
            assert ad2_res.status_code == 201, ad2_res.text
            ad2 = ad2_res.json()
            created_ad_ids.append(int(ad2["id"]))
            assert ad2["has_redirect_link"] is True
            assert ad2["action_button_text"] == "Explore Course"

            # 9. Ad 3: Scheduled future ad (must NOT appear to students yet)
            future_start = (datetime.now(timezone.utc) + timedelta(days=2)).isoformat()
            ad3_res = client.post(
                "/api/v1/admin/ads",
                headers=hdr_adm,
                json={
                    "internal_name": f"{TEST_AD_PREFIX}Scheduled",
                    "media_source_type": "uploaded",
                    "media_blob_id": png_blob_id,
                    "starts_at": future_start,
                    "is_active": True,
                },
            )
            assert ad3_res.status_code == 201
            ad3 = ad3_res.json()
            created_ad_ids.append(int(ad3["id"]))
            assert ad3["computed_status"] == "scheduled"

            # 10. Ad 4: Expired ad (must NOT appear to students)
            past_end = (datetime.now(timezone.utc) - timedelta(hours=2)).isoformat()
            ad4_res = client.post(
                "/api/v1/admin/ads",
                headers=hdr_adm,
                json={
                    "internal_name": f"{TEST_AD_PREFIX}Expired",
                    "media_source_type": "uploaded",
                    "media_blob_id": png_blob_id,
                    "ends_at": past_end,
                    "is_active": True,
                },
            )
            assert ad4_res.status_code == 201
            ad4 = ad4_res.json()
            created_ad_ids.append(int(ad4["id"]))
            assert ad4["computed_status"] == "expired"

            # 11. Student eligibility: Class 8 sees ad1 & ad2 only; Class 5 sees ad1 only; internal_name NEVER exposed!
            elig8 = client.get("/api/v1/student/ads/eligible", headers=hdr_s8)
            assert elig8.status_code == 200
            ids8 = {a["id"] for a in elig8.json()["ads"]}
            assert int(ad1["id"]) in ids8 and int(ad2["id"]) in ids8
            assert int(ad3["id"]) not in ids8 and int(ad4["id"]) not in ids8
            for item in elig8.json()["ads"]:
                assert "internal_name" not in item
                assert "internal_code" not in item

            elig5 = client.get("/api/v1/student/ads/eligible", headers=hdr_s5)
            ids5 = {a["id"] for a in elig5.json()["ads"]}
            assert int(ad1["id"]) in ids5
            assert int(ad2["id"]) not in ids5

            # 12. Analytics tracking & dedup: impression once, duplicate skipped, click on no-link blocked, click on link counted
            inst = "inst-pytest-0001"
            t_imp1 = client.post(
                "/api/v1/student/ads/track",
                headers=hdr_s8,
                json={"ad_id": ad2["id"], "display_instance_id": inst, "event_type": "impression"},
            )
            assert t_imp1.status_code == 200 and t_imp1.json()["recorded"] is True

            t_imp_dup = client.post(
                "/api/v1/student/ads/track",
                headers=hdr_s8,
                json={"ad_id": ad2["id"], "display_instance_id": inst, "event_type": "impression"},
            )
            assert t_imp_dup.status_code == 200 and t_imp_dup.json()["duplicate"] is True

            # Ad1 has NO redirect link -> click rejected
            t_bad_click = client.post(
                "/api/v1/student/ads/track",
                headers=hdr_s8,
                json={"ad_id": ad1["id"], "display_instance_id": inst, "event_type": "click"},
            )
            assert t_bad_click.status_code == 422

            assert (
                client.post(
                    "/api/v1/student/ads/track",
                    headers=hdr_s8,
                    json={"ad_id": ad2["id"], "display_instance_id": inst, "event_type": "click"},
                ).json()["recorded"]
                is True
            )
            assert (
                client.post(
                    "/api/v1/student/ads/track",
                    headers=hdr_s8,
                    json={"ad_id": ad2["id"], "display_instance_id": inst, "event_type": "video_complete"},
                ).json()["recorded"]
                is True
            )
            assert (
                client.post(
                    "/api/v1/student/ads/track",
                    headers=hdr_s8,
                    json={"ad_id": ad2["id"], "display_instance_id": inst, "event_type": "skip"},
                ).json()["recorded"]
                is True
            )

            # 13. Edit ad1 without redeployment (add internal route + action button)
            ed1 = client.put(
                f"/api/v1/admin/ads/{ad1['id']}",
                headers=hdr_adm,
                json={
                    "redirect_url": "/games?tab=shop",
                    "action_button_text": "Visit Dino Shop",
                },
            )
            assert ed1.status_code == 200
            assert ed1.json()["redirect_url"] == "/games?tab=shop"
            assert ed1.json()["action_button_text"] == "Visit Dino Shop"

            # Verify live eligible payload updates immediately
            elig8_edited = client.get("/api/v1/student/ads/eligible", headers=hdr_s8).json()["ads"]
            ad1_stu = next(x for x in elig8_edited if x["id"] == ad1["id"])
            assert ad1_stu["redirect_url"] == "/games?tab=shop"
            assert ad1_stu["action_button_text"] == "Visit Dino Shop"

            # 14. Live Deactivation immediately blocks eligibility and status check returns still_eligible=False
            deact = client.post(
                f"/api/v1/admin/ads/{ad2['id']}/status",
                headers=hdr_adm,
                json={"is_active": False},
            )
            assert deact.status_code == 200
            assert deact.json()["computed_status"] == "inactive"
            st_chk = client.get(f"/api/v1/student/ads/{ad2['id']}/status", headers=hdr_s8)
            assert st_chk.status_code == 200 and st_chk.json()["still_eligible"] is False

            # 15. Global OFF switch disables all ads immediately
            set_off = client.put(
                "/api/v1/admin/ads/settings",
                headers=hdr_adm,
                json={
                    "global_enabled": False,
                    "min_gap_seconds": 300,
                    "display_probability_percent": 25,
                    "max_ads_per_session": 3,
                    "max_ads_per_day": 5,
                    "avoid_consecutive_repeat": True,
                },
            )
            assert set_off.status_code == 200
            elig_off = client.get("/api/v1/student/ads/eligible", headers=hdr_s8)
            assert elig_off.status_code == 200
            assert elig_off.json()["config"]["global_enabled"] is False
            assert elig_off.json()["ads"] == []

            # 16. Verify analytics numbers in Admin list before delete
            adm_list = client.get("/api/v1/admin/ads", headers=hdr_adm).json()
            ad2_row = next(x for x in adm_list["items"] if x["id"] == ad2["id"])
            assert ad2_row["impressions_count"] == 1
            assert ad2_row["clicks_count"] == 1
            assert ad2_row["skips_count"] == 1
            assert ad2_row["video_completions_count"] == 1
            assert ad2_row["ctr_percent"] == 100.0

            # 17. Shared media protection on delete:
            # Deleting ad1 (shares png_blob_id with ad3 & ad4) MUST keep png_blob_id intact,
            # while deleting ad2 (sole user of mp4_blob_id) MUST reclaim mp4_blob_id cleanly!
            assert client.delete(f"/api/v1/admin/ads/{ad1['id']}", headers=hdr_adm).status_code == 200
            assert client.delete(f"/api/v1/admin/ads/{ad2['id']}", headers=hdr_adm).status_code == 200

            with SessionLocal() as db:
                assert db.get(AdvertisementMediaBlob, png_blob_id) is not None
                assert db.get(AdvertisementMediaBlob, mp4_blob_id) is None
                created_blob_ids.remove(mp4_blob_id)
                ad2_db = db.get(Advertisement, ad2["id"])
                assert ad2_db is not None and ad2_db.is_deleted is True and ad2_db.impressions_count == 1
    finally:
        _cleanup(created_ad_ids, created_blob_ids, saved_settings)
