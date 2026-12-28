"""Business logic for DinoSpeak UPI QR, Offline Payments, Coupons, Verification, Receipts & Exports."""

from __future__ import annotations

import base64
from datetime import datetime, timedelta, timezone
from io import BytesIO
import re
from typing import Any
from urllib.parse import quote
from uuid import uuid4
from zoneinfo import ZoneInfo

from fastapi import HTTPException, status
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from PIL import Image, UnidentifiedImageError
import qrcode
import qrcode.image.svg
from reportlab.lib import colors as rl_colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas as rl_canvas
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.courses import Course, CourseBatch, CourseRegistration
from app.models.payments import (
    CouponReservation,
    CoursePaymentSubmission,
    DiscountCoupon,
    PaymentAuditLog,
    PaymentMediaBlob,
    PaymentReceipt,
    PaymentSettings,
)
from app.models.student import Student
from app.models.teacher import TeacherAccount
from app.schemas.payments import (
    AdminPaymentDashboardOut,
    AdminReportRowOut,
    AdminReportSummaryOut,
    CouponOut,
    PaymentAuditLogOut,
    PaymentReceiptOut,
    PaymentSubmissionOut,
    StudentCouponValidateOut,
    StudentCoursePaymentStatusOut,
    StudentPaymentConfigOut,
)
from app.services.courses_service import ensure_default_courses_seeded

IST_ZONE = ZoneInfo("Asia/Kolkata")
UPI_ID_REGEX = re.compile(r"^[a-zA-Z0-9._-]{2,80}@[a-zA-Z0-9.-]{2,40}$")
ALLOWED_IMAGE_CONTENT_TYPES = {"image/png", "image/jpeg", "image/jpg", "image/webp"}
MAX_PROOF_BYTES = 5 * 1024 * 1024  # 5 MB serverless-safe limit


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def fmt_ist(dt: datetime | None) -> str:
    if dt is None:
        return ""
    return _as_utc(dt).astimezone(IST_ZONE).strftime("%d %b %Y, %I:%M %p IST")


def student_code(student_id: int) -> str:
    return f"STD{student_id:04d}"


def normalize_utr(utr: str | None) -> str | None:
    cleaned = re.sub(r"\s+", "", (utr or "")).strip()
    if not cleaned:
        return None
    return cleaned.lower()


def validate_upi_id(upi_id: str) -> bool:
    return bool(UPI_ID_REGEX.match((upi_id or "").strip()))


def build_upi_deep_link(
    *,
    upi_id: str,
    account_holder_name: str,
    amount_inr: int,
    transaction_note: str,
) -> str:
    pa = quote((upi_id or "").strip(), safe="@._-")
    pn = quote((account_holder_name or "DinoSpeak Academy").strip()[:80], safe="")
    tn = quote((transaction_note or "DinoSpeak Course Fee").strip()[:80], safe="")
    amt = f"{max(1, int(amount_inr))}"
    return f"upi://pay?pa={pa}&pn={pn}&am={amt}&cu=INR&tn={tn}"


def generate_upi_qr_svg_data_uri(upi_uri: str) -> str:
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=8,
        border=2,
    )
    qr.add_data(upi_uri)
    qr.make(fit=True)
    img = qr.make_image(image_factory=qrcode.image.svg.SvgPathImage)
    buf = BytesIO()
    img.save(buf)
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/svg+xml;base64,{b64}"


def inspect_uploaded_image(raw: bytes, content_type: str, filename: str) -> tuple[str, int, int]:
    """Validate uploaded PNG/JPG/WEBP binary safely using Pillow and return (mime, width, height)."""
    if not raw or len(raw) == 0:
        raise HTTPException(status_code=400, detail="Uploaded image file is empty.")
    if len(raw) > MAX_PROOF_BYTES:
        raise HTTPException(status_code=413, detail="Image size must not exceed 5 MB.")
    try:
        with Image.open(BytesIO(raw)) as im:
            im.verify()
        with Image.open(BytesIO(raw)) as im2:
            fmt = (im2.format or "").upper()
            width, height = im2.size
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise HTTPException(
            status_code=400,
            detail="Invalid image file. Please upload a clear PNG, JPG, or WEBP image.",
        ) from exc

    mime_map = {
        "PNG": "image/png",
        "JPEG": "image/jpeg",
        "JPG": "image/jpeg",
        "WEBP": "image/webp",
    }
    resolved_mime = mime_map.get(fmt)
    if not resolved_mime:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported image format '{fmt}'. Allowed formats: PNG, JPG, WEBP.",
        )
    return resolved_mime, int(width), int(height)


def ensure_payment_settings(db: Session) -> PaymentSettings:
    cfg = db.get(PaymentSettings, 1)
    if cfg is None:
        cfg = PaymentSettings(
            id=1,
            institution_name="DinoSpeak Academy",
            account_holder_name="",
            upi_id="",
            online_upi_enabled=True,
            offline_payment_enabled=True,
        )
        db.add(cfg)
        db.commit()
        db.refresh(cfg)
    return cfg


def evaluate_online_upi_ready(cfg: PaymentSettings) -> tuple[bool, str | None]:
    if not cfg.online_upi_enabled:
        return False, "Online UPI payment is currently disabled by Admin. Please use Offline Payment if enabled."
    if not (cfg.upi_id or "").strip() or not validate_upi_id(cfg.upi_id):
        return False, "Online payment is temporarily unavailable. Please pay offline or contact Admin."
    return True, None


def serialize_student_payment_config(cfg: PaymentSettings) -> StudentPaymentConfigOut:
    ready, reason = evaluate_online_upi_ready(cfg)
    return StudentPaymentConfigOut(
        institution_name=cfg.institution_name or "DinoSpeak Academy",
        account_holder_name=cfg.account_holder_name or "",
        upi_id=cfg.upi_id or "",
        qr_configured=bool(cfg.qr_image_blob_id),
        qr_image_url=f"/api/v1/payments/qr-image/{cfg.qr_image_blob_id}" if cfg.qr_image_blob_id else None,
        qr_detected_upi_id=cfg.qr_detected_upi_id or "",
        qr_detected_fixed_amount=cfg.qr_detected_fixed_amount,
        qr_mismatch_warning=cfg.qr_mismatch_warning or "",
        online_upi_enabled=bool(cfg.online_upi_enabled),
        offline_payment_enabled=bool(cfg.offline_payment_enabled),
        online_upi_ready=ready,
        online_unavailable_reason=reason,
        payment_instructions=cfg.payment_instructions or "",
        receipt_footer_note=cfg.receipt_footer_note or "",
        razorpay_disabled=True,
    )


def log_payment_audit(
    db: Session,
    *,
    submission_id: int | None,
    actor_role: str,
    actor_id: str,
    action: str,
    detail: str,
    metadata: dict[str, Any] | None = None,
) -> PaymentAuditLog:
    row = PaymentAuditLog(
        submission_id=submission_id,
        actor_role=actor_role,
        actor_id=str(actor_id),
        action=action,
        detail=detail,
        metadata_json=metadata or {},
    )
    db.add(row)
    return row


# ── COUPON ENGINE ────────────────────────────────────────────────────────────


