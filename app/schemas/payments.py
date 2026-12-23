"""Pydantic schemas for Razorpay Payment Preparation, Checkout Verification & Admin Payment Management."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class PaymentGatewayPublicConfigOut(BaseModel):
    payment_enabled: bool = False
    gateway_ready: bool = False
    mode: Literal["manual_temporary", "razorpay_checkout"] = "manual_temporary"
    razorpay_key_id: str | None = None
    currency: str = "INR"
    message: str = ""


class RazorpayCreateOrderRequest(BaseModel):
    course_id: int = Field(ge=1)


class RazorpayCreateOrderResponse(BaseModel):
    transaction_id: int
    registration_id: int
    order_id: str
    amount_paise: int
    amount_inr: int
    currency: str = "INR"
    key_id: str
    course_id: int
    course_name: str
    course_duration: str
    student_id: int
    student_name: str
    student_email: str
    student_phone: str
    payment_status: str = "created"


class RazorpayVerifyPaymentRequest(BaseModel):
    course_id: int = Field(ge=1)
    razorpay_order_id: str = Field(min_length=4, max_length=120)
    razorpay_payment_id: str = Field(min_length=4, max_length=120)
    razorpay_signature: str = Field(min_length=10, max_length=256)


class RazorpayVerifyPaymentResponse(BaseModel):
    verified: bool
    idempotent: bool = False
    transaction_id: int
    registration_id: int
    course_id: int
    course_name: str
    order_id: str
    payment_id: str
    amount_paise: int
    currency: str
    payment_status: str
    enrollment_status: str
    message: str


class RazorpayMarkStatusRequest(BaseModel):
    course_id: int = Field(ge=1)
    razorpay_order_id: str = Field(min_length=4, max_length=120)
    status: Literal["cancelled", "failed"] = "cancelled"
    reason: str = ""


class AdminPaymentConfigStatusOut(BaseModel):
    payment_enabled: bool = False
    gateway_ready: bool = False
    key_id_configured: bool = False
    key_secret_configured: bool = False
    webhook_secret_configured: bool = False
    currency: str = "INR"
    webhook_endpoint_path: str = "/api/v1/payments/razorpay/webhook"
    manual_unpaid_enrollments_count: int = 0
    paid_verified_enrollments_count: int = 0
    pending_payments_count: int = 0
    status_note: str = ""


class AdminPaymentLedgerRowOut(BaseModel):
    registration_id: int
    transaction_id: int | None = None
    student_id: int
    student_code: str
    student_name: str
    class_level: int
    email: str
    phone_number: str
    course_id: int
    course_name: str
    course_fee: int
    amount_paise: int = 0
    currency: str = "INR"
    enrollment_mode: str = "manual_unpaid"  # manual_unpaid | paid_online
    enrollment_status: str = "waiting_batch"
    payment_required: bool = False
    payment_status: str = "deferred"  # deferred | pending | paid | failed | cancelled | refunded
    verification_status: str = "manual_unpaid"  # manual_unpaid | unverified | verified | signature_failed
    payment_verified: bool = False
    transaction_reference: str | None = None
    razorpay_order_id: str | None = None
    razorpay_payment_id: str | None = None
    payment_method: str | None = None
    payment_date: datetime | None = None
    refund_status: str = "none"
    refund_id: str | None = None
    batch_allocation_status: str = "waiting_batch"
    batch_id: int | None = None
    batch_code: str | None = None
    batch_name: str | None = None
    registered_at: datetime


class AdminRefundUpdateRequest(BaseModel):
    refund_status: Literal["initiated", "processed", "failed"] = "processed"
    refund_id: str = Field(default="", max_length=120)
    note: str = Field(default="", max_length=240)


class AdminManualMigrationPolicyRequest(BaseModel):
    policy: Literal["keep_manual_unpaid_authorized", "require_payment_for_future_unpaid"] = "keep_manual_unpaid_authorized"
    registration_ids: list[int] = Field(default_factory=list)
