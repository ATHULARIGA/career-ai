import logging
import os
import re
import secrets
import time
import traceback
import urllib.parse

import requests
from fastapi import APIRouter, Form, Request
from fastapi.responses import (
    HTMLResponse,
    PlainTextResponse,
    RedirectResponse,
)

from core import *
from services.analytics.acquisition import record_campaign_signup

_log = logging.getLogger(__name__)

router = APIRouter()


def _safe_coding_next(raw: Optional[str]) -> str:
    val = (raw or "").strip()
    if not val or len(val) > 200:
        return ""
    if any(ch in val for ch in ("\r", "\n", "\\")):
        return ""
    if not (val == "/coding" or val.startswith("/coding?")):
        return ""
    return val


def _post_login_destination(request: Request, default: str = "/", next_url: str = "") -> str:
    """Resume only validated interview or coding routes after sign-in."""
    saved_id = request.session.pop("interview_after_login", None)
    interview_id = interview_sign_in_id(request) or saved_id
    if interview_id is not None:
        if not interview_id:
            return "/interview"
        return "/interview?" + urllib.parse.urlencode({"session_id": interview_id})
    safe_next = _safe_coding_next(next_url) or _safe_coding_next(request.session.pop("coding_after_login", None))
    if safe_next:
        return safe_next
    return default


def _safe_public_base_url(request: Request) -> str:
    """Resolve a validated base URL for redirects/links, rejecting untrusted Host headers."""
    from core.config import PUBLIC_BASE_URL, TRUSTED_HOSTS

    host = (request.headers.get("x-forwarded-host") or request.url.netloc or "").split(",")[0].strip().lower()
    host_only = host.split(":", 1)[0]
    proto = (request.headers.get("x-forwarded-proto") or request.url.scheme or "https").split(",")[0].strip().lower()
    if proto not in ("http", "https"):
        proto = "https"

    def _is_trusted(h: str) -> bool:
        if not h:
            return False
        for pattern in TRUSTED_HOSTS or []:
            p = pattern.strip().lower().split(":", 1)[0]
            if not p or p == "*":
                continue
            if p.startswith("*.") and (h.endswith(p[1:]) or h == p[2:]):
                return True
            if h == p:
                return True
        return False

    if _is_trusted(host_only):
        return f"{proto}://{host}"
    return PUBLIC_BASE_URL


def get_google_redirect_uri(request: Request) -> str:
    env_uri = os.getenv("GOOGLE_REDIRECT_URI", "").strip()
    if env_uri:
        return env_uri
    return f"{_safe_public_base_url(request)}/auth/google/callback"


@router.get("/auth/google", response_class=RedirectResponse)
def google_auth_login(request: Request):
    interview_id = interview_sign_in_id(request)
    if interview_id:
        request.session["interview_after_login"] = interview_id
    safe_next = _safe_coding_next(request.query_params.get("next"))
    if safe_next:
        request.session["coding_after_login"] = safe_next
    client_id = (os.getenv("GOOGLE_CLIENT_ID") or os.getenv("google_client_id") or "").strip().strip("'\"")
    if not client_id:
        _log.warning("Google OAuth initiated but GOOGLE_CLIENT_ID is not configured.")
        return RedirectResponse("/login?error=Google+Sign-In+is+not+configured+yet", status_code=303)

    state = secrets.token_urlsafe(32)
    request.session["oauth_state"] = state
    redirect_uri = get_google_redirect_uri(request)

    params = {
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": "openid email profile",
        "state": state,
        "access_type": "online",
        "prompt": "select_account",
    }
    google_url = f"https://accounts.google.com/o/oauth2/v2/auth?{urllib.parse.urlencode(params)}"
    return RedirectResponse(google_url, status_code=303)


def _login_error_redirect(message: str) -> RedirectResponse:
    from urllib.parse import quote_plus

    return RedirectResponse(f"/login?error={quote_plus(message)}", status_code=303)