def expire_stale_reservations(db: Session) -> None:
    now = utc_now()
    stale = list(
        db.execute(
            select(CouponReservation).where(
                CouponReservation.status == "reserved",
                CouponReservation.expires_at < now,
            )
        ).scalars().all()
    )
    for res in stale:
        res.status = "expired"
        res.resolved_at = now
        coupon = db.get(DiscountCoupon, res.coupon_id)
        if coupon is not None:
            coupon.reserved_count = max(0, int(coupon.reserved_count or 0) - 1)


def coupon_computed_status(c: DiscountCoupon, now: datetime | None = None) -> str:
    now_dt = now or utc_now()
    if not c.is_active:
        return "inactive"
    exp = _as_utc(c.expires_at)
    if exp is not None and exp < now_dt:
        return "expired"
    start = _as_utc(c.starts_at)
    if start is not None and start > now_dt:
        return "scheduled"
    used_total = int(c.redeemed_count or 0) + int(c.reserved_count or 0)
    if c.max_total_uses is not None and used_total >= int(c.max_total_uses):
        return "exhausted"
    return "active"


def serialize_coupon(c: DiscountCoupon) -> CouponOut:
    return CouponOut(
        id=c.id,
        code=c.code,
        description=c.description or "",
        discount_type=c.discount_type,
        discount_value=int(c.discount_value or 0),
        applicable_course_ids=[int(x) for x in (c.applicable_course_ids_json or [])],
        starts_at=c.starts_at,
        expires_at=c.expires_at,
        max_total_uses=c.max_total_uses,
        max_uses_per_student=int(c.max_uses_per_student or 1),
        min_course_fee=int(c.min_course_fee or 0),
        allowed_student_ids=[int(x) for x in (c.allowed_student_ids_json or [])],
        reserved_count=int(c.reserved_count or 0),
        redeemed_count=int(c.redeemed_count or 0),
        is_active=bool(c.is_active),
        computed_status=coupon_computed_status(c),
        created_by_admin=c.created_by_admin or "admin",
        created_at=c.created_at,
        updated_at=c.updated_at,
    )


