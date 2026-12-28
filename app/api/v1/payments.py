"""API routes for DinoSpeak Direct UPI QR, Offline Payments, Coupons, Admin Verification, Receipts & Reports."""

from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Query,
    Response,
    UploadFile,
    status,
)
from fastapi.responses import StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import (
    bearer_scheme,
    decode_verified_token,
    require_admin,
    require_student,
)
from app.db.session import get_db
from app.models.courses import (
    Course,
    CourseBatch,
    CoursePaymentTransaction,
    CourseRegistration,
)
from app.models.payments import (
    CoursePaymentSubmission,
    DiscountCoupon,
    PaymentAuditLog,
    PaymentMediaBlob,
    PaymentReceipt,
    PaymentSettings,
)
from app.models.student import Student
from app.schemas.payments import (
    AdminMigrationPolicyRequest,
    AdminMigrationPolicyResponse,
    AdminPaymentDashboardOut,
    AdminPaymentSettingsOut,
    AdminPaymentSettingsUpdateRequest,
    AdminPaymentSubmissionsPageOut,
    AdminPaymentTransactionOut,
    AdminRecordOfflineRequest,
    AdminRefundUpdateRequest,
    AdminRejectPaymentRequest,
    AdminReportSummaryOut,
    AdminStudentBriefOptionOut,
    AdminVerifyPaymentRequest,
    CouponCreateRequest,
    CouponOut,
    CouponUpdateRequest,
    CourseFeeSettingOut,
    PaymentAuditLogOut,
    PaymentConfigStatusOut,
    PaymentProofUploadOut,
    PaymentReceiptOut,
    PaymentSubmissionOut,
    StudentCouponValidateOut,
    StudentCouponValidateRequest,
    StudentCoursePaymentStatusOut,
    StudentPaymentQuoteOut,
    StudentSubmitOfflinePaymentRequest,
    StudentSubmitOnlinePaymentRequest,
    StudentSubmitZeroFeeRequest,
)
from app.services.courses_service import ensure_default_courses_seeded
from app.services.payment_service import (
    build_admin_payment_dashboard,
    build_excel_report,
    build_pdf_report,
    build_receipt_pdf,
    build_report_summary,
    ensure_payment_settings,
    evaluate_coupon_for_student,
    evaluate_online_upi_ready,
    generate_upi_qr_svg_data_uri,
    get_student_course_payment_status,
    inspect_uploaded_image,
    log_payment_audit,
    serialize_coupon,
    serialize_receipt,
    serialize_student_payment_config,
    serialize_submission,
    student_code,
    submit_payment_tx,
    validate_upi_id,
    verify_and_approve_submission_tx,
    reject_submission_tx,
    build_upi_deep_link,
)

router = APIRouter(tags=["payments"])


def _require_student_or_admin(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    payload = decode_verified_token(credentials.credentials, settings)
    role = payload.get("role")
    if role == "admin":
        return require_admin(credentials=credentials, db=db, settings=settings)
    if role == "student":
        return require_student(credentials=credentials, settings=settings)
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Student or Admin authorization required for payment proofs and receipts.",
    )


def _student_id_code(student_id: int) -> str:
    return student_code(student_id)


# ── PUBLIC / SHARED SAFE CONFIG & QR IMAGE ───────────────────────────────────


@router.get("/payments/config", response_model=PaymentConfigStatusOut)
def get_public_payment_config(
    db: Session = Depends(get_db),
) -> PaymentConfigStatusOut:
    cfg = ensure_payment_settings(db)
    ready, reason = evaluate_online_upi_ready(cfg)

    manual_cnt = int(
        db.execute(
            select(func.count(CourseRegistration.id)).where(
                CourseRegistration.enrollment_mode == "manual_unpaid",
                CourseRegistration.payment_verified.is_(False),
                CourseRegistration.status.in_(["waiting_batch", "enrolled"]),
            )
        ).scalar_one()
    )
    paid_cnt = int(
        db.execute(
            select(func.count(CourseRegistration.id)).where(
                CourseRegistration.payment_verified.is_(True),
            )
        ).scalar_one()
    )
    pend_cnt = int(
        db.execute(
            select(func.count(CoursePaymentSubmission.id)).where(
                CoursePaymentSubmission.verification_status == "pending_verification"
            )
        ).scalar_one()
    )
    return PaymentConfigStatusOut(
        payment_enabled=bool(ready or cfg.offline_payment_enabled),
        gateway_ready=ready,
        mode="upi_offline_manual",
        razorpay_disabled=True,
        razorpay_key_id=None,
        currency="INR",
        online_upi_ready=ready,
        online_upi_enabled=bool(cfg.online_upi_enabled),
        offline_payment_enabled=bool(cfg.offline_payment_enabled),
        institution_name=cfg.institution_name or "DinoSpeak Academy",
        upi_id=cfg.upi_id or "",
        account_holder_name=cfg.account_holder_name or "",
        qr_configured=bool(cfg.qr_image_blob_id),
        qr_image_url=f"/api/v1/payments/qr-image/{cfg.qr_image_blob_id}" if cfg.qr_image_blob_id else None,
        qr_mismatch_warning=cfg.qr_mismatch_warning or "",
        online_unavailable_reason=reason,
        status_message=(
            reason
            if not ready and cfg.online_upi_enabled
            else "Direct UPI QR & Offline Admin Verification active."
        ),
        manual_unpaid_enrollments_count=manual_cnt,
        paid_verified_enrollments_count=paid_cnt,
        pending_verification_count=pend_cnt,
    )


