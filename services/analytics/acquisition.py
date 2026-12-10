"""First tagged visit and sign-up attribution for outreach links."""

from urllib.parse import urlencode
from uuid import uuid4

from starlette.requests import Request

import db.backend as db
from services.analytics.admin_analytics import _conn, log_event


CAMPAIGN_CHANNELS = {
    "linkedin": ("LinkedIn", "social"),
    "placement_club": ("Placement clubs", "outreach"),
    "whatsapp": ("WhatsApp", "messaging"),
    "email": ("Email", "outreach"),
}
CAMPAIGN_NAME = "resume_readiness"
CAMPAIGN_PATH = "/resume/demo"


def record_campaign_visit(request: Request) -> None:
    """Attribute the first recognized campaign viewed in a signed-out browser session."""
    if request.method != "GET" or request.url.path.rstrip("/") != CAMPAIGN_PATH:
        return
    if request.session.get("user_id") or request.session.get("admin") or request.session.get("acquisition_source"):
        return
    purpose = " ".join(request.headers.get(header, "") for header in ("sec-purpose", "purpose")).lower()
    user_agent = request.headers.get("user-agent", "").lower()
    if "prefetch" in purpose or any(marker in user_agent for marker in ("bot", "crawler", "spider", "preview")):
        return
    if request.query_params.get("utm_campaign") != CAMPAIGN_NAME:
        return
    source = request.query_params.get("utm_source", "")
    if source in CAMPAIGN_CHANNELS:
        request.session["acquisition_source"] = source
        log_event("campaign_visit", "acquisition", user_id=uuid4().hex, cohort=source)


def record_campaign_signup(request: Request, user_id: int) -> None:
    source = request.session.get("acquisition_source")
    if user_id and source in CAMPAIGN_CHANNELS:
        log_event("campaign_signup", "acquisition", user_id=str(user_id), cohort=source)


def campaign_funnel(base_url: str) -> list[dict]:
    conn = _conn()
    try:
        cur = conn.cursor()
        db.execute(cur, """
            SELECT cohort, COUNT(DISTINCT user_id)
            FROM user_events
            WHERE event_type='campaign_visit' AND feature='acquisition'
            GROUP BY cohort
        """)
        visits = dict(cur.fetchall())
        db.execute(cur, """
            WITH signups AS (
                SELECT user_id, cohort, MIN(ts) AS signup_ts
                FROM user_events
                WHERE event_type='campaign_signup' AND feature='acquisition'
                GROUP BY user_id, cohort
            )
            SELECT s.cohort, COUNT(*),
                SUM(CASE WHEN EXISTS (
                    SELECT 1 FROM user_events r
                    WHERE r.user_id=s.user_id AND r.event_type='resume_review_completed'
                      AND r.feature='resume_review' AND r.ts>=s.signup_ts
                ) THEN 1 ELSE 0 END)
            FROM signups s
            GROUP BY s.cohort
        """)
        conversions = {source: (signups, completed) for source, signups, completed in cur.fetchall()}
    finally:
        conn.close()

    rows = []
    for source, (label, medium) in CAMPAIGN_CHANNELS.items():
        signups, completed = conversions.get(source, (0, 0))
        query = urlencode({"utm_source": source, "utm_medium": medium, "utm_campaign": CAMPAIGN_NAME})
        rows.append({
            "label": label,
            "url": f"{base_url}{CAMPAIGN_PATH}?{query}",
            "visits": visits.get(source, 0),
            "signups": signups,
            "completed": completed,
        })
    return rows
