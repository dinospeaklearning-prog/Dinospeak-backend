"""Regression tests for Dino Shop 3D/slot logic, Drawing auto-save & redraw, and Razorpay removal."""

from uuid import uuid4

from fastapi.testclient import TestClient

from app.db.session import SessionLocal
from app.main import app
from app.models import Student, StudentModuleRoundRecord

client = TestClient(app)


def _register_and_login_student() -> tuple[dict[str, str], int]:
    tag = uuid4().hex[:8]
    email = f"shopdraw_{tag}@dinospeak.test"
    phone = f"98765{abs(hash(tag)) % 100000:05d}"
    pw = "DinoShop@123"

    reg = client.post(
        "/api/v1/students/register",
        json={
            "full_name": f"Shop Kid {tag}",
            "email": email,
            "phone_number": phone,
            "class_level": 5,
            "password": pw,
            "confirm_password": pw,
        },
    )
    assert reg.status_code == 201, reg.text
    token = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    with SessionLocal() as db:
        st = db.query(Student).filter(Student.email == email).one()
        sid = st.id
    return headers, sid


def test_dino_shop_buy_slot_equip_unequip_and_persistence() -> None:
    headers, sid = _register_and_login_student()

    # Initial catalog has 19 seeded items and 0 coins
    cat0 = client.get("/api/v1/student/games/shop", headers=headers)
    assert cat0.status_code == 200, cat0.text
    data0 = cat0.json()
    assert data0["coins_balance"] == 0
    assert len(data0["items"]) >= 19

    # Insufficient coins must be blocked cleanly
    fail_buy = client.post(
        "/api/v1/student/games/shop/buy",
        headers=headers,
        json={"item_code": "JUNGLE_CAP"},
    )
    assert fail_buy.status_code == 400
    err_body = fail_buy.json()
    err_msg = err_body.get("detail") or err_body.get("error", {}).get("message", "")
    assert "need" in err_msg.lower(), err_body

    # Grant 400 Dino Coins via completed learning record
    with SessionLocal() as db:
        db.add(
            StudentModuleRoundRecord(
                student_id=sid,
                module_key="speaking",
                class_scope=5,
                round_number=1,
                status="completed",
                best_score_percent=100,
                latest_score_percent=100,
                attempts_count=1,
                stars_earned=3,
                xp_awarded=100,
                coins_awarded=400,
            )
        )
        db.commit()

    # Read synced coin balance after completing round (includes any unlocked starter badge coins)
    bal_before = client.get("/api/v1/student/games/shop", headers=headers).json()["coins_balance"]
    assert bal_before >= 400

    # Buy Explorer Cap (60 coins) -> auto-equips, deducts exact 60 coins
    buy_cap = client.post(
        "/api/v1/student/games/shop/buy",
        headers=headers,
        json={"item_code": "JUNGLE_CAP"},
    )
    assert buy_cap.status_code == 200, buy_cap.text
    bal_after_cap = buy_cap.json()["coins_balance"]
    assert bal_after_cap == bal_before - 60
    assert buy_cap.json()["item"]["owned"] is True
    assert buy_cap.json()["item"]["is_equipped"] is True

    # Re-buying owned item must NOT double-charge coins
    dup_cap = client.post(
        "/api/v1/student/games/shop/buy",
        headers=headers,
        json={"item_code": "JUNGLE_CAP"},
    )
    assert dup_cap.status_code == 200
    assert dup_cap.json()["coins_balance"] == bal_after_cap

    # Buy another head_top item (WIZARD_HAT = 85 coins) -> auto-replaces JUNGLE_CAP in head_top slot
    buy_wiz = client.post(
        "/api/v1/student/games/shop/buy",
        headers=headers,
        json={"item_code": "WIZARD_HAT"},
    )
    assert buy_wiz.status_code == 200, buy_wiz.text
    assert buy_wiz.json()["coins_balance"] == bal_after_cap - 85

    # Buy eyes + shoes items -> multi-slot stacking works cleanly together
    assert client.post("/api/v1/student/games/shop/buy", headers=headers, json={"item_code": "COOL_GLASSES"}).status_code == 200
    assert client.post("/api/v1/student/games/shop/buy", headers=headers, json={"item_code": "SNEAKERS_DINO"}).status_code == 200

    cat_multi = client.get("/api/v1/student/games/shop", headers=headers).json()
    assert set(cat_multi["equipped_codes"]) == {"WIZARD_HAT", "COOL_GLASSES", "SNEAKERS_DINO"}
    assert "JUNGLE_CAP" not in cat_multi["equipped_codes"]

    # Unequip COOL_GLASSES -> persists immediately across reload without losing ownership
    unequip = client.post(
        "/api/v1/student/games/shop/equip",
        headers=headers,
        json={"item_code": "COOL_GLASSES", "equip": False},
    )
    assert unequip.status_code == 200
    assert set(unequip.json()["equipped_codes"]) == {"WIZARD_HAT", "SNEAKERS_DINO"}
    glasses_row = next(i for i in unequip.json()["items"] if i["code"] == "COOL_GLASSES")
    assert glasses_row["owned"] is True
    assert glasses_row["is_equipped"] is False