def evaluate_coupon_for_student(
    db: Session,
    *,
    student_id: int,
    course: Course,
    coupon_code: str,
) -> tuple[DiscountCoupon | None, StudentCouponValidateOut]:
    expire_stale_reservations(db)
    code_norm = (coupon_code or "").strip().upper()
    orig_fee = max(0, int(course.fee_amount or 0))
    if not code_norm:
        return None, StudentCouponValidateOut(
            valid=False,
            coupon_code="",
            original_fee_inr=orig_fee,
            final_payable_inr=orig_fee,
            message="Please enter a coupon code.",
        )

    c = db.execute(select(DiscountCoupon).where(DiscountCoupon.code == code_norm)).scalar_one_or_none()
    if c is None:
        return None, StudentCouponValidateOut(
            valid=False,
            coupon_code=code_norm,
            original_fee_inr=orig_fee,
            final_payable_inr=orig_fee,
            message="Invalid coupon code. Please verify and try again.",
        )

    now = utc_now()
    if not c.is_active:
        return None, StudentCouponValidateOut(
            valid=False,
            coupon_code=c.code,
            original_fee_inr=orig_fee,
            final_payable_inr=orig_fee,
            message="This coupon is currently inactive.",
        )

    start = _as_utc(c.starts_at)
    if start is not None and start > now:
        return None, StudentCouponValidateOut(
            valid=False,
            coupon_code=c.code,
            original_fee_inr=orig_fee,
            final_payable_inr=orig_fee,
            message="This coupon is not active yet.",
        )

    exp = _as_utc(c.expires_at)
    if exp is not None and exp < now:
        return None, StudentCouponValidateOut(
            valid=False,
            coupon_code=c.code,
            original_fee_inr=orig_fee,
            final_payable_inr=orig_fee,
            message="This coupon has expired.",
        )

    allowed_courses = [int(x) for x in (c.applicable_course_ids_json or [])]
    if allowed_courses and course.id not in allowed_courses:
        return None, StudentCouponValidateOut(
            valid=False,
            coupon_code=c.code,
            original_fee_inr=orig_fee,
            final_payable_inr=orig_fee,
            message="This coupon is not applicable to the selected course.",
        )

    allowed_students = [int(x) for x in (c.allowed_student_ids_json or [])]
    if allowed_students and student_id not in allowed_students:
        return None, StudentCouponValidateOut(
            valid=False,
            coupon_code=c.code,
            original_fee_inr=orig_fee,
            final_payable_inr=orig_fee,
            message="This coupon is restricted to specific eligible students.",
        )

    if orig_fee < int(c.min_course_fee or 0):
        return None, StudentCouponValidateOut(
            valid=False,
            coupon_code=c.code,
            original_fee_inr=orig_fee,
            final_payable_inr=orig_fee,
            message=f"Minimum course fee of ₹{c.min_course_fee} is required for this coupon.",
        )

    used_total = int(c.redeemed_count or 0) + int(c.reserved_count or 0)
    if c.max_total_uses is not None and used_total >= int(c.max_total_uses):
        return None, StudentCouponValidateOut(
            valid=False,
            coupon_code=c.code,
            original_fee_inr=orig_fee,
            final_payable_inr=orig_fee,
            message="This coupon has reached its maximum usage limit.",
        )

    stu_uses = int(
        db.execute(
            select(func.count(CouponReservation.id)).where(
                CouponReservation.coupon_id == c.id,
                CouponReservation.student_id == student_id,
                CouponReservation.status.in_(["reserved", "redeemed"]),
            )
        ).scalar_one()
    )
    if stu_uses >= int(c.max_uses_per_student or 1):
        return None, StudentCouponValidateOut(
            valid=False,
            coupon_code=c.code,
            original_fee_inr=orig_fee,
            final_payable_inr=orig_fee,
            message="You have already used this coupon up to its per-student limit.",
        )

    if c.discount_type == "percentage":
        pct = max(0, min(100, int(c.discount_value or 0)))
        disc = min(orig_fee, (orig_fee * pct) // 100)
    else:
        disc = min(orig_fee, max(0, int(c.discount_value or 0)))

    final_amt = max(0, orig_fee - disc)
    return c, StudentCouponValidateOut(
        valid=True,
        coupon_id=c.id,
        coupon_code=c.code,
        discount_type=c.discount_type,
        discount_value=int(c.discount_value or 0),
        original_fee_inr=orig_fee,
        discount_amount_inr=disc,
        final_payable_inr=final_amt,
        is_zero_fee=(final_amt == 0),
        message=(
            f"Coupon '{c.code}' applied! 100% covered (₹0 payable)."
            if final_amt == 0
            else f"Coupon '{c.code}' applied! You save ₹{disc}."
        ),
    )


def reserve_coupon_for_submission(
    db: Session,
    *,
    coupon: DiscountCoupon,
    student_id: int,
    course_id: int,
    submission_id: int,
) -> CouponReservation:
    if db.bind and db.bind.dialect.name == "postgresql":
        db.execute(select(DiscountCoupon).where(DiscountCoupon.id == coupon.id).with_for_update()).scalar_one()
    else:
        db.refresh(coupon)

    used_total = int(coupon.redeemed_count or 0) + int(coupon.reserved_count or 0)
    if coupon.max_total_uses is not None and used_total >= int(coupon.max_total_uses):
        raise HTTPException(status_code=409, detail="Coupon usage limit was just exhausted. Please try without coupon.")

    coupon.reserved_count = int(coupon.reserved_count or 0) + 1
    res = CouponReservation(
        coupon_id=coupon.id,
        student_id=student_id,
        course_id=course_id,
        submission_id=submission_id,
        status="reserved",
        expires_at=utc_now() + timedelta(days=30),
    )
    db.add(res)
    return res


def _resolve_coupon_reservation(db: Session, submission_id: int, *, target_status: str) -> None:
    res = db.execute(
        select(CouponReservation).where(
            CouponReservation.submission_id == submission_id,
            CouponReservation.status == "reserved",
        )
    ).scalar_one_or_none()
    if res is None:
        return
    now = utc_now()
    res.status = target_status
    res.resolved_at = now
    coupon = db.get(DiscountCoupon, res.coupon_id)
    if coupon is not None:
        coupon.reserved_count = max(0, int(coupon.reserved_count or 0) - 1)
        if target_status == "redeemed":
            coupon.redeemed_count = int(coupon.redeemed_count or 0) + 1


# ── SUBMISSION & SERIALIZATION HELPERS ───────────────────────────────────────


def serialize_submission(db: Session, sub: CoursePaymentSubmission) -> PaymentSubmissionOut:
    stu = db.get(Student, sub.student_id)
    crs = db.get(Course, sub.course_id)
    reg = db.get(CourseRegistration, sub.registration_id) if sub.registration_id else None
    batch = db.get(CourseBatch, reg.batch_id) if reg and reg.batch_id else None
    teacher = db.get(TeacherAccount, batch.teacher_id) if batch and batch.teacher_id else None

    return PaymentSubmissionOut(
        id=sub.id,
        payment_reference=sub.payment_reference,
        student_id=sub.student_id,
        student_code=student_code(sub.student_id),
        student_name=stu.full_name if stu else f"Student #{sub.student_id}",
        student_email=stu.email if stu else None,
        student_phone=stu.phone_number if stu else "",
        student_class_level=int(stu.class_level) if stu else 1,
        course_id=sub.course_id,
        course_code=crs.code if crs else "",
        course_name=crs.name if crs else f"Course #{sub.course_id}",
        tamil_course_name=(crs.tamil_name or crs.name) if crs else "",
        registration_id=sub.registration_id,
        original_fee_inr=int(sub.original_fee_inr or 0),
        coupon_id=sub.coupon_id,
        coupon_code=sub.coupon_code,
        discount_amount_inr=int(sub.discount_amount_inr or 0),
        final_payable_inr=int(sub.final_payable_inr or 0),
        reported_paid_inr=int(sub.reported_paid_inr or 0),
        verified_received_inr=sub.verified_received_inr,
        payment_channel=sub.payment_channel,
        payment_method=sub.payment_method,
        upi_transaction_id=sub.upi_transaction_id,
        payment_date=sub.payment_date or "",
        paid_to_staff=sub.paid_to_staff or "",
        offline_receipt_number=sub.offline_receipt_number or "",
        student_remarks=sub.student_remarks or "",
        proof_blob_id=sub.proof_blob_id,
        proof_filename=sub.proof_filename or "",
        proof_url=f"/api/v1/payments/proof/{sub.id}" if sub.proof_blob_id else None,
        verification_status=sub.verification_status,
        checklist={str(k): bool(v) for k, v in (sub.checklist_json or {}).items()},
        verified_by_admin=sub.verified_by_admin,
        verified_at=sub.verified_at,
        admin_remarks=sub.admin_remarks or "",
        rejection_reason=sub.rejection_reason or "",
        receipt_number=sub.receipt_number,
        receipt_url=f"/api/v1/payments/receipt/{sub.receipt_number}/pdf" if sub.receipt_number else None,
        recorded_by_admin=bool(sub.recorded_by_admin),
        registration_status=reg.status if reg else None,
        batch_id=batch.id if batch else None,
        batch_code=batch.batch_code if batch else None,
        batch_name=batch.batch_name if batch else None,
        teacher_name=teacher.full_name if teacher else None,
        submitted_at=sub.submitted_at,
        created_at=sub.created_at,
    )


def serialize_receipt(db: Session, rec: PaymentReceipt) -> PaymentReceiptOut:
    stu = db.get(Student, rec.student_id)
    crs = db.get(Course, rec.course_id)
    sub = db.get(CoursePaymentSubmission, rec.submission_id)
    cfg = ensure_payment_settings(db)
    return PaymentReceiptOut(
        id=rec.id,
        receipt_number=rec.receipt_number,
        submission_id=rec.submission_id,
        payment_reference=sub.payment_reference if sub else rec.receipt_number,
        student_id=rec.student_id,
        student_code=student_code(rec.student_id),
        student_name=stu.full_name if stu else f"Student #{rec.student_id}",
        student_class_level=int(stu.class_level) if stu else 1,
        student_email=stu.email if stu else None,
        student_phone=stu.phone_number if stu else "",
        course_id=rec.course_id,
        course_name=crs.name if crs else f"Course #{rec.course_id}",
        original_fee_inr=int(rec.original_fee_inr or 0),
        coupon_code=rec.coupon_code,
        discount_amount_inr=int(rec.discount_amount_inr or 0),
        final_payable_inr=int(rec.final_payable_inr or 0),
        verified_received_inr=int(rec.verified_received_inr or 0),
        payment_channel=rec.payment_channel,
        payment_method=rec.payment_method,
        transaction_reference=rec.transaction_reference or "",
        payment_date=rec.payment_date or "",
        verified_at=rec.verified_at,
        verified_by_admin=rec.verified_by_admin,
        institution_name=rec.institution_name or cfg.institution_name or "DinoSpeak Academy",
        footer_note=cfg.receipt_footer_note or "Official payment receipt verified by DinoSpeak Administration.",
        download_pdf_url=f"/api/v1/payments/receipt/{rec.receipt_number}/pdf",
        issued_at=rec.issued_at,
    )


def get_student_course_payment_status(
    db: Session,
    *,
    student_id: int,
    course: Course,
) -> StudentCoursePaymentStatusOut:
    reg = db.execute(
        select(CourseRegistration).where(
            CourseRegistration.student_id == student_id,
            CourseRegistration.course_id == course.id,
        )
    ).scalar_one_or_none()
    latest_sub = db.execute(
        select(CoursePaymentSubmission)
        .where(
            CoursePaymentSubmission.student_id == student_id,
            CoursePaymentSubmission.course_id == course.id,
        )
        .order_by(CoursePaymentSubmission.id.desc())
        .limit(1)
    ).scalar_one_or_none()

    rec = None
    if latest_sub is not None and latest_sub.verification_status == "verified":
        rec = db.execute(
            select(PaymentReceipt).where(PaymentReceipt.submission_id == latest_sub.id)
        ).scalar_one_or_none()

    batch = db.get(CourseBatch, reg.batch_id) if reg and reg.batch_id else None
    teacher = db.get(TeacherAccount, batch.teacher_id) if batch and batch.teacher_id else None

    if reg and reg.status == "enrolled" and reg.authorized_by_admin and reg.payment_verified:
        stage = "enrolled"
    elif latest_sub is not None and latest_sub.verification_status == "verified":
        stage = "enrolled" if (reg and reg.status == "enrolled" and reg.authorized_by_admin) else "verified_waiting_batch"
    elif latest_sub is not None and latest_sub.verification_status == "pending_verification":
        stage = "pending_verification"
    elif latest_sub is not None and latest_sub.verification_status == "rejected":
        stage = "rejected"
    elif reg is not None and reg.enrollment_mode == "manual_unpaid" and reg.status in ("waiting_batch", "enrolled"):
        stage = "legacy_unpaid"
    elif reg is not None:
        stage = "payment_required"
    else:
        stage = "not_enrolled"

    can_resubmit = stage in ("not_enrolled", "payment_required", "rejected", "legacy_unpaid")
    can_join_live = bool(stage == "enrolled" and batch is not None and batch.status == "active")

    return StudentCoursePaymentStatusOut(
        course_id=course.id,
        course_code=course.code,
        course_name=course.name,
        tamil_course_name=course.tamil_name or course.name,
        enrollment_stage=stage,
        registration_id=reg.id if reg else None,
        registration_status=reg.status if reg else None,
        payment_status=reg.payment_status if reg else None,
        payment_verified=bool(reg.payment_verified) if reg else False,
        batch_id=batch.id if batch else None,
        batch_code=batch.batch_code if batch else None,
        batch_name=batch.batch_name if batch else None,
        teacher_name=teacher.full_name if teacher else None,
        latest_submission=serialize_submission(db, latest_sub) if latest_sub else None,
        receipt=serialize_receipt(db, rec) if rec else None,
        can_resubmit=can_resubmit,
        can_join_live=can_join_live,
    )


def _check_duplicate_utr(db: Session, norm_utr: str | None) -> None:
    if not norm_utr:
        return
    dup = db.execute(
        select(CoursePaymentSubmission).where(
            CoursePaymentSubmission.upi_transaction_id_norm == norm_utr,
            CoursePaymentSubmission.verification_status.in_(["pending_verification", "verified"]),
        )
    ).scalar_one_or_none()
    if dup is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This UTR / Transaction Reference has already been submitted or verified.",
        )