def _exchange_google_code(code: str, client_id: str, client_secret: str, redirect_uri: str) -> tuple[Optional[str], Optional[RedirectResponse]]:
    try:
        resp = requests.post(
            "https://oauth2.googleapis.com/token",
            data={
                "code": code,
                "client_id": client_id,
                "client_secret": client_secret,
                "redirect_uri": redirect_uri,
                "grant_type": "authorization_code",
            },
            headers={"Accept": "application/json"},
            timeout=10,
        )
    except Exception as exc:
        _log.error("Google token request exception: %s", exc)
        return None, _login_error_redirect("Error connecting to Google authentication service")

    if resp.status_code != 200:
        _log.error("Google token exchange failed: %s %s", resp.status_code, resp.text)
        return None, _login_error_redirect("Failed to exchange Google authorization token")

    access_token = resp.json().get("access_token")
    if not access_token:
        return None, _login_error_redirect("Failed to obtain access token from Google")
    return access_token, None


def _fetch_google_userinfo(access_token: str) -> tuple[Optional[dict], Optional[RedirectResponse]]:
    try:
        resp = requests.get(
            "https://www.googleapis.com/oauth2/v3/userinfo",
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=10,
        )
    except Exception as exc:
        _log.error("Google userinfo request exception: %s", exc)
        return None, _login_error_redirect("Error fetching Google user profile")

    if resp.status_code != 200:
        _log.error("Google userinfo fetch failed: %s %s", resp.status_code, resp.text)
        return None, _login_error_redirect("Failed to retrieve Google user profile")
    return resp.json(), None


def _sync_google_user(email: str, full_name: str) -> tuple[int, str, str, str, bool]:
    conn = db.get_conn()
    cur = conn.cursor()
    try:
        db.execute(cur, "SELECT id, full_name, role, plan FROM users WHERE email=?", (email,))
        row = cur.fetchone()
        has_auth_provider = "auth_provider" in db.list_columns(conn, "users")
        if row:
            user_id = int(row[0])
            full_name = row[1] or full_name
            role = row[2] or "user"
            plan = row[3] or "free"
            if has_auth_provider:
                db.execute(cur, "UPDATE users SET auth_provider='google' WHERE id=?", (user_id,))
                conn.commit()
            return user_id, full_name, role, plan, False

        dummy_hash = hash_password(f"oauth:google:{secrets.token_hex(16)}")
        now = int(time.time())
        if has_auth_provider:
            db.execute(
                cur,
                "INSERT INTO users(full_name,email,password_hash,role,plan,auth_provider,password_updated_ts,created_ts) VALUES(?,?,?,?,?,?,?,?)",
                (full_name, email, dummy_hash, "user", "free", "google", now, now),
            )
        else:
            db.execute(
                cur,
                "INSERT INTO users(full_name,email,password_hash,role,plan,password_updated_ts,created_ts) VALUES(?,?,?,?,?,?,?)",
                (full_name, email, dummy_hash, "user", "free", now, now),
            )
        conn.commit()
        db.execute(cur, "SELECT id FROM users WHERE email=?", (email,))
        created_row = cur.fetchone()
        return int((created_row or [0])[0] or 0), full_name, "user", "free", True
    finally:
        conn.close()


def _google_picture_url(value: object) -> str:
    if not isinstance(value, str) or not value or len(value) > 512:
        return ""
    try:
        url = urllib.parse.urlsplit(value)
    except ValueError:
        return ""
    if url.scheme == "https" and re.fullmatch(r"lh[0-9]+\.googleusercontent\.com", url.netloc):
        return value
    return ""


