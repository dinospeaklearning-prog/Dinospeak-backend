"""Razorpay server-side Orders, Checkout Signature, Webhook & Payment Capture Verification."""

import base64
from datetime import datetime, timezone
import hashlib
import hmac
import json
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from fastapi import HTTPException, status

from app.core.config import Settings

RAZORPAY_API_BASE = "https://api.razorpay.com/v1"


def validate_razorpay_ready(settings: Settings) -> tuple[bool, str]:
    """
    Fail-safe check for Razorpay activation.
    Returns (gateway_ready, message). Never enables checkout without required secrets.
    """
    if not settings.PAYMENT_ENABLED:
        return (
            False,
            "Payments disabled (PAYMENT_ENABLED=false). Temporary Admin manual allocation mode is active.",
        )
    missing: list[str] = []
    if not (settings.RAZORPAY_KEY_ID or "").strip():
        missing.append("RAZORPAY_KEY_ID")
    if not (settings.RAZORPAY_KEY_SECRET or "").strip():
        missing.append("RAZORPAY_KEY_SECRET")
    if not (settings.RAZORPAY_WEBHOOK_SECRET or "").strip():
        missing.append("RAZORPAY_WEBHOOK_SECRET")
    if missing:
        return (
            False,
            f"PAYMENT_ENABLED=true but missing required Razorpay configuration: {', '.join(missing)}.",
        )
    return True, "Razorpay checkout configured cleanly."


def _razorpay_auth_header(settings: Settings) -> str:
    creds = f"{settings.RAZORPAY_KEY_ID.strip()}:{settings.RAZORPAY_KEY_SECRET.strip()}".encode("utf-8")
    return "Basic " + base64.b64encode(creds).decode("ascii")


def create_razorpay_order_remote(
    settings: Settings,
    *,
    amount_paise: int,
    currency: str,
    receipt: str,
    notes: dict[str, Any],
) -> dict[str, Any]:
    """Call official Razorpay Orders API over HTTPS using Basic Auth."""
    payload = json.dumps(
        {
            "amount": int(amount_paise),
            "currency": currency.upper(),
            "receipt": receipt[:40],
            "payment_capture": 1,
            "notes": notes,
        }
    ).encode("utf-8")
    req = Request(
        f"{RAZORPAY_API_BASE}/orders",
        data=payload,
        method="POST",
        headers={
            "Authorization": _razorpay_auth_header(settings),
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
    )
    try:
        with urlopen(req, timeout=15) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="ignore")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Razorpay order creation rejected ({exc.code}): {detail[:200]}",
        ) from exc
    except (URLError, TimeoutError, OSError) as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Unable to reach Razorpay Orders API right now. Please try again shortly.",
        ) from exc


def fetch_razorpay_payment_remote(settings: Settings, *, payment_id: str) -> dict[str, Any]:
    """Fetch authoritative payment state directly from Razorpay Payments API."""
    req = Request(
        f"{RAZORPAY_API_BASE}/payments/{payment_id.strip()}",
        method="GET",
        headers={
            "Authorization": _razorpay_auth_header(settings),
            "Accept": "application/json",
        },
    )
    try:
        with urlopen(req, timeout=15) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="ignore")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Unable to verify payment status with Razorpay ({exc.code}): {detail[:200]}",
        ) from exc
    except (URLError, TimeoutError, OSError) as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Unable to reach Razorpay verification API right now.",
        ) from exc


def verify_checkout_hmac_signature(
    *,
    order_id: str,
    payment_id: str,
    signature: str,
    key_secret: str,
) -> bool:
    """Verify Razorpay Checkout signature: HMAC-SHA256(key_secret, f'{order_id}|{payment_id}')."""
    if not order_id or not payment_id or not signature or not key_secret:
        return False
    expected = hmac.new(
        key_secret.strip().encode("utf-8"),
        f"{order_id.strip()}|{payment_id.strip()}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(expected.lower(), signature.strip().lower())


def verify_webhook_hmac_signature(
    *,
    raw_body: bytes,
    signature_header: str,
    webhook_secret: str,
) -> bool:
    """Verify Razorpay Webhook X-Razorpay-Signature header using HMAC-SHA256 over raw body bytes."""
    if not raw_body or not signature_header or not webhook_secret:
        return False
    expected = hmac.new(
        webhook_secret.strip().encode("utf-8"),
        raw_body,
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(expected.lower(), signature_header.strip().lower())


def utc_now() -> datetime:
    return datetime.now(timezone.utc)
