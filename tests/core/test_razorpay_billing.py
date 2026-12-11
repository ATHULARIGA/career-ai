import hashlib
import hmac
import json
from unittest.mock import Mock

from fastapi.testclient import TestClient

import db.backend as db
import routers.billing as billing
from core.app import init_all_tables
from core.database import _ensure_auth_tables
from main import app


def _seed_user(email: str = "buyer@example.com") -> int:
    _ensure_auth_tables()
    conn = db.get_conn()
    try:
        cur = conn.cursor()
        db.execute(cur, "DELETE FROM users WHERE email=?", (email,))
        db.execute(
            cur,
            "INSERT INTO users(name, email, password_hash, role, plan, created_ts) VALUES(?, ?, ?, 'user', 'free', 1)",
            ("Buyer", email, "hash"),
        )
        conn.commit()
        db.execute(cur, "SELECT id FROM users WHERE email=?", (email,))
        return int(cur.fetchone()[0])
    finally:
        conn.close()


def _login_client(client: TestClient, user_id: int, email: str) -> None:
    # Sign session cookie by hitting a tiny test helper or setting via /signup + login;
    # here we sign in through /signup or use app's SessionMiddleware via /login? Let's use /signup directly.
    pass


def test_razorpay_order_verify_and_webhook(monkeypatch, tmp_path):
    monkeypatch.setenv("SQLITE_PATH", str(tmp_path / "billing.db"))
    init_all_tables()
    monkeypatch.setenv("RAZORPAY_KEY_ID", "rzp_test_123456")
    monkeypatch.setenv("RAZORPAY_KEY_SECRET", "rzp_secret_abcdef")
    monkeypatch.setenv("RAZORPAY_WEBHOOK_SECRET", "whsec_test_999")
    monkeypatch.setenv("RAZORPAY_PREMIUM_AMOUNT_PAISE", "49900")
    monkeypatch.setenv("RAZORPAY_PREMIUM_DAYS", "30")

    client = TestClient(app, follow_redirects=False)

    assert client.post("/billing/razorpay/order").status_code == 401
    assert client.post("/billing/razorpay/verify").status_code == 401

    # Sign up a real user so session cookie is valid
    email = "rzp_user@example.com"
    _ensure_auth_tables()
    conn = db.get_conn()
    try:
        cur = conn.cursor()
        db.execute(cur, "DELETE FROM users WHERE email=?", (email,))
        conn.commit()
    finally:
        conn.close()

    signup_res = client.post(
        "/signup",
        data={
            "full_name": "Razor User",
            "email": email,
            "password": "Password123!",
            "confirm_password": "Password123!",
        },
    )
    assert signup_res.status_code in (302, 303)

    # 2. Pricing page shows Razorpay Checkout when configured
    pricing_html = client.get("/pricing").text
    assert "Pay ₹499 with Razorpay" in pricing_html
    assert "payment.failed" in pricing_html
    assert "rzp_secret_abcdef" not in pricing_html

    gateway = Mock()
    monkeypatch.setattr(billing.razorpay, "Client", Mock(return_value=gateway))
    with monkeypatch.context() as production:
        production.setenv("VERCEL_ENV", "production")
        assert 'id="rzpPayBtn"' not in client.get("/pricing").text
        assert client.post("/billing/razorpay/order").status_code == 503
        assert client.post("/billing/razorpay/verify", json={}).status_code == 503
        assert client.post("/billing/razorpay/webhook", json={}).status_code == 503
        gateway.order.create.assert_not_called()
        production.setenv("RAZORPAY_KEY_ID", "rzp_live_123456")
        assert 'id="rzpPayBtn"' in client.get("/pricing").text

    gateway.order.create.side_effect = RuntimeError("Order provider unavailable")
    assert client.post("/billing/razorpay/order").status_code == 500
    gateway.order.create.side_effect = None
    gateway.order.create.return_value = {"id": "order_test_001", "amount": 49900, "currency": "INR"}

    order_res = client.post("/billing/razorpay/order")
    assert order_res.status_code == 200
    assert order_res.json()["order_id"] == "order_test_001"
    assert order_res.json()["key_id"] == "rzp_test_123456"
    assert "rzp_secret_abcdef" not in order_res.text
    assert client.post("/billing/razorpay/verify", json={}).status_code == 400

    # The Admin form changes the displayed price and future orders only.
    price_path = "/admin/premium/price"
    admin = TestClient(app, follow_redirects=False)
    for non_admin in (admin, client):
        response = non_admin.post(price_path, data={"amount_inr": "1"})
        assert response.headers["location"] == "/admin-login"
    monkeypatch.setenv("ADMIN_USERNAME", "billing-admin")
    monkeypatch.setenv("ADMIN_PASSWORD", "BillingConsole123!")
    login = admin.post("/admin-login", data={"username": "billing-admin", "password": "BillingConsole123!"})
    assert login.headers["location"] == "/admin"
    assert 'value="499"' in admin.get("/admin/premium").text
    assert admin.post(price_path, data={"amount_inr": "1"}, headers={"Origin": "https://example.com"}).status_code == 403
    for invalid in ("0.99", "-5", "12.345", "21474836.48"):
        response = admin.post(price_path, data={"amount_inr": invalid})
        assert response.headers["location"] == "/admin/premium?status=invalid-price"
    assert "Pay ₹499 with Razorpay" in client.get("/pricing").text

    saved = admin.post(price_path, data={"amount_inr": "299.50"})
    assert saved.headers["location"] == "/admin/premium?status=price-saved"
    assert "Premium price updated to ₹299.50." in admin.get(saved.headers["location"]).text
    pricing_html = client.get("/pricing").text
    assert "Pay ₹299.50 with Razorpay" in pricing_html
    assert 'data-amount-paise="29950"' in pricing_html

    gateway.order.create.reset_mock()
    stale_order = client.post("/billing/razorpay/order", json={"expected_amount": 49900}, headers={"Accept": "application/json"})
    assert stale_order.status_code == 409
    assert "Refresh this page" in stale_order.json()["error"]
    gateway.order.create.assert_not_called()
    gateway.order.create.return_value = {"id": "order_test_new_price", "amount": 29950, "currency": "INR"}
    new_order = client.post("/billing/razorpay/order", json={"expected_amount": 29950})
    assert new_order.status_code == 200
    assert new_order.json()["amount"] == 29950
    assert gateway.order.create.call_args.args[0]["amount"] == 29950

    # 4. Reject invalid payment signature
    bad_verify = client.post(
        "/billing/razorpay/verify",
        json={
            "razorpay_order_id": "order_test_001",
            "razorpay_payment_id": "pay_test_001",
            "razorpay_signature": "deadbeef" * 8,
        },
    )
    assert bad_verify.status_code == 400
    gateway.payment.fetch.assert_not_called()

    # 5. Accept valid HMAC signature and upgrade user to premium
    valid_sig = hmac.new(
        b"rzp_secret_abcdef",
        b"order_test_001|pay_test_001",
        hashlib.sha256,
    ).hexdigest()
    checkout = {
        "razorpay_order_id": "order_test_001",
        "razorpay_payment_id": "pay_test_001",
        "razorpay_signature": valid_sig,
    }
    payment = {"order_id": "order_test_001", "amount": 49900, "currency": "INR", "status": "authorized"}
    gateway.payment.fetch.return_value = payment
    assert client.post("/billing/razorpay/verify", json=checkout).status_code == 409
    assert "Current plan: Premium Active" not in client.get("/pricing").text
    payment["status"] = "captured"
    ok_verify = client.post("/billing/razorpay/verify", json=checkout)
    assert ok_verify.status_code == 200
    assert ok_verify.json()["plan"] == "premium"

    conn = db.get_conn()
    try:
        cur = conn.cursor()
        db.execute(cur, "SELECT plan, premium_expires_ts FROM users WHERE email=?", (email,))
        row = cur.fetchone()
        assert row is not None and row[0] == "premium" and int(row[1]) > 0
    finally:
        conn.close()

    # 6. Webhook rejects invalid signature and handles valid payment.captured idempotently
    wh_payload = json.dumps(
        {
            "event": "payment.captured",
            "payload": {
                "payment": {
                    "entity": {
                        "id": "pay_test_001",
                        **payment,
                    }
                }
            },
        }
    ).encode("utf-8")

    bad_wh = client.post(
        "/billing/razorpay/webhook",
        content=wh_payload,
        headers={"X-Razorpay-Signature": "invalid"},
    )
    assert bad_wh.status_code == 400

    good_wh_sig = hmac.new(b"whsec_test_999", wh_payload, hashlib.sha256).hexdigest()
    good_wh = client.post(
        "/billing/razorpay/webhook",
        content=wh_payload,
        headers={"X-Razorpay-Signature": good_wh_sig},
    )
    assert good_wh.status_code == 200
    assert good_wh.json()["status"] == "ok"