@router.get("/auth/google/callback", response_class=RedirectResponse)
def google_auth_callback(request: Request):
    if error := request.query_params.get("error"):
        _log.info("Google OAuth returned error: %s", error)
        return _login_error_redirect("Google Sign-In was cancelled")

    client_id = (os.getenv("GOOGLE_CLIENT_ID") or os.getenv("google_client_id") or "").strip().strip("'\"")
    client_secret = (os.getenv("GOOGLE_CLIENT_SECRET") or os.getenv("google_client_secret") or "").strip().strip("'\"")
    if not client_id or not client_secret:
        return _login_error_redirect("Google OAuth credentials are not configured")

    query_state = request.query_params.get("state")
    saved_state = request.session.pop("oauth_state", None)
    if not saved_state or saved_state != query_state:
        _log.warning("Google OAuth state mismatch: saved=%s, query=%s", saved_state, query_state)
        return _login_error_redirect("Invalid or expired session. Please try again.")

    code = request.query_params.get("code")
    if not code:
        return _login_error_redirect("Missing authorization code from Google")

    access_token, err_resp = _exchange_google_code(code, client_id, client_secret, get_google_redirect_uri(request))
    if err_resp:
        return err_resp

    user_info, err_resp = _fetch_google_userinfo(access_token)
    if err_resp:
        return err_resp

    email = (user_info.get("email") or "").strip().lower()
    if not email or "@" not in email:
        return _login_error_redirect("Google did not provide a valid email address")
    if user_info.get("email_verified") is False:
        return _login_error_redirect("Google account email is not verified")

    full_name = (user_info.get("name") or user_info.get("given_name") or email.split("@")[0]).strip()
    if len(full_name) < 2:
        full_name = email.split("@")[0].capitalize()

    try:
        user_id, full_name, role, plan, created = _sync_google_user(email, full_name)
    except Exception:
        _log.error("Google user database sync failed: %s", traceback.format_exc())
        return _login_error_redirect("Account creation failed. Please try again.")

    # Never elevate to admin via Google OAuth; /admin requires explicit /admin-login.
    if created:
        record_campaign_signup(request, user_id)
    signup_destination = "/?auth=signup&provider=google" if created else "/?auth=success"
    destination = _post_login_destination(request, signup_destination)
    request.session.clear()
    request.session["user_id"] = int(user_id)
    request.session["user_name"] = full_name
    request.session["user_email"] = email
    request.session["user_role"] = "user" if role == "admin" else role
    request.session["user_plan"] = plan
    request.session["login_provider"] = "google"
    picture = _google_picture_url(user_info.get("picture"))
    if picture:
        request.session["google_profile_picture"] = picture

    return RedirectResponse(destination, status_code=303)

@router.post("/signup", response_class=HTMLResponse)
def signup(
    request: Request,
    full_name: str = Form(...),
    email: str = Form(...),
    password: str = Form(...),
    confirm_password: str = Form(...),
    website: str = Form(""),
    next: str = Form(""),
):
    if (website or "").strip():
        return templates.TemplateResponse(request=request, name="signup.html", context={"request": request, "error": "Request blocked."})
    full_name = full_name.strip()
    email = email.strip().lower()
    blocked, retry = is_rate_limited(request, "signup", identity=email, max_attempts=15, window_sec=300, block_sec=600)
    if blocked:
        return templates.TemplateResponse(
            request=request,
            name="signup.html",
            status_code=429,
            context={"request": request, "error": f"Too many signup attempts. Try again in {retry}s."},
        )
    record_auth_failure(request, "signup", identity=email, window_sec=300)

    if len(full_name) < 2:
        return templates.TemplateResponse(request=request, name="signup.html", context={"request": request, "error": "Enter a valid name."})
    if "@" not in email or "." not in email:
        return templates.TemplateResponse(request=request, name="signup.html", context={"request": request, "error": "Enter a valid email."})
    pw_error = validate_password_strength(password)
    if pw_error:
        return templates.TemplateResponse(request=request, name="signup.html", context={"request": request, "error": pw_error})
    if password != confirm_password:
        return templates.TemplateResponse(request=request, name="signup.html", context={"request": request, "error": "Passwords do not match."})

    conn = db.get_conn()
    cur = conn.cursor()
    try:
        # Check if email already exists first – gives a clear, user-friendly error
        db.execute(cur, "SELECT id FROM users WHERE email=?", (email,))
        if cur.fetchone():
            conn.close()
            return templates.TemplateResponse(
                request=request,
                name="signup.html",
                context={"request": request, "error": "An account with this email already exists. Try logging in or use a different email."},
            )
        db.execute(cur,
            "INSERT INTO users(full_name,email,password_hash,role,password_updated_ts,created_ts) VALUES(?,?,?,?,?,?)",
            (full_name, email, hash_password(password), "user", int(time.time()), int(time.time())),
        )
        conn.commit()
        db.execute(cur, "SELECT id FROM users WHERE email=?", (email,))
        row = cur.fetchone()
        user_id = int((row or [0])[0] or 0)
    except Exception:
        err_detail = traceback.format_exc()
        _log.error("Signup error: %s", err_detail)
        try:
            conn.close()
        except Exception:
            pass
        return templates.TemplateResponse(request=request, name="signup.html", context={"request": request, "error": "Signup failed. Please try again or contact support."})
    conn.close()

    record_campaign_signup(request, user_id)
    destination = _post_login_destination(request, "/?auth=signup", next_url=next)
    request.session.clear()
    request.session["user_id"] = int(user_id)
    request.session["user_name"] = full_name
    request.session["user_email"] = email
    request.session["user_role"] = "user"
    request.session["user_plan"] = "free"
    return RedirectResponse(destination, status_code=303)


