"""Razorpay Checkout Order Creation, Payment Signature Verification, Webhook & Admin Payment Management APIs."""

import json
from typing import Any
from uuid import uuid4

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import require_admin, require_student
from app.db.session import get_db
from app.models.courses import (
    Course,
    CourseBatch,
    CoursePaymentTransaction,
    CourseRegistration,
)
from app.models.student import Student
from app.schemas.payments import (
    AdminManualMigrationPolicyRequest,
    AdminPaymentConfigStatusOut,
    AdminPaymentLedgerRowOut,
    AdminRefundUpdateRequest,
    PaymentGatewayPublicConfigOut,
    RazorpayCreateOrderRequest,
    RazorpayCreateOrderResponse,
    RazorpayMarkStatusRequest,
    RazorpayVerifyPaymentRequest,
    RazorpayVerifyPaymentResponse,
)
from app.services.razorpay_service import (
    create_razorpay_order_remote,
    fetch_razorpay_payment_remote,
    utc_now,
    validate_razorpay_ready,
    verify_checkout_hmac_signature,
    verify_webhook_hmac_signature,
)

router = APIRouter(tags=["payments-razorpay"])


def _student_code(student_id: int) -> str:
    return f"STD{student_id:04d}"


# ── PUBLIC / STUDENT GATEWAY CONFIG ─────────────────────────────────────────


@router.get("/payments/config", response_model=PaymentGatewayPublicConfigOut)
def get_payment_gateway_config(
    settings: Settings = Depends(get_settings),
) -> PaymentGatewayPublicConfigOut:
    """Return non-secret payment availability state so frontend chooses Manual vs Razorpay Checkout safely."""
    ready, msg = validate_razorpay_ready(settings)
    return PaymentGatewayPublicConfigOut(
        payment_enabled=bool(settings.PAYMENT_ENABLED),
        gateway_ready=ready,
        mode="razorpay_checkout" if (settings.PAYMENT_ENABLED and ready) else "manual_temporary",
        razorpay_key_id=settings.RAZORPAY_KEY_ID.strip() if (settings.PAYMENT_ENABLED and ready) else None,
        currency=(settings.RAZORPAY_CURRENCY or "INR").upper(),
        message=msg,
    )


# ── STUDENT RAZORPAY CHECKOUT WORKFLOW ──────────────────────────────────────