def _check_existing_active_submission(db: Session, student_id: int, course_id: int) -> CoursePaymentSubmission | None:
    active = db.execute(
        select(CoursePaymentSubmission).where(
            CoursePaymentSubmission.student_id == student_id,
            CoursePaymentSubmission.course_id == course_id,
            CoursePaymentSubmission.verification_status.in_(["pending_verification", "verified"]),
        )
    ).scalar_one_or_none()
    return active


def _upsert_course_registration_for_submission(
    db: Session,
    *,
    student_id: int,
    course_id: int,
    enrollment_mode: str,
    final_payable_inr: int,
    payment_reference: str,
    latest_tx_id: str | None,
) -> CourseRegistration:
    reg = db.execute(
        select(CourseRegistration).where(
            CourseRegistration.student_id == student_id,
            CourseRegistration.course_id == course_id,
        )
    ).scalar_one_or_none()
    if reg is None:
        reg = CourseRegistration(
            student_id=student_id,
            course_id=course_id,
            status="pending_verification",
            batch_id=None,
            authorized_by_admin=False,
            payment_required=True,
            payment_verified=False,
            enrollment_mode=enrollment_mode,
            payment_status="pending_verification",
            refund_status="none",
            fee_amount_snapshot=final_payable_inr,
            payment_reference=payment_reference,
            latest_payment_id=latest_tx_id,
        )
        db.add(reg)
        db.flush()
        return reg

    # Preserve already-allocated batch if upgrading a legacy manual_unpaid enrollment via payment
    if reg.status not in ("enrolled",):
        reg.status = "pending_verification"
        reg.authorized_by_admin = False
        reg.batch_id = None
    reg.payment_required = True
    reg.payment_verified = False
    reg.enrollment_mode = enrollment_mode
    reg.payment_status = "pending_verification"
    reg.fee_amount_snapshot = final_payable_inr
    reg.payment_reference = payment_reference
    reg.latest_payment_id = latest_tx_id
    db.flush()
    return reg


def submit_payment_tx(
    db: Session,
    *,
    student_id: int,
    course_id: int,
    payment_channel: str,
    payment_method: str,
    upi_transaction_id: str | None = None,
    payment_date: str = "",
    paid_to_staff: str = "",
    offline_receipt_number: str = "",
    reported_paid_inr: int = 0,
    proof_blob_id: int | None = None,
    coupon_code: str | None = None,
    student_remarks: str = "",
    admin_remarks: str = "",
    idempotency_key: str | None = None,
    recorded_by_admin: bool = False,
    actor_id: str = "",
) -> CoursePaymentSubmission:
    ensure_default_courses_seeded(db)
    cfg = ensure_payment_settings(db)

    if idempotency_key and idempotency_key.strip():
        existing_idem = db.execute(
            select(CoursePaymentSubmission).where(
                CoursePaymentSubmission.idempotency_key == idempotency_key.strip()
            )
        ).scalar_one_or_none()
        if existing_idem is not None:
            return existing_idem

    course = db.get(Course, course_id)
    if course is None or not course.is_active:
        raise HTTPException(status_code=404, detail="Course not found or inactive.")
    stu = db.get(Student, student_id)
    if stu is None:
        raise HTTPException(status_code=404, detail="Student account not found.")

    active_sub = _check_existing_active_submission(db, student_id, course_id)
    if active_sub is not None:
        if active_sub.verification_status == "verified":
            raise HTTPException(status_code=409, detail="Payment for this course is already verified.")
        raise HTTPException(
            status_code=409,
            detail="A payment submission for this course is already pending Admin verification.",
        )

    if payment_channel == "online_upi":
        ready, reason = evaluate_online_upi_ready(cfg)
        if not ready:
            raise HTTPException(status_code=503, detail=reason or "Online UPI payment is unavailable.")
    elif payment_channel == "offline_institution" and not recorded_by_admin and not cfg.offline_payment_enabled:
        raise HTTPException(status_code=403, detail="Offline payment submission is currently disabled by Admin.")

    orig_fee = max(0, int(course.fee_amount or 0))
    coupon: DiscountCoupon | None = None
    disc_amt = 0
    final_amt = orig_fee
    if coupon_code and coupon_code.strip():
        coupon, res_eval = evaluate_coupon_for_student(
            db, student_id=student_id, course=course, coupon_code=coupon_code
        )
        if not res_eval.valid or coupon is None:
            raise HTTPException(status_code=400, detail=res_eval.message)
        disc_amt = res_eval.discount_amount_inr
        final_amt = res_eval.final_payable_inr

    if payment_channel == "zero_fee_coupon" and final_amt != 0:
        raise HTTPException(
            status_code=400,
            detail=f"Payable amount is ₹{final_amt}. Zero-fee submission is only allowed when payable total is ₹0.",
        )
    if payment_channel != "zero_fee_coupon" and final_amt > 0 and int(reported_paid_inr) != final_amt and not recorded_by_admin:
        # Enforce honest payment reporting matching server-calculated payable amount
        raise HTTPException(
            status_code=400,
            detail=f"Paid amount must match the final payable fee of ₹{final_amt}.",
        )

    utr_clean = (upi_transaction_id or "").strip() or None
    utr_norm = normalize_utr(utr_clean)
    if payment_channel == "online_upi" and not utr_clean:
        raise HTTPException(status_code=400, detail="UPI Transaction ID / UTR is required.")
    if payment_channel == "offline_institution" and payment_method in ("direct_upi", "bank_transfer") and not utr_clean and not offline_receipt_number.strip():
        raise HTTPException(
            status_code=400,
            detail="Transaction / Reference number or offline receipt number is required for Direct UPI or Bank Transfer.",
        )

    _check_duplicate_utr(db, utr_norm)

    proof_blob: PaymentMediaBlob | None = None
    if proof_blob_id is not None:
        proof_blob = db.get(PaymentMediaBlob, proof_blob_id)
        if proof_blob is None:
            raise HTTPException(status_code=404, detail="Uploaded payment proof file was not found.")
    elif payment_channel == "online_upi":
        raise HTTPException(status_code=400, detail="Payment screenshot upload is required for Online UPI verification.")

    pay_ref = f"PAY-{utc_now().strftime('%Y%m%d')}-{uuid4().hex[:8].upper()}"
    enr_mode = "paid_online" if payment_channel == "online_upi" else ("zero_fee_coupon" if payment_channel == "zero_fee_coupon" else "paid_offline")

    reg = _upsert_course_registration_for_submission(
        db,
        student_id=student_id,
        course_id=course_id,
        enrollment_mode=enr_mode,
        final_payable_inr=final_amt,
        payment_reference=pay_ref,
        latest_tx_id=utr_clean,
    )

    now = utc_now()
    sub = CoursePaymentSubmission(
        payment_reference=pay_ref,
        idempotency_key=idempotency_key.strip() if idempotency_key and idempotency_key.strip() else None,
        student_id=student_id,
        course_id=course_id,
        registration_id=reg.id,
        original_fee_inr=orig_fee,
        coupon_id=coupon.id if coupon else None,
        coupon_code=coupon.code if coupon else None,
        discount_amount_inr=disc_amt,
        final_payable_inr=final_amt,
        reported_paid_inr=0 if payment_channel == "zero_fee_coupon" else int(reported_paid_inr),
        verified_received_inr=None,
        payment_channel=payment_channel,
        payment_method=payment_method,
        upi_transaction_id=utr_clean,
        upi_transaction_id_norm=utr_norm,
        payment_date=payment_date.strip() or now.astimezone(IST_ZONE).strftime("%Y-%m-%d"),
        paid_to_staff=paid_to_staff.strip(),
        offline_receipt_number=offline_receipt_number.strip(),
        student_remarks=student_remarks.strip(),
        proof_blob_id=proof_blob.id if proof_blob else None,
        proof_filename=proof_blob.filename if proof_blob else "",
        verification_status="pending_verification",
        checklist_json={},
        admin_remarks=admin_remarks.strip(),
        recorded_by_admin=recorded_by_admin,
        submitted_at=now,
    )
    db.add(sub)
    db.flush()

    if coupon is not None:
        reserve_coupon_for_submission(
            db,
            coupon=coupon,
            student_id=student_id,
            course_id=course_id,
            submission_id=sub.id,
        )

    log_payment_audit(
        db,
        submission_id=sub.id,
        actor_role="admin" if recorded_by_admin else "student",
        actor_id=actor_id or str(student_id),
        action="payment_submitted",
        detail=f"{payment_channel} ({payment_method}) submission {pay_ref} for course #{course_id} payable ₹{final_amt}.",
        metadata={
            "course_id": course_id,
            "student_id": student_id,
            "coupon_code": coupon.code if coupon else None,
            "final_payable_inr": final_amt,
        },
    )
    return sub


