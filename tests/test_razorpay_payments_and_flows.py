"""Automated tests for Razorpay payment gateway readiness, fail-safe config, signature/webhook HMAC verification, idempotency, Admin ledger & migration policy."""

import hashlib
import hmac
import json
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.core.security import decode_verified_token
from app.main import app


def _make_admin_headers(client: TestClient) -> dict[str, str]:
    s = get_settings()
    res = client.post(
        "/api/v1/admin/login",
        json={"username": s.ADMIN_USERNAME, "password": s.ADMIN_PASSWORD},
    )
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def _register_student(client: TestClient, idx: int) -> tuple[int, dict[str, str]]:
    tag = uuid4().hex[:6]
    digits = str(abs(hash(f"{idx}_{tag}")) % 90_000_000 + 10_000_000)
    res = client.post(
        "/api/v1/students/register",
        json={
            "full_name": f"Pay Learner {idx}",
            "email": f"pay_stu_{idx}_{tag}@dinospeak.test",
            "phone_number": f"98{digits}",
            "class_level": 5,
            "location": "Chennai",
            "password": "StrongPassword@123",
            "confirm_password": "StrongPassword@123",
        },
    )
    assert res.status_code == 201, res.text
    data = res.json()
    claims = decode_verified_token(data["access_token"], get_settings())
    return int(claims["student_id"]), {"Authorization": f"Bearer {data['access_token']}"}


