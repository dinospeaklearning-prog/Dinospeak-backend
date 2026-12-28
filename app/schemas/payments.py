"""Pydantic schemas for DinoSpeak Direct UPI QR, Offline Payments, Coupons, Verification, Receipts & Reports."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator


# ── BACKWARD-COMPATIBLE HISTORICAL LEDGER & CONFIG SCHEMAS ──────────────────


class PaymentConfigStatusOut(BaseModel):
    payment_enabled: bool = False
    gateway_ready: bool = False
    mode: str = "upi_offline_manual"
    razorpay_disabled: bool = True
    razorpay_key_id: str | None = None
    currency: str = "INR"
    online_upi_ready: bool = False
    online_upi_enabled: bool = True
    offline_payment_enabled: bool = True
    institution_name: str = "DinoSpeak Academy"
    upi_id: str = ""
    account_holder_name: str = ""
    qr_configured: bool = False
    qr_image_url: str | None = None
    qr_mismatch_warning: str = ""
    online_unavailable_reason: str | None = None
    status_message: str = ""
    manual_unpaid_enrollments_count: int = 0
    paid_verified_enrollments_count: int = 0
    pending_verification_count: int = 0


class AdminPaymentTransactionOut(BaseModel):
    id: int
    registration_id: int | None
    student_id: int
    student_code: str
    student_name: str
    course_id: int
    course_name: str
    batch_id: int | None
    batch_name: str | None
    razorpay_order_id: str | None = None
    razorpay_payment_id: str | None = None
    amount_inr: int
    currency: str = "INR"
    status: str
    failure_reason: str | None = None
    refund_status: str = "none"
    enrollment_mode: str = "manual_unpaid"
    payment_verified: bool = False
    payment_status: str = "deferred"
    batch_allocation_status: str = "waiting_batch"
    created_at: datetime
    paid_at: datetime | None = None


class AdminMigrationPolicyRequest(BaseModel):
    action: Literal["grandfather_legacy_access", "mark_legacy_payment_required"]
    course_id: int | None = Field(default=None, ge=1)


class AdminMigrationPolicyResponse(BaseModel):
    affected_count: int
    action: str
    message: str


class AdminRefundUpdateRequest(BaseModel):
    refund_status: Literal["none", "pending", "refunded", "rejected"]
    notes: str = Field(default="", max_length=300)


# ── PAYMENT SETTINGS & COURSE FEES (SECTION 5) ───────────────────────────────


class CourseFeeSettingOut(BaseModel):
    course_id: int
    code: str
    name: str
    tamil_name: str
    fee_amount: int
    currency: str = "INR"
    is_active: bool = True


class CourseFeeUpdateItem(BaseModel):
    course_id: int = Field(ge=1)
    fee_amount: int = Field(ge=1, le=500000)


class StudentPaymentConfigOut(BaseModel):
    institution_name: str
    account_holder_name: str
    upi_id: str
    qr_configured: bool
    qr_image_url: str | None = None
    qr_detected_upi_id: str = ""
    qr_detected_fixed_amount: int | None = None
    qr_mismatch_warning: str = ""
    online_upi_enabled: bool
    offline_payment_enabled: bool
    online_upi_ready: bool
    online_unavailable_reason: str | None = None
    payment_instructions: str
    receipt_footer_note: str
    razorpay_disabled: bool = True


class AdminPaymentSettingsOut(StudentPaymentConfigOut):
    qr_image_blob_id: int | None = None
    qr_image_filename: str = ""
    updated_by_admin: str = ""
    updated_at: datetime | None = None
    course_fees: list[CourseFeeSettingOut] = Field(default_factory=list)


class AdminPaymentSettingsUpdateRequest(BaseModel):
    institution_name: str = Field(min_length=2, max_length=160)
    account_holder_name: str = Field(default="", max_length=160)
    upi_id: str = Field(default="", max_length=160)
    online_upi_enabled: bool = True
    offline_payment_enabled: bool = True
    payment_instructions: str = Field(default="", max_length=1500)
    receipt_footer_note: str = Field(default="", max_length=500)
    course_fees: list[CourseFeeUpdateItem] | None = None

    @field_validator("upi_id")
    @classmethod
    def normalize_upi(cls, v: str) -> str:
        return v.strip()


# ── COUPON SCHEMAS ───────────────────────────────────────────────────────────


class CouponCreateRequest(BaseModel):
    code: str = Field(min_length=2, max_length=48)
    description: str = Field(default="", max_length=300)
    discount_type: Literal["percentage", "fixed"]
    discount_value: int = Field(ge=1, le=500000)
    applicable_course_ids: list[int] = Field(default_factory=list)
    starts_at: datetime | None = None
    expires_at: datetime | None = None
    max_total_uses: int | None = Field(default=None, ge=1, le=100000)
    max_uses_per_student: int = Field(default=1, ge=1, le=100)
    min_course_fee: int = Field(default=0, ge=0, le=500000)
    allowed_student_ids: list[int] = Field(default_factory=list)
    is_active: bool = True

    @field_validator("code")
    @classmethod
    def norm_code(cls, v: str) -> str:
        return v.strip().upper()


class CouponUpdateRequest(BaseModel):
    description: str | None = Field(default=None, max_length=300)
    discount_type: Literal["percentage", "fixed"] | None = None
    discount_value: int | None = Field(default=None, ge=1, le=500000)
    applicable_course_ids: list[int] | None = None
    starts_at: datetime | None = None
    expires_at: datetime | None = None
    max_total_uses: int | None = Field(default=None, ge=1, le=100000)
    max_uses_per_student: int | None = Field(default=None, ge=1, le=100)
    min_course_fee: int | None = Field(default=None, ge=0, le=500000)
    allowed_student_ids: list[int] | None = None
    is_active: bool | None = None


class CouponOut(BaseModel):
    id: int
    code: str
    description: str
    discount_type: str
    discount_value: int
    applicable_course_ids: list[int] = Field(default_factory=list)
    starts_at: datetime | None = None
    expires_at: datetime | None = None
    max_total_uses: int | None = None
    max_uses_per_student: int
    min_course_fee: int
    allowed_student_ids: list[int] = Field(default_factory=list)
    reserved_count: int
    redeemed_count: int
    is_active: bool
    computed_status: str
    created_by_admin: str
    created_at: datetime
    updated_at: datetime


class StudentCouponValidateRequest(BaseModel):
    course_id: int = Field(ge=1)
    coupon_code: str = Field(min_length=1, max_length=48)


class StudentCouponValidateOut(BaseModel):
    valid: bool
    coupon_id: int | None = None
    coupon_code: str
    discount_type: str | None = None
    discount_value: int = 0
    original_fee_inr: int
    discount_amount_inr: int = 0
    final_payable_inr: int
    is_zero_fee: bool = False
    message: str


# ── PAYMENT PROOF / SUBMISSIONS / STATUS / RECEIPTS ──────────────────────────


class PaymentProofUploadOut(BaseModel):
    blob_id: int
    blob_key: str
    filename: str
    content_type: str
    size_bytes: int
    preview_url: str


class PaymentSubmissionOut(BaseModel):
    id: int
    payment_reference: str
    student_id: int
    student_code: str
    student_name: str
    student_email: str | None = None
    student_phone: str
    student_class_level: int
    course_id: int
    course_code: str
    course_name: str
    tamil_course_name: str
    registration_id: int | None = None
    original_fee_inr: int
    coupon_id: int | None = None
    coupon_code: str | None = None
    discount_amount_inr: int
    final_payable_inr: int
    reported_paid_inr: int
    verified_received_inr: int | None = None
    payment_channel: str
    payment_method: str
    upi_transaction_id: str | None = None
    payment_date: str
    paid_to_staff: str
    offline_receipt_number: str
    student_remarks: str
    proof_blob_id: int | None = None
    proof_filename: str
    proof_url: str | None = None
    verification_status: str
    checklist: dict[str, bool] = Field(default_factory=dict)
    verified_by_admin: str | None = None
    verified_at: datetime | None = None
    admin_remarks: str
    rejection_reason: str
    receipt_number: str | None = None
    receipt_url: str | None = None
    recorded_by_admin: bool
    registration_status: str | None = None
    batch_id: int | None = None
    batch_code: str | None = None
    batch_name: str | None = None
    teacher_name: str | None = None
    submitted_at: datetime | None = None
    created_at: datetime


class PaymentReceiptOut(BaseModel):
    id: int
    receipt_number: str
    submission_id: int
    payment_reference: str
    student_id: int
    student_code: str
    student_name: str
    student_class_level: int
    student_email: str | None = None
    student_phone: str
    course_id: int
    course_name: str
    original_fee_inr: int
    coupon_code: str | None = None
    discount_amount_inr: int
    final_payable_inr: int
    verified_received_inr: int
    payment_channel: str
    payment_method: str
    transaction_reference: str
    payment_date: str
    verified_at: datetime
    verified_by_admin: str
    institution_name: str
    footer_note: str
    download_pdf_url: str
    issued_at: datetime


class StudentPaymentQuoteOut(BaseModel):
    course_id: int
    course_code: str
    course_name: str
    tamil_course_name: str
    duration_label: str
    original_fee_inr: int
    currency: str = "INR"
    coupon: StudentCouponValidateOut | None = None
    discount_amount_inr: int
    final_payable_inr: int
    is_zero_fee: bool
    config: StudentPaymentConfigOut
    dynamic_upi_uri: str | None = None
    dynamic_qr_svg_data_uri: str | None = None
    existing_status: "StudentCoursePaymentStatusOut | None" = None


class StudentSubmitOnlinePaymentRequest(BaseModel):
    course_id: int = Field(ge=1)
    payment_method: Literal["upi_qr", "upi_app"] = "upi_qr"
    upi_transaction_id: str = Field(min_length=4, max_length=120)
    payment_date: str = Field(min_length=8, max_length=24)
    reported_paid_inr: int = Field(ge=1, le=500000)
    proof_blob_id: int = Field(ge=1)
    coupon_code: str | None = Field(default=None, max_length=48)
    student_remarks: str = Field(default="", max_length=500)
    idempotency_key: str | None = Field(default=None, max_length=100)


class StudentSubmitOfflinePaymentRequest(BaseModel):
    course_id: int = Field(ge=1)
    payment_method: Literal["cash", "direct_upi", "bank_transfer"]
    payment_date: str = Field(min_length=8, max_length=24)
    paid_to_staff: str = Field(min_length=2, max_length=120)
    offline_receipt_number: str = Field(default="", max_length=80)
    upi_transaction_id: str = Field(default="", max_length=120)
    reported_paid_inr: int = Field(ge=1, le=500000)
    proof_blob_id: int | None = Field(default=None, ge=1)
    coupon_code: str | None = Field(default=None, max_length=48)
    student_remarks: str = Field(default="", max_length=500)
    idempotency_key: str | None = Field(default=None, max_length=100)


class StudentSubmitZeroFeeRequest(BaseModel):
    course_id: int = Field(ge=1)
    coupon_code: str = Field(min_length=1, max_length=48)
    student_remarks: str = Field(default="", max_length=500)
    idempotency_key: str | None = Field(default=None, max_length=100)


class StudentCoursePaymentStatusOut(BaseModel):
    course_id: int
    course_code: str
    course_name: str
    tamil_course_name: str
    enrollment_stage: str  # not_enrolled | payment_required | pending_verification | verified_waiting_batch | enrolled | rejected | legacy_unpaid
    registration_id: int | None = None
    registration_status: str | None = None
    payment_status: str | None = None
    payment_verified: bool = False
    batch_id: int | None = None
    batch_code: str | None = None
    batch_name: str | None = None
    teacher_name: str | None = None
    latest_submission: PaymentSubmissionOut | None = None
    receipt: PaymentReceiptOut | None = None
    can_resubmit: bool = True
    can_join_live: bool = False


# ── ADMIN VERIFICATION, OFFLINE ENTRY, AUDIT LOGS & REPORTS ──────────────────


class AdminVerifyPaymentRequest(BaseModel):
    verified_received_inr: int | None = Field(default=None, ge=0, le=500000)
    checklist: dict[str, bool] = Field(default_factory=dict)
    admin_remarks: str = Field(default="", max_length=600)


class AdminRejectPaymentRequest(BaseModel):
    rejection_reason: str = Field(min_length=3, max_length=600)
    admin_remarks: str = Field(default="", max_length=600)


class AdminRecordOfflineRequest(BaseModel):
    student_id: int = Field(ge=1)
    course_id: int = Field(ge=1)
    payment_method: Literal["cash", "direct_upi", "bank_transfer"]
    payment_date: str = Field(min_length=8, max_length=24)
    paid_to_staff: str = Field(min_length=2, max_length=120)
    offline_receipt_number: str = Field(default="", max_length=80)
    upi_transaction_id: str = Field(default="", max_length=120)
    reported_paid_inr: int = Field(ge=0, le=500000)
    coupon_code: str | None = Field(default=None, max_length=48)
    proof_blob_id: int | None = Field(default=None, ge=1)
    admin_remarks: str = Field(default="", max_length=600)
    verify_immediately: bool = False
    checklist: dict[str, bool] = Field(default_factory=dict)


class AdminPaymentSubmissionsPageOut(BaseModel):
    items: list[PaymentSubmissionOut]
    total: int
    page: int
    page_size: int
    total_pages: int


class PaymentAuditLogOut(BaseModel):
    id: int
    submission_id: int | None
    actor_role: str
    actor_id: str
    action: str
    detail: str
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class AdminPaymentDashboardOut(BaseModel):
    total_verified_received_inr: int
    pending_count: int
    verified_count: int
    rejected_count: int
    online_verified_inr: int
    online_verified_count: int
    offline_verified_inr: int
    offline_verified_count: int
    zero_fee_verified_count: int
    total_verified_discount_inr: int
    waiting_batch_paid_count: int
    unpaid_legacy_count: int
    active_coupons_count: int
    recent_pending: list[PaymentSubmissionOut] = Field(default_factory=list)
    recent_verified: list[PaymentSubmissionOut] = Field(default_factory=list)


class AdminReportRowOut(BaseModel):
    payment_reference: str
    receipt_number: str
    student_id: int
    student_code: str
    student_name: str
    student_phone: str
    course_name: str
    payment_channel: str
    payment_method: str
    upi_transaction_id: str
    paid_to_staff: str
    original_fee_inr: int
    coupon_code: str
    discount_amount_inr: int
    final_payable_inr: int
    verified_received_inr: int | None
    verification_status: str
    payment_date: str
    verified_at: datetime | None
    verified_by_admin: str
    batch_name: str


class AdminReportSummaryOut(BaseModel):
    generated_at: datetime
    institution_name: str
    period_label: str
    total_verified_inr: int
    online_verified_inr: int
    offline_verified_inr: int
    total_discount_inr: int
    verified_count: int
    pending_count: int
    rejected_count: int
    unpaid_requests_count: int
    coupon_redemption_count: int
    offline_snapshot_notice: str
    rows: list[AdminReportRowOut] = Field(default_factory=list)


class AdminStudentBriefOptionOut(BaseModel):
    id: int
    student_code: str
    full_name: str
    class_level: int
    phone_number: str
    email: str | None = None