def verify_and_approve_submission_tx(
    db: Session,
    *,
    submission_id: int,
    admin_username: str,
    verified_received_inr: int | None,
    checklist: dict[str, bool],
    admin_remarks: str = "",
) -> CoursePaymentSubmission:
    sub = db.get(CoursePaymentSubmission, submission_id)
    if sub is None:
        raise HTTPException(status_code=404, detail="Payment submission not found.")

    if sub.verification_status == "verified":
        return sub

    if sub.verification_status != "pending_verification":
        raise HTTPException(
            status_code=400,
            detail=f"Only pending verification submissions can be approved (current: {sub.verification_status}).",
        )

    required_checks = ("amount_verified", "reference_verified", "method_verified")
    if not all(bool(checklist.get(k)) for k in required_checks):
        raise HTTPException(
            status_code=400,
            detail="Please confirm all three verification checklist items before approving.",
        )

    received_amt = int(sub.final_payable_inr if verified_received_inr is None else verified_received_inr)
    if sub.final_payable_inr > 0 and received_amt <= 0:
        raise HTTPException(status_code=400, detail="Verified received amount must be greater than ₹0.")
    if sub.final_payable_inr == 0 and received_amt != 0:
        raise HTTPException(status_code=400, detail="Verified received amount must be ₹0 for 100% coupon submissions.")

    now = utc_now()
    cfg = ensure_payment_settings(db)
    receipt_no = sub.receipt_number or f"RCPT-{now.astimezone(IST_ZONE).strftime('%Y%m')}-{sub.id:05d}"

    sub.verification_status = "verified"
    sub.verified_received_inr = received_amt
    sub.checklist_json = {k: bool(v) for k, v in checklist.items()}
    sub.verified_by_admin = admin_username
    sub.verified_at = now
    if admin_remarks.strip():
        sub.admin_remarks = admin_remarks.strip()
    sub.rejection_reason = ""
    sub.receipt_number = receipt_no

    _resolve_coupon_reservation(db, sub.id, target_status="redeemed")

    reg = db.get(CourseRegistration, sub.registration_id) if sub.registration_id else None
    if reg is None:
        reg = db.execute(
            select(CourseRegistration).where(
                CourseRegistration.student_id == sub.student_id,
                CourseRegistration.course_id == sub.course_id,
            )
        ).scalar_one_or_none()
    if reg is not None:
        reg.payment_required = True
        reg.payment_verified = True
        reg.payment_status = "waived" if sub.final_payable_inr == 0 else "paid"
        reg.payment_reference = receipt_no
        reg.latest_payment_id = sub.upi_transaction_id or sub.payment_reference
        reg.paid_at = now
        if reg.status != "enrolled":
            reg.status = "waiting_batch"
            reg.authorized_by_admin = False
        sub.registration_id = reg.id

    existing_rec = db.execute(
        select(PaymentReceipt).where(PaymentReceipt.submission_id == sub.id)
    ).scalar_one_or_none()
    if existing_rec is None:
        db.add(
            PaymentReceipt(
                receipt_number=receipt_no,
                submission_id=sub.id,
                student_id=sub.student_id,
                course_id=sub.course_id,
                registration_id=sub.registration_id,
                original_fee_inr=int(sub.original_fee_inr or 0),
                coupon_code=sub.coupon_code,
                discount_amount_inr=int(sub.discount_amount_inr or 0),
                final_payable_inr=int(sub.final_payable_inr or 0),
                verified_received_inr=received_amt,
                payment_channel=sub.payment_channel,
                payment_method=sub.payment_method,
                transaction_reference=sub.upi_transaction_id or sub.offline_receipt_number or sub.payment_reference,
                payment_date=sub.payment_date or "",
                verified_at=now,
                verified_by_admin=admin_username,
                institution_name=cfg.institution_name or "DinoSpeak Academy",
            )
        )

    log_payment_audit(
        db,
        submission_id=sub.id,
        actor_role="admin",
        actor_id=admin_username,
        action="payment_verified",
        detail=f"Verified payment {sub.payment_reference} (₹{received_amt}) and issued receipt {receipt_no}.",
        metadata={"receipt_number": receipt_no, "verified_received_inr": received_amt},
    )
    return sub


