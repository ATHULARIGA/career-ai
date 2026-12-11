"""Razorpay billing endpoints: order creation, signature verification, and webhooks."""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import time
from typing import Optional
from uuid import uuid4

import razorpay
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, ValidationError

import db.backend as db
from core.security import is_admin_session, is_premium_user
from services.analytics.admin_analytics import get_setting, log_audit

logger = logging.getLogger(__name__)
router = APIRouter()

_payment_table_initialized = False
PREMIUM_PRICE_SETTING = "premium_price_paise"
MAX_PREMIUM_PRICE_PAISE = 2_147_483_647  # payment_orders.amount_paise is a PostgreSQL INTEGER.


class RazorpayOrderRequest(BaseModel):
    expected_amount: int = Field(..., strict=True, ge=100)


class RazorpayVerifyRequest(BaseModel):
    """Payload returned by Razorpay Checkout handler on the client."""

    razorpay_order_id: str = Field(..., pattern=r"^order_[A-Za-z0-9_]{1,114}$")
    razorpay_payment_id: str = Field(..., pattern=r"^pay_[A-Za-z0-9_]{1,116}$")
    razorpay_signature: str = Field(..., pattern=r"^[a-fA-F0-9]{64}$")


def get_premium_price_paise() -> int:
    saved_price = get_setting(PREMIUM_PRICE_SETTING)
    if saved_price:
        return int(saved_price)
    return max(100, int(os.getenv("RAZORPAY_PREMIUM_AMOUNT_PAISE") or 49900))


def format_premium_price_inr(amount_paise: int) -> str:
    rupees, paise = divmod(amount_paise, 100)
    return f"{rupees}.{paise:02d}" if paise else str(rupees)


def _razorpay_config() -> tuple[str, str, str, int]:
    """Reads live Razorpay config (supports test monkeypatching via env)."""
    key_id = (os.getenv("RAZORPAY_KEY_ID") or "").strip().strip("'\"")
    key_secret = (os.getenv("RAZORPAY_KEY_SECRET") or "").strip().strip("'\"")
    webhook_secret = (os.getenv("RAZORPAY_WEBHOOK_SECRET") or "").strip().strip("'\"")
    premium_days = max(0, int(os.getenv("RAZORPAY_PREMIUM_DAYS") or 30))
    return key_id, key_secret, webhook_secret, premium_days


def _razorpay_key_prefix(key_id: str) -> str:
    if key_id.startswith("rzp_live_") and len(key_id) > len("rzp_live_"):
        return "rzp_live_"
    if key_id.startswith("rzp_test_") and len(key_id) > len("rzp_test_"):
        return "rzp_test_"
    return "unrecognized" if key_id else "missing"


def razorpay_checkout_enabled(key_id: str, key_secret: str) -> bool:
    prefix = _razorpay_key_prefix(key_id)
    production = "production" in (os.getenv("VERCEL_ENV"), os.getenv("VERCEL_TARGET_ENV"))
    return bool(key_secret) and (prefix == "rzp_live_" or (prefix == "rzp_test_" and not production))


def _require_checkout_config(key_id: str, key_secret: str) -> None:
    if not razorpay_checkout_enabled(key_id, key_secret):
        logger.warning("Razorpay configuration rejected (key_prefix=%s)", _razorpay_key_prefix(key_id))
        raise HTTPException(status_code=503, detail="Razorpay checkout is temporarily unavailable.")


def ensure_payment_tables() -> None:
    """Initializes payment tables and applies idempotent billing migrations."""
    global _payment_table_initialized
    if _payment_table_initialized and not db.is_testing():
        return
    conn = db.get_conn()
    try:
        cur = conn.cursor()
        db.execute(
            cur,
            """
            CREATE TABLE IF NOT EXISTS payment_orders (
                order_id TEXT PRIMARY KEY,
                user_id INTEGER,
                user_email TEXT NOT NULL,
                amount_paise INTEGER NOT NULL,
                currency TEXT NOT NULL DEFAULT 'INR',
                status TEXT NOT NULL DEFAULT 'created',
                payment_id TEXT DEFAULT '',
                created_ts INTEGER NOT NULL,
                paid_ts INTEGER DEFAULT 0
            )
            """,
        )
        columns = db.list_columns(conn, "payment_orders")
        if "refund_id" not in columns:
            db.execute(cur, "ALTER TABLE payment_orders ADD COLUMN refund_id TEXT DEFAULT ''")
        if "refunded_ts" not in columns:
            db.execute(cur, "ALTER TABLE payment_orders ADD COLUMN refunded_ts INTEGER DEFAULT 0")
        db.execute(
            cur,
            """
            CREATE TABLE IF NOT EXISTS razorpay_webhook_events (
                event_id TEXT PRIMARY KEY,
                event_name TEXT NOT NULL,
                received_ts INTEGER NOT NULL
            )
            """,
        )
        conn.commit()
        _payment_table_initialized = True
    finally:
        conn.close()