@router.post("/payments/razorpay/create-order", response_model=RazorpayCreateOrderResponse)
def student_create_razorpay_order(
    payload: RazorpayCreateOrderRequest,
    db: Session = Depends(get_db),
    student_claims: dict[str, Any] = Depends(require_student),
    settings: Settings = Depends(get_settings),
) -> RazorpayCreateOrderResponse:
    if not settings.PAYMENT_ENABLED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Online payment is disabled (PAYMENT_ENABLED=false). Use Join Course directly during temporary manual mode.",
        )
    ready, msg = validate_razorpay_ready(settings)
    if not ready:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=msg)

    sid = int(student_claims["student_id"])
    student = db.get(Student, sid)
    course = db.get(Course, payload.course_id)
    if student is None:
        raise HTTPException(status_code=404, detail="Student account not found.")
    if course is None or not course.is_active:
        raise HTTPException(status_code=404, detail="Course not found or inactive.")
    if int(course.fee_amount or 0) <= 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Course fee must be configured (> ₹0) by Admin before online Razorpay checkout.",
        )

    reg = db.execute(
        select(CourseRegistration).where(
            CourseRegistration.student_id == sid,
            CourseRegistration.course_id == course.id,
        )
    ).scalar_one_or_none()

    if reg is not None and (
        reg.payment_verified
        or reg.payment_status == "paid"
        or reg.status == "enrolled"
        or (reg.status == "waiting_batch" and reg.enrollment_mode == "manual_unpaid")
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You are already registered or paid for this course.",
        )

    amount_inr = int(course.fee_amount)
    amount_paise = amount_inr * 100
    currency = (course.currency or settings.RAZORPAY_CURRENCY or "INR").upper()

    if reg is None:
        reg = CourseRegistration(
            student_id=sid,
            course_id=course.id,
            status="pending_payment",
            batch_id=None,
            authorized_by_admin=False,
            payment_required=True,
            payment_verified=False,
            enrollment_mode="paid_online",
            payment_status="pending",
            refund_status="none",
            fee_amount_snapshot=amount_inr,
        )
        db.add(reg)
        db.flush()
    else:
        reg.status = "pending_payment"
        reg.payment_required = True
        reg.payment_verified = False
        reg.enrollment_mode = "paid_online"
        reg.payment_status = "pending"
        reg.fee_amount_snapshot = amount_inr

    receipt = f"dino_{sid}_{course.id}_{uuid4().hex[:6]}"
    rz_order = create_razorpay_order_remote(
        settings,
        amount_paise=amount_paise,
        currency=currency,
        receipt=receipt,
        notes={
            "student_id": str(sid),
            "student_code": _student_code(sid),
            "course_id": str(course.id),
            "course_name": course.name,
            "registration_id": str(reg.id),
        },
    )
    order_id = str(rz_order.get("id") or "").strip()
    if not order_id:
        raise HTTPException(status_code=502, detail="Razorpay did not return a valid order_id.")

    tx = CoursePaymentTransaction(
        student_id=sid,
        course_id=course.id,
        registration_id=reg.id,
        razorpay_order_id=order_id,
        receipt=receipt,
        amount_paise=int(rz_order.get("amount") or amount_paise),
        currency=str(rz_order.get("currency") or currency).upper(),
        payment_status="created",
        verification_status="unverified",
        refund_status="none",
        raw_metadata_json={"order_status": rz_order.get("status"), "course_name": course.name},
    )
    db.add(tx)
    reg.latest_order_id = order_id
    db.commit()
    db.refresh(tx)

    return RazorpayCreateOrderResponse(
        transaction_id=tx.id,
        registration_id=reg.id,
        order_id=order_id,
        amount_paise=tx.amount_paise,
        amount_inr=amount_inr,
        currency=tx.currency,
        key_id=settings.RAZORPAY_KEY_ID.strip(),
        course_id=course.id,
        course_name=course.name,
        course_duration=course.duration_label or "8 Weeks",
        student_id=sid,
        student_name=student.full_name,
        student_email=student.email,
        student_phone=student.phone_number,
        payment_status=tx.payment_status,
    )


