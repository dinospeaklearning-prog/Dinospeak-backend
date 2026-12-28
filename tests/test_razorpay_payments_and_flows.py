"""Regression verification confirming Razorpay checkout is safely disabled while historical ledger & legacy preservation work."""

from uuid import uuid4

from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.main import app
from app.models.courses import Course, CoursePaymentTransaction, CourseRegistration

client = TestClient(app)


def _register_student(tag: str) -> tuple[dict[str, str], int]:
    phone = f"7{abs(hash(tag)) % 10**9:09d}"
    r = client.post(
        "/api/v1/students/register",
        json={
            "full_name": f"Legacy Tester {tag}",
            "class_level": 6,
            "phone_number": phone,
            "email": f"legacy_{tag}@dinospeak.test",
            "password": "StudentPassword@123",
            "confirm_password": "StudentPassword@123",
            "location": "Madurai",
        },
    )
    assert r.status_code == 201, r.text
    d = r.json()
    return {"Authorization": f"Bearer {d['access_token']}"}, int(d["id"])


def _admin_headers() -> dict[str, str]:
    s = get_settings()
    r = client.post(
        "/api/v1/admin/login",
        json={"username": s.ADMIN_USERNAME, "password": s.ADMIN_PASSWORD},
    )
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_razorpay_safely_disabled_and_historical_records_preserved() -> None:
    tag = uuid4().hex[:8]
    admin_hdr = _admin_headers()
    stu_hdr, stu_id = _register_student(tag)

    courses = client.get("/api/v1/student/courses", headers=stu_hdr).json()
    vedic = next(c for c in courses if c["code"] == "vedic_maths")
    assert vedic["fee_amount"] >= 1

    # Seed historical manual_unpaid + historical Razorpay ledger transaction directly in DB
    with SessionLocal() as db:
        crs = db.get(Course, vedic["id"])
        assert crs is not None
        reg = CourseRegistration(
            student_id=stu_id,
            course_id=crs.id,
            status="waiting_batch",
            authorized_by_admin=False,
            payment_required=False,
            payment_verified=False,
            enrollment_mode="manual_unpaid",
            payment_status="deferred",
            fee_amount_snapshot=crs.fee_amount,
        )
        db.add(reg)
        db.flush()
        db.add(
            CoursePaymentTransaction(
                registration_id=reg.id,
                student_id=stu_id,
                course_id=crs.id,
                razorpay_order_id=f"order_hist_{tag}",
                razorpay_payment_id=f"pay_hist_{tag}",
                amount_paise=149900,
                currency="INR",
                payment_status="captured",
                verification_status="verified",
                refund_status="none",
            )
        )
        db.commit()

    # All active Razorpay endpoints return 410 Gone
    assert client.post("/api/v1/payments/razorpay/create-order", headers=stu_hdr).status_code == 410
    assert client.post("/api/v1/payments/razorpay/verify", headers=stu_hdr).status_code == 410
    assert client.post("/api/v1/payments/razorpay/mark-status", headers=stu_hdr).status_code == 410
    assert client.post("/api/v1/payments/razorpay/webhook").status_code == 410

    # Public & admin config confirm Razorpay disabled & UPI/Offline mode active
    cfg = client.get("/api/v1/payments/config").json()
    assert cfg["razorpay_disabled"] is True
    assert cfg["mode"] == "upi_offline_manual"

    # Historical ledger remains readable by Admin and preserves legacy manual_unpaid enrollment
    ledger = client.get("/api/v1/admin/payments/transactions", headers=admin_hdr).json()
    row = next(r for r in ledger if r["student_id"] == stu_id)
    assert row["razorpay_order_id"] == f"order_hist_{tag}"
    assert row["enrollment_mode"] == "manual_unpaid"
    assert row["payment_verified"] is False
    assert row["payment_status"] == "deferred"

    # Student / anonymous unauthorized checks
    assert client.get("/api/v1/admin/payments/transactions", headers=stu_hdr).status_code == 403
    assert client.get("/api/v1/admin/payments/transactions").status_code == 401