@router.get("/admin/payments/config-status", response_model=PaymentConfigStatusOut)
def admin_get_payment_config_status(
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> PaymentConfigStatusOut:
    return get_public_payment_config(db=db)


@router.get("/payments/qr-image/{blob_id}")
def get_configured_qr_image(
    blob_id: int,
    db: Session = Depends(get_db),
) -> Response:
    blob = db.execute(
        select(PaymentMediaBlob).where(
            PaymentMediaBlob.id == blob_id,
            PaymentMediaBlob.kind == "qr_scanner",
        )
    ).scalar_one_or_none()
    if blob is None:
        raise HTTPException(status_code=404, detail="QR image not found.")
    return Response(
        content=blob.data,
        media_type=blob.content_type or "image/png",
        headers={"Cache-Control": "public, max-age=300"},
    )


# ── DEPRECATED RAZORPAY ENDPOINTS (DISABLED SAFELY) ──────────────────────────


@router.post("/payments/razorpay/create-order")
def disabled_razorpay_create_order() -> None:
    raise HTTPException(
        status_code=status.HTTP_410_GONE,
        detail="Razorpay checkout has been disabled. Use Direct UPI QR or Offline Institution payment.",
    )


@router.post("/payments/razorpay/verify")
def disabled_razorpay_verify() -> None:
    raise HTTPException(
        status_code=status.HTTP_410_GONE,
        detail="Razorpay verification has been disabled. Payments use Admin verification.",
    )


@router.post("/payments/razorpay/mark-status")
def disabled_razorpay_mark_status() -> None:
    raise HTTPException(
        status_code=status.HTTP_410_GONE,
        detail="Razorpay gateway is disabled.",
    )


@router.post("/payments/razorpay/webhook")
def disabled_razorpay_webhook() -> None:
    raise HTTPException(
        status_code=status.HTTP_410_GONE,
        detail="Razorpay webhook is disabled.",
    )


# ── AUTHENTICATED PROOF & RECEIPT ACCESS (STUDENT OWNER OR ADMIN ONLY) ───────


@router.get("/payments/proof/{submission_id}")
def download_payment_proof_image(
    submission_id: int,
    db: Session = Depends(get_db),
    actor: dict[str, Any] = Depends(_require_student_or_admin),
) -> Response:
    sub = db.get(CoursePaymentSubmission, submission_id)
    if sub is None or not sub.proof_blob_id:
        raise HTTPException(status_code=404, detail="Payment proof image not found.")
    if actor.get("role") == "student" and int(actor["student_id"]) != int(sub.student_id):
        raise HTTPException(status_code=403, detail="You can only view your own uploaded payment proof.")
    blob = db.get(PaymentMediaBlob, sub.proof_blob_id)
    if blob is None:
        raise HTTPException(status_code=404, detail="Proof binary missing.")
    return Response(
        content=blob.data,
        media_type=blob.content_type or "image/png",
        headers={
            "Cache-Control": "private, no-store",
            "Content-Disposition": f'inline; filename="{blob.filename or "proof.png"}"',
        },
    )


@router.get("/payments/receipt/{receipt_number}", response_model=PaymentReceiptOut)
def get_payment_receipt_details(
    receipt_number: str,
    db: Session = Depends(get_db),
    actor: dict[str, Any] = Depends(_require_student_or_admin),
) -> PaymentReceiptOut:
    rec = db.execute(
        select(PaymentReceipt).where(PaymentReceipt.receipt_number == receipt_number.strip())
    ).scalar_one_or_none()
    if rec is None:
        raise HTTPException(status_code=404, detail="Official payment receipt not found.")
    if actor.get("role") == "student" and int(actor["student_id"]) != int(rec.student_id):
        raise HTTPException(status_code=403, detail="You can only access your own payment receipt.")
    return serialize_receipt(db, rec)


@router.get("/payments/receipt/{receipt_number}/pdf")
def download_payment_receipt_pdf(
    receipt_number: str,
    db: Session = Depends(get_db),
    actor: dict[str, Any] = Depends(_require_student_or_admin),
) -> StreamingResponse:
    rec = db.execute(
        select(PaymentReceipt).where(PaymentReceipt.receipt_number == receipt_number.strip())
    ).scalar_one_or_none()
    if rec is None:
        raise HTTPException(status_code=404, detail="Official payment receipt not found.")
    if actor.get("role") == "student" and int(actor["student_id"]) != int(rec.student_id):
        raise HTTPException(status_code=403, detail="You can only download your own payment receipt.")
    dto = serialize_receipt(db, rec)
    pdf_bytes = build_receipt_pdf(dto)
    return StreamingResponse(
        iter([pdf_bytes]),
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{dto.receipt_number}.pdf"',
            "Cache-Control": "private, no-store",
        },
    )


# ── STUDENT COURSE PAYMENT ENDPOINTS ─────────────────────────────────────────


@router.get("/student/payments/quote/{course_id}", response_model=StudentPaymentQuoteOut)
def student_get_payment_quote(
    course_id: int,
    coupon_code: str | None = Query(default=None),
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
) -> StudentPaymentQuoteOut:
    ensure_default_courses_seeded(db)
    sid = int(student["student_id"])
    course = db.get(Course, course_id)
    if course is None or not course.is_active:
        raise HTTPException(status_code=404, detail="Course not found or inactive.")
    cfg = ensure_payment_settings(db)
    cfg_dto = serialize_student_payment_config(cfg)

    orig_fee = max(0, int(course.fee_amount or 0))
    coupon_eval: StudentCouponValidateOut | None = None
    disc_amt = 0
    final_amt = orig_fee
    if coupon_code and coupon_code.strip():
        _, res = evaluate_coupon_for_student(
            db, student_id=sid, course=course, coupon_code=coupon_code
        )
        coupon_eval = res
        if res.valid:
            disc_amt = res.discount_amount_inr
            final_amt = res.final_payable_inr

    dynamic_uri = None
    dynamic_svg = None
    if cfg_dto.online_upi_ready and final_amt > 0:
        dynamic_uri = build_upi_deep_link(
            upi_id=cfg.upi_id,
            account_holder_name=cfg.account_holder_name or cfg.institution_name or "DinoSpeak Academy",
            amount_inr=final_amt,
            transaction_note=f"DinoSpeak {course.code} STD{sid:04d}",
        )
        dynamic_svg = generate_upi_qr_svg_data_uri(dynamic_uri)

    status_dto = get_student_course_payment_status(db, student_id=sid, course=course)
    return StudentPaymentQuoteOut(
        course_id=course.id,
        course_code=course.code,
        course_name=course.name,
        tamil_course_name=course.tamil_name or course.name,
        duration_label=course.duration_label or "8 Weeks",
        original_fee_inr=orig_fee,
        currency=course.currency or "INR",
        coupon=coupon_eval,
        discount_amount_inr=disc_amt,
        final_payable_inr=final_amt,
        is_zero_fee=(final_amt == 0),
        config=cfg_dto,
        dynamic_upi_uri=dynamic_uri,
        dynamic_qr_svg_data_uri=dynamic_svg,
        existing_status=status_dto,
    )