def reject_submission_tx(
    db: Session,
    *,
    submission_id: int,
    admin_username: str,
    rejection_reason: str,
    admin_remarks: str = "",
) -> CoursePaymentSubmission:
    sub = db.get(CoursePaymentSubmission, submission_id)
    if sub is None:
        raise HTTPException(status_code=404, detail="Payment submission not found.")
    if sub.verification_status == "verified":
        raise HTTPException(status_code=409, detail="Already verified payment cannot be rejected.")
    if sub.verification_status == "rejected":
        return sub

    reason = rejection_reason.strip()
    if len(reason) < 3:
        raise HTTPException(status_code=400, detail="Please enter a clear rejection reason.")

    sub.verification_status = "rejected"
    sub.rejection_reason = reason
    if admin_remarks.strip():
        sub.admin_remarks = admin_remarks.strip()
    sub.verified_by_admin = admin_username
    sub.verified_at = utc_now()

    _resolve_coupon_reservation(db, sub.id, target_status="released")

    reg = db.get(CourseRegistration, sub.registration_id) if sub.registration_id else None
    if reg is not None and reg.status != "enrolled":
        reg.payment_verified = False
        reg.authorized_by_admin = False
        reg.payment_status = "rejected"
        reg.status = "payment_rejected"

    log_payment_audit(
        db,
        submission_id=sub.id,
        actor_role="admin",
        actor_id=admin_username,
        action="payment_rejected",
        detail=f"Rejected payment {sub.payment_reference}: {reason}",
        metadata={"rejection_reason": reason},
    )
    return sub


# ── DASHBOARD & REPORT QUERIES + EXPORTS ─────────────────────────────────────


def build_admin_payment_dashboard(db: Session) -> AdminPaymentDashboardOut:
    subs = list(
        db.execute(select(CoursePaymentSubmission).order_by(CoursePaymentSubmission.id.desc())).scalars().all()
    )
    verified = [s for s in subs if s.verification_status == "verified"]
    pending = [s for s in subs if s.verification_status == "pending_verification"]
    rejected = [s for s in subs if s.verification_status == "rejected"]

    online_ver = [s for s in verified if s.payment_channel == "online_upi"]
    offline_ver = [s for s in verified if s.payment_channel == "offline_institution"]
    zero_ver = [s for s in verified if s.payment_channel == "zero_fee_coupon"]

    waiting_paid_cnt = int(
        db.execute(
            select(func.count(CourseRegistration.id)).where(
                CourseRegistration.payment_verified.is_(True),
                CourseRegistration.status == "waiting_batch",
            )
        ).scalar_one()
    )
    unpaid_legacy_cnt = int(
        db.execute(
            select(func.count(CourseRegistration.id)).where(
                CourseRegistration.payment_verified.is_(False),
                CourseRegistration.enrollment_mode == "manual_unpaid",
                CourseRegistration.status.in_(["waiting_batch", "enrolled"]),
            )
        ).scalar_one()
    )
    active_coupons_cnt = 0
    now = utc_now()
    for c in db.execute(select(DiscountCoupon)).scalars().all():
        if coupon_computed_status(c, now) == "active":
            active_coupons_cnt += 1

    return AdminPaymentDashboardOut(
        total_verified_received_inr=sum(int(s.verified_received_inr or 0) for s in verified),
        pending_count=len(pending),
        verified_count=len(verified),
        rejected_count=len(rejected),
        online_verified_inr=sum(int(s.verified_received_inr or 0) for s in online_ver),
        online_verified_count=len(online_ver),
        offline_verified_inr=sum(int(s.verified_received_inr or 0) for s in offline_ver),
        offline_verified_count=len(offline_ver),
        zero_fee_verified_count=len(zero_ver),
        total_verified_discount_inr=sum(int(s.discount_amount_inr or 0) for s in verified),
        waiting_batch_paid_count=waiting_paid_cnt,
        unpaid_legacy_count=unpaid_legacy_cnt,
        active_coupons_count=active_coupons_cnt,
        recent_pending=[serialize_submission(db, s) for s in pending[:8]],
        recent_verified=[serialize_submission(db, s) for s in verified[:8]],
    )


def build_report_summary(
    db: Session,
    *,
    date_from: str | None = None,
    date_to: str | None = None,
    preset: str = "all",
    course_id: int | None = None,
    student_id: int | None = None,
    payment_channel: str | None = None,
    payment_method: str | None = None,
    verification_status: str | None = None,
    coupon_only: bool = False,
) -> AdminReportSummaryOut:
    cfg = ensure_payment_settings(db)
    now = utc_now()
    now_ist = now.astimezone(IST_ZONE)
    start_dt: datetime | None = None
    end_dt: datetime | None = None
    period_label = "All Dates"

    if preset == "daily":
        start_dt = now_ist.replace(hour=0, minute=0, second=0, microsecond=0).astimezone(timezone.utc)
        period_label = f"Today ({now_ist.strftime('%d %b %Y')})"
    elif preset == "weekly":
        start_dt = (now_ist - timedelta(days=6)).replace(hour=0, minute=0, second=0, microsecond=0).astimezone(timezone.utc)
        period_label = f"Last 7 Days ({(now_ist - timedelta(days=6)).strftime('%d %b')} - {now_ist.strftime('%d %b %Y')})"
    elif preset == "monthly":
        start_dt = now_ist.replace(day=1, hour=0, minute=0, second=0, microsecond=0).astimezone(timezone.utc)
        period_label = f"This Month ({now_ist.strftime('%B %Y')})"

    if date_from:
        try:
            d1 = datetime.strptime(date_from.strip(), "%Y-%m-%d").replace(tzinfo=IST_ZONE).astimezone(timezone.utc)
            start_dt = d1
            period_label = f"{date_from} to {date_to or 'Now'}"
        except ValueError:
            pass
    if date_to:
        try:
            d2 = (
                datetime.strptime(date_to.strip(), "%Y-%m-%d")
                .replace(hour=23, minute=59, second=59, tzinfo=IST_ZONE)
                .astimezone(timezone.utc)
            )
            end_dt = d2
            period_label = f"{date_from or 'Start'} to {date_to}"
        except ValueError:
            pass

    stmt = select(CoursePaymentSubmission)
    if course_id is not None:
        stmt = stmt.where(CoursePaymentSubmission.course_id == course_id)
    if student_id is not None:
        stmt = stmt.where(CoursePaymentSubmission.student_id == student_id)
    if payment_channel and payment_channel != "all":
        stmt = stmt.where(CoursePaymentSubmission.payment_channel == payment_channel)
    if payment_method and payment_method != "all":
        stmt = stmt.where(CoursePaymentSubmission.payment_method == payment_method)
    if verification_status and verification_status != "all":
        stmt = stmt.where(CoursePaymentSubmission.verification_status == verification_status)
    if coupon_only:
        stmt = stmt.where(CoursePaymentSubmission.coupon_id.is_not(None))
    if start_dt is not None:
        stmt = stmt.where(CoursePaymentSubmission.created_at >= start_dt)
    if end_dt is not None:
        stmt = stmt.where(CoursePaymentSubmission.created_at <= end_dt)

    subs = list(db.execute(stmt.order_by(CoursePaymentSubmission.id.desc())).scalars().all())

    rows: list[AdminReportRowOut] = []
    tot_ver = 0
    on_ver = 0
    off_ver = 0
    tot_disc = 0
    ver_cnt = 0
    pend_cnt = 0
    rej_cnt = 0
    coup_cnt = 0

    for s in subs:
        dto = serialize_submission(db, s)
        rows.append(
            AdminReportRowOut(
                payment_reference=dto.payment_reference,
                receipt_number=dto.receipt_number or "",
                student_id=dto.student_id,
                student_code=dto.student_code,
                student_name=dto.student_name,
                student_phone=dto.student_phone,
                course_name=dto.course_name,
                payment_channel=dto.payment_channel,
                payment_method=dto.payment_method,
                upi_transaction_id=dto.upi_transaction_id or "",
                paid_to_staff=dto.paid_to_staff or "",
                original_fee_inr=dto.original_fee_inr,
                coupon_code=dto.coupon_code or "",
                discount_amount_inr=dto.discount_amount_inr,
                final_payable_inr=dto.final_payable_inr,
                verified_received_inr=dto.verified_received_inr,
                verification_status=dto.verification_status,
                payment_date=dto.payment_date,
                verified_at=dto.verified_at,
                verified_by_admin=dto.verified_by_admin or "",
                batch_name=dto.batch_name or ("Waiting Batch" if dto.registration_status == "waiting_batch" else ""),
            )
        )
        if s.verification_status == "verified":
            ver_cnt += 1
            amt = int(s.verified_received_inr or 0)
            tot_ver += amt
            tot_disc += int(s.discount_amount_inr or 0)
            if s.payment_channel == "online_upi":
                on_ver += amt
            elif s.payment_channel == "offline_institution":
                off_ver += amt
            if s.coupon_id:
                coup_cnt += 1
        elif s.verification_status == "pending_verification":
            pend_cnt += 1
        elif s.verification_status == "rejected":
            rej_cnt += 1

    unpaid_cnt = int(
        db.execute(
            select(func.count(CourseRegistration.id)).where(
                CourseRegistration.payment_verified.is_(False),
                CourseRegistration.status.in_(["waiting_batch", "enrolled", "pending_payment", "payment_rejected"]),
            )
        ).scalar_one()
    )

    return AdminReportSummaryOut(
        generated_at=now,
        institution_name=cfg.institution_name or "DinoSpeak Academy",
        period_label=period_label,
        total_verified_inr=tot_ver,
        online_verified_inr=on_ver,
        offline_verified_inr=off_ver,
        total_discount_inr=tot_disc,
        verified_count=ver_cnt,
        pending_count=pend_cnt,
        rejected_count=rej_cnt,
        unpaid_requests_count=unpaid_cnt,
        coupon_redemption_count=coup_cnt,
        offline_snapshot_notice=(
            "This exported file is an offline snapshot generated at "
            f"{fmt_ist(now)}. Live records remain on the server; new changes after export are not reflected automatically."
        ),
        rows=rows,
    )