def test_razorpay_disabled_manual_flow_and_enabled_security():
    client = TestClient(app)
    # 1. Default PAYMENT_ENABLED=false mode: temporary direct Join Course + Admin ledger shows Unpaid/Manual
    cfg_res = client.get("/api/v1/payments/config")
    assert cfg_res.status_code == 200
    cfg = cfg_res.json()
    assert cfg["payment_enabled"] is False
    assert cfg["gateway_ready"] is False
    assert cfg["mode"] == "manual_temporary"
    assert cfg["razorpay_key_id"] is None

    admin_hdr = _make_admin_headers(client)
    stu1_id, stu1_hdr = _register_student(client, 101)
    stu2_id, stu2_hdr = _register_student(client, 102)

    courses = client.get("/api/v1/student/courses", headers=stu1_hdr).json()
    assert len(courses) >= 4
    vedic = next(c for c in courses if c["code"] == "vedic_maths")

    # Join under PAYMENT_ENABLED=false -> saves directly, payment_status=deferred (never Paid!)
    j_res = client.post(f"/api/v1/student/courses/{vedic['id']}/join", headers=stu1_hdr)
    assert j_res.status_code == 200, j_res.text
    assert j_res.json()["status"] == "waiting_batch"

    # Admin create-order blocked when PAYMENT_ENABLED=false
    co_disabled = client.post(
        "/api/v1/payments/razorpay/create-order",
        headers=stu1_hdr,
        json={"course_id": vedic["id"]},
    )
    assert co_disabled.status_code == 400

    # Admin Payment Ledger shows manual_unpaid + deferred + zero secrets exposed
    adm_cfg = client.get("/api/v1/admin/payments/config-status", headers=admin_hdr).json()
    assert adm_cfg["payment_enabled"] is False
    assert adm_cfg["manual_unpaid_enrollments_count"] >= 1
    assert adm_cfg["paid_verified_enrollments_count"] == 0

    ledger = client.get("/api/v1/admin/payments/transactions", headers=admin_hdr).json()
    row1 = next(r for r in ledger if r["student_id"] == stu1_id)
    assert row1["enrollment_mode"] == "manual_unpaid"
    assert row1["payment_status"] == "deferred"
    assert row1["payment_verified"] is False
    assert row1["batch_allocation_status"] == "waiting_batch"

    # Student / Admin unauthorized access check
    assert client.get("/api/v1/admin/payments/transactions", headers=stu1_hdr).status_code == 403
    assert client.get("/api/v1/admin/payments/transactions").status_code == 401

    # 2. Simulate PAYMENT_ENABLED=true WITHOUT credentials -> must fail safely (503)
    base_settings = get_settings()
    missing_creds_settings = Settings(
        DATABASE_URL=base_settings.DATABASE_URL,
        ADMIN_USERNAME=base_settings.ADMIN_USERNAME,
        ADMIN_PASSWORD=base_settings.ADMIN_PASSWORD,
        AUTH_SECRET_KEY=base_settings.AUTH_SECRET_KEY,
        PAYMENT_ENABLED=True,
        RAZORPAY_KEY_ID="",
        RAZORPAY_KEY_SECRET="",
        RAZORPAY_WEBHOOK_SECRET="",
    )
    app.dependency_overrides[get_settings] = lambda: missing_creds_settings
    try:
        safe_fail = client.post(
            "/api/v1/payments/razorpay/create-order",
            headers=stu2_hdr,
            json={"course_id": vedic["id"]},
        )
        assert safe_fail.status_code == 503
        # Direct unpaid Join bypass is blocked with 402!
        bypass_join = client.post(f"/api/v1/student/courses/{vedic['id']}/join", headers=stu2_hdr)
        assert bypass_join.status_code == 402
    finally:
        app.dependency_overrides.clear()

    # 3. Simulate PAYMENT_ENABLED=true WITH configured Test credentials (mocking Razorpay HTTP API)
    active_settings = Settings(
        DATABASE_URL=base_settings.DATABASE_URL,
        ADMIN_USERNAME=base_settings.ADMIN_USERNAME,
        ADMIN_PASSWORD=base_settings.ADMIN_PASSWORD,
        AUTH_SECRET_KEY=base_settings.AUTH_SECRET_KEY,
        PAYMENT_ENABLED=True,
        RAZORPAY_KEY_ID="rzp_test_dino_key",
        RAZORPAY_KEY_SECRET="rzp_test_secret_12345",
        RAZORPAY_WEBHOOK_SECRET="rzp_webhook_secret_98765",
    )
    app.dependency_overrides[get_settings] = lambda: active_settings
    run_tag = uuid4().hex[:6]
    test_order_id = f"order_DinoTest_{run_tag}"
    test_pay_id = f"pay_DinoTest_{run_tag}"
    test_evt_id = f"evt_dino_ref_{run_tag}"
    try:
        # Student 2 creates order (amount comes strictly from DB course fee in paise)
        with patch(
            "app.api.v1.payments.create_razorpay_order_remote",
            return_value={
                "id": test_order_id,
                "amount": int(vedic["fee_amount"]) * 100,
                "currency": "INR",
                "status": "created",
            },
        ) as mock_ord:
            ord_res = client.post(
                "/api/v1/payments/razorpay/create-order",
                headers=stu2_hdr,
                json={"course_id": vedic["id"]},
            )
            assert ord_res.status_code == 200, ord_res.text
            ord_data = ord_res.json()
            assert ord_data["order_id"] == test_order_id
            assert ord_data["amount_paise"] == int(vedic["fee_amount"]) * 100
            assert ord_data["key_id"] == "rzp_test_dino_key"
            assert mock_ord.called

        # Bad signature must fail with 400 and NEVER mark Paid
        bad_ver = client.post(
            "/api/v1/payments/razorpay/verify",
            headers=stu2_hdr,
            json={
                "course_id": vedic["id"],
                "razorpay_order_id": test_order_id,
                "razorpay_payment_id": test_pay_id,
                "razorpay_signature": "bad_tampered_signature_0000",
            },
        )
        assert bad_ver.status_code == 400

        # Authorized-only (not yet captured) payment must NOT mark Paid
        valid_sig = hmac.new(
            b"rzp_test_secret_12345",
            f"{test_order_id}|{test_pay_id}".encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        with patch(
            "app.api.v1.payments.fetch_razorpay_payment_remote",
            return_value={
                "id": test_pay_id,
                "order_id": test_order_id,
                "status": "authorized",
                "amount": int(vedic["fee_amount"]) * 100,
                "currency": "INR",
                "method": "upi",
            },
        ):
            auth_only = client.post(
                "/api/v1/payments/razorpay/verify",
                headers=stu2_hdr,
                json={
                    "course_id": vedic["id"],
                    "razorpay_order_id": test_order_id,
                    "razorpay_payment_id": test_pay_id,
                    "razorpay_signature": valid_sig,
                },
            )
            assert auth_only.status_code == 400

        # Authoritative 'captured' + valid HMAC signature -> verified + waiting_batch (still never auto-assigns batch!)
        with patch(
            "app.api.v1.payments.fetch_razorpay_payment_remote",
            return_value={
                "id": test_pay_id,
                "order_id": test_order_id,
                "status": "captured",
                "amount": int(vedic["fee_amount"]) * 100,
                "currency": "INR",
                "method": "upi",
            },
        ):
            ok_ver = client.post(
                "/api/v1/payments/razorpay/verify",
                headers=stu2_hdr,
                json={
                    "course_id": vedic["id"],
                    "razorpay_order_id": test_order_id,
                    "razorpay_payment_id": test_pay_id,
                    "razorpay_signature": valid_sig,
                },
            )
            assert ok_ver.status_code == 200, ok_ver.text
            assert ok_ver.json()["verified"] is True
            assert ok_ver.json()["payment_status"] == "paid"
            assert ok_ver.json()["enrollment_status"] == "waiting_batch"

            # Idempotent replay call returns verified without duplicating or failing
            replay_ver = client.post(
                "/api/v1/payments/razorpay/verify",
                headers=stu2_hdr,
                json={
                    "course_id": vedic["id"],
                    "razorpay_order_id": test_order_id,
                    "razorpay_payment_id": test_pay_id,
                    "razorpay_signature": valid_sig,
                },
            )
            assert replay_ver.status_code == 200
            assert replay_ver.json()["idempotent"] is True

        # Admin migration policy preserves existing manual_unpaid Student 1 as deferred (NEVER marks Paid!)
        pol_res = client.post(
            "/api/v1/admin/payments/migration-policy",
            headers=admin_hdr,
            json={"policy": "keep_manual_unpaid_authorized", "registration_ids": []},
        )
        assert pol_res.status_code == 200

        # Webhook verification: reject tampered signature, accept valid signed refund.processed + idempotency
        wh_body = json.dumps(
            {
                "event": "refund.processed",
                "payload": {
                    "refund": {"entity": {"id": f"rfnd_Dino_{run_tag}", "payment_id": test_pay_id}}
                },
            }
        ).encode("utf-8")
        assert (
            client.post(
                "/api/v1/payments/razorpay/webhook",
                content=wh_body,
                headers={"X-Razorpay-Signature": "wrong_sig", "Content-Type": "application/json"},
            ).status_code
            == 401
        )
        wh_sig = hmac.new(b"rzp_webhook_secret_98765", wh_body, hashlib.sha256).hexdigest()
        wh_ok = client.post(
            "/api/v1/payments/razorpay/webhook",
            content=wh_body,
            headers={
                "X-Razorpay-Signature": wh_sig,
                "X-Razorpay-Event-Id": test_evt_id,
                "Content-Type": "application/json",
            },
        )
        assert wh_ok.status_code == 200, wh_ok.text
        assert wh_ok.json()["ok"] is True

        # Duplicate webhook event ID must be safely idempotent
        wh_dup = client.post(
            "/api/v1/payments/razorpay/webhook",
            content=wh_body,
            headers={
                "X-Razorpay-Signature": wh_sig,
                "X-Razorpay-Event-Id": test_evt_id,
                "Content-Type": "application/json",
            },
        )
        assert wh_dup.status_code == 200
        assert wh_dup.json()["idempotent"] is True

        # Confirm Student 1 remained unpaid/deferred and Student 2 reflects refunded cleanly in Admin ledger
        ledger2 = client.get("/api/v1/admin/payments/transactions", headers=admin_hdr).json()
        l1 = next(r for r in ledger2 if r["student_id"] == stu1_id)
        l2 = next(r for r in ledger2 if r["student_id"] == stu2_id)
        assert l1["payment_status"] == "deferred"
        assert l1["payment_verified"] is False
        assert l2["payment_status"] == "refunded"
        assert l2["refund_status"] == "processed"
    finally:
        app.dependency_overrides.clear()