def test_drawing_round_auto_save_next_and_redraw_safety() -> None:
    headers, _ = _register_and_login_student()

    catalog0 = client.get("/api/v1/student/fun-zone/drawing/catalog", headers=headers)
    assert catalog0.status_code == 200, catalog0.text
    templates = catalog0.json()["templates"]
    assert len(templates) >= 2
    r1_code = templates[0]["code"]
    r2_code = templates[1]["code"]

    # Blank / tiny canvas fails cleanly and unlocks nothing
    blank_res = client.post(
        f"/api/v1/student/fun-zone/drawing/rounds/{r1_code}/complete",
        headers=headers,
        json={
            "canvas_data": "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==",
            "thumbnail_url": "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==",
            "score": 8,
            "interior_coverage_pct": 2,
            "outside_spill_ratio": 0.0,
            "distinct_colors_count": 1,
            "colored_pixels_count": 12,
        },
    )
    assert blank_res.status_code == 200, blank_res.text
    assert blank_res.json()["accepted"] is False
    assert blank_res.json()["completed"] is False
    assert blank_res.json()["next_round_code"] is None
    assert blank_res.json()["artwork"] is None

    # Valid colouring auto-saves, grants XP+Coins once, and returns next round code
    first_png = "data:image/png;base64,FIRST_ROUND_ART_DATA_PAYLOAD_001"
    done_res = client.post(
        f"/api/v1/student/fun-zone/drawing/rounds/{r1_code}/complete",
        headers=headers,
        json={
            "canvas_data": first_png,
            "thumbnail_url": first_png,
            "score": 84,
            "interior_coverage_pct": 72,
            "outside_spill_ratio": 0.08,
            "distinct_colors_count": 4,
            "colored_pixels_count": 3200,
        },
    )
    assert done_res.status_code == 200, done_res.text
    done_data = done_res.json()
    assert done_data["accepted"] is True
    assert done_data["completed"] is True
    assert done_data["next_round_code"] == r2_code
    assert done_data["reward"]["xp_earned"] == 20
    assert done_data["reward"]["coins_earned"] == 10
    assert done_data["artwork"]["thumbnail_url"] == first_png

    # Failed redraw later must NOT delete saved artwork or completed status
    bad_redraw = client.post(
        f"/api/v1/student/fun-zone/drawing/rounds/{r1_code}/complete",
        headers=headers,
        json={
            "canvas_data": "data:image/png;base64,EMPTY_RETRY_PAYLOAD",
            "thumbnail_url": "data:image/png;base64,EMPTY_RETRY_PAYLOAD",
            "score": 15,
            "interior_coverage_pct": 5,
            "outside_spill_ratio": 0.1,
            "distinct_colors_count": 1,
            "colored_pixels_count": 40,
        },
    )
    assert bad_redraw.status_code == 200
    assert bad_redraw.json()["accepted"] is False
    assert bad_redraw.json()["completed"] is True
    assert bad_redraw.json()["best_score"] == 84

    catalog_mid = client.get("/api/v1/student/fun-zone/drawing/catalog", headers=headers).json()
    assert catalog_mid["artworks"][0]["thumbnail_url"] == first_png

    # Accepted redraw updates artwork & best score, awarding 0 duplicate XP/Coins
    second_png = "data:image/png;base64,SECOND_BETTER_ART_DATA_PAYLOAD_002"
    good_redraw = client.post(
        f"/api/v1/student/fun-zone/drawing/rounds/{r1_code}/complete",
        headers=headers,
        json={
            "canvas_data": second_png,
            "thumbnail_url": second_png,
            "score": 95,
            "interior_coverage_pct": 88,
            "outside_spill_ratio": 0.04,
            "distinct_colors_count": 5,
            "colored_pixels_count": 4800,
        },
    )
    assert good_redraw.status_code == 200
    gd = good_redraw.json()
    assert gd["accepted"] is True
    assert gd["best_score"] == 95
    assert gd["reward"]["xp_earned"] == 0
    assert gd["reward"]["coins_earned"] == 0
    assert gd["artwork"]["thumbnail_url"] == second_png


def test_razorpay_endpoints_removed_and_direct_payment_config_intact() -> None:
    cfg = client.get("/api/v1/payments/config")
    assert cfg.status_code == 200, cfg.text
    cfg_data = cfg.json()
    assert "razorpay_disabled" not in cfg_data
    assert "razorpay_key_id" not in cfg_data
    assert "upi_id" in cfg_data

    for path in (
        "/api/v1/payments/razorpay/create-order",
        "/api/v1/payments/razorpay/verify",
        "/api/v1/payments/razorpay/mark-status",
        "/api/v1/payments/razorpay/webhook",
    ):
        res = client.post(path, json={})
        assert res.status_code == 404, f"Expected 404 for removed Razorpay route {path}, got {res.status_code}"
