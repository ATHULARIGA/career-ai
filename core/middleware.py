import os
import time
import uuid
from collections import defaultdict, deque

from fastapi import Request
from fastapi.responses import PlainTextResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.background import BackgroundTask
from starlette.concurrency import run_in_threadpool
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.routing import Match

from core.config import APP_ENV, REQUESTS_PER_MINUTE, logger
from core.security import _same_origin, get_client_geo, get_client_ip, is_admin_session
from services.analytics.admin_analytics import (
    is_bot_ua,
    is_scanner_probe_path,
    record_visitor_traffic,
)
from services.analytics.acquisition import CAMPAIGN_PATH, record_campaign_visit

PUBLIC_PATHS = {
    "/",
    "/login",
    "/signup",
    "/auth/google",
    "/auth/google/callback",
    "/admin-login",
    "/admin-logout",
    "/forgot-password",
    "/reset-password",
    "/editorial",
    "/privacy",
    "/terms",
    "/feedback",
    "/pricing",
    "/pricing/demo",
    "/career-map",
    "/roadmap",
    "/mindmap",
    "/skill-info",
    "/healthz",
    "/readyz",
    "/robots.txt",
    "/sitemap.xml",
    "/sitemap",
    "/llms.txt",
    "/llms-full.txt",
    "/theme-tokens.css",
    "/favicon.ico",
    "/openapi.json",
    "/google0159a71a230a2359.html",
    "/resume",
    "/upload",
    "/interview",
    "/coding",
    "/coding/problems",
    "/book-call",
    "/account",
    "/account/demo",
    "/resume/compare",
    "/resume/compare/demo",
    "/resume/cover-letter/demo",
    "/resume/demo/cover-letter",
    "/resume/demo",
    "/admin/demo",
}
PUBLIC_PREFIXES = ("/static", "/roadmap", "/resume", "/coding", "/book-call", "/schedule", "/admin/demo", "/.well-known", "/auth", "/interview", "/api/interview", "/api/v1/health", "/api/v1/interview")
_BILLING_API_PATHS = {"/billing/razorpay/order", "/billing/razorpay/verify", "/billing/razorpay/webhook"}

_rate_hits = defaultdict(deque)


class AuthGateMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        path = request.url.path or "/"
        normalized_path = path.rstrip("/") or "/"

        if normalized_path in (PUBLIC_PATHS | _BILLING_API_PATHS) or any(path.startswith(prefix) for prefix in PUBLIC_PREFIXES):
            return await call_next(request)

        # Allow demo / audit preview for admin or resume demo routes
        qs = request.scope.get("query_string", b"")
        if isinstance(qs, (bytes, bytearray)):
            qs = qs.decode("utf-8", "ignore")
        if ("demo=true" in qs or "demo=1" in qs or "demo=audit" in qs) and (path.startswith("/admin") or path.startswith("/resume")):
            return await call_next(request)
        if path.startswith("/admin/demo"):
            return await call_next(request)

        if request.session.get("user_id") or is_admin_session(request):
            return await call_next(request)

        # Let unknown paths and single-segment root GET/HEAD handle lookups fall through
        # instead of redirecting unauthenticated visitors to /?auth=required.
        if (
            request.method in ("GET", "HEAD")
            and normalized_path.count("/") == 1
            and normalized_path not in {"/admin", "/logout", "/docs", "/redoc"}
        ):
            return await call_next(request)

        matched_routes = [
            route
            for route in getattr(request.app, "routes", ())
            if route.matches(request.scope)[0] != Match.NONE
        ]
        if not matched_routes:
            return await call_next(request)
        if all(getattr(route, "name", "") == "coding_vanity_profile_redirect" for route in matched_routes):
            return await call_next(request)

        if path.startswith("/admin"):
            return RedirectResponse("/admin-login", status_code=303)
        if normalized_path == "/generate" and request.method == "POST":
            request.session["interview_after_login"] = ""
            return RedirectResponse("/login", status_code=303)

        return RedirectResponse("/?auth=required", status_code=303)


_CSP_STRICT_SCRIPT = (
    "script-src 'self' https://cdnjs.cloudflare.com https://cdn.jsdelivr.net "
    "https://d3js.org https://www.clarity.ms https://*.clarity.ms https://www.googletagmanager.com; "
)
_CSP_APP_SCRIPT = (
    "script-src 'self' 'unsafe-inline' 'unsafe-eval' https://cdnjs.cloudflare.com "
    "https://cdn.jsdelivr.net https://d3js.org https://www.clarity.ms https://*.clarity.ms "
    "https://www.googletagmanager.com https://checkout.razorpay.com; "
)
_CSP_COMMON_TAIL = (
    "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
    "font-src 'self' https://fonts.gstatic.com data:; "
    "img-src 'self' data: https: blob: https://*.clarity.ms; "
    "connect-src 'self' https: https://*.clarity.ms https://www.google-analytics.com https://*.google-analytics.com https://*.analytics.google.com https://www.googletagmanager.com; "
    "frame-src https://api.razorpay.com https://checkout.razorpay.com; "
    "worker-src 'self' blob:; "
    "object-src 'none'; "
    "frame-ancestors 'none'; "
    "base-uri 'self'; "
    "form-action 'self' https://www.overleaf.com;"
)
_PRIVATE_ROBOTS_PATHS = {"/login", "/signup", "/admin-login", "/forgot-password", "/reset-password", "/account"}
_TRAFFIC_SKIP_PATHS = {"/favicon.ico", "/robots.txt", "/sitemap.xml", "/theme-tokens.css"}


