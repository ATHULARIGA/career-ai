import hashlib
import hmac
import logging
import os
import secrets
from dataclasses import dataclass
from urllib.parse import urlparse

from dotenv import load_dotenv
from fastapi.templating import Jinja2Templates

load_dotenv()

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

logger = logging.getLogger("resumate")
if not logger.handlers:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")


def _env_bool(key: str, default: str = "false") -> bool:
    return (os.getenv(key) or default).strip().lower() in ("1", "true", "yes", "on")


def _public_base_url() -> str:
    return (os.getenv("PUBLIC_BASE_URL") or "").strip().rstrip("/") or "https://resumate.quest"


PUBLIC_BASE_URL = _public_base_url()


@dataclass(frozen=True)
class Settings:
    """Centralized, typed environment configuration for ResuMate."""

    app_env: str
    is_production: bool
    csrf_strict: bool
    requests_per_minute: int
    max_upload_bytes: int
    free_resume_daily_limit: int
    coding_max_code_chars: int
    coding_max_custom_input_chars: int
    coding_async_judge: bool
    coding_deep_insights: bool
    trusted_hosts: list[str]
    enable_https_redirect: bool
    sentry_dsn: str
    session_secret: str
    gemini_api_key: str
    openai_api_key: str
    groq_api_key: str
    embedding_model: str
    embedding_dim: int
    google_client_id: str
    google_client_secret: str
    google_site_verification: str
    razorpay_key_id: str
    razorpay_key_secret: str
    razorpay_webhook_secret: str
    razorpay_premium_amount_paise: int
    razorpay_premium_days: int

    @classmethod
    def from_env(cls) -> "Settings":
        app_env = (os.getenv("APP_ENV") or ("production" if os.getenv("VERCEL") else "development")).strip().lower()
        is_prod = app_env == "production" or bool(os.getenv("VERCEL"))
        default_host_list = ["localhost", "127.0.0.1", "testserver", "*.vercel.app", "*.onrender.com", "*.replit.app"]
        for host_url in (
            _public_base_url(),
            os.getenv("VERCEL_URL"),
            os.getenv("VERCEL_BRANCH_URL"),
            os.getenv("VERCEL_PROJECT_PRODUCTION_URL"),
        ):
            raw_val = (host_url or "").strip()
            if not raw_val:
                continue
            parsed_host = (urlparse(raw_val if "://" in raw_val else f"https://{raw_val}").netloc or "").split(":")[0].lower()
            if parsed_host and parsed_host not in default_host_list:
                default_host_list.append(parsed_host)
        default_hosts = ",".join(default_host_list)
        trusted_hosts = [h.strip() for h in (os.getenv("TRUSTED_HOSTS") or default_hosts).split(",") if h.strip()]

        secret = os.getenv("SESSION_SECRET_KEY") or os.getenv("SESSION_SECRET")
        if not secret:
            if is_prod:
                entropy_parts = [
                    os.getenv("DATABASE_URL") or "",
                    os.getenv("ADMIN_PASSWORD") or "",
                    os.getenv("GOOGLE_CLIENT_SECRET") or "",
                    os.getenv("VERCEL_PROJECT_ID") or "",
                ]
                entropy_seed = "|".join(p for p in entropy_parts if p)
                if entropy_seed:
                    # Deterministic cross-instance key when SESSION_SECRET_KEY is unset on serverless.
                    secret = hmac.new(b"resumate-fallback-session-key", entropy_seed.encode("utf-8"), hashlib.sha256).hexdigest()
                    logging.getLogger(__name__).error("SESSION_SECRET_KEY not configured in production; using derived fallback key. Set SESSION_SECRET_KEY explicitly.")
                else:
                    secret = secrets.token_urlsafe(32)
                    logging.getLogger(__name__).warning("SESSION_SECRET_KEY not configured in production; generated ephemeral key.")
            else:
                secret = "dev-only-change-this-secret"

        return cls(
            app_env=app_env,
            is_production=is_prod,
            csrf_strict=_env_bool("CSRF_STRICT", "true" if is_prod else "false"),
            requests_per_minute=int(os.getenv("REQUESTS_PER_MINUTE") or 120),
            max_upload_bytes=int(os.getenv("MAX_UPLOAD_BYTES") or 5_000_000),
            free_resume_daily_limit=max(1, int(os.getenv("FREE_RESUME_DAILY_LIMIT") or 3)),
            coding_max_code_chars=max(2000, int(os.getenv("CODING_MAX_CODE_CHARS") or 40000)),
            coding_max_custom_input_chars=max(100, int(os.getenv("CODING_MAX_CUSTOM_INPUT_CHARS") or 10000)),
            coding_async_judge=_env_bool("CODING_ASYNC_JUDGE", "false" if is_prod else "true"),
            coding_deep_insights=_env_bool("CODING_DEEP_INSIGHTS", "false"),
            trusted_hosts=trusted_hosts,
            enable_https_redirect=_env_bool("ENABLE_HTTPS_REDIRECT", "false"),
            sentry_dsn=(os.getenv("SENTRY_DSN") or "").strip(),
            session_secret=secret,
            gemini_api_key=(os.getenv("GEMINI_API_KEY") or "").strip(),
            openai_api_key=(os.getenv("OPENAI_API_KEY") or "").strip(),
            groq_api_key=(os.getenv("GROQ_API_KEY") or "").strip(),
            embedding_model=(os.getenv("EMBEDDING_MODEL") or "gemini-embedding-001").strip(),
            embedding_dim=max(64, int(os.getenv("EMBEDDING_DIM") or 768)),
            google_client_id=(os.getenv("GOOGLE_CLIENT_ID") or os.getenv("google_client_id") or "").strip().strip("'\""),
            google_client_secret=(os.getenv("GOOGLE_CLIENT_SECRET") or os.getenv("google_client_secret") or "").strip().strip("'\""),
            google_site_verification=os.getenv("GOOGLE_SITE_VERIFICATION", ""),
            razorpay_key_id=(os.getenv("RAZORPAY_KEY_ID") or "").strip().strip("'\""),
            razorpay_key_secret=(os.getenv("RAZORPAY_KEY_SECRET") or "").strip().strip("'\""),
            razorpay_webhook_secret=(os.getenv("RAZORPAY_WEBHOOK_SECRET") or "").strip().strip("'\""),
            razorpay_premium_amount_paise=max(100, int(os.getenv("RAZORPAY_PREMIUM_AMOUNT_PAISE") or 49900)),
            razorpay_premium_days=max(0, int(os.getenv("RAZORPAY_PREMIUM_DAYS") or 30)),
        )