def _activate_premium_for_order(
    order_id: str,
    payment_id: str,
    amount: int,
    currency: str,
    premium_days: int = 30,
) -> tuple[bool, str]:
    """Marks payment_orders paid and upgrades the user to premium idempotently."""
    ensure_payment_tables()
    now_ts = int(time.time())
    expires_ts = (now_ts + premium_days * 86400) if premium_days > 0 else 0

    conn = db.get_conn()
    try:
        cur = conn.cursor()
        db.execute(
            cur,
            "SELECT user_email, status, amount_paise, currency, payment_id FROM payment_orders WHERE order_id=?",
            (order_id,),
        )
        row = cur.fetchone()
        if not row or row[2] != amount or row[3] != currency:
            return False, ""
        user_email = row[0]

        if row[1] == "refunded":
            return False, user_email
        if row[1] == "paid":
            return row[4] == payment_id, user_email

        db.execute(
            cur,
            "UPDATE payment_orders SET status='paid', payment_id=?, paid_ts=? WHERE order_id=? AND status='created'",
            (payment_id, now_ts, order_id),
        )
        if cur.rowcount != 1:
            db.execute(
                cur,
                "SELECT payment_id FROM payment_orders WHERE order_id=? AND status='paid'",
                (order_id,),
            )
            paid = cur.fetchone()
            return bool(paid and paid[0] == payment_id), user_email

        db.execute(
            cur,
            """
            UPDATE users
            SET plan='premium', premium_since=?, premium_expires_ts=?
            WHERE email=?
            """,
            (now_ts, expires_ts, user_email),
        )
        conn.commit()
    finally:
        conn.close()

    log_audit(user_email, "razorpay_premium_activated", f"order={order_id},payment={payment_id}")
    return True, user_email


def _record_refund(payment_id: str, refund_id: str) -> tuple[bool, str]:
    """Record a refund and revoke Premium only when no paid order remains."""
    ensure_payment_tables()
    conn = db.get_conn()
    user_email = ""
    revoked = False
    try:
        cur = conn.cursor()
        db.execute(cur, "SELECT order_id,user_email,status FROM payment_orders WHERE payment_id=?", (payment_id,))
        row = cur.fetchone()
        if not row:
            return False, ""
        order_id, user_email, status = row
        if status == "refunded":
            return True, user_email
        now_ts = int(time.time())
        db.execute(
            cur,
            "UPDATE payment_orders SET status='refunded', refund_id=?, refunded_ts=? WHERE order_id=?",
            (refund_id, now_ts, order_id),
        )
        db.execute(cur, "SELECT COUNT(*) FROM payment_orders WHERE user_email=? AND status='paid'", (user_email,))
        if int(cur.fetchone()[0] or 0) == 0:
            db.execute(
                cur,
                "UPDATE users SET plan='free', premium_since=0, premium_expires_ts=0 WHERE email=? AND plan='premium'",
                (user_email,),
            )
            revoked = cur.rowcount > 0
        conn.commit()
    finally:
        conn.close()
    log_audit(user_email, "razorpay_payment_refunded", f"payment={payment_id},refund={refund_id},premium_revoked={revoked}")
    return True, user_email