@router.post("/payments/razorpay/verify", response_model=RazorpayVerifyPaymentResponse)
def student_verify_razorpay_payment(
    payload: RazorpayVerifyPaymentRequest,
    db: Session = Depends(get_db),
    student_claims: dict[str, Any] = Depends(require_student),
    settings: Settings = Depends(get_settings),
) -> RazorpayVerifyPaymentResponse:
    if not settings.PAYMENT_ENABLED:
        raise HTTPException(status_code=400, detail="Payment verification is disabled (PAYMENT_ENABLED=false).")
    ready, msg = validate_razorpay_ready(settings)
    if not ready:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=msg)

    sid = int(student_claims["student_id"])
    tx = db.execute(
        select(CoursePaymentTransaction).where(
            CoursePaymentTransaction.razorpay_order_id == payload.razorpay_order_id.strip()
        )
    ).scalar_one_or_none()
    if tx is None or tx.student_id != sid or tx.course_id != payload.course_id:
        raise HTTPException(status_code=404, detail="Matching Razorpay order transaction not found for student.")

    course = db.get(Course, tx.course_id)
    reg = db.get(CourseRegistration, tx.registration_id) if tx.registration_id else None
    if reg is None:
        reg = db.execute(
            select(CourseRegistration).where(
                CourseRegistration.student_id == sid,
                CourseRegistration.course_id == tx.course_id,
            )
        ).scalar_one_or_none()
    if course is None or reg is None:
        raise HTTPException(status_code=404, detail="Course registration record not found.")

    # Idempotent replay protection
    if (
        tx.verification_status == "verified"
        and tx.payment_status == "captured"
        and tx.razorpay_payment_id == payload.razorpay_payment_id.strip()
    ):
        return RazorpayVerifyPaymentResponse(
            verified=True,
            idempotent=True,
            transaction_id=tx.id,
            registration_id=reg.id,
            course_id=course.id,
            course_name=course.name,
            order_id=tx.razorpay_order_id or "",
            payment_id=tx.razorpay_payment_id or "",
            amount_paise=tx.amount_paise,
            currency=tx.currency,
            payment_status="paid",
            enrollment_status=reg.status,
            message="Payment already verified! Waiting for Admin batch and teacher allocation.",
        )

    # Duplicate payment_id protection across different orders
    dup_pay = db.execute(
        select(CoursePaymentTransaction).where(
            CoursePaymentTransaction.razorpay_payment_id == payload.razorpay_payment_id.strip(),
            CoursePaymentTransaction.id != tx.id,
        )
    ).scalar_one_or_none()
    if dup_pay is not None:
        raise HTTPException(status_code=409, detail="Duplicate Razorpay payment reference detected.")

    # 1. Verify HMAC-SHA256 Checkout Signature
    sig_ok = verify_checkout_hmac_signature(
        order_id=payload.razorpay_order_id,
        payment_id=payload.razorpay_payment_id,
        signature=payload.razorpay_signature,
        key_secret=settings.RAZORPAY_KEY_SECRET,
    )
    if not sig_ok:
        tx.razorpay_payment_id = payload.razorpay_payment_id.strip()
        tx.razorpay_signature = payload.razorpay_signature.strip()
        tx.payment_status = "failed"
        tx.verification_status = "signature_failed"
        tx.gateway_error = "Razorpay HMAC signature mismatch."
        reg.payment_verified = False
        reg.payment_status = "failed"
        db.commit()
        raise HTTPException(status_code=400, detail="Payment signature verification failed.")

    # 2. Authoritative Razorpay Payment Capture + Amount + Currency check
    rz_payment = fetch_razorpay_payment_remote(settings, payment_id=payload.razorpay_payment_id)
    remote_order_id = str(rz_payment.get("order_id") or "").strip()
    remote_status = str(rz_payment.get("status") or "").strip().lower()
    remote_amount = int(rz_payment.get("amount") or -1)
    remote_currency = str(rz_payment.get("currency") or "").strip().upper()
    remote_method = str(rz_payment.get("method") or "").strip().lower() or None

    if remote_order_id != (tx.razorpay_order_id or "").strip():
        tx.payment_status = "failed"
        tx.verification_status = "signature_failed"
        tx.gateway_error = "Payment order_id mismatch on gateway check."
        reg.payment_status = "failed"
        db.commit()
        raise HTTPException(status_code=400, detail="Payment order mismatch.")

    if remote_amount != tx.amount_paise or remote_currency != tx.currency.upper():
        tx.payment_status = "failed"
        tx.verification_status = "signature_failed"
        tx.gateway_error = f"Amount/currency mismatch: expected {tx.amount_paise} {tx.currency}, got {remote_amount} {remote_currency}."
        reg.payment_status = "failed"
        db.commit()
        raise HTTPException(status_code=400, detail="Course fee amount verification failed.")

    if remote_status != "captured":
        tx.razorpay_payment_id = payload.razorpay_payment_id.strip()
        tx.razorpay_signature = payload.razorpay_signature.strip()
        tx.payment_method = remote_method
        tx.payment_status = "authorized" if remote_status == "authorized" else "pending"
        tx.verification_status = "unverified"
        tx.gateway_error = f"Gateway payment status is '{remote_status}', waiting for captured state."
        reg.payment_verified = False
        reg.payment_status = "pending"
        db.commit()
        raise HTTPException(
            status_code=400,
            detail=f"Payment is currently '{remote_status}' and not yet captured.",
        )

    now = utc_now()
    tx.razorpay_payment_id = payload.razorpay_payment_id.strip()
    tx.razorpay_signature = payload.razorpay_signature.strip()
    tx.payment_method = remote_method
    tx.payment_status = "captured"
    tx.verification_status = "verified"
    tx.gateway_error = ""
    tx.paid_at = now
    tx.verified_at = now

    # Enrollment confirmation (NEVER auto-assigns batch; moves to Waiting for Batch Allocation)
    reg.payment_required = True
    reg.payment_verified = True
    reg.enrollment_mode = "paid_online"
    reg.payment_status = "paid"
    reg.payment_reference = tx.razorpay_payment_id
    reg.latest_order_id = tx.razorpay_order_id
    reg.latest_payment_id = tx.razorpay_payment_id
    reg.paid_at = now
    if reg.status in ("pending_payment", "inactive", ""):
        reg.status = "waiting_batch"

    db.commit()
    return RazorpayVerifyPaymentResponse(
        verified=True,
        idempotent=False,
        transaction_id=tx.id,
        registration_id=reg.id,
        course_id=course.id,
        course_name=course.name,
        order_id=tx.razorpay_order_id or "",
        payment_id=tx.razorpay_payment_id or "",
        amount_paise=tx.amount_paise,
        currency=tx.currency,
        payment_status="paid",
        enrollment_status=reg.status,
        message="Payment verified! Enrollment confirmed — Waiting for Batch Allocation.",
    )