settings = Settings.from_env()

APP_ENV = settings.app_env
IS_PRODUCTION = settings.is_production
CSRF_STRICT = settings.csrf_strict
REQUESTS_PER_MINUTE = settings.requests_per_minute
MAX_UPLOAD_BYTES = settings.max_upload_bytes
FREE_RESUME_DAILY_LIMIT = settings.free_resume_daily_limit
CODING_MAX_CODE_CHARS = settings.coding_max_code_chars
CODING_MAX_CUSTOM_INPUT_CHARS = settings.coding_max_custom_input_chars
CODING_ASYNC_JUDGE = settings.coding_async_judge
CODING_DEEP_INSIGHTS = settings.coding_deep_insights
TRUSTED_HOSTS = settings.trusted_hosts
ENABLE_HTTPS_REDIRECT = settings.enable_https_redirect
SENTRY_DSN = settings.sentry_dsn
session_secret = settings.session_secret

if SENTRY_DSN:
    try:
        import sentry_sdk

        sentry_sdk.init(dsn=SENTRY_DSN, environment=APP_ENV, traces_sample_rate=0.1)
        logger.info("Sentry initialized")
    except Exception as e:
        logger.warning("Sentry init failed: %s", e)

template_dirs = [
    os.path.join(BASE_DIR, "templates"),
    os.path.join(BASE_DIR, "templates", "admin"),
    os.path.join(BASE_DIR, "templates", "auth"),
    os.path.join(BASE_DIR, "templates", "resume"),
    os.path.join(BASE_DIR, "templates", "coding"),
    os.path.join(BASE_DIR, "templates", "interview"),
    os.path.join(BASE_DIR, "templates", "roadmap"),
    os.path.join(BASE_DIR, "templates", "pages"),
]
templates = Jinja2Templates(directory=template_dirs)
templates.env.globals["PUBLIC_BASE_URL"] = PUBLIC_BASE_URL
templates.env.globals["google_site_verification"] = os.getenv("GOOGLE_SITE_VERIFICATION", "")
templates.env.globals["google_analytics_id"] = (os.getenv("GOOGLE_ANALYTICS_ID") or "").strip()
templates.env.globals["vercel_analytics_enabled"] = bool(os.getenv("VERCEL"))


def _format_ts(value) -> str:
    if value is None or value == "":
        return ""
    try:
        ts = int(float(value))
        if ts <= 0:
            return ""
        from datetime import datetime, timezone

        return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%b %d, %Y")
    except (TypeError, ValueError, OSError):
        return str(value)


def _format_ts_utc(value) -> str:
    try:
        ts = int(float(value or 0))
    except (TypeError, ValueError):
        return "—"
    if ts <= 0:
        return "—"
    from datetime import datetime, timezone

    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def _lc_prose(value) -> str:
    """Safely render lightweight inline code/emphasis markers in problem descriptions."""
    import re
    from markupsafe import Markup, escape

    escaped = str(escape(str(value or "")))
    code_spans: list[str] = []

    def _stash_code(match):
        idx = len(code_spans)
        code_spans.append(f'<code class="lc-prose-code">{match.group(1)}</code>')
        return f"\x00LCCODE{idx}\x00"

    escaped = re.sub(r"`([^`]+)`", _stash_code, escaped)
    escaped = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", escaped)
    escaped = re.sub(r"\*([^*]+)\*", r"<em>\1</em>", escaped)
    for idx, html in enumerate(code_spans):
        escaped = escaped.replace(f"\x00LCCODE{idx}\x00", html)
    return Markup(escaped)


def _plain_prose(value: str) -> str:
    """Strip inline Markdown markers for clean plain-text card previews."""
    import re

    text = str(value or "")
    code_spans: list[str] = []

    def _stash_code(match):
        idx = len(code_spans)
        code_spans.append(match.group(1))
        return f"\x00PLAINCODE{idx}\x00"

    text = re.sub(r"`([^`]+)`", _stash_code, text)
    text = re.sub(r"\*\*([^\s*](?:[^*]*[^\s*])?)\*\*", r"\1", text)
    text = re.sub(r"__([^\s_](?:[^_]*[^\s_])?)__", r"\1", text)
    text = re.sub(r"\*([^\s*](?:[^*]*[^\s*])?)\*", r"\1", text)
    text = re.sub(r"(?m)^#+\s*", "", text)
    text = text.replace("**", "").replace("`", "")
    for idx, inner in enumerate(code_spans):
        text = text.replace(f"\x00PLAINCODE{idx}\x00", inner)
    return re.sub(r"\s+", " ", text).strip()


templates.env.filters["format_ts"] = _format_ts
templates.env.filters["format_ts_utc"] = _format_ts_utc
templates.env.filters["lc_prose"] = _lc_prose
templates.env.filters["plain_prose"] = _plain_prose