@router.post("/login", response_class=HTMLResponse)
def login(
    request: Request,
    email: str = Form(...),
    password: str = Form(...),
    website: str = Form(""),
    next: str = Form(""),
):
    if (website or "").strip():
        return templates.TemplateResponse(request=request, name="login.html", context={"request": request, "error": "Request blocked."})
    identity = email.strip()
    email = identity.lower()
    blocked, retry = is_rate_limited(request, "login", identity=email)
    if blocked:
        return templates.TemplateResponse(request=request, name="login.html", context={"request": request, "error": f"Too many attempts. Try again in {retry}s."})

    # Admin credentials check: logs in to regular site only (NOT admin panel).
    # Admin panel access exclusively requires /admin-login.
    admin_username, admin_password, admin_email = get_admin_settings()
    is_admin_identity = (
        (admin_username and identity.lower() == admin_username.lower())
        or (admin_email and email == admin_email.lower())
    )
    if (
        admin_password
        and is_admin_identity
        and hmac.compare_digest(password.encode("utf-8"), admin_password.encode("utf-8"))
    ):
        # Log admin in as a regular non-admin session for site access.
        # Admin panel access exclusively requires /admin-login.
        destination = _post_login_destination(request, "/", next_url=next)
        request.session.clear()
        request.session["user_id"] = -1
        request.session["user_name"] = "Admin"
        request.session["user_email"] = admin_email or admin_username
        request.session["user_role"] = "user"
        request.session["user_plan"] = "premium"
        record_auth_success(request, "login", identity=email)
        log_audit("admin", "admin_site_login", "Admin logged into site via /login")
        return RedirectResponse(destination, status_code=303)

    conn = db.get_conn()
    try:
        cur = conn.cursor()
        db.execute(cur, "SELECT id, full_name, email, password_hash, role, plan FROM users WHERE email=?", (email,))
        row = cur.fetchone()
        if not row or not verify_password(row[3], password):
            record_auth_failure(request, "login", identity=email)
            return templates.TemplateResponse(request=request, name="login.html", context={"request": request, "error": "Invalid email or password."})
        if not str(row[3]).startswith("pbkdf2_sha256$"):
            db.execute(
                cur,
                "UPDATE users SET password_hash=?, password_updated_ts=? WHERE id=?",
                (hash_password(password), int(time.time()), int(row[0])),
            )
            conn.commit()
    finally:
        conn.close()
    record_auth_success(request, "login", identity=email)

    db_role = (row[4] or "user").strip().lower()
    destination = _post_login_destination(request, "/", next_url=next)
    request.session.clear()
    request.session["user_id"] = int(row[0])
    request.session["user_name"] = row[1]
    request.session["user_email"] = row[2]
    # Admin panel access exclusively requires /admin-login (never auto-elevate via /login).
    request.session["user_role"] = "user" if db_role == "admin" else db_role
    if db_role == "admin":
        request.session["staff_password_verified"] = True
    request.session["user_plan"] = (row[5] or "free")
    request.session["login_ts"] = int(time.time())
    return RedirectResponse(destination, status_code=303)


@router.get("/logout")
def logout(request: Request):
    request.session.clear()
    return RedirectResponse("/", status_code=303)


@router.post("/account/memory")
def save_account_memory(
    request: Request,
    target_role: str = Form(""),
    target_company: str = Form(""),
    focus_area: str = Form(""),
):
    if not request.session.get("user_id") or is_admin_session(request):
        return RedirectResponse("/login", status_code=303)
    user_email = (request.session.get("user_email") or "").strip().lower()
    save_user_memory(user_email, target_role, target_company, focus_area)
    return RedirectResponse("/account?status=memory-saved", status_code=303)