@router.post("/payments/razorpay/mark-status")
def student_mark_razorpay_checkout_outcome(
    payload: RazorpayMarkStatusRequest,
    db: Session = Depends(get_db),
    student_claims: dict[str, Any] = Depends(require_student),
) -> dict[str, Any]:
    """Record client cancellation/failure accurately without ever touching verified/paid rows."""
    sid = int(student_claims["student_id"])
    tx = db.execute(
        select(CoursePaymentTransaction).where(
            CoursePaymentTransaction.razorpay_order_id == payload.razorpay_order_id.strip(),
            CoursePaymentTransaction.student_id == sid,
            CoursePaymentTransaction.course_id == payload.course_id,
        )
    ).scalar_one_or_none()
    if tx is None:
        raise HTTPException(status_code=404, detail="Transaction order not found.")
    if tx.verification_status == "verified" and tx.payment_status == "captured":
        return {"updated": False, "status": "captured", "message": "Verified payment cannot be downgraded."}

    tx.payment_status = payload.status
    if payload.reason:
        tx.gateway_error = payload.reason[:400]

    reg = db.get(CourseRegistration, tx.registration_id) if tx.registration_id else None
    if reg is not None and not reg.payment_verified and reg.status == "pending_payment":
        reg.payment_status = payload.status
    db.commit()
    return {"updated": True, "payment_status": tx.payment_status}


# ── SERVER-TO-SERVER RAZORPAY WEBHOOK ───────────────────────────────────────