def build_excel_report(summary: AdminReportSummaryOut) -> bytes:
    wb = Workbook()
    ws_sum = wb.active
    ws_sum.title = "Summary"
    header_fill = PatternFill(start_color="065F46", end_color="065F46", fill_type="solid")
    sub_fill = PatternFill(start_color="ECFDF5", end_color="ECFDF5", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True, size=11)
    bold_font = Font(bold=True, size=11)

    ws_sum["A1"] = f"{summary.institution_name} — Payment Report Summary"
    ws_sum["A1"].font = Font(bold=True, size=14, color="064E3B")
    ws_sum["A2"] = f"Period: {summary.period_label} | Generated: {fmt_ist(summary.generated_at)}"
    ws_sum["A3"] = summary.offline_snapshot_notice

    metrics = [
        ("Total Verified Collection (INR)", summary.total_verified_inr),
        ("Online UPI Verified Collection (INR)", summary.online_verified_inr),
        ("Offline Verified Collection (INR)", summary.offline_verified_inr),
        ("Total Verified Discounts (INR)", summary.total_discount_inr),
        ("Verified Submissions Count", summary.verified_count),
        ("Pending Verification Count", summary.pending_count),
        ("Rejected Submissions Count", summary.rejected_count),
        ("Unpaid / Pending Enrollment Requests", summary.unpaid_requests_count),
        ("Verified Coupon Redemptions", summary.coupon_redemption_count),
    ]
    ws_sum.append([])
    ws_sum.append(["Metric", "Value"])
    for cell in ws_sum[5]:
        cell.fill = header_fill
        cell.font = header_font
    for k, v in metrics:
        ws_sum.append([k, v])
    ws_sum.column_dimensions["A"].width = 44
    ws_sum.column_dimensions["B"].width = 24

    ws = wb.create_sheet("Payment Records")
    headers = [
        "Payment Ref",
        "Receipt No",
        "Student Code",
        "Student Name",
        "Phone",
        "Course",
        "Channel",
        "Method",
        "UTR / Ref",
        "Staff Collected",
        "Orig Fee (INR)",
        "Coupon",
        "Discount (INR)",
        "Payable (INR)",
        "Verified Received (INR)",
        "Status",
        "Payment Date",
        "Verified At (IST)",
        "Verified By",
        "Batch",
    ]
    ws.append(headers)
    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")

    for r in summary.rows:
        ws.append(
            [
                r.payment_reference,
                r.receipt_number,
                r.student_code,
                r.student_name,
                r.student_phone,
                r.course_name,
                r.payment_channel,
                r.payment_method,
                r.upi_transaction_id,
                r.paid_to_staff,
                r.original_fee_inr,
                r.coupon_code,
                r.discount_amount_inr,
                r.final_payable_inr,
                r.verified_received_inr if r.verified_received_inr is not None else "",
                r.verification_status,
                r.payment_date,
                fmt_ist(r.verified_at),
                r.verified_by_admin,
                r.batch_name,
            ]
        )

    tot_row_idx = ws.max_row + 1
    ws.append(
        [
            "TOTAL (Verified)",
            "",
            "",
            "",
            "",
            "",
            "",
            "",
            "",
            "",
            sum(r.original_fee_inr for r in summary.rows),
            "",
            summary.total_discount_inr,
            sum(r.final_payable_inr for r in summary.rows),
            summary.total_verified_inr,
            f"{summary.verified_count} Verified",
            "",
            "",
            "",
            "",
        ]
    )
    for cell in ws[tot_row_idx]:
        cell.fill = sub_fill
        cell.font = bold_font

    for col in ws.columns:
        col_letter = col[0].column_letter
        max_len = max((len(str(c.value or "")) for c in col), default=12)
        ws.column_dimensions[col_letter].width = min(40, max(12, max_len + 3))

    out = BytesIO()
    wb.save(out)
    return out.getvalue()


class _NumberedLandscapeCanvas(rl_canvas.Canvas):
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self._saved_page_states: list[dict[str, Any]] = []

    def showPage(self) -> None:
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self) -> None:
        total = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.setFont("Helvetica", 8)
            self.setFillColor(rl_colors.HexColor("#475569"))
            self.drawRightString(
                landscape(A4)[0] - 14 * mm,
                10 * mm,
                f"Page {self._pageNumber} of {total}",
            )
            self.drawString(14 * mm, 10 * mm, "DinoSpeak Course Payments • Offline Snapshot Report")
            super().showPage()
        super().save()


