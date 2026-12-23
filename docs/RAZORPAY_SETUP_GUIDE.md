# DinoSpeak Razorpay Payment Gateway Setup Guide

> [!IMPORTANT]
> Keep `PAYMENT_ENABLED=false` until your Razorpay account KYC, bank settlement verification, webhook secret configuration, and Test Mode verification are completed by the authorized DinoSpeak Administrator.

## 1. Environment Variables Required (Backend / Vercel)

Configure these environment variables securely inside your backend environment (`backend/.env` locally or Vercel Project Settings → Environment Variables in production). **Never commit real keys to GitHub.**

- `PAYMENT_ENABLED=true` *(keep `false` until Test Mode passes completely)*
- `RAZORPAY_KEY_ID` *(Test key `rzp_test_...` first, then Live key `rzp_live_...`)*
- `RAZORPAY_KEY_SECRET` *(Server-side only — never expose in frontend code)*
- `RAZORPAY_WEBHOOK_SECRET` *(Generated when configuring the Razorpay webhook below)*
- `RAZORPAY_CURRENCY=INR`

## 2. Step-by-Step Razorpay Account Activation

1. Create or sign in to the official **Razorpay Dashboard** with the organization owner account.
2. Complete **Business KYC** and **Bank Account Verification** in Razorpay Settings until Live settlements are approved.
3. Under **Account & Settings → API Keys**:
   - First generate **Test Mode** API Keys (`rzp_test_...`) to verify the complete student flow safely.
   - Later, once Test Mode verification passes, generate **Live Mode** API Keys (`rzp_live_...`).
4. Ensure desired payment methods (**UPI / QR, Debit & Credit Cards, Net Banking**) are enabled inside your Razorpay Payment Methods configuration.

## 3. Webhook URL & Secret Configuration

1. In Razorpay Dashboard, open **Account & Settings → Webhooks → Add New Webhook**.
2. Set the Webhook URL to:
   ```text
   https://dinospeak-backend.vercel.app/api/v1/payments/razorpay/webhook
   ```
3. Enter a strong random **Secret** and copy that exact string into `RAZORPAY_WEBHOOK_SECRET`.
4. Subscribe to these webhook events:
   - `payment.captured`
   - `payment.failed`
   - `refund.created`
   - `refund.processed`

## 4. Course Fee Configuration in DinoSpeak Admin Portal

1. Sign in to `https://dinospeak-frontend.vercel.app/admin/login`.
2. Open **Courses & Batches → All Courses**.
3. Click **Edit** on each course (`Vedic Maths`, `Abacus`, `Phonics`, `Chess`) and set the approved **Course Fee (INR)**, duration, description, and active state.
4. Backend order creation always calculates `amount_paise = course.fee_amount * 100` directly from PostgreSQL — client requests cannot tamper with fees.

## 5. Test Mode Verification Checklist (Before Live Activation)

1. Set `PAYMENT_ENABLED=true` with `rzp_test_...` credentials in a staging or test backend.
2. Log in as a test student → **Courses → Explore Courses** → select a course → review fee details → click **Proceed to Pay**.
3. Complete a Razorpay Test Mode payment (test UPI/card) and also test cancelling/failing a payment.
4. Verify inside **Admin Portal → Courses & Batches → Payments & Razorpay**:
   - Successful payment shows `Payment Status: PAID`, `Verification: VERIFIED`, `Razorpay Payment ID`, and `Waiting for Batch Allocation`.
   - Failed/cancelled payments never unlock batch allocation or live classroom access.
   - Duplicate replay calls remain idempotent and never create duplicate transactions.

## 6. Handling Pre-Payment Manual Enrollments (Zero Auto-Paid Policy)

- Students who registered while `PAYMENT_ENABLED=false` are explicitly recorded as `enrollment_mode = manual_unpaid` and `payment_status = deferred`.
- Activating `PAYMENT_ENABLED=true` automatically blocks unpaid bypass for **new** paid course enrollments (`HTTP 402` until verified via Razorpay), while **preserving existing Admin-authorized manual enrollments** under the Admin Migration Policy without ever falsely marking unpaid students as `Paid`.

## 7. Production Activation

1. Replace `rzp_test_...` keys with **Live Mode** `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, and Live `RAZORPAY_WEBHOOK_SECRET`.
2. Set `PAYMENT_ENABLED=true` in Vercel Backend Environment Variables and trigger a clean redeploy.
3. Verify `/api/v1/payments/config` reports `payment_enabled: true`, `gateway_ready: true`, and `mode: "razorpay_checkout"` before opening paid registrations to students.