@router.post("/payments/razorpay/webhook")
async def razorpay_webhook_handler(
    request: Request,
    x_razorpay_signature: str | None = Header(default=None, alias="X-Razorpay-Signature"),
    x_razorpay_event_id: str | None = Header(default=None, alias="X-Razorpay-Event-Id"),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    """Verify Razorpay Webhook HMAC-SHA256 signature over raw request bytes and apply idempotent state updates."""
    if not settings.PAYMENT_ENABLED or not (settings.RAZORPAY_WEBHOOK_SECRET or "").strip():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Razorpay webhook is disabled or missing RAZORPAY_WEBHOOK_SECRET.",
        )

    raw_body = await request.body()
    if not x_razorpay_signature or not verify_webhook_hmac_signature(
        raw_body=raw_body,
        signature_header=x_razorpay_signature,
        webhook_secret=settings.RAZORPAY_WEBHOOK_SECRET,
    ):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid Razorpay webhook signature.")

    try:
        event_payload = json.loads(raw_body.decode("utf-8"))
    except Exception as exc:
        raise HTTPException(status_code=400, detail="Malformed webhook JSON payload.") from exc

    event_name = str(event_payload.get("event") or "").strip().lower()
    event_id = (x_razorpay_event_id or "").strip() or None
    if event_id:
        dup_ev = db.execute(
            select(CoursePaymentTransaction).where(CoursePaymentTransaction.webhook_event_id == event_id)
        ).scalar_one_or_none()
        if dup_ev is not None:
            return {"ok": True, "idempotent": True, "event": event_name}

    pay_entity = ((event_payload.get("payload") or {}).get("payment") or {}).get("entity") or {}
    ref_entity = ((event_payload.get("payload") or {}).get("refund") or {}).get("entity") or {}

    order_id = str(pay_entity.get("order_id") or "").strip()
    payment_id = str(pay_entity.get("id") or ref_entity.get("payment_id") or "").strip()

    tx = None
    if order_id:
        tx = db.execute(
            select(CoursePaymentTransaction).where(CoursePaymentTransaction.razorpay_order_id == order_id)
        ).scalar_one_or_none()
    if tx is None and payment_id:
        tx = db.execute(
            select(CoursePaymentTransaction).where(CoursePaymentTransaction.razorpay_payment_id == payment_id)
        ).scalar_one_or_none()
    if tx is None:
        return {"ok": True, "ignored": True, "reason": "No matching DinoSpeak transaction"}

    reg = db.get(CourseRegistration, tx.registration_id) if tx.registration_id else None
    now = utc_now()

    if event_name == "payment.captured":
        amt = int(pay_entity.get("amount") or -1)
        cur = str(pay_entity.get("currency") or "").strip().upper()
        if amt != tx.amount_paise or cur != tx.currency.upper():
            raise HTTPException(status_code=400, detail="Webhook payment amount/currency mismatch.")
        tx.razorpay_payment_id = payment_id or tx.razorpay_payment_id
        tx.payment_method = str(pay_entity.get("method") or tx.payment_method or "") or None
        tx.payment_status = "captured"
        tx.verification_status = "verified"
        tx.paid_at = tx.paid_at or now
        tx.verified_at = tx.verified_at or now
        if event_id:
            tx.webhook_event_id = event_id
        if reg is not None:
            reg.payment_required = True
            reg.payment_verified = True
            reg.enrollment_mode = "paid_online"
            reg.payment_status = "paid"
            reg.payment_reference = tx.razorpay_payment_id
            reg.latest_order_id = tx.razorpay_order_id
            reg.latest_payment_id = tx.razorpay_payment_id
            reg.paid_at = reg.paid_at or now
            if reg.status in ("pending_payment", "inactive", ""):
                reg.status = "waiting_batch"

    elif event_name == "payment.failed":
        if tx.verification_status != "verified":
            tx.razorpay_payment_id = payment_id or tx.razorpay_payment_id
            tx.payment_status = "failed"
            tx.gateway_error = str(pay_entity.get("error_description") or "Payment failed on Razorpay")[:400]
            if event_id:
                tx.webhook_event_id = event_id
            if reg is not None and not reg.payment_verified and reg.status == "pending_payment":
                reg.payment_status = "failed"

    elif event_name in ("refund.created", "refund.processed"):
        tx.refund_id = str(ref_entity.get("id") or tx.refund_id or "") or None
        tx.refund_status = "processed" if event_name == "refund.processed" else "initiated"
        if event_name == "refund.processed":
            tx.payment_status = "refunded"
            tx.refunded_at = now
        if event_id:
            tx.webhook_event_id = event_id
        if reg is not None:
            reg.refund_status = tx.refund_status
            if event_name == "refund.processed":
                reg.payment_status = "refunded"
                reg.payment_verified = False

    db.commit()
    return {"ok": True, "event": event_name, "transaction_id": tx.id}


# ── ADMIN PAYMENT MANAGEMENT & CONFIGURATION STATUS ─────────────────────────