def build_pdf_report(summary: AdminReportSummaryOut) -> bytes:
    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=landscape(A4),
        leftMargin=12 * mm,
        rightMargin=12 * mm,
        topMargin=14 * mm,
        bottomMargin=16 * mm,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "DinoRepTitle",
        parent=styles["Heading1"],
        fontSize=15,
        textColor=rl_colors.HexColor("#064E3B"),
        spaceAfter=3,
    )
    meta_style = ParagraphStyle(
        "DinoRepMeta",
        parent=styles["Normal"],
        fontSize=8.5,
        textColor=rl_colors.HexColor("#334155"),
        spaceAfter=6,
    )
    cell_style = ParagraphStyle("Cell", parent=styles["Normal"], fontSize=7.5, leading=9.5)

    elems: list[Any] = [
        Paragraph(f"{summary.institution_name} — Verified Course Payment Report", title_style),
        Paragraph(
            f"<b>Period:</b> {summary.period_label} &nbsp;|&nbsp; <b>Generated:</b> {fmt_ist(summary.generated_at)}<br/>"
            f"<i>{summary.offline_snapshot_notice}</i>",
            meta_style,
        ),
    ]

    kpi_table = Table(
        [
            [
                "Total Verified Received",
                "Online UPI Verified",
                "Offline Verified",
                "Verified Discounts",
                "Verified / Pending / Rejected",
            ],
            [
                f"INR {summary.total_verified_inr:,}",
                f"INR {summary.online_verified_inr:,}",
                f"INR {summary.offline_verified_inr:,}",
                f"INR {summary.total_discount_inr:,}",
                f"{summary.verified_count} / {summary.pending_count} / {summary.rejected_count}",
            ],
        ],
        colWidths=[52 * mm, 52 * mm, 50 * mm, 50 * mm, 68 * mm],
    )
    kpi_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), rl_colors.HexColor("#065F46")),
                ("TEXTCOLOR", (0, 0), (-1, 0), rl_colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("BACKGROUND", (0, 1), (-1, 1), rl_colors.HexColor("#ECFDF5")),
                ("FONTNAME", (0, 1), (-1, 1), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.5, rl_colors.HexColor("#A7F3D0")),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elems.extend([kpi_table, Spacer(1, 6 * mm)])

    table_data: list[list[Any]] = [
        [
            "Ref / Receipt",
            "Student",
            "Course",
            "Channel / Method",
            "UTR / Staff",
            "Fee / Disc",
            "Verified INR",
            "Status",
            "Date / Verified By",
        ]
    ]
    for r in summary.rows:
        table_data.append(
            [
                Paragraph(f"<b>{r.payment_reference}</b><br/>{r.receipt_number or '-'}", cell_style),
                Paragraph(f"<b>{r.student_name}</b><br/>{r.student_code} • {r.student_phone}", cell_style),
                Paragraph(f"{r.course_name}<br/>{r.batch_name}", cell_style),
                Paragraph(f"{r.payment_channel}<br/>{r.payment_method}", cell_style),
                Paragraph(f"{r.upi_transaction_id or '-'}<br/>{r.paid_to_staff or ''}", cell_style),
                Paragraph(
                    f"Orig: ₹{r.original_fee_inr}<br/>"
                    + (f"Coup {r.coupon_code}: -₹{r.discount_amount_inr}" if r.coupon_code else "No Coupon"),
                    cell_style,
                ),
                f"₹{r.verified_received_inr}" if r.verified_received_inr is not None else "-",
                r.verification_status,
                Paragraph(f"{r.payment_date}<br/>{r.verified_by_admin or '-'}", cell_style),
            ]
        )
    if not summary.rows:
        table_data.append(["No records match selected filters.", "", "", "", "", "", "", "", ""])

    col_w = [34 * mm, 40 * mm, 32 * mm, 29 * mm, 34 * mm, 29 * mm, 20 * mm, 24 * mm, 30 * mm]
    rep_table = Table(table_data, colWidths=col_w, repeatRows=1)
    rep_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), rl_colors.HexColor("#064E3B")),
                ("TEXTCOLOR", (0, 0), (-1, 0), rl_colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 7.5),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [rl_colors.white, rl_colors.HexColor("#F8FAFC")]),
                ("GRID", (0, 0), (-1, -1), 0.4, rl_colors.HexColor("#CBD5E1")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    elems.append(rep_table)
    doc.build(elems, canvasmaker=_NumberedLandscapeCanvas)
    return buf.getvalue()


def build_receipt_pdf(rec: PaymentReceiptOut) -> bytes:
    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
    )
    styles = getSampleStyleSheet()
    h1 = ParagraphStyle(
        "RcptH1",
        parent=styles["Heading1"],
        fontSize=18,
        textColor=rl_colors.HexColor("#064E3B"),
        spaceAfter=4,
    )
    sub_st = ParagraphStyle("RcptSub", parent=styles["Normal"], fontSize=10, textColor=rl_colors.HexColor("#047857"))
    body_st = ParagraphStyle("RcptBody", parent=styles["Normal"], fontSize=10, leading=14)

    rows = [
        ["Receipt Number", rec.receipt_number],
        ["Payment Reference", rec.payment_reference],
        ["Student Name", f"{rec.student_name} ({rec.student_code})"],
        ["Class / Phone", f"Class {rec.student_class_level} • {rec.student_phone}"],
        ["Course Name", rec.course_name],
        ["Original Course Fee", f"INR {rec.original_fee_inr}"],
        ["Discount Coupon", f"{rec.coupon_code} (-INR {rec.discount_amount_inr})" if rec.coupon_code else "None"],
        ["Final Payable Amount", f"INR {rec.final_payable_inr}"],
        ["Verified Amount Received", f"INR {rec.verified_received_inr}"],
        ["Payment Channel & Method", f"{rec.payment_channel} / {rec.payment_method}"],
        ["Transaction / Receipt Ref", rec.transaction_reference or "-"],
        ["Payment Date", rec.payment_date or "-"],
        ["Verified By Admin", f"{rec.verified_by_admin} on {fmt_ist(rec.verified_at)}"],
        ["Status", "VERIFIED & CONFIRMED"],
    ]
    tbl = Table(rows, colWidths=[60 * mm, 114 * mm])
    tbl.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("BACKGROUND", (0, 0), (0, -1), rl_colors.HexColor("#ECFDF5")),
                ("TEXTCOLOR", (0, 0), (0, -1), rl_colors.HexColor("#064E3B")),
                ("BACKGROUND", (1, -1), (1, -1), rl_colors.HexColor("#DCFCE7")),
                ("FONTNAME", (1, -1), (1, -1), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.6, rl_colors.HexColor("#CBD5E1")),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    elems = [
        Paragraph(f"DinoSpeak • {rec.institution_name}", h1),
        Paragraph("Official Course Payment Receipt (Verified)", sub_st),
        Spacer(1, 6 * mm),
        tbl,
        Spacer(1, 8 * mm),
        Paragraph(rec.footer_note, body_st),
        Spacer(1, 3 * mm),
        Paragraph(f"Issued at: {fmt_ist(rec.issued_at)}", ParagraphStyle("Ft", parent=styles["Normal"], fontSize=8.5, textColor=rl_colors.HexColor("#64748B"))),
    ]
    doc.build(elems)
    return buf.getvalue()