@router.post("/student/payments/validate-coupon", response_model=StudentCouponValidateOut)
def student_validate_coupon(
    payload: StudentCouponValidateRequest,
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
) -> StudentCouponValidateOut:
    ensure_default_courses_seeded(db)
    sid = int(student["student_id"])
    course = db.get(Course, payload.course_id)
    if course is None or not course.is_active:
        raise HTTPException(status_code=404, detail="Course not found or inactive.")
    _, res = evaluate_coupon_for_student(
        db, student_id=sid, course=course, coupon_code=payload.coupon_code
    )
    db.commit()
    return res


@router.post("/student/payments/upload-proof", response_model=PaymentProofUploadOut)
async def student_upload_payment_proof(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
) -> PaymentProofUploadOut:
    sid = int(student["student_id"])
    raw = await file.read()
    mime, _, _ = inspect_uploaded_image(raw, file.content_type or "", file.filename or "proof.png")
    import hashlib

    sha = hashlib.sha256(raw).hexdigest()
    key = f"proof_{sid}_{uuid4().hex[:12]}"
    blob = PaymentMediaBlob(
        blob_key=key,
        kind="payment_proof",
        content_type=mime,
        filename=(file.filename or "payment-proof.png")[:250],
        size_bytes=len(raw),
        sha256=sha,
        data=raw,
        uploaded_by_role="student",
        uploaded_by_id=sid,
    )
    db.add(blob)
    db.commit()
    db.refresh(blob)
    return PaymentProofUploadOut(
        blob_id=blob.id,
        blob_key=blob.blob_key,
        filename=blob.filename,
        content_type=blob.content_type,
        size_bytes=blob.size_bytes,
        preview_url="",
    )


@router.post("/student/payments/submit-online", response_model=PaymentSubmissionOut)
def student_submit_online_payment(
    payload: StudentSubmitOnlinePaymentRequest,
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
) -> PaymentSubmissionOut:
    sid = int(student["student_id"])
    sub = submit_payment_tx(
        db,
        student_id=sid,
        course_id=payload.course_id,
        payment_channel="online_upi",
        payment_method=payload.payment_method,
        upi_transaction_id=payload.upi_transaction_id,
        payment_date=payload.payment_date,
        reported_paid_inr=payload.reported_paid_inr,
        proof_blob_id=payload.proof_blob_id,
        coupon_code=payload.coupon_code,
        student_remarks=payload.student_remarks,
        idempotency_key=payload.idempotency_key,
        recorded_by_admin=False,
        actor_id=str(sid),
    )
    db.commit()
    db.refresh(sub)
    return serialize_submission(db, sub)


@router.post("/student/payments/submit-offline", response_model=PaymentSubmissionOut)
def student_submit_offline_payment(
    payload: StudentSubmitOfflinePaymentRequest,
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
) -> PaymentSubmissionOut:
    sid = int(student["student_id"])
    sub = submit_payment_tx(
        db,
        student_id=sid,
        course_id=payload.course_id,
        payment_channel="offline_institution",
        payment_method=payload.payment_method,
        upi_transaction_id=payload.upi_transaction_id,
        payment_date=payload.payment_date,
        paid_to_staff=payload.paid_to_staff,
        offline_receipt_number=payload.offline_receipt_number,
        reported_paid_inr=payload.reported_paid_inr,
        proof_blob_id=payload.proof_blob_id,
        coupon_code=payload.coupon_code,
        student_remarks=payload.student_remarks,
        idempotency_key=payload.idempotency_key,
        recorded_by_admin=False,
        actor_id=str(sid),
    )
    db.commit()
    db.refresh(sub)
    return serialize_submission(db, sub)


@router.post("/student/payments/submit-zero-fee", response_model=PaymentSubmissionOut)
def student_submit_zero_fee_coupon(
    payload: StudentSubmitZeroFeeRequest,
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
) -> PaymentSubmissionOut:
    sid = int(student["student_id"])
    sub = submit_payment_tx(
        db,
        student_id=sid,
        course_id=payload.course_id,
        payment_channel="zero_fee_coupon",
        payment_method="coupon_100",
        reported_paid_inr=0,
        coupon_code=payload.coupon_code,
        student_remarks=payload.student_remarks,
        idempotency_key=payload.idempotency_key,
        recorded_by_admin=False,
        actor_id=str(sid),
    )
    db.commit()
    db.refresh(sub)
    return serialize_submission(db, sub)


@router.get("/student/payments/status/{course_id}", response_model=StudentCoursePaymentStatusOut)
def student_get_course_payment_status(
    course_id: int,
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
) -> StudentCoursePaymentStatusOut:
    ensure_default_courses_seeded(db)
    course = db.get(Course, course_id)
    if course is None:
        raise HTTPException(status_code=404, detail="Course not found.")
    return get_student_course_payment_status(db, student_id=int(student["student_id"]), course=course)


@router.get("/student/payments/submissions", response_model=list[PaymentSubmissionOut])
def student_list_own_submissions(
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
) -> list[PaymentSubmissionOut]:
    sid = int(student["student_id"])
    rows = list(
        db.execute(
            select(CoursePaymentSubmission)
            .where(CoursePaymentSubmission.student_id == sid)
            .order_by(CoursePaymentSubmission.id.desc())
        ).scalars().all()
    )
    return [serialize_submission(db, r) for r in rows]


# ── ADMIN PAYMENT MANAGEMENT PORTAL ENDPOINTS ────────────────────────────────