@router.get("/admin/payments/config-status", response_model=AdminPaymentConfigStatusOut)
def admin_payment_config_status(
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
    settings: Settings = Depends(get_settings),
) -> AdminPaymentConfigStatusOut:
    ready, note = validate_razorpay_ready(settings)
    manual_unpaid_cnt = int(
        db.execute(
            select(func.count(CourseRegistration.id)).where(
                CourseRegistration.enrollment_mode == "manual_unpaid",
                CourseRegistration.status != "inactive",
            )
        ).scalar_one()
    )
    paid_verified_cnt = int(
        db.execute(
            select(func.count(CourseRegistration.id)).where(
                CourseRegistration.payment_verified.is_(True),
                CourseRegistration.payment_status == "paid",
            )
        ).scalar_one()
    )
    pending_cnt = int(
        db.execute(
            select(func.count(CourseRegistration.id)).where(
                CourseRegistration.payment_status.in_(["pending", "created"])
            )
        ).scalar_one()
    )
    return AdminPaymentConfigStatusOut(
        payment_enabled=bool(settings.PAYMENT_ENABLED),
        gateway_ready=ready,
        key_id_configured=bool((settings.RAZORPAY_KEY_ID or "").strip()),
        key_secret_configured=bool((settings.RAZORPAY_KEY_SECRET or "").strip()),
        webhook_secret_configured=bool((settings.RAZORPAY_WEBHOOK_SECRET or "").strip()),
        currency=(settings.RAZORPAY_CURRENCY or "INR").upper(),
        manual_unpaid_enrollments_count=manual_unpaid_cnt,
        paid_verified_enrollments_count=paid_verified_cnt,
        pending_payments_count=pending_cnt,
        status_note=note,
    )


@router.get("/admin/payments/transactions", response_model=list[AdminPaymentLedgerRowOut])
def admin_list_payment_ledger(
    course_id: int | None = Query(default=None, ge=1),
    payment_status: str | None = Query(default=None),
    batch_status: str | None = Query(default=None),  # all | waiting_batch | enrolled
    q: str | None = Query(default=None),
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> list[AdminPaymentLedgerRowOut]:
    """Unified Admin Payment & Enrollment Ledger separating payment status from batch allocation."""
    stmt = (
        select(CourseRegistration, Student, Course)
        .join(Student, Student.id == CourseRegistration.student_id)
        .join(Course, Course.id == CourseRegistration.course_id)
    )
    if course_id is not None:
        stmt = stmt.where(CourseRegistration.course_id == course_id)
    if payment_status and payment_status != "all":
        stmt = stmt.where(CourseRegistration.payment_status == payment_status)
    if batch_status == "waiting_batch":
        stmt = stmt.where(CourseRegistration.batch_id.is_(None))
    elif batch_status == "enrolled":
        stmt = stmt.where(CourseRegistration.batch_id.is_not(None))
    if q and q.strip():
        pat = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                Student.full_name.ilike(pat),
                Student.email.ilike(pat),
                Student.phone_number.ilike(pat),
                Course.name.ilike(pat),
                CourseRegistration.payment_reference.ilike(pat),
                CourseRegistration.latest_order_id.ilike(pat),
                CourseRegistration.latest_payment_id.ilike(pat),
            )
        )

    rows = db.execute(stmt.order_by(CourseRegistration.registered_at.desc(), CourseRegistration.id.desc())).all()
    if not rows:
        return []

    reg_ids = [r.id for r, _, _ in rows]
    batch_ids = [r.batch_id for r, _, _ in rows if r.batch_id]
    batches = (
        {b.id: b for b in db.execute(select(CourseBatch).where(CourseBatch.id.in_(batch_ids))).scalars().all()}
        if batch_ids
        else {}
    )
    tx_rows = list(
        db.execute(
            select(CoursePaymentTransaction)
            .where(CoursePaymentTransaction.registration_id.in_(reg_ids))
            .order_by(CoursePaymentTransaction.id.desc())
        ).scalars().all()
    )
    latest_tx_by_reg: dict[int, CoursePaymentTransaction] = {}
    for tx in tx_rows:
        if tx.registration_id and tx.registration_id not in latest_tx_by_reg:
            latest_tx_by_reg[tx.registration_id] = tx

    out: list[AdminPaymentLedgerRowOut] = []
    for r, s, c in rows:
        b = batches.get(r.batch_id) if r.batch_id else None
        tx = latest_tx_by_reg.get(r.id)
        fee = int(r.fee_amount_snapshot if r.fee_amount_snapshot is not None else (c.fee_amount or 0))
        if tx is not None:
            ver_status = tx.verification_status
        elif r.payment_verified:
            ver_status = "verified"
        elif r.enrollment_mode == "manual_unpaid":
            ver_status = "manual_unpaid"
        else:
            ver_status = "unverified"

        out.append(
            AdminPaymentLedgerRowOut(
                registration_id=r.id,
                transaction_id=tx.id if tx else None,
                student_id=s.id,
                student_code=_student_code(s.id),
                student_name=s.full_name,
                class_level=s.class_level,
                email=s.email,
                phone_number=s.phone_number,
                course_id=c.id,
                course_name=c.name,
                course_fee=fee,
                amount_paise=tx.amount_paise if tx else fee * 100,
                currency=tx.currency if tx else (c.currency or "INR"),
                enrollment_mode=r.enrollment_mode or "manual_unpaid",
                enrollment_status=r.status,
                payment_required=bool(r.payment_required),
                payment_status=r.payment_status or "deferred",
                verification_status=ver_status,
                payment_verified=bool(r.payment_verified),
                transaction_reference=r.payment_reference or (tx.razorpay_payment_id if tx else None),
                razorpay_order_id=r.latest_order_id or (tx.razorpay_order_id if tx else None),
                razorpay_payment_id=r.latest_payment_id or (tx.razorpay_payment_id if tx else None),
                payment_method=tx.payment_method if tx else None,
                payment_date=r.paid_at or (tx.paid_at if tx else None),
                refund_status=tx.refund_status if tx else (r.refund_status or "none"),
                refund_id=tx.refund_id if tx else None,
                batch_allocation_status="assigned" if b else "waiting_batch",
                batch_id=b.id if b else None,
                batch_code=b.batch_code if b else None,
                batch_name=b.batch_name if b else None,
                registered_at=r.registered_at,
            )
        )
    return out