def _verify_payment_signature(order_id: str, payment_id: str, signature: str, secret: str) -> bool:
    expected = hmac.new(
        secret.encode("utf-8"),
        f"{order_id}|{payment_id}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(expected, signature.lower())


def _verify_webhook_signature(raw_body: bytes, signature: str, webhook_secret: str) -> bool:
    expected = hmac.new(
        webhook_secret.encode("utf-8"),
        raw_body,
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(expected.encode("ascii"), signature.encode("utf-8"))


@router.post("/billing/razorpay/order")
def create_razorpay_order(request: Request, quote: Optional[RazorpayOrderRequest] = None):
    """Creates a Razorpay order for the authenticated user."""
    if not request.session.get("user_id") or is_admin_session(request):
        raise HTTPException(status_code=401, detail="Authentication required.")
    if is_premium_user(request):
        raise HTTPException(status_code=400, detail="Your account is already on Premium.")

    key_id, key_secret, _wh, _days = _razorpay_config()
    _require_checkout_config(key_id, key_secret)
    amount_paise = get_premium_price_paise()
    if quote is not None and quote.expected_amount != amount_paise:
        raise HTTPException(status_code=409, detail="The Premium price changed. Refresh this page before continuing.")

    user_id = int(request.session.get("user_id") or 0)
    user_email = (request.session.get("user_email") or "").strip().lower()
    user_name = (request.session.get("user_name") or "").strip()
    if not user_email:
        raise HTTPException(status_code=401, detail="User email is required.")

    # Reuse a recent unpaid order for this account to make double-clicks and retries safe.
    ensure_payment_tables()
    conn = db.get_conn()
    try:
        cur = conn.cursor()
        db.execute(
            cur,
            "SELECT order_id,amount_paise,currency FROM payment_orders WHERE user_email=? AND amount_paise=? AND status='created' AND created_ts>=? ORDER BY created_ts DESC LIMIT 1",
            (user_email, amount_paise, int(time.time()) - 900),
        )
        existing = cur.fetchone()
    finally:
        conn.close()
    if existing:
        return JSONResponse({
            "key_id": key_id,
            "order_id": existing[0],
            "amount": existing[1],
            "currency": existing[2],
            "user_email": user_email,
            "user_name": user_name,
        })

    receipt = f"rcpt_{uuid4().hex}"
    try:
        order_data = razorpay.Client(auth=(key_id, key_secret)).order.create(
            {"amount": amount_paise, "currency": "INR", "receipt": receipt},
            timeout=10.0,
        )
    except razorpay.errors.BadRequestError as exc:
        description = " ".join(str(exc).replace(key_secret, "[redacted]").replace(key_id, "[redacted]").split())
        logger.warning(
            "Razorpay rejected the order (amount_paise=%s, key_prefix=%s): %s",
            amount_paise, _razorpay_key_prefix(key_id), description[:200],
        )
        raise HTTPException(status_code=500, detail="Could not create Razorpay order.") from exc
    except Exception as exc:
        logger.warning("Razorpay order creation failed (%s)", type(exc).__name__)
        raise HTTPException(status_code=500, detail="Could not create Razorpay order.") from exc

    order_id = str(order_data.get("id") or "").strip()
    if (
        not order_id.startswith("order_")
        or order_data.get("amount") != amount_paise
        or order_data.get("currency") != "INR"
    ):
        raise HTTPException(status_code=500, detail="Invalid order response from Razorpay.")

    conn = db.get_conn()
    try:
        cur = conn.cursor()
        db.execute(
            cur,
            """
            INSERT INTO payment_orders(order_id, user_id, user_email, amount_paise, currency, status, created_ts)
            VALUES (?, ?, ?, ?, 'INR', 'created', ?)
            """,
            (order_id, user_id, user_email, amount_paise, int(time.time())),
        )
        conn.commit()
    finally:
        conn.close()

    logger.info("Razorpay order created (key_prefix=%s)", _razorpay_key_prefix(key_id))
    return JSONResponse(
        {
            "key_id": key_id,
            "order_id": order_id,
            "amount": amount_paise,
            "currency": "INR",
            "user_email": user_email,
            "user_name": user_name,
        }
    )


@router.post("/billing/razorpay/verify")
def verify_razorpay_payment(request: Request, payload: Optional[dict] = None):
    """Verifies Checkout and activates Premium once the payment is captured."""
    if not request.session.get("user_id") or is_admin_session(request):
        raise HTTPException(status_code=401, detail="Authentication required.")

    key_id, key_secret, _wh, premium_days = _razorpay_config()
    _require_checkout_config(key_id, key_secret)
    try:
        checkout = RazorpayVerifyRequest(**(payload or {}))
    except ValidationError as exc:
        raise HTTPException(status_code=400, detail="Missing or invalid payment verification fields.") from exc

    user_email = (request.session.get("user_email") or "").strip().lower()
    ensure_payment_tables()
    conn = db.get_conn()
    try:
        cur = conn.cursor()
        db.execute(
            cur,
            "SELECT order_id, user_email, amount_paise, currency, status, payment_id FROM payment_orders WHERE order_id=?",
            (checkout.razorpay_order_id,),
        )
        row = cur.fetchone()
    finally:
        conn.close()

    if not row or row[1] != user_email:
        raise HTTPException(status_code=403, detail="Order does not belong to this account.")

    order_id, _, amount, currency, status, paid_id = row
    payment_id = checkout.razorpay_payment_id
    if not _verify_payment_signature(order_id, payment_id, checkout.razorpay_signature, key_secret):
        raise HTTPException(status_code=400, detail="Invalid payment signature.")

    if status == "paid":
        if paid_id != payment_id:
            raise HTTPException(status_code=400, detail="Order has already been paid.")
    else:
        try:
            payment = razorpay.Client(auth=(key_id, key_secret)).payment.fetch(payment_id, timeout=10.0)
        except Exception as exc:
            logger.warning("Razorpay payment lookup failed (%s)", type(exc).__name__)
            raise HTTPException(status_code=500, detail="Could not confirm payment status. Please retry verification.") from exc

        if payment.get("order_id") != order_id or payment.get("amount") != amount or payment.get("currency") != currency:
            raise HTTPException(status_code=400, detail="Payment does not match the order.")
        if payment.get("status") != "captured":
            raise HTTPException(status_code=409, detail="Payment is not yet captured. Please retry verification.")

        ok, _ = _activate_premium_for_order(order_id, payment_id, amount, currency, premium_days)
        if not ok:
            raise HTTPException(status_code=400, detail="Could not activate Premium for this order.")

    request.session["user_plan"] = "premium"
    return JSONResponse({"status": "ok", "plan": "premium", "user_email": user_email})


@router.post("/billing/razorpay/webhook")
async def razorpay_webhook(request: Request):
    """Handles Razorpay server-to-server payment webhooks (idempotent)."""
    key_id, key_secret, webhook_secret, premium_days = _razorpay_config()
    _require_checkout_config(key_id, key_secret)
    if not webhook_secret:
        raise HTTPException(status_code=503, detail="Razorpay webhook secret not configured.")

    signature = (request.headers.get("x-razorpay-signature") or "").strip()
    raw_body = await request.body()
    if not signature or not _verify_webhook_signature(raw_body, signature, webhook_secret):
        raise HTTPException(status_code=400, detail="Invalid webhook signature.")

    try:
        event = json.loads(raw_body.decode("utf-8"))
    except Exception as exc:
        raise HTTPException(status_code=400, detail="Invalid webhook JSON.") from exc

    event_name = str(event.get("event") or "")
    event_id = (request.headers.get("x-razorpay-event-id") or event.get("id") or "").strip()
    if event_name not in ("payment.captured", "order.paid", "payment.refunded", "refund.processed"):
        return JSONResponse({"status": "ignored", "event": event_name})

    ensure_payment_tables()
    if event_id:
        conn = db.get_conn()
        try:
            cur = conn.cursor()
            db.execute(cur, "SELECT 1 FROM razorpay_webhook_events WHERE event_id=?", (event_id,))
            if cur.fetchone():
                return JSONResponse({"status": "duplicate", "event": event_name})
            db.execute(
                cur,
                "INSERT INTO razorpay_webhook_events(event_id,event_name,received_ts) VALUES(?,?,?)",
                (event_id, event_name, int(time.time())),
            )
            conn.commit()
        finally:
            conn.close()

    payload_obj = event.get("payload") or {}
    payment_entity = (payload_obj.get("payment") or {}).get("entity") or {}
    order_entity = (payload_obj.get("order") or {}).get("entity") or {}

    if event_name in ("payment.refunded", "refund.processed"):
        refund_entity = (payload_obj.get("refund") or {}).get("entity") or {}
        payment_id = str(payment_entity.get("id") or refund_entity.get("payment_id") or "").strip()
        refund_id = str(refund_entity.get("id") or "").strip()
        if not payment_id or not refund_id:
            return JSONResponse({"status": "ignored", "reason": "missing_refund_identifiers"})
        ok, refunded_email = _record_refund(payment_id, refund_id)
        return JSONResponse({"status": "ok" if ok else "ignored", "user_email": refunded_email})

    order_id = str(payment_entity.get("order_id") or order_entity.get("id") or "").strip()
    payment_id = str(payment_entity.get("id") or "").strip()
    if not order_id or not payment_id or payment_entity.get("status") != "captured":
        return JSONResponse({"status": "ignored", "reason": "missing_captured_payment"})

    ok, activated_email = _activate_premium_for_order(
        order_id=order_id,
        payment_id=payment_id,
        amount=payment_entity.get("amount"),
        currency=payment_entity.get("currency"),
        premium_days=premium_days,
    )
    return JSONResponse({"status": "ok" if ok else "ignored", "user_email": activated_email})