@router.get("/admin/payments/dashboard", response_model=AdminPaymentDashboardOut)
def admin_payment_dashboard(
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> AdminPaymentDashboardOut:
    ensure_default_courses_seeded(db)
    ensure_payment_settings(db)
    return build_admin_payment_dashboard(db)


@router.get("/admin/payments/settings", response_model=AdminPaymentSettingsOut)
def admin_get_payment_settings(
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> AdminPaymentSettingsOut:
    ensure_default_courses_seeded(db)
    cfg = ensure_payment_settings(db)
    base = serialize_student_payment_config(cfg)
    courses = list(
        db.execute(select(Course).order_by(Course.sort_order.asc(), Course.id.asc())).scalars().all()
    )
    return AdminPaymentSettingsOut(
        **base.model_dump(),
        qr_image_blob_id=cfg.qr_image_blob_id,
        qr_image_filename=cfg.qr_image_filename or "",
        updated_by_admin=cfg.updated_by_admin or "",
        updated_at=cfg.updated_at,
        course_fees=[
            CourseFeeSettingOut(
                course_id=c.id,
                code=c.code,
                name=c.name,
                tamil_name=c.tamil_name or c.name,
                fee_amount=int(c.fee_amount or 0),
                currency=c.currency or "INR",
                is_active=bool(c.is_active),
            )
            for c in courses
        ],
    )


@router.put("/admin/payments/settings", response_model=AdminPaymentSettingsOut)
def admin_update_payment_settings(
    payload: AdminPaymentSettingsUpdateRequest,
    db: Session = Depends(get_db),
    admin: dict[str, Any] = Depends(require_admin),
) -> AdminPaymentSettingsOut:
    ensure_default_courses_seeded(db)
    cfg = ensure_payment_settings(db)
    admin_user = str(admin.get("sub") or "admin")

    upi = payload.upi_id.strip()
    if upi and not validate_upi_id(upi):
        raise HTTPException(
            status_code=400,
            detail="Please enter a valid UPI ID (e.g., academy@okicici or merchant@upi).",
        )

    cfg.institution_name = payload.institution_name.strip()
    cfg.account_holder_name = payload.account_holder_name.strip()
    cfg.upi_id = upi
    cfg.online_upi_enabled = bool(payload.online_upi_enabled)
    cfg.offline_payment_enabled = bool(payload.offline_payment_enabled)
    cfg.payment_instructions = payload.payment_instructions.strip()
    cfg.receipt_footer_note = payload.receipt_footer_note.strip()
    cfg.updated_by_admin = admin_user

    if cfg.qr_detected_upi_id and upi and cfg.qr_detected_upi_id.lower() != upi.lower():
        cfg.qr_mismatch_warning = (
            f"Uploaded QR embeds UPI '{cfg.qr_detected_upi_id}', which differs from saved UPI '{upi}'."
        )
    else:
        cfg.qr_mismatch_warning = ""

    fee_changes: list[str] = []
    if payload.course_fees:
        for item in payload.course_fees:
            c = db.get(Course, item.course_id)
            if c is not None:
                old_fee = int(c.fee_amount or 0)
                if old_fee != int(item.fee_amount):
                    c.fee_amount = int(item.fee_amount)
                    fee_changes.append(f"{c.name}: ₹{old_fee} -> ₹{item.fee_amount}")

    log_payment_audit(
        db,
        submission_id=None,
        actor_role="admin",
        actor_id=admin_user,
        action="settings_updated",
        detail="Updated payment settings" + (f" and fees ({', '.join(fee_changes)})" if fee_changes else ""),
        metadata={"upi_id": upi, "online_upi_enabled": cfg.online_upi_enabled, "fee_changes": fee_changes},
    )
    db.commit()
    return admin_get_payment_settings(db=db, _=admin)


@router.post("/admin/payments/settings/qr-image", response_model=AdminPaymentSettingsOut)
async def admin_upload_qr_image(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    admin: dict[str, Any] = Depends(require_admin),
) -> AdminPaymentSettingsOut:
    cfg = ensure_payment_settings(db)
    admin_user = str(admin.get("sub") or "admin")
    raw = await file.read()
    mime, w, h = inspect_uploaded_image(raw, file.content_type or "", file.filename or "qr.png")
    import hashlib

    sha = hashlib.sha256(raw).hexdigest()
    old_blob_id = cfg.qr_image_blob_id

    blob = PaymentMediaBlob(
        blob_key=f"qr_{uuid4().hex[:12]}",
        kind="qr_scanner",
        content_type=mime,
        filename=(file.filename or "upi-qr.png")[:250],
        size_bytes=len(raw),
        sha256=sha,
        data=raw,
        uploaded_by_role="admin",
        uploaded_by_id=int(admin.get("admin_id") or 0) or None,
    )
    db.add(blob)
    db.flush()
    cfg.qr_image_blob_id = blob.id
    cfg.qr_image_filename = blob.filename
    cfg.updated_by_admin = admin_user
    cfg.qr_detected_upi_id = ""
    cfg.qr_detected_fixed_amount = None
    cfg.qr_mismatch_warning = ""

    if old_blob_id:
        old_blob = db.get(PaymentMediaBlob, old_blob_id)
        if old_blob is not None:
            db.delete(old_blob)

    log_payment_audit(
        db,
        submission_id=None,
        actor_role="admin",
        actor_id=admin_user,
        action="qr_image_uploaded",
        detail=f"Uploaded institution QR image {blob.filename} ({w}x{h}px).",
    )
    db.commit()
    return admin_get_payment_settings(db=db, _=admin)


@router.delete("/admin/payments/settings/qr-image", response_model=AdminPaymentSettingsOut)
def admin_remove_qr_image(
    db: Session = Depends(get_db),
    admin: dict[str, Any] = Depends(require_admin),
) -> AdminPaymentSettingsOut:
    cfg = ensure_payment_settings(db)
    admin_user = str(admin.get("sub") or "admin")
    old_blob_id = cfg.qr_image_blob_id
    cfg.qr_image_blob_id = None
    cfg.qr_image_filename = ""
    cfg.qr_detected_upi_id = ""
    cfg.qr_detected_fixed_amount = None
    cfg.qr_mismatch_warning = ""
    cfg.updated_by_admin = admin_user
    if old_blob_id:
        old_blob = db.get(PaymentMediaBlob, old_blob_id)
        if old_blob is not None:
            db.delete(old_blob)
    log_payment_audit(
        db,
        submission_id=None,
        actor_role="admin",
        actor_id=admin_user,
        action="qr_image_removed",
        detail="Removed uploaded UPI QR scanner image.",
    )
    db.commit()
    return admin_get_payment_settings(db=db, _=admin)


@router.get("/admin/payments/submissions", response_model=AdminPaymentSubmissionsPageOut)
def admin_list_payment_submissions(
    q: str | None = Query(default=None),
    course_id: int | None = Query(default=None, ge=1),
    payment_channel: str | None = Query(default=None),
    payment_method: str | None = Query(default=None),
    verification_status: str | None = Query(default=None),
    date_from: str | None = Query(default=None),
    date_to: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> AdminPaymentSubmissionsPageOut:
    stmt = (
        select(CoursePaymentSubmission)
        .join(Student, Student.id == CoursePaymentSubmission.student_id)
        .join(Course, Course.id == CoursePaymentSubmission.course_id)
    )
    if course_id is not None:
        stmt = stmt.where(CoursePaymentSubmission.course_id == course_id)
    if payment_channel and payment_channel != "all":
        stmt = stmt.where(CoursePaymentSubmission.payment_channel == payment_channel)
    if payment_method and payment_method != "all":
        stmt = stmt.where(CoursePaymentSubmission.payment_method == payment_method)
    if verification_status and verification_status != "all":
        stmt = stmt.where(CoursePaymentSubmission.verification_status == verification_status)
    if q and q.strip():
        pat = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                Student.full_name.ilike(pat),
                Student.phone_number.ilike(pat),
                Course.name.ilike(pat),
                CoursePaymentSubmission.payment_reference.ilike(pat),
                CoursePaymentSubmission.upi_transaction_id.ilike(pat),
                CoursePaymentSubmission.receipt_number.ilike(pat),
                CoursePaymentSubmission.coupon_code.ilike(pat),
                CoursePaymentSubmission.offline_receipt_number.ilike(pat),
            )
        )
    if date_from:
        try:
            d1 = datetime.strptime(date_from.strip(), "%Y-%m-%d").replace(tzinfo=timezone.utc)
            stmt = stmt.where(CoursePaymentSubmission.created_at >= d1)
        except ValueError:
            pass
    if date_to:
        try:
            d2 = datetime.strptime(date_to.strip(), "%Y-%m-%d").replace(hour=23, minute=59, second=59, tzinfo=timezone.utc)
            stmt = stmt.where(CoursePaymentSubmission.created_at <= d2)
        except ValueError:
            pass

    all_rows = list(db.execute(stmt.order_by(CoursePaymentSubmission.id.desc())).scalars().all())
    total = len(all_rows)
    total_pages = max(1, (total + page_size - 1) // page_size)
    offset = (page - 1) * page_size
    page_rows = all_rows[offset : offset + page_size]

    return AdminPaymentSubmissionsPageOut(
        items=[serialize_submission(db, r) for r in page_rows],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.post("/admin/payments/submissions/{submission_id}/verify", response_model=PaymentSubmissionOut)
def admin_verify_payment_submission(
    submission_id: int,
    payload: AdminVerifyPaymentRequest,
    db: Session = Depends(get_db),
    admin: dict[str, Any] = Depends(require_admin),
) -> PaymentSubmissionOut:
    admin_user = str(admin.get("sub") or "admin")
    sub = verify_and_approve_submission_tx(
        db,
        submission_id=submission_id,
        admin_username=admin_user,
        verified_received_inr=payload.verified_received_inr,
        checklist=payload.checklist,
        admin_remarks=payload.admin_remarks,
    )
    db.commit()
    db.refresh(sub)
    return serialize_submission(db, sub)


@router.post("/admin/payments/submissions/{submission_id}/reject", response_model=PaymentSubmissionOut)
def admin_reject_payment_submission(
    submission_id: int,
    payload: AdminRejectPaymentRequest,
    db: Session = Depends(get_db),
    admin: dict[str, Any] = Depends(require_admin),
) -> PaymentSubmissionOut:
    admin_user = str(admin.get("sub") or "admin")
    sub = reject_submission_tx(
        db,
        submission_id=submission_id,
        admin_username=admin_user,
        rejection_reason=payload.rejection_reason,
        admin_remarks=payload.admin_remarks,
    )
    db.commit()
    db.refresh(sub)
    return serialize_submission(db, sub)


@router.post("/admin/payments/offline-record", response_model=PaymentSubmissionOut)
def admin_record_offline_payment(
    payload: AdminRecordOfflineRequest,
    db: Session = Depends(get_db),
    admin: dict[str, Any] = Depends(require_admin),
) -> PaymentSubmissionOut:
    admin_user = str(admin.get("sub") or "admin")
    sub = submit_payment_tx(
        db,
        student_id=payload.student_id,
        course_id=payload.course_id,
        payment_channel="offline_institution",
        payment_method=payload.payment_method,
        upi_transaction_id=payload.upi_transaction_id,
        payment_date=payload.payment_date,
        paid_to_staff=payload.paid_to_staff,
        offline_receipt_number=payload.offline_receipt_number,
        reported_paid_inr=payload.reported_paid_inr,
        proof_blob_id=payload.proof_blob_id,
        coupon_code=payload.coupon_code,
        admin_remarks=payload.admin_remarks,
        recorded_by_admin=True,
        actor_id=admin_user,
    )
    if payload.verify_immediately:
        verify_and_approve_submission_tx(
            db,
            submission_id=sub.id,
            admin_username=admin_user,
            verified_received_inr=payload.reported_paid_inr,
            checklist=payload.checklist or {
                "amount_verified": True,
                "reference_verified": True,
                "method_verified": True,
            },
            admin_remarks=payload.admin_remarks,
        )
    db.commit()
    db.refresh(sub)
    return serialize_submission(db, sub)


@router.post("/admin/payments/upload-proof", response_model=PaymentProofUploadOut)
async def admin_upload_payment_proof(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    admin: dict[str, Any] = Depends(require_admin),
) -> PaymentProofUploadOut:
    raw = await file.read()
    mime, _, _ = inspect_uploaded_image(raw, file.content_type or "", file.filename or "offline-proof.png")
    import hashlib

    sha = hashlib.sha256(raw).hexdigest()
    blob = PaymentMediaBlob(
        blob_key=f"adm_proof_{uuid4().hex[:12]}",
        kind="payment_proof",
        content_type=mime,
        filename=(file.filename or "offline-proof.png")[:250],
        size_bytes=len(raw),
        sha256=sha,
        data=raw,
        uploaded_by_role="admin",
        uploaded_by_id=int(admin.get("admin_id") or 0) or None,
    )
    db.add(blob)
    db.commit()
    db.refresh(blob)
    return PaymentProofUploadOut(
        blob_id=blob.id,
        blob_key=blob.blob_key,
        filename=blob.filename,
        content_type=blob.content_type,
        size_bytes=blob.size_bytes,
        preview_url="",
    )


@router.get("/admin/payments/students-search", response_model=list[AdminStudentBriefOptionOut])
def admin_search_students_for_payment(
    q: str = Query(default=""),
    limit: int = Query(default=25, ge=1, le=80),
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> list[AdminStudentBriefOptionOut]:
    stmt = select(Student)
    if q.strip():
        pat = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                Student.full_name.ilike(pat),
                Student.phone_number.ilike(pat),
                Student.email.ilike(pat),
            )
        )
    rows = list(db.execute(stmt.order_by(Student.id.desc()).limit(limit)).scalars().all())
    return [
        AdminStudentBriefOptionOut(
            id=s.id,
            student_code=_student_id_code(s.id),
            full_name=s.full_name,
            class_level=int(s.class_level or 1),
            phone_number=s.phone_number,
            email=s.email,
        )
        for s in rows
    ]


# ── ADMIN COUPONS CRUD ───────────────────────────────────────────────────────


@router.get("/admin/payments/coupons", response_model=list[CouponOut])
def admin_list_coupons(
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> list[CouponOut]:
    rows = list(db.execute(select(DiscountCoupon).order_by(DiscountCoupon.id.desc())).scalars().all())
    return [serialize_coupon(c) for c in rows]


@router.post("/admin/payments/coupons", response_model=CouponOut, status_code=status.HTTP_201_CREATED)
def admin_create_coupon(
    payload: CouponCreateRequest,
    db: Session = Depends(get_db),
    admin: dict[str, Any] = Depends(require_admin),
) -> CouponOut:
    admin_user = str(admin.get("sub") or "admin")
    dup = db.execute(select(DiscountCoupon).where(DiscountCoupon.code == payload.code)).scalar_one_or_none()
    if dup is not None:
        raise HTTPException(status_code=409, detail=f"Coupon code '{payload.code}' already exists.")
    if payload.discount_type == "percentage" and payload.discount_value > 100:
        raise HTTPException(status_code=400, detail="Percentage discount cannot exceed 100%.")
    if payload.starts_at and payload.expires_at and payload.expires_at <= payload.starts_at:
        raise HTTPException(status_code=400, detail="Expiry date must be after start date.")

    c = DiscountCoupon(
        code=payload.code,
        description=payload.description.strip(),
        discount_type=payload.discount_type,
        discount_value=int(payload.discount_value),
        applicable_course_ids_json=payload.applicable_course_ids,
        starts_at=payload.starts_at,
        expires_at=payload.expires_at,
        max_total_uses=payload.max_total_uses,
        max_uses_per_student=int(payload.max_uses_per_student),
        min_course_fee=int(payload.min_course_fee),
        allowed_student_ids_json=payload.allowed_student_ids,
        is_active=bool(payload.is_active),
        created_by_admin=admin_user,
    )
    db.add(c)
    db.flush()
    log_payment_audit(
        db,
        submission_id=None,
        actor_role="admin",
        actor_id=admin_user,
        action="coupon_created",
        detail=f"Created coupon '{c.code}' ({c.discount_type}: {c.discount_value}).",
    )
    db.commit()
    db.refresh(c)
    return serialize_coupon(c)


@router.patch("/admin/payments/coupons/{coupon_id}", response_model=CouponOut)
def admin_update_coupon(
    coupon_id: int,
    payload: CouponUpdateRequest,
    db: Session = Depends(get_db),
    admin: dict[str, Any] = Depends(require_admin),
) -> CouponOut:
    admin_user = str(admin.get("sub") or "admin")
    c = db.get(DiscountCoupon, coupon_id)
    if c is None:
        raise HTTPException(status_code=404, detail="Coupon not found.")
    if payload.description is not None:
        c.description = payload.description.strip()
    if payload.discount_type is not None:
        c.discount_type = payload.discount_type
    if payload.discount_value is not None:
        c.discount_value = int(payload.discount_value)
    if c.discount_type == "percentage" and c.discount_value > 100:
        raise HTTPException(status_code=400, detail="Percentage discount cannot exceed 100%.")
    if payload.applicable_course_ids is not None:
        c.applicable_course_ids_json = payload.applicable_course_ids
    if "starts_at" in payload.model_fields_set:
        c.starts_at = payload.starts_at
    if "expires_at" in payload.model_fields_set:
        c.expires_at = payload.expires_at
    if "max_total_uses" in payload.model_fields_set:
        c.max_total_uses = payload.max_total_uses
    if payload.max_uses_per_student is not None:
        c.max_uses_per_student = int(payload.max_uses_per_student)
    if payload.min_course_fee is not None:
        c.min_course_fee = int(payload.min_course_fee)
    if payload.allowed_student_ids is not None:
        c.allowed_student_ids_json = payload.allowed_student_ids
    if payload.is_active is not None:
        c.is_active = bool(payload.is_active)

    log_payment_audit(
        db,
        submission_id=None,
        actor_role="admin",
        actor_id=admin_user,
        action="coupon_updated",
        detail=f"Updated coupon '{c.code}' (active={c.is_active}).",
    )
    db.commit()
    db.refresh(c)
    return serialize_coupon(c)


# ── ADMIN AUDIT LOGS & REPORTS (.XLSX / .PDF / SUMMARY) ──────────────────────


@router.get("/admin/payments/audit-logs", response_model=list[PaymentAuditLogOut])
def admin_list_payment_audit_logs(
    submission_id: int | None = Query(default=None, ge=1),
    limit: int = Query(default=60, ge=1, le=200),
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> list[PaymentAuditLogOut]:
    stmt = select(PaymentAuditLog)
    if submission_id is not None:
        stmt = stmt.where(PaymentAuditLog.submission_id == submission_id)
    rows = list(db.execute(stmt.order_by(PaymentAuditLog.id.desc()).limit(limit)).scalars().all())
    return [
        PaymentAuditLogOut(
            id=r.id,
            submission_id=r.submission_id,
            actor_role=r.actor_role,
            actor_id=r.actor_id,
            action=r.action,
            detail=r.detail,
            metadata=dict(r.metadata_json or {}),
            created_at=r.created_at,
        )
        for r in rows
    ]


@router.get("/admin/payments/reports/summary", response_model=AdminReportSummaryOut)
def admin_payment_report_summary(
    date_from: str | None = Query(default=None),
    date_to: str | None = Query(default=None),
    preset: str = Query(default="all"),
    course_id: int | None = Query(default=None, ge=1),
    student_id: int | None = Query(default=None, ge=1),
    payment_channel: str | None = Query(default=None),
    payment_method: str | None = Query(default=None),
    verification_status: str | None = Query(default=None),
    coupon_only: bool = Query(default=False),
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> AdminReportSummaryOut:
    return build_report_summary(
        db,
        date_from=date_from,
        date_to=date_to,
        preset=preset,
        course_id=course_id,
        student_id=student_id,
        payment_channel=payment_channel,
        payment_method=payment_method,
        verification_status=verification_status,
        coupon_only=coupon_only,
    )


@router.get("/admin/payments/reports/export.xlsx")
def admin_export_payment_excel(
    date_from: str | None = Query(default=None),
    date_to: str | None = Query(default=None),
    preset: str = Query(default="all"),
    course_id: int | None = Query(default=None, ge=1),
    student_id: int | None = Query(default=None, ge=1),
    payment_channel: str | None = Query(default=None),
    payment_method: str | None = Query(default=None),
    verification_status: str | None = Query(default=None),
    coupon_only: bool = Query(default=False),
    db: Session = Depends(get_db),
    admin: dict[str, Any] = Depends(require_admin),
) -> StreamingResponse:
    summary = build_report_summary(
        db,
        date_from=date_from,
        date_to=date_to,
        preset=preset,
        course_id=course_id,
        student_id=student_id,
        payment_channel=payment_channel,
        payment_method=payment_method,
        verification_status=verification_status,
        coupon_only=coupon_only,
    )
    xls_bytes = build_excel_report(summary)
    log_payment_audit(
        db,
        submission_id=None,
        actor_role="admin",
        actor_id=str(admin.get("sub") or "admin"),
        action="report_exported_xlsx",
        detail=f"Exported Excel report ({len(summary.rows)} rows, {summary.period_label}).",
    )
    db.commit()
    return StreamingResponse(
        iter([xls_bytes]),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": 'attachment; filename="DinoSpeak_Payment_Report.xlsx"',
            "Cache-Control": "private, no-store",
        },
    )


@router.get("/admin/payments/reports/export.pdf")
def admin_export_payment_pdf(
    date_from: str | None = Query(default=None),
    date_to: str | None = Query(default=None),
    preset: str = Query(default="all"),
    course_id: int | None = Query(default=None, ge=1),
    student_id: int | None = Query(default=None, ge=1),
    payment_channel: str | None = Query(default=None),
    payment_method: str | None = Query(default=None),
    verification_status: str | None = Query(default=None),
    coupon_only: bool = Query(default=False),
    db: Session = Depends(get_db),
    admin: dict[str, Any] = Depends(require_admin),
) -> StreamingResponse:
    summary = build_report_summary(
        db,
        date_from=date_from,
        date_to=date_to,
        preset=preset,
        course_id=course_id,
        student_id=student_id,
        payment_channel=payment_channel,
        payment_method=payment_method,
        verification_status=verification_status,
        coupon_only=coupon_only,
    )
    pdf_bytes = build_pdf_report(summary)
    log_payment_audit(
        db,
        submission_id=None,
        actor_role="admin",
        actor_id=str(admin.get("sub") or "admin"),
        action="report_exported_pdf",
        detail=f"Exported PDF report ({len(summary.rows)} rows, {summary.period_label}).",
    )
    db.commit()
    return StreamingResponse(
        iter([pdf_bytes]),
        media_type="application/pdf",
        headers={
            "Content-Disposition": 'attachment; filename="DinoSpeak_Payment_Report.pdf"',
            "Cache-Control": "private, no-store",
        },
    )


# ── HISTORICAL LEGACY LEDGER & MIGRATION POLICY PRESERVATION ─────────────────


@router.get("/admin/payments/transactions", response_model=list[AdminPaymentTransactionOut])
def admin_list_payment_ledger(
    course_id: int | None = Query(default=None, ge=1),
    payment_status: str | None = Query(default=None),
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> list[AdminPaymentTransactionOut]:
    ensure_default_courses_seeded(db)
    tx_rows = list(
        db.execute(select(CoursePaymentTransaction).order_by(CoursePaymentTransaction.created_at.desc(), CoursePaymentTransaction.id.desc()))
        .scalars()
        .all()
    )
    reg_stmt = select(CourseRegistration).where(CourseRegistration.status != "inactive")
    if course_id is not None:
        reg_stmt = reg_stmt.where(CourseRegistration.course_id == course_id)
    regs = list(db.execute(reg_stmt.order_by(CourseRegistration.registered_at.desc())).scalars().all())
    reg_by_id = {r.id: r for r in regs}
    reg_by_pair = {(r.student_id, r.course_id): r for r in regs}

    all_sids = {r.student_id for r in regs} | {t.student_id for t in tx_rows}
    all_cids = {r.course_id for r in regs} | {t.course_id for t in tx_rows}
    stu_map = (
        {s.id: s for s in db.execute(select(Student).where(Student.id.in_(all_sids))).scalars().all()}
        if all_sids
        else {}
    )
    crs_map = (
        {c.id: c for c in db.execute(select(Course).where(Course.id.in_(all_cids))).scalars().all()}
        if all_cids
        else {}
    )
    bids = {r.batch_id for r in regs if r.batch_id}
    batch_map = (
        {b.id: b for b in db.execute(select(CourseBatch).where(CourseBatch.id.in_(bids))).scalars().all()}
        if bids
        else {}
    )

    out: list[AdminPaymentTransactionOut] = []
    seen_reg_ids: set[int] = set()
    for tx in tx_rows:
        if course_id is not None and tx.course_id != course_id:
            continue
        reg = reg_by_id.get(tx.registration_id) if tx.registration_id else reg_by_pair.get((tx.student_id, tx.course_id))
        if reg:
            seen_reg_ids.add(reg.id)
        stu = stu_map.get(tx.student_id)
        crs = crs_map.get(tx.course_id)
        batch = batch_map.get(reg.batch_id) if reg and reg.batch_id else None
        pstat = (reg.payment_status if reg else tx.payment_status) or "pending"
        if payment_status and payment_status != "all" and pstat != payment_status:
            continue
        out.append(
            AdminPaymentTransactionOut(
                id=tx.id,
                registration_id=reg.id if reg else tx.registration_id,
                student_id=tx.student_id,
                student_code=_student_id_code(tx.student_id),
                student_name=stu.full_name if stu else f"Student #{tx.student_id}",
                course_id=tx.course_id,
                course_name=crs.name if crs else f"Course #{tx.course_id}",
                batch_id=batch.id if batch else None,
                batch_name=batch.batch_name if batch else None,
                razorpay_order_id=tx.razorpay_order_id,
                razorpay_payment_id=tx.razorpay_payment_id,
                amount_inr=int(tx.amount_paise or 0) // 100,
                currency=tx.currency or "INR",
                status=tx.payment_status,
                failure_reason=tx.gateway_error or None,
                refund_status=tx.refund_status or "none",
                enrollment_mode=(reg.enrollment_mode if reg else "paid_online") or "paid_online",
                payment_verified=bool(reg.payment_verified) if reg else (tx.verification_status == "verified"),
                payment_status=pstat,
                batch_allocation_status=(reg.status if reg else "waiting_batch"),
                created_at=tx.created_at,
                paid_at=tx.paid_at or tx.verified_at,
            )
        )

    for reg in regs:
        if reg.id in seen_reg_ids:
            continue
        pstat = reg.payment_status or "deferred"
        if payment_status and payment_status != "all" and pstat != payment_status:
            continue
        stu = stu_map.get(reg.student_id)
        crs = crs_map.get(reg.course_id)
        batch = batch_map.get(reg.batch_id) if reg.batch_id else None
        out.append(
            AdminPaymentTransactionOut(
                id=-(reg.id),
                registration_id=reg.id,
                student_id=reg.student_id,
                student_code=_student_id_code(reg.student_id),
                student_name=stu.full_name if stu else f"Student #{reg.student_id}",
                course_id=reg.course_id,
                course_name=crs.name if crs else f"Course #{reg.course_id}",
                batch_id=batch.id if batch else None,
                batch_name=batch.batch_name if batch else None,
                razorpay_order_id=reg.latest_order_id,
                razorpay_payment_id=reg.latest_payment_id,
                amount_inr=int(reg.fee_amount_snapshot or (crs.fee_amount if crs else 0) or 0),
                currency="INR",
                status=pstat,
                failure_reason=None,
                refund_status=reg.refund_status or "none",
                enrollment_mode=reg.enrollment_mode or "manual_unpaid",
                payment_verified=bool(reg.payment_verified),
                payment_status=pstat,
                batch_allocation_status=reg.status,
                created_at=reg.registered_at,
                paid_at=reg.paid_at,
            )
        )
    return out


@router.post("/admin/payments/migration-policy", response_model=AdminMigrationPolicyResponse)
def admin_apply_manual_enrollment_migration_policy(
    payload: AdminMigrationPolicyRequest,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> AdminMigrationPolicyResponse:
    stmt = select(CourseRegistration).where(
        CourseRegistration.enrollment_mode == "manual_unpaid",
        CourseRegistration.payment_verified.is_(False),
    )
    if payload.course_id is not None:
        stmt = stmt.where(CourseRegistration.course_id == payload.course_id)
    rows = list(db.execute(stmt).scalars().all())
    affected = 0
    for reg in rows:
        if payload.action == "grandfather_legacy_access":
            reg.payment_required = False
            reg.payment_status = "waived"
            affected += 1
        elif payload.action == "mark_legacy_payment_required":
            reg.payment_required = True
            reg.payment_status = "pending"
            affected += 1
    db.commit()
    return AdminMigrationPolicyResponse(
        affected_count=affected,
        action=payload.action,
        message=f"Updated {affected} existing manual enrollment record(s) with policy '{payload.action}'.",
    )


@router.patch("/admin/payments/transactions/{tx_id}/refund", response_model=dict)
def admin_update_refund_status(
    tx_id: int,
    payload: AdminRefundUpdateRequest,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> dict[str, Any]:
    tx = db.get(CoursePaymentTransaction, tx_id)
    if tx is None:
        raise HTTPException(status_code=404, detail="Historical transaction record not found.")
    tx.refund_status = payload.refund_status
    if tx.registration_id:
        reg = db.get(CourseRegistration, tx.registration_id)
        if reg is not None:
            reg.refund_status = payload.refund_status
    db.commit()
    return {
        "ok": True,
        "transaction_id": tx.id,
        "refund_status": tx.refund_status,
        "notes": payload.notes,
    }
