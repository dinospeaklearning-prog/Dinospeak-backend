"""End-to-end tests for DinoSpeak Direct UPI QR, Offline Payments, Coupons, Verification, Receipts & Reports."""

from datetime import datetime, timedelta, timezone
from io import BytesIO
from uuid import uuid4

from fastapi.testclient import TestClient
from openpyxl import load_workbook
from PIL import Image
from sqlalchemy import select

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.main import app
from app.models.courses import Course, CourseRegistration
from app.models.payments import CoursePaymentSubmission, DiscountCoupon

client = TestClient(app)


def _make_png_bytes(color: tuple[int, int, int] = (22, 163, 74)) -> bytes:
    img = Image.new("RGB", (120, 120), color=color)
    buf = BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _register_student(tag: str, cls: int = 5) -> tuple[dict[str, str], int]:
    phone = f"9{abs(hash(tag)) % 10**9:09d}"
    r = client.post(
        "/api/v1/students/register",
        json={
            "full_name": f"Pay Tester {tag}",
            "class_level": cls,
            "phone_number": phone,
            "email": f"pay_{tag}@dinospeak.test",
            "password": "StudentPassword@123",
            "confirm_password": "StudentPassword@123",
            "location": "Chennai",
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


def _teacher_headers(admin_hdr: dict[str, str], tag: str) -> tuple[dict[str, str], int]:
    r = client.post(
        "/api/v1/admin/teachers",
        headers=admin_hdr,
        json={
            "full_name": f"Pay Teacher {tag}",
            "email": f"tpay_{tag}@dinospeak.test",
            "username": f"tpay_{tag}",
            "phone_number": f"8{abs(hash(tag)) % 10**9:09d}",
            "password": "TeacherPass@123",
            "confirm_password": "TeacherPass@123",
            "is_active": True,
        },
    )
    assert r.status_code == 201, r.text
    lr = client.post(
        "/api/v1/teacher/login",
        json={"identifier": f"tpay_{tag}", "password": "TeacherPass@123"},
    )
    assert lr.status_code == 200, lr.text
    tid = int(lr.json()["teacher"]["id"])
    return {"Authorization": f"Bearer {lr.json()['access_token']}"}, tid


def test_complete_upi_offline_coupon_verification_and_reports_flow() -> None:
    tag = uuid4().hex[:8]
    admin_hdr = _admin_headers()
    stu1_hdr, stu1_id = _register_student(f"s1_{tag}", cls=5)
    stu2_hdr, stu2_id = _register_student(f"s2_{tag}", cls=6)
    tea_hdr, tea_id = _teacher_headers(admin_hdr, tag)

    # 1. Verify initial ₹1 fee on all 4 starter courses & no active legacy gateway routes
    courses = client.get("/api/v1/student/courses", headers=stu1_hdr).json()
    by_code = {c["code"]: c for c in courses}
    for code in ("vedic_maths", "abacus", "phonics", "chess"):
        assert code in by_code
        assert by_code[code]["fee_amount"] == 1

    assert client.post("/api/v1/payments/razorpay/create-order").status_code == 404
    assert client.post("/api/v1/payments/razorpay/verify").status_code == 404
    assert client.post("/api/v1/payments/razorpay/webhook").status_code == 404

    # Direct unpaid /join blocked for paid ₹1 course
    vedic = by_code["vedic_maths"]
    abacus = by_code["abacus"]
    phonics = by_code["phonics"]
    assert client.post(f"/api/v1/student/courses/{vedic['id']}/join", headers=stu1_hdr).status_code == 402

    # 2. Initial unconfigured UPI state fails safely without blocking offline
    cfg_init = client.get("/api/v1/payments/config").json()
    assert cfg_init["mode"] == "upi_offline_manual"
    assert cfg_init["online_upi_ready"] is False

    # Upload proof first as student1
    png_bytes = _make_png_bytes()
    up1 = client.post(
        "/api/v1/student/payments/upload-proof",
        headers=stu1_hdr,
        files={"file": ("upi_proof.png", png_bytes, "image/png")},
    )
    assert up1.status_code == 200, up1.text
    proof1_id = up1.json()["blob_id"]

    # Attempt online submit before UPI configured -> 503 unavailable
    unavail = client.post(
        "/api/v1/student/payments/submit-online",
        headers=stu1_hdr,
        json={
            "course_id": vedic["id"],
            "payment_method": "upi_qr",
            "upi_transaction_id": f"UTRINIT{tag}",
            "payment_date": "2026-12-28",
            "reported_paid_inr": 1,
            "proof_blob_id": proof1_id,
        },
    )
    assert unavail.status_code == 503

    # 3. Admin configures UPI ID, uploads QR image, and edits Phonics fee to ₹499
    bad_upi = client.put(
        "/api/v1/admin/payments/settings",
        headers=admin_hdr,
        json={
            "institution_name": "DinoSpeak Academy",
            "account_holder_name": "DinoSpeak Trust",
            "upi_id": "not-a-valid-upi",
            "online_upi_enabled": True,
            "offline_payment_enabled": True,
        },
    )
    assert bad_upi.status_code == 400

    upd_set = client.put(
        "/api/v1/admin/payments/settings",
        headers=admin_hdr,
        json={
            "institution_name": "DinoSpeak Academy",
            "account_holder_name": "DinoSpeak Trust",
            "upi_id": "dinospeak@okicici",
            "online_upi_enabled": True,
            "offline_payment_enabled": True,
            "payment_instructions": "Pay using QR and upload UTR.",
            "receipt_footer_note": "Verified DinoSpeak Official Receipt.",
            "course_fees": [{"course_id": phonics["id"], "fee_amount": 499}],
        },
    )
    assert upd_set.status_code == 200, upd_set.text
    assert upd_set.json()["online_upi_ready"] is True

    qr_up = client.post(
        "/api/v1/admin/payments/settings/qr-image",
        headers=admin_hdr,
        files={"file": ("academy_qr.png", _make_png_bytes((4, 120, 87)), "image/png")},
    )
    assert qr_up.status_code == 200, qr_up.text
    qr_url = qr_up.json()["qr_image_url"]
    assert qr_url and client.get(qr_url).status_code == 200

    # Quote shows ₹499 on Phonics + dynamic QR SVG + ₹1 on Vedic Maths
    q_ph = client.get(f"/api/v1/student/payments/quote/{phonics['id']}", headers=stu1_hdr).json()
    assert q_ph["original_fee_inr"] == 499
    assert q_ph["final_payable_inr"] == 499
    assert q_ph["dynamic_qr_svg_data_uri"].startswith("data:image/svg+xml;base64,")
    assert "am=499" in q_ph["dynamic_upi_uri"]

    # 4. Online UPI submission validation (tamper amount rejected, duplicate UTR rejected, idempotency honored)
    tamper = client.post(
        "/api/v1/student/payments/submit-online",
        headers=stu1_hdr,
        json={
            "course_id": phonics["id"],
            "payment_method": "upi_qr",
            "upi_transaction_id": f"UTRPH1{tag}",
            "payment_date": "2026-12-28",
            "reported_paid_inr": 1,  # tampered vs ₹499
            "proof_blob_id": proof1_id,
        },
    )
    assert tamper.status_code == 400

    idem_key = f"idem_{tag}_1"
    sub1 = client.post(
        "/api/v1/student/payments/submit-online",
        headers=stu1_hdr,
        json={
            "course_id": phonics["id"],
            "payment_method": "upi_qr",
            "upi_transaction_id": f"UTRPH1{tag}",
            "payment_date": "2026-12-28",
            "reported_paid_inr": 499,
            "proof_blob_id": proof1_id,
            "idempotency_key": idem_key,
        },
    )
    assert sub1.status_code == 200, sub1.text
    sub1_id = sub1.json()["id"]
    assert sub1.json()["verification_status"] == "pending_verification"

    # Idempotency retry returns identical submission
    sub1_retry = client.post(
        "/api/v1/student/payments/submit-online",
        headers=stu1_hdr,
        json={
            "course_id": phonics["id"],
            "payment_method": "upi_qr",
            "upi_transaction_id": f"UTRPH1{tag}",
            "payment_date": "2026-12-28",
            "reported_paid_inr": 499,
            "proof_blob_id": proof1_id,
            "idempotency_key": idem_key,
        },
    )
    assert sub1_retry.status_code == 200
    assert sub1_retry.json()["id"] == sub1_id

    # Same UTR by another student -> 409 conflict
    up2 = client.post(
        "/api/v1/student/payments/upload-proof",
        headers=stu2_hdr,
        files={"file": ("upi_proof2.png", png_bytes, "image/png")},
    ).json()["blob_id"]
    dup_utr = client.post(
        "/api/v1/student/payments/submit-online",
        headers=stu2_hdr,
        json={
            "course_id": phonics["id"],
            "payment_method": "upi_qr",
            "upi_transaction_id": f"  utrph1{tag.upper()} ",
            "payment_date": "2026-12-28",
            "reported_paid_inr": 499,
            "proof_blob_id": up2,
        },
    )
    assert dup_utr.status_code == 409

    # Proof authorization: stu2 & teacher get 403, stu1 & admin get 200
    assert client.get(f"/api/v1/payments/proof/{sub1_id}", headers=stu2_hdr).status_code == 403
    assert client.get(f"/api/v1/payments/proof/{sub1_id}", headers=tea_hdr).status_code == 403
    assert client.get(f"/api/v1/payments/proof/{sub1_id}", headers=stu1_hdr).status_code == 200
    assert client.get(f"/api/v1/payments/proof/{sub1_id}", headers=admin_hdr).status_code == 200

    # Admin financial pages blocked for student and teacher
    assert client.get("/api/v1/admin/payments/dashboard", headers=stu1_hdr).status_code == 403
    assert client.get("/api/v1/admin/payments/dashboard", headers=tea_hdr).status_code == 403

    # Pending submission cannot be assigned to batch yet
    b_unpaid = client.post(
        "/api/v1/admin/courses/batches",
        headers=admin_hdr,
        json={
            "course_id": phonics["id"],
            "batch_code": f"PH-BLOCK-{tag}".upper(),
            "batch_name": "Phonics Batch Block",
            "teacher_id": tea_id,
            "capacity": 20,
            "start_date": "2026-12-28",
            "end_date": "2027-02-28",
            "class_days": "Mon, Wed",
            "class_timing": "05:00 PM IST",
            "student_ids": [stu1_id],
        },
    )
    assert b_unpaid.status_code == 402

    # Admin verification requires all 3 checklist items
    chk_fail = client.post(
        f"/api/v1/admin/payments/submissions/{sub1_id}/verify",
        headers=admin_hdr,
        json={
            "verified_received_inr": 499,
            "checklist": {"amount_verified": True, "reference_verified": False, "method_verified": True},
        },
    )
    assert chk_fail.status_code == 400

    # Approve cleanly -> generates receipt & PDF
    ver1 = client.post(
        f"/api/v1/admin/payments/submissions/{sub1_id}/verify",
        headers=admin_hdr,
        json={
            "verified_received_inr": 499,
            "checklist": {"amount_verified": True, "reference_verified": True, "method_verified": True},
            "admin_remarks": "Matched bank statement",
        },
    )
    assert ver1.status_code == 200, ver1.text
    rcpt_no = ver1.json()["receipt_number"]
    assert rcpt_no and rcpt_no.startswith("RCPT-")
    assert client.get(f"/api/v1/payments/receipt/{rcpt_no}", headers=stu2_hdr).status_code == 403
    pdf_rcpt = client.get(f"/api/v1/payments/receipt/{rcpt_no}/pdf", headers=stu1_hdr)
    assert pdf_rcpt.status_code == 200
    assert pdf_rcpt.content[:4] == b"%PDF"

    # Now student 1 can be assigned to Phonics batch cleanly
    b_ok = client.post(
        "/api/v1/admin/courses/batches",
        headers=admin_hdr,
        json={
            "course_id": phonics["id"],
            "batch_code": f"PH-A-{tag}".upper(),
            "batch_name": "Phonics Alpha",
            "teacher_id": tea_id,
            "capacity": 20,
            "start_date": "2026-12-28",
            "end_date": "2027-02-28",
            "class_days": "Mon, Wed",
            "class_timing": "05:00 PM IST",
            "student_ids": [stu1_id],
        },
    )
    assert b_ok.status_code == 201, b_ok.text
    st_after = client.get(f"/api/v1/student/payments/status/{phonics['id']}", headers=stu1_hdr).json()
    assert st_after["enrollment_stage"] == "enrolled"
    assert st_after["can_join_live"] is True

    # 5. Discount coupons: ₹0 100% coupon + percentage coupon + rejection release
    c_zero = client.post(
        "/api/v1/admin/payments/coupons",
        headers=admin_hdr,
        json={
            "code": f"FREE100{tag}",
            "description": "100% Scholarship Coupon",
            "discount_type": "percentage",
            "discount_value": 100,
            "applicable_course_ids": [vedic["id"]],
            "max_total_uses": 1,
            "max_uses_per_student": 1,
            "is_active": True,
        },
    )
    assert c_zero.status_code == 201, c_zero.text
    free_code = c_zero.json()["code"]

    # Wrong course rejected cleanly
    val_wrong = client.post(
        "/api/v1/student/payments/validate-coupon",
        headers=stu2_hdr,
        json={"course_id": abacus["id"], "coupon_code": free_code},
    ).json()
    assert val_wrong["valid"] is False

    # Correct course validates to ₹0 payable
    val_ok = client.post(
        "/api/v1/student/payments/validate-coupon",
        headers=stu2_hdr,
        json={"course_id": vedic["id"], "coupon_code": free_code},
    ).json()
    assert val_ok["valid"] is True
    assert val_ok["final_payable_inr"] == 0
    assert val_ok["is_zero_fee"] is True

    # Submit ₹0 flow (no UTR/proof required) -> reserves max_total_uses=1 -> other student rejected -> Admin rejects -> slot released!
    z_sub = client.post(
        "/api/v1/student/payments/submit-zero-fee",
        headers=stu2_hdr,
        json={"course_id": vedic["id"], "coupon_code": free_code, "student_remarks": "Scholarship"},
    )
    assert z_sub.status_code == 200, z_sub.text
    z_id = z_sub.json()["id"]
    assert z_sub.json()["payment_channel"] == "zero_fee_coupon"

    val_exhaust = client.post(
        "/api/v1/student/payments/validate-coupon",
        headers=stu1_hdr,
        json={"course_id": vedic["id"], "coupon_code": free_code},
    ).json()
    assert val_exhaust["valid"] is False

    rej = client.post(
        f"/api/v1/admin/payments/submissions/{z_id}/reject",
        headers=admin_hdr,
        json={"rejection_reason": "Scholarship letter missing"},
    )
    assert rej.status_code == 200, rej.text
    assert rej.json()["verification_status"] == "rejected"

    # Released slot is available again and stu2 can resubmit Offline Cash (no UTR needed!)
    val_back = client.post(
        "/api/v1/student/payments/validate-coupon",
        headers=stu1_hdr,
        json={"course_id": vedic["id"], "coupon_code": free_code},
    ).json()
    assert val_back["valid"] is True

    off_cash = client.post(
        "/api/v1/student/payments/submit-offline",
        headers=stu2_hdr,
        json={
            "course_id": vedic["id"],
            "payment_method": "cash",
            "payment_date": "2026-12-28",
            "paid_to_staff": "Office Counter",
            "reported_paid_inr": 1,
            "student_remarks": "Paid ₹1 coin at counter",
        },
    )
    assert off_cash.status_code == 200, off_cash.text
    off_id = off_cash.json()["id"]
    assert client.post(
        f"/api/v1/admin/payments/submissions/{off_id}/verify",
        headers=admin_hdr,
        json={
            "verified_received_inr": 1,
            "checklist": {"amount_verified": True, "reference_verified": True, "method_verified": True},
        },
    ).status_code == 200

    # Admin records offline payment directly + verifies immediately for stu1 Abacus
    adm_off = client.post(
        "/api/v1/admin/payments/offline-record",
        headers=admin_hdr,
        json={
            "student_id": stu1_id,
            "course_id": abacus["id"],
            "payment_method": "cash",
            "payment_date": "2026-12-28",
            "paid_to_staff": "Principal",
            "offline_receipt_number": f"MAN-{tag}",
            "reported_paid_inr": 1,
            "verify_immediately": True,
        },
    )
    assert adm_off.status_code == 200, adm_off.text
    assert adm_off.json()["verification_status"] == "verified"

    # 6. Dashboard totals + Excel + PDF exports
    dash = client.get("/api/v1/admin/payments/dashboard", headers=admin_hdr).json()
    assert dash["verified_count"] >= 3
    assert dash["online_verified_inr"] >= 499
    assert dash["offline_verified_inr"] >= 2
    assert dash["rejected_count"] >= 1

    xls_res = client.get("/api/v1/admin/payments/reports/export.xlsx", headers=admin_hdr)
    assert xls_res.status_code == 200
    wb = load_workbook(BytesIO(xls_res.content))
    assert "Summary" in wb.sheetnames and "Payment Records" in wb.sheetnames

    pdf_res = client.get("/api/v1/admin/payments/reports/export.pdf", headers=admin_hdr)
    assert pdf_res.status_code == 200
    assert pdf_res.content[:4] == b"%PDF"

    # 7. Cleanup test QR image setting cleanly so production DB stays pristine if needed
    assert client.delete("/api/v1/admin/payments/settings/qr-image", headers=admin_hdr).status_code == 200
    assert client.get("/api/v1/admin/payments/audit-logs", headers=admin_hdr).status_code == 200