def _is_rate_limited_ip(ip: str, now: float) -> bool:
    if ip == "testclient" or os.getenv("PYTEST_CURRENT_TEST"):
        return False
    if len(_rate_hits) > 2000:
        stale = [k for k, q in _rate_hits.items() if not q or (now - q[-1] > 60)]
        for k in stale:
            _rate_hits.pop(k, None)
    dq = _rate_hits[ip]
    while dq and now - dq[0] > 60:
        dq.popleft()
    dq.append(now)
    return len(dq) > REQUESTS_PER_MINUTE


def _apply_security_headers(request: Request, response, req_id: str, path: str) -> None:
    response.headers["X-Request-ID"] = req_id
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "geolocation=(), microphone=(self), camera=()"

    normalized_path = path.rstrip("/") or "/"
    host = (request.headers.get("host") or "").lower()
    is_preview = os.getenv("VERCEL_ENV", "").lower() == "preview" or "career-ai-dev" in host
    is_private = normalized_path in _PRIVATE_ROBOTS_PATHS or path.startswith("/admin")
    if is_preview or is_private:
        response.headers["X-Robots-Tag"] = "noindex, nofollow"

    script_src = _CSP_STRICT_SCRIPT if path == "/" else _CSP_APP_SCRIPT
    tail = _CSP_COMMON_TAIL
    if normalized_path.startswith("/resume/") and normalized_path.endswith(("/fix", "/fix/demo")):
        tail = tail.replace("frame-src ", "frame-src blob: ")
    response.headers["Content-Security-Policy"] = f"default-src 'self'; {script_src}{tail}"

    if request.url.scheme == "https" or APP_ENV == "production":
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"


def _record_traffic_safely(request: Request, ip: str, path: str, status_code: int) -> None:
    if path.startswith(("/healthz", "/readyz")) or path in _TRAFFIC_SKIP_PATHS:
        return
    try:
        geo = get_client_geo(request)
        user_id = "anonymous"
        if "session" in request.scope:
            session = request.session
            user_id = str(session.get("user_id") or session.get("user_email") or session.get("admin_user") or "anonymous")
        record_visitor_traffic(
            ip=ip,
            country=geo.get("country", "Unknown"),
            region=geo.get("region", "Unknown"),
            city=geo.get("city", "Unknown"),
            path=path,
            method=request.method,
            status_code=status_code,
            user_agent=request.headers.get("user-agent", ""),
            user_id=user_id,
        )
    except Exception:
        pass


def _attach_traffic_background(response, request: Request, ip: str, path: str, status_code: int) -> None:
    if path.startswith(("/healthz", "/readyz")) or path in _TRAFFIC_SKIP_PATHS:
        return
    if is_scanner_probe_path(path) or is_bot_ua(request.headers.get("user-agent", "")):
        return
    existing = getattr(response, "background", None)
    if existing is None:
        response.background = BackgroundTask(_record_traffic_safely, request, ip, path, status_code)
    else:
        async def _chained():
            await existing()
            _record_traffic_safely(request, ip, path, status_code)
        response.background = BackgroundTask(_chained)


class RequestGuardMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        path = request.url.path or "/"
        if path.startswith("/static"):
            response = await call_next(request)
            response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
            return response

        req_id = request.headers.get("x-request-id") or str(uuid.uuid4())
        request.state.request_id = req_id
        ip = get_client_ip(request)

        if _is_rate_limited_ip(ip, time.time()):
            return PlainTextResponse(
                "Too Many Requests", status_code=429,
                headers={"X-Request-ID": req_id, "Retry-After": "60", "Cache-Control": "no-store"},
            )

        if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
            csrf_exempt = path.startswith("/healthz") or path.rstrip("/") == "/billing/razorpay/webhook"
            if not csrf_exempt and not _same_origin(request):
                return PlainTextResponse("CSRF validation failed", status_code=403, headers={"X-Request-ID": req_id})

        started = time.time()
        response = await call_next(request)
        latency_ms = round((time.time() - started) * 1000.0, 1)

        _apply_security_headers(request, response, req_id, path)
        if response.status_code == 200 and path.rstrip("/") == CAMPAIGN_PATH and "utm_source" in request.query_params:
            await run_in_threadpool(record_campaign_visit, request)
        _attach_traffic_background(response, request, ip, path, response.status_code)
        logger.info("request_id=%s method=%s path=%s status=%s latency_ms=%s", req_id, request.method, path, response.status_code, latency_ms)
        return response


class CachedStaticFiles(StaticFiles):
    async def get_response(self, path: str, scope):
        response = await super().get_response(path, scope)
        if response.status_code == 200:
            # Minimal deployment images can lack the system WebP MIME mapping.
            if path.lower().endswith(".webp"):
                response.headers["Content-Type"] = "image/webp"
            response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        return response