@router.post("/admin/payments/transactions/{tx_id}/refund-status")
def admin_update_refund_status(
    tx_id: int,
    payload: AdminRefundUpdateRequest,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> dict[str, Any]:
    tx = db.get(CoursePaymentTransaction, tx_id)
    if tx is None:
        raise HTTPException(status_code=404, detail="Payment transaction not found.")
    if tx.payment_status not in ("captured", "refunded"):
        raise HTTPException(status_code=400, detail="Only captured online payments can record refund states.")

    tx.refund_status = payload.refund_status
    if payload.refund_id.strip():
        tx.refund_id = payload.refund_id.strip()
    if payload.note.strip():
        tx.gateway_error = payload.note.strip()
    if payload.refund_status == "processed":
        tx.payment_status = "refunded"
        tx.refunded_at = utc_now()

    reg = db.get(CourseRegistration, tx.registration_id) if tx.registration_id else None
    if reg is not None:
        reg.refund_status = payload.refund_status
        if payload.refund_status == "processed":
            reg.payment_status = "refunded"
            reg.payment_verified = False

    db.commit()
    return {"updated": True, "transaction_id": tx.id, "refund_status": tx.refund_status, "payment_status": tx.payment_status}


@router.post("/admin/payments/migration-policy")
def admin_apply_manual_enrollment_migration_policy(
    payload: AdminManualMigrationPolicyRequest,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> dict[str, Any]:
    """
    Explicit Admin policy for pre-payment manual enrollments:
    NEVER automatically marks unpaid students as Paid or Payment Verified.
    """
    stmt = select(CourseRegistration).where(CourseRegistration.enrollment_mode == "manual_unpaid")
    if payload.registration_ids:
        stmt = stmt.where(CourseRegistration.id.in_(payload.registration_ids))
    rows = list(db.execute(stmt).scalars().all())
    updated = 0
    for r in rows:
        if r.payment_verified or r.payment_status == "paid":
            continue
        if payload.policy == "keep_manual_unpaid_authorized":
            r.payment_required = False
            r.payment_status = "deferred"
            r.payment_verified = False
        elif payload.policy == "require_payment_for_future_unpaid":
            if not r.authorized_by_admin:
                r.payment_required = True
                r.payment_status = "pending"
                r.payment_verified = False
                r.enrollment_mode = "paid_online"
                r.status = "pending_payment"
        updated += 1
    db.commit()
    return {
        "updated_count": updated,
        "policy": payload.policy,
        "note": "Existing unpaid enrollments preserved cleanly without ever marking unpaid rows as Paid.",
    }