@router.post("/premium/request")
def create_premium_request(
    request: Request,
    upi_txn_ref: str = Form(...),
    amount: str = Form(""),
    screenshot_url: str = Form(""),
    notes: str = Form(""),
):
    if not request.session.get("user_id") or is_admin_session(request):
        return RedirectResponse("/login", status_code=303)
    user_id = int(request.session.get("user_id") or 0)
    user_email = (request.session.get("user_email") or "").strip().lower()
    if is_premium_user(request):
        return RedirectResponse("/pricing?status=already-premium", status_code=303)

    upi_txn_ref = (upi_txn_ref or "").strip()
    amount = (amount or "").strip()
    screenshot_url = (screenshot_url or "").strip()
    notes = (notes or "").strip()
    if len(upi_txn_ref) < 5:
        return RedirectResponse("/pricing?status=invalid-ref", status_code=303)
    if screenshot_url and not screenshot_url.startswith(("http://", "https://")):
        return RedirectResponse("/pricing?status=invalid-link", status_code=303)

    conn = db.get_conn()
    try:
        cur = conn.cursor()
        db.execute(
            cur,
            """
            SELECT id FROM premium_requests
            WHERE user_email=? AND status='pending'
            ORDER BY created_ts DESC
            LIMIT 1
            """,
            (user_email,),
        )
        pending = cur.fetchone()
        if pending:
            return RedirectResponse("/pricing?status=already-pending", status_code=303)

        db.execute(
            cur,
            """
            INSERT INTO premium_requests(
                user_id,user_email,upi_txn_ref,amount,screenshot_url,notes,status,created_ts
            ) VALUES(?,?,?,?,?,?,?,?)
            """,
            (user_id, user_email, upi_txn_ref[:120], amount[:40], screenshot_url[:400], notes[:1000], "pending", int(time.time())),
        )
        conn.commit()
    finally:
        conn.close()
    log_audit(user_email or "user", "premium_request_submitted", f"txn={upi_txn_ref[:40]}")
    return RedirectResponse("/pricing?status=submitted", status_code=303)


@router.post("/account/delete")
def delete_account(request: Request):
    user_email = (request.session.get("user_email") or "").strip().lower()
    if not user_email or is_admin_session(request):
        return RedirectResponse("/", status_code=303)
    conn = db.get_conn()
    try:
        from db.repositories.assessments import ensure_assessment_schema
        from services.coding.coding_profile import ensure_coding_profile_tables
        ensure_assessment_schema(conn)
        ensure_coding_profile_tables(conn)
        cur = conn.cursor()
        for stmt in (
            "DELETE FROM interview_assessment_attempts WHERE candidate_id IN (SELECT id FROM users WHERE email=?)",
            "DELETE FROM interview_assessment_attempts WHERE assessment_id IN (SELECT id FROM interview_assessments WHERE owner_id IN (SELECT id FROM users WHERE email=?))",
            "DELETE FROM interview_assessment_questions WHERE assessment_id IN (SELECT id FROM interview_assessments WHERE owner_id IN (SELECT id FROM users WHERE email=?))",
            "DELETE FROM interview_assessments WHERE owner_id IN (SELECT id FROM users WHERE email=?)",
            "DELETE FROM users WHERE email=?",
            "DELETE FROM resume_reports WHERE user_email=?",
            "DELETE FROM coding_profiles WHERE user_email=?",
            "DELETE FROM coding_submissions WHERE user_email=?",
            "DELETE FROM coding_judge_jobs WHERE user_email=?",
            "DELETE FROM coding_attempt_timeline WHERE user_email=?",
            "DELETE FROM saved_resumes WHERE user_email=?",
            "DELETE FROM interview_sessions WHERE user_email=?",
            "DELETE FROM user_cheatsheets WHERE user_email=?",
            "DELETE FROM user_card_states WHERE user_email=?",
            "DELETE FROM bookings WHERE LOWER(email)=?",
            "DELETE FROM premium_requests WHERE user_email=?",
            "DELETE FROM user_memory WHERE user_email=?",
            "DELETE FROM document_chunks WHERE LOWER(user_email)=?",
            "DELETE FROM user_events WHERE LOWER(user_id)=?",
        ):
            db.execute(cur, stmt, (user_email,))
        conn.commit()
    except Exception as exc:
        try:
            conn.rollback()
        except Exception:
            pass
        _log.error("Account deletion failed for %s: %s", user_email, exc)
        return PlainTextResponse("Account deletion failed. Please try again later.", status_code=500)
    finally:
        conn.close()
    request.session.clear()
    return RedirectResponse("/", status_code=303)


@router.post("/forgot-password", response_class=HTMLResponse)
def forgot_password(request: Request, email: str = Form(...), website: str = Form("")):
    if (website or "").strip():
        return templates.TemplateResponse(request=request, name="forgot_password.html", context={"request": request, "error": "Request blocked."})
    email = (email or "").strip().lower()
    blocked, retry = is_rate_limited(request, "forgot_password", identity=email, max_attempts=4, window_sec=300, block_sec=900)
    if blocked:
        return templates.TemplateResponse(
            request=request,
            name="forgot_password.html",
            context={"request": request, "error": f"Too many requests. Try again in {retry}s."},
        )
    conn = db.get_conn()
    try:
        cur = conn.cursor()
        db.execute(cur, "SELECT id FROM users WHERE email=?", (email,))
        row = cur.fetchone()
        if row:
            token = secrets.token_urlsafe(28)
            expiry = int(time.time()) + 1800
            db.execute(
                cur,
                "UPDATE users SET reset_token=?, reset_token_expiry=? WHERE id=?",
                (token, expiry, int(row[0])),
            )
            conn.commit()
            base = _safe_public_base_url(request)
            reset_link = f"{base}/reset-password?token={token}"
            body = f"Reset your ResuMate password using this link:\n\n{reset_link}\n\nThis link expires in 30 minutes."
            send_mail(email, subject="ResuMate Password Reset", body=body)
    finally:
        conn.close()
    record_auth_success(request, "forgot_password", identity=email)
    return templates.TemplateResponse(
        request=request,
        name="forgot_password.html",
        context={"request": request, "message": "If this email exists, a reset link has been sent."},
    )


@router.post("/reset-password", response_class=HTMLResponse)
def reset_password(
    request: Request,
    token: str = Form(""),
    password: str = Form(...),
    confirm_password: str = Form(...),
    website: str = Form(""),
    next: str = Form(""),
):
    if (website or "").strip():
        return templates.TemplateResponse(request=request, name="reset_password.html", context={"request": request, "error": "Request blocked.", "token": token})
    token = (token or "").strip()
    if not token:
        return templates.TemplateResponse(request=request, name="reset_password.html", context={"request": request, "error": "Reset token is required.", "token": token})
    blocked, retry = is_rate_limited(request, "reset_password", identity=token[:24], max_attempts=10, window_sec=300, block_sec=900)
    if blocked:
        return templates.TemplateResponse(
            request=request,
            name="reset_password.html",
            status_code=429,
            context={"request": request, "error": f"Too many attempts. Try again in {retry}s.", "token": token},
        )
    record_auth_failure(request, "reset_password", identity=token[:24], window_sec=300)
    pw_error = validate_password_strength(password)
    if pw_error:
        return templates.TemplateResponse(request=request, name="reset_password.html", context={"request": request, "error": pw_error, "token": token})
    if password != confirm_password:
        return templates.TemplateResponse(request=request, name="reset_password.html", context={"request": request, "error": "Passwords do not match.", "token": token})

    now = int(time.time())
    conn = db.get_conn()
    try:
        cur = conn.cursor()
        db.execute(
            cur,
            "SELECT id, email, reset_token_expiry FROM users WHERE reset_token=?",
            (token,),
        )
        row = cur.fetchone()
        if not row or int(row[2] or 0) < now:
            return templates.TemplateResponse(request=request, name="reset_password.html", context={"request": request, "error": "Token is invalid or expired.", "token": token})
        db.execute(
            cur,
            "UPDATE users SET password_hash=?, password_updated_ts=?, reset_token=NULL, reset_token_expiry=0 WHERE id=?",
            (hash_password(password), now, int(row[0])),
        )
        conn.commit()
    finally:
        conn.close()
    return templates.TemplateResponse(request=request, name="login.html", context={"request": request, "message": "Password reset successful. Please login."})


# RESUME UPLOAD PAGE
