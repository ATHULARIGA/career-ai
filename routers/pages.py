import re
from contextlib import closing
from pathlib import Path
from datetime import datetime, timezone
import db.backend as db
from decimal import Decimal
from urllib.parse import urlencode

from fastapi import APIRouter, BackgroundTasks, Depends, Form, HTTPException, Request
from fastapi.responses import (
    FileResponse,
    HTMLResponse,
    JSONResponse,
    PlainTextResponse,
    RedirectResponse,
    Response,
)

from core import *
from core.config import PUBLIC_BASE_URL
from routers.billing import (
    MAX_PREMIUM_PRICE_PAISE,
    PREMIUM_PRICE_SETTING,
    _razorpay_config,
    format_premium_price_inr,
    get_premium_price_paise,
    razorpay_checkout_enabled,
    ensure_payment_tables,
)
from services.analytics.admin_analytics import set_setting, delete_experiment, delete_ab_test
from services.coding.practice_guides import HINTS, PRACTICE_PATHS, SEARCH_SNIPPETS, SEARCH_TITLES, STUDY_NEIGHBORS, WALKTHROUGHS
from services.coding.python_solutions import PYTHON_SOLUTIONS
from services.roadmap.roadmap_tracks import get_all_tracks, get_track_by_slug
from services.roadmap.role_guides import ROLE_GUIDES

router = APIRouter()
CURATED_CODING_PROBLEMS = {problem["id"]: problem for problem in DEFAULT_PROBLEMS}
PRACTICE_GROUPS = {
    topic: [CURATED_CODING_PROBLEMS[key] for key in keys]
    for topic, keys in PRACTICE_PATHS.items()
}
_product_feedback_initialized = False


def ensure_product_feedback_table() -> None:
    global _product_feedback_initialized
    if _product_feedback_initialized and not db.is_testing():
        return
    conn = db.get_conn()
    try:
        cur = conn.cursor()
        id_col = db.id_pk_col()
        db.execute(
            cur,
            f"""
            CREATE TABLE IF NOT EXISTS product_feedback(
                id {id_col},
                user_id INTEGER,
                user_email TEXT,
                category TEXT NOT NULL,
                rating INTEGER NOT NULL DEFAULT 0,
                message TEXT NOT NULL,
                page_url TEXT,
                follow_up INTEGER NOT NULL DEFAULT 0,
                status TEXT NOT NULL DEFAULT 'new',
                admin_note TEXT,
                created_ts INTEGER NOT NULL,
                updated_ts INTEGER NOT NULL
            )
            """,
        )
        db.execute(cur, "CREATE INDEX IF NOT EXISTS idx_product_feedback_status ON product_feedback(status, created_ts DESC)")
        conn.commit()
        _product_feedback_initialized = True
    finally:
        conn.close()

@router.api_route("/healthz", methods=["GET", "HEAD"])
def healthz():
    import db.backend as db

    payload = {
        "status": "ok",
        "ts": int(time.time()),
        "is_postgres": db.is_postgres(),
    }
    try:
        conn = db.get_conn()
        cur = conn.cursor()
        cur.execute("SELECT 1")
        row = cur.fetchone()
        payload["db_connected"] = bool(row and row[0] == 1)
        conn.close()
    except Exception as exc:
        payload["db_connected"] = False
        payload["db_error"] = f"{type(exc).__name__}: {exc!s}"
    try:
        from services.resume.rubric import review_health
        payload["resume_review"] = review_health()
    except Exception:
        payload["resume_review"] = {"retrieval_ok": False}
    return payload


@router.api_route("/robots.txt", methods=["GET", "HEAD"], response_class=PlainTextResponse)
def robots_txt():
    # Keep named crawlers in the same group so they receive every exclusion.
    content = f"""User-agent: GPTBot
User-agent: OAI-SearchBot
User-agent: ChatGPT-User
User-agent: ClaudeBot
User-agent: PerplexityBot
User-agent: Google-Extended
User-agent: *
Disallow: /admin/
Disallow: /admin
Disallow: /admin-login
Disallow: /admin-delete/
Disallow: /api/
Disallow: /coding/submit
Disallow: /coding/api/
Disallow: /coding/judge-status/
Disallow: /login
Disallow: /signup
Disallow: /account
Disallow: /forgot-password
Disallow: /reset-password
Allow: /

Sitemap: {PUBLIC_BASE_URL}/sitemap.xml
"""
    return content


@router.api_route("/sitemap.xml", methods=["GET", "HEAD"])
def sitemap_xml():
    base = PUBLIC_BASE_URL
    static_urls = [
        ("/", "weekly", "1.0"),
        ("/resume", "weekly", "0.9"),
        ("/resume/demo", "weekly", "0.9"),
        ("/resume/for-freshers", "monthly", "0.8"),
        ("/resume/sql-project", "monthly", "0.8"),
        ("/interview/for-freshers", "monthly", "0.8"),
        ("/resume/ats-resume-format", "monthly", "0.8"),
        ("/resume/tailor-resume-to-job-description", "monthly", "0.8"),
        ("/interview/tell-me-about-yourself", "monthly", "0.8"),
        ("/interview/star-method", "monthly", "0.8"),
        ("/resume/project-description-examples", "monthly", "0.8"),
        ("/resume/summary-for-freshers", "monthly", "0.8"),
        ("/interview/how-to-explain-a-project", "monthly", "0.8"),
        ("/interview/hr-interview-questions-for-freshers", "monthly", "0.8"),
        ("/roadmap", "weekly", "0.9"),
        ("/career-map", "weekly", "0.8"),
        ("/interview", "weekly", "0.8"),
        ("/coding/problems", "weekly", "0.8"),
        ("/book-call", "weekly", "0.8"),
        ("/feedback", "monthly", "0.5"),
        ("/editorial", "monthly", "0.5"),
        ("/privacy", "monthly", "0.3"),
        ("/terms", "monthly", "0.3"),
        ("/sitemap", "weekly", "0.5"),
    ]
    entries = []
    seen = set()
    for path, freq, prio in static_urls:
        loc = f"{base}{path}"
        seen.add(loc)
        entries.append((loc, freq, prio))

    for track in get_all_tracks():
        slug = track.get("slug", "").strip()
        if not slug:
            continue
        loc = f"{base}/roadmap/{slug}"
        if loc not in seen:
            seen.add(loc)
            entries.append((loc, "weekly", "0.9"))
            if slug in ROLE_GUIDES:
                for section in ("resume-examples", "interview-questions"):
                    entries.append((f"{loc}/{section}", "monthly", "0.8"))

    for problem_id in CURATED_CODING_PROBLEMS:
        entries.append((f"{base}/coding/problems/{problem_id}", "monthly", "0.7"))

    url_blocks = "\n".join(
        f"  <url>\n    <loc>{loc}</loc>\n    <changefreq>{freq}</changefreq>\n    <priority>{prio}</priority>\n  </url>"
        for loc, freq, prio in entries
    )
    xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
{url_blocks}
</urlset>"""
    return Response(content=xml, media_type="application/xml")


@router.api_route("/sitemap", methods=["GET", "HEAD"], response_class=HTMLResponse)
def html_sitemap(request: Request):
    return templates.TemplateResponse(
        request=request, name="sitemap.html",
        context={"request": request, "problems": CURATED_CODING_PROBLEMS.values(), "tracks": get_all_tracks()},
    )


@router.api_route("/interview/tell-me-about-yourself", methods=["GET", "HEAD"], response_class=HTMLResponse)
def interview_intro_guide(request: Request):
    return templates.TemplateResponse(request=request, name="interview_intro.html", context={"request": request})


@router.api_route("/interview/star-method", methods=["GET", "HEAD"], response_class=HTMLResponse)
def interview_star_guide(request: Request):
    return templates.TemplateResponse(request=request, name="interview_star.html", context={"request": request})


@router.api_route("/interview/how-to-explain-a-project", methods=["GET", "HEAD"], response_class=HTMLResponse)
def project_interview_guide(request: Request):
    return templates.TemplateResponse(request=request, name="project_interview.html", context={"request": request})


@router.api_route("/interview/hr-interview-questions-for-freshers", methods=["GET", "HEAD"], response_class=HTMLResponse)
def hr_freshers_guide(request: Request):
    return templates.TemplateResponse(request=request, name="hr_freshers.html", context={"request": request})


@router.api_route("/interview/for-freshers", methods=["GET", "HEAD"], response_class=HTMLResponse)
def fresher_interview_guide(request: Request):
    return templates.TemplateResponse(request=request, name="interview_freshers.html", context={"request": request})


@router.api_route("/roadmap", methods=["GET", "HEAD"], response_class=HTMLResponse)
def roadmap_index(request: Request):
    tracks = get_all_tracks()
    return templates.TemplateResponse(
        request=request,
        name="roadmap_index.html",
        context={"request": request, "tracks": tracks}
    )


@router.api_route("/roadmap/{slug}", methods=["GET", "HEAD"], response_class=HTMLResponse)
def roadmap_detail(request: Request, slug: str):
    track = get_track_by_slug(slug)
    if not track:
        raise HTTPException(status_code=404)
    return templates.TemplateResponse(
        request=request,
        name="roadmap_detail.html",
        context={
            "request": request,
            "track": track,
            "practice_problems": [
                CURATED_CODING_PROBLEMS[key] for key in track.get("project", {}).get("problems", [])
            ],
        },
    )


@router.api_route("/roadmap/{slug}/{section}", methods=["GET", "HEAD"], response_class=HTMLResponse)
def role_guide(request: Request, slug: str, section: str):
    track = get_track_by_slug(slug)
    guide = ROLE_GUIDES.get(slug)
    if not track or not guide or section not in ("resume-examples", "interview-questions"):
        raise HTTPException(status_code=404)
    resume = section == "resume-examples"
    heading = guide["role"] + (" Resume Examples" if resume else " Interview Questions")
    if resume:
        search_title = guide.get("resume_title", heading)
        description = guide["resume"]
    else:
        search_title = guide.get("interview_title", heading + " and Answers")
        description = guide.get("interview_description", guide["interview"])
    return templates.TemplateResponse(
        request=request, name="role_guide.html",
        context={
            "request": request, "track": track, "guide": guide, "resume_guide": resume,
            "heading": heading, "search_title": search_title, "description": description,
        },
    )


@router.get("/google0159a71a230a2359.html")
def google_file_verification():
    return Response(content="google-site-verification: google0159a71a230a2359.html", media_type="text/html")


@router.api_route("/llms.txt", methods=["GET", "HEAD"], response_class=PlainTextResponse)
def llms_txt():
    content = f"""# ResuMate

> AI-powered career platform providing ATS resume audits, realistic mock interviews, personalized career roadmaps, and coding practice.

ResuMate helps software engineers and job seekers prepare for technical hiring, optimize resumes for ATS parsing, and practice interactive mock interviews with quantitative feedback.

## Core Services
- [Resume Review]({PUBLIC_BASE_URL}/resume): Instant ATS resume audit, keyword coverage scoring, and Google XYZ formatted bullet rewrites.
- [Mock Interviews]({PUBLIC_BASE_URL}/interview): Realistic behavioral and technical interview simulator with STAR-framework feedback.
- [Career Roadmaps]({PUBLIC_BASE_URL}/roadmap): Project roadmaps, resume examples and interview questions for Python, Java, React, data and DevOps roles.
- [Coding Practice]({PUBLIC_BASE_URL}/coding/problems): Algorithmic challenges with automated execution and heuristic code reviews.
- [Mentorship]({PUBLIC_BASE_URL}/book-call): 1-on-1 career strategy calls with industry mentors.

## Documentation
- [System Health]({PUBLIC_BASE_URL}/healthz): Real-time API and platform status.
- [Privacy Policy]({PUBLIC_BASE_URL}/privacy): User privacy and data protection guidelines.
- [Terms of Service]({PUBLIC_BASE_URL}/terms): Terms governing platform usage.
- [Sitemap]({PUBLIC_BASE_URL}/sitemap.xml): Machine-readable index of all public routes.
- [Full LLM Documentation]({PUBLIC_BASE_URL}/llms-full.txt): Complete reference of all tools and career roadmap tracks.
"""
    return Response(content=content, media_type="text/plain; charset=utf-8")


@router.api_route("/favicon.ico", methods=["GET", "HEAD"])
def favicon_ico():
    return FileResponse(
        Path(__file__).resolve().parents[1] / "static" / "resumate-logo.svg",
        media_type="image/svg+xml",
        headers={"Cache-Control": "public, max-age=86400"},
    )


@router.api_route("/theme-tokens.css", methods=["GET", "HEAD"])
def theme_tokens_css(request: Request, domain: str = "animejs.com", refresh: bool = False):
    """Serves CSS custom properties extracted via Context.dev Styleguide API (cached locally)."""
    try:
        from services.design.context_dev import extract_design_tokens

        allow_refresh = bool(refresh) and is_admin_session(request)
        payload = extract_design_tokens(domain, force_refresh=allow_refresh)
        cache_hdr = "no-store" if allow_refresh else "public, max-age=86400, stale-while-revalidate=604800"
        return Response(
            content=payload["css_variables"],
            media_type="text/css; charset=utf-8",
            headers={"Cache-Control": cache_hdr},
        )
    except ValueError as exc:
        safe_msg = str(exc).replace("*/", "* /").replace("\r", " ").replace("\n", " ")[:120]
        return Response(
            content=f"/* {safe_msg} */\n:root {{}}\n",
            media_type="text/css; charset=utf-8",
            headers={"Cache-Control": "public, max-age=3600"},
        )
    except Exception as exc:
        logger.warning("theme_tokens_css fallback for %s: %s", domain, exc)
        return Response(
            content=":root {}\n",
            media_type="text/css; charset=utf-8",
            headers={"Cache-Control": "public, max-age=3600"},
        )


@router.api_route("/llms-full.txt", methods=["GET", "HEAD"])
def llms_full_txt():
    base = PUBLIC_BASE_URL
    track_lines = "\n".join(
        f"- [{t['role_name']}]({base}/roadmap/{t['slug']}) — {t['tagline']} "
        f"[Resume examples]({base}/roadmap/{t['slug']}/resume-examples) · "
        f"[Interview questions]({base}/roadmap/{t['slug']}/interview-questions)"
        for t in get_all_tracks()
        if t.get("slug")
    )
    content = f"""# ResuMate — Full Platform Reference

> AI-powered career suite for ATS resume optimization, realistic mock interviews, technology cheat sheets, coding practice, and personalized career roadmaps.

## Public Tools & Pages
- [Home]({base}/): Overview of ResuMate career intelligence tools and FAQs.
- [Resume Review]({base}/resume): Instant ATS resume audit, keyword gap analysis, and STAR/XYZ bullet rewrites.
- [Mock Interviews]({base}/interview): Realistic technical and behavioral interview simulator with Friendly, Neutral, and Pressure Test personas, plus blueprint-driven technology cheat sheets with active-recall Study and Cram modes.
- [Career Roadmaps]({base}/roadmap): Structured engineering skill trees, study guides, and interview milestones.
- [Interactive Career Map]({base}/career-map): Visual career progression and role-transition canvas.
- [Coding Practice]({base}/coding/problems): Multi-language algorithmic challenges (Python, JavaScript, TypeScript, Java, C++) with test execution and complexity feedback.
- [Mentorship]({base}/book-call): 1-on-1 career strategy sessions with industry mentors.
- [Pricing]({base}/pricing): Free and premium plans.

## First job guides
- [ATS resume for freshers]({base}/resume/for-freshers) — Download a one-page Word template and compare project bullets with a job description.
- [SQL project for a data analyst resume]({base}/resume/sql-project) — Reconcile a synthetic bookstore CSV with three SQLite queries and an Excel pivot table.
- [Mock interview for freshers]({base}/interview/for-freshers) — Practice five questions with sample answers and follow-ups.

## Application and interview guides
- [ATS resume format and checklist]({base}/resume/ats-resume-format) — Check the reading order of a one-page resume with a worked example.
- [Tailoring a resume to a job description]({base}/resume/tailor-resume-to-job-description) — Compare two applications built from the same project.
- [Tell me about yourself]({base}/interview/tell-me-about-yourself) — Prepare an introduction for a first job or a career change.
- [Resume project description examples]({base}/resume/project-description-examples) — Rewrite project bullets for software, data and DevOps roles and download the practice sheet.
- [Resume summary for freshers]({base}/resume/summary-for-freshers) — Choose a two-line summary for a first job or learn when to leave it out.
- [How to explain a project in an interview]({base}/interview/how-to-explain-a-project) — Rehearse a 60-second project answer and defend a technical decision.
- [HR interview questions for freshers]({base}/interview/hr-interview-questions-for-freshers) — Practice six HR questions about strengths, team decisions and your first role.
- [STAR interview answers]({base}/interview/star-method) — Turn a project setback into a behavioral answer and practice follow-ups.

## Career Roadmap Tracks
{track_lines}

## Machine-Readable Endpoints
- [Sitemap XML]({base}/sitemap.xml)
- [OpenAPI Spec]({base}/openapi.json)
- [LLMs Index]({base}/llms.txt)
"""
    return Response(content=content, media_type="text/plain; charset=utf-8")


@router.api_route("/.well-known/agent.json", methods=["GET", "HEAD"])
@router.api_route("/.well-known/ai-plugin.json", methods=["GET", "HEAD"])
def ai_plugin_manifest():
    manifest = {
        "schema_version": "v1",
        "name_for_model": "resumate_career_ai",
        "name_for_human": "ResuMate AI Career Platform",
        "description_for_model": "AI career platform to audit resumes for ATS compliance, simulate technical/behavioral mock interviews, and build career roadmaps.",
        "description_for_human": "Optimize resumes for ATS, practice realistic mock interviews, and master tailored career roadmaps.",
        "auth": {"type": "none"},
        "api": {
            "type": "openapi",
            "url": f"{PUBLIC_BASE_URL}/openapi.json"
        },
        "logo_url": f"{PUBLIC_BASE_URL}/static/hero-bg.webp",
        "contact_email": "athulariga12@gmail.com",
        "legal_info_url": f"{PUBLIC_BASE_URL}/terms"
    }
    return JSONResponse(manifest)


@router.api_route("/.well-known/ard.json", methods=["GET", "HEAD"])
def ard_manifest():
    ard = {
        "specVersion": "0.91",
        "name": "ResuMate",
        "url": PUBLIC_BASE_URL,
        "description": "AI-powered career platform for ATS resume review, mock interviews, and career roadmaps.",
        "entries": [
            {
                "identifier": "urn:air:career-ai-psi-dun.vercel.app:agent:resumate",
                "displayName": "ResuMate AI Career Platform",
                "type": "application/json",
                "version": "1.0.0",
                "url": f"{PUBLIC_BASE_URL}/.well-known/agent.json"
            },
            {
                "identifier": "urn:air:career-ai-psi-dun.vercel.app:docs:llms",
                "displayName": "ResuMate LLM Documentation",
                "type": "text/markdown",
                "version": "1.0.0",
                "url": f"{PUBLIC_BASE_URL}/llms.txt"
            },
            {
                "identifier": "urn:air:career-ai-psi-dun.vercel.app:api:openapi",
                "displayName": "ResuMate OpenAPI Specification",
                "type": "application/json",
                "version": "1.0.0",
                "url": f"{PUBLIC_BASE_URL}/openapi.json"
            }
        ]
    }
    return JSONResponse(ard)


@router.get("/readyz")
def readyz():
    try:
        conn = db.get_conn()
        cur = conn.cursor()
        db.execute(cur, "SELECT 1")
        cur.fetchone()
        conn.close()
        return {"status": "ready"}
    except Exception as e:
        return JSONResponse({"status": "not_ready", "error": str(e)}, status_code=503)


@router.api_route("/editorial", methods=["GET", "HEAD"], response_class=HTMLResponse)
def editorial(request: Request):
    return templates.TemplateResponse(request=request, name="editorial.html", context={"request": request})


@router.get("/privacy", response_class=HTMLResponse)
def privacy(request: Request):
    return templates.TemplateResponse(request=request, name="privacy.html", context={"request": request})


@router.get("/terms", response_class=HTMLResponse)
def terms(request: Request):
    return templates.TemplateResponse(request=request, name="terms.html", context={"request": request})


@router.get("/feedback", response_class=HTMLResponse)
def feedback_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="feedback.html",
        context={
            "request": request,
            "submitted": request.query_params.get("status") == "submitted",
            "prefill_email": (request.session.get("user_email") or "").strip(),
        },
    )


@router.post("/feedback")
def submit_product_feedback(
    request: Request,
    email: str = Form(""),
    category: str = Form("Other"),
    rating: str = Form("0"),
    message: str = Form(""),
    page_url: str = Form(""),
    follow_up: str = Form(""),
):
    contact_email = (email or request.session.get("user_email") or "").strip().lower()
    if not contact_email or len(contact_email) > 254 or not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", contact_email):
        return RedirectResponse("/feedback?status=invalid_email", status_code=303)
    message = (message or "").strip()
    allowed_categories = {"Resume Review", "Mock Interview", "Coding", "Career Roadmaps", "Payments", "Other"}
    category = category.strip() if category.strip() in allowed_categories else "Other"
    try:
        rating_value = max(0, min(5, int(rating or 0)))
    except ValueError:
        rating_value = 0
    if len(message) < 10:
        return RedirectResponse("/feedback?status=invalid", status_code=303)
    ensure_product_feedback_table()
    now_ts = int(time.time())
    conn = db.get_conn()
    try:
        cur = conn.cursor()
        db.execute(
            cur,
            "INSERT INTO product_feedback(user_id,user_email,category,rating,message,page_url,follow_up,status,created_ts,updated_ts) VALUES(?,?,?,?,?,?,?,?,?,?)",
            (
                request.session.get("user_id"),
                contact_email,
                category,
                rating_value,
                message[:2000],
                page_url.strip()[:500],
                1 if follow_up == "1" else 0,
                "new",
                now_ts,
                now_ts,
            ),
        )
        conn.commit()
    finally:
        conn.close()
    log_audit(contact_email, "product_feedback_submitted", f"category={category}")
    return RedirectResponse("/feedback?status=submitted", status_code=303)




# LANDING PAGE
@router.api_route("/", methods=["GET", "HEAD"], response_class=HTMLResponse)
def home(request: Request, background_tasks: BackgroundTasks):
    background_tasks.add_task(log_event, "page_view", "landing", metadata={"path": "/"})
    auth_notice = request.query_params.get("auth") == "required"
    return templates.TemplateResponse(request=request, name="index.html", context={"request": request, "auth_notice": auth_notice})


@router.get("/signup", response_class=HTMLResponse)
def signup_page(request: Request):
    if request.session.get("user_id"):
        return RedirectResponse("/", status_code=303)
    from routers.auth import _safe_coding_next

    safe_next = _safe_coding_next(request.query_params.get("next"))
    if safe_next:
        request.session["coding_after_login"] = safe_next
    error = request.query_params.get("error", "")
    return templates.TemplateResponse(request=request, name="signup.html", context={"request": request, "error": error})


@router.get("/login", response_class=HTMLResponse)
def login_page(request: Request):
    from routers.auth import _safe_coding_next

    interview_id = interview_sign_in_id(request)
    if not interview_id and "interview_after_login" not in request.session and is_admin_session(request):
        return RedirectResponse("/admin", status_code=303)
    safe_next = _safe_coding_next(request.query_params.get("next"))
    if request.session.get("user_id"):
        destination = "/interview?" + urlencode({"session_id": interview_id}) if interview_id else (safe_next or "/")
        return RedirectResponse(destination, status_code=303)
    if safe_next:
        request.session["coding_after_login"] = safe_next
    error = request.query_params.get("error", "")
    message = request.query_params.get("message", "")
    if not message and (interview_id or "interview_after_login" in request.session):
        message = "Sign in to continue to your mock interview."
    return templates.TemplateResponse(request=request, name="login.html", context={"request": request, "error": error, "message": message})


@router.api_route("/account", methods=["GET", "HEAD"], response_class=HTMLResponse)
@router.api_route("/account/demo", methods=["GET", "HEAD"], response_class=HTMLResponse)
def account_page(request: Request):
    user_id = request.session.get("user_id")
    is_demo_route = request.url.path.endswith("/demo")
    preview = is_demo_route or request.query_params.get("preview") in ("true", "1", "audit", "demo")

    if not user_id and not preview:
        return RedirectResponse("/login", status_code=303)

    user_email = (request.session.get("user_email") or "").strip().lower()
    user_name = (request.session.get("user_name") or "").strip()
    is_demo = is_demo_route or not user_id
    saved_resumes = []
    saved_resumes_total = 0
    recent_runs = []
    recent_interviews = []
    my_bookings = []
    quota = {}
    premium_expires_ts = 0

    if is_demo:
        user_email = "demo.candidate@resumate.io"
        user_name = "Alex Rivera (Demo)"
        plan = "premium"
        memory = {"target_role": "Senior Full-Stack Engineer", "target_company": "Google, Vercel", "focus_area": "System Design, Python, React"}
        progress = {
            "resume_runs_7d": 4,
            "resume_avg_7d": 8.5,
            "coding_submissions_7d": 12,
            "coding_accept_rate_7d": 83.3,
            "active_days_7d": 5,
            "current_streak_days": 3,
            "next_action": "Complete a timed System Design mock interview or compare your saved ATS audits.",
        }
        saved_resumes = [
            {"id": 1, "title": "Senior Backend Engineer CV", "target_role": "Backend Engineer", "resume_type": "pdf"},
            {"id": 2, "title": "Full-Stack Platform Resume", "target_role": "Full-Stack Engineer", "resume_type": "latex"},
        ]
        saved_resumes_total = 2
        recent_runs = [
            {"id": 101, "overall": 8.5, "ats": 8.8, "target_role": "Senior Full-Stack Engineer"},
            {"id": 100, "overall": 7.9, "ats": 8.1, "target_role": "Backend Engineer"},
        ]
        recent_interviews = [
            {"session_id": "demo-1", "topic": "System Design", "difficulty": "advanced", "overall_score": 8.2, "finished": True},
            {"session_id": "demo-2", "topic": "Python", "difficulty": "intermediate", "overall_score": 0.0, "finished": False},
        ]
        quota = {"plan": "premium", "limit": None, "remaining": None}
        coding_profile = {
            "handle": "demo",
            "display_name": "Alex Rivera",
            "headline": "Senior Backend & Distributed Systems Candidate",
            "github_url": "https://github.com/example-dev",
            "linkedin_url": "",
            "is_public": True,
        }
        coding_share_url = f"{str(request.base_url).rstrip('/')}/coding/u/demo"
    else:
        if is_admin_session(request):
            return RedirectResponse("/admin", status_code=303)
        plan = current_user_plan(request)
        coding_profile = None
        coding_share_url = ""
        memory = {"target_role": "", "target_company": "", "focus_area": ""}
        progress = {
            "resume_runs_7d": 0,
            "resume_avg_7d": 0.0,
            "coding_submissions_7d": 0,
            "coding_accept_rate_7d": 0.0,
            "active_days_7d": 0,
            "current_streak_days": 0,
            "next_action": "Run your first resume review (8 min).",
        }
        try:
            quota = resume_quota_state(request)
        except Exception:
            quota = {}
        try:
            from services.booking.booking_db import get_bookings_for_user
            my_bookings = get_bookings_for_user(email=user_email, booking_ids=request.session.get("my_booking_ids", []))
        except Exception:
            my_bookings = []
        conn = db.get_conn()
        try:
            memory = get_user_memory(user_email, conn=conn)
            progress = user_progress_summary(user_email, conn=conn)
            all_saved = get_user_saved_resumes(user_email)
            saved_resumes_total = len(all_saved)
            saved_resumes = all_saved[:4]
            recent_runs = list(reversed(get_recent_resume_runs_for_user(user_email, limit=4)))
            cur = conn.cursor()
            db.execute(
                cur,
                "SELECT session_id, topic, difficulty, overall_score, finished "
                "FROM interview_sessions WHERE LOWER(user_email)=? ORDER BY created_at DESC LIMIT 4",
                (user_email,),
            )
            recent_interviews = [
                {
                    "session_id": str(r[0] or ""),
                    "topic": str(r[1] or "Mock Interview"),
                    "difficulty": str(r[2] or "intermediate"),
                    "overall_score": float(r[3] or 0.0),
                    "finished": bool(r[4]),
                }
                for r in cur.fetchall()
            ]
            db.execute(cur, "SELECT premium_expires_ts FROM users WHERE id=?", (int(user_id),))
            u_row = cur.fetchone()
            if u_row and u_row[0]:
                premium_expires_ts = int(u_row[0])
        except Exception as account_error:
            logger.warning("account_snapshot_failed user=%s err=%s", user_email, str(account_error))
        finally:
            conn.close()
        try:
            from services.coding.coding_profile import get_or_init_coding_profile

            coding_profile = get_or_init_coding_profile(
                user_email,
                user_name=user_name,
                default_headline=memory.get("target_role") or "",
            )
            if coding_profile:
                coding_share_url = f"{str(request.base_url).rstrip('/')}/coding/u/{coding_profile['handle']}"
        except Exception:
            coding_profile = None

    next_text = str(progress.get("next_action") or "").lower()
    if "coding" in next_text:
        next_action_url, next_action_label = "/coding/problems", "Practice Coding →"
    elif "interview" in next_text:
        next_action_url, next_action_label = "/interview/new", "Start Mock Interview →"
    else:
        next_action_url, next_action_label = "/resume", "Run Resume Review →"

    return templates.TemplateResponse(
        request=request,
        name="account.html",
        context={
            "request": request,
            "user_plan": plan,
            "user_email": user_email,
            "user_name": user_name,
            "is_demo": is_demo,
            "has_live_account": bool(user_id),
            "memory": memory,
            "progress": progress,
            "next_action_url": next_action_url,
            "next_action_label": next_action_label,
            "saved_resumes": saved_resumes,
            "saved_resumes_total": saved_resumes_total,
            "recent_runs": recent_runs,
            "recent_interviews": recent_interviews,
            "my_bookings": my_bookings[:3],
            "my_bookings_total": len(my_bookings),
            "quota": quota,
            "premium_expires_ts": premium_expires_ts,
            "coding_profile": coding_profile,
            "coding_share_url": coding_share_url,
            "profile_status": (request.query_params.get("profile_status") or "").strip().lower(),
            "profile_msg": (request.query_params.get("profile_msg") or "").strip(),
            "status": (request.query_params.get("status") or "").strip().lower(),
        },
    )


def _format_utc_date(ts: int = 0) -> str:
    if not ts or int(ts) <= 0:
        return ""
    return datetime.fromtimestamp(int(ts), timezone.utc).strftime("%b %d, %Y")


@router.get("/pricing", response_class=HTMLResponse)
@router.get("/pricing/demo", response_class=HTMLResponse)
def pricing_page(request: Request):
    is_demo = request.url.path.rstrip("/") == "/pricing/demo"
    if not is_demo and is_admin_session(request):
        return RedirectResponse("/admin", status_code=303)

    session_user_id = int(request.session.get("user_id") or 0)
    is_signed_in = True if is_demo else bool(session_user_id)
    user_email = "demo.candidate@resumate.io" if is_demo else (request.session.get("user_email") or "").strip().lower()
    user_name = "Alex Rivera (Demo)" if is_demo else (request.session.get("user_name") or "").strip()

    latest_request = None
    premium_expires_ts = 0
    if is_demo:
        user_plan = "free"
    elif is_signed_in and user_email:
        user_plan = current_user_plan(request)
        conn = db.get_conn()
        try:
            cur = conn.cursor()
            db.execute(
                cur,
                """
                SELECT id, upi_txn_ref, amount, screenshot_url, notes, status, rejection_reason, created_ts
                FROM premium_requests
                WHERE user_email=?
                ORDER BY created_ts DESC
                LIMIT 1
                """,
                (user_email,),
            )
            latest_request = cur.fetchone()
            if session_user_id > 0:
                try:
                    db.execute(cur, "SELECT premium_expires_ts FROM users WHERE id=?", (session_user_id,))
                    u_row = cur.fetchone()
                    if u_row and u_row[0]:
                        premium_expires_ts = int(u_row[0])
                except Exception:
                    premium_expires_ts = 0
        finally:
            conn.close()
    else:
        user_plan = "free"

    rzp_key_id, rzp_key_secret, _wh, rzp_days = _razorpay_config()
    razorpay_enabled = True if is_demo else razorpay_checkout_enabled(rzp_key_id, rzp_key_secret)
    rzp_amount_paise = get_premium_price_paise()
    premium_expires_label = _format_utc_date(premium_expires_ts) if user_plan == "premium" else ""
    latest_request_created_label = _format_utc_date(latest_request[7]) if latest_request and len(latest_request) > 7 else ""
    return templates.TemplateResponse(
        request=request,
        name="pricing.html",
        context={
            "request": request,
            "is_demo": is_demo,
            "is_signed_in": is_signed_in,
            "has_live_session": bool(session_user_id),
            "user_name": user_name,
            "user_email": user_email,
            "user_plan": user_plan,
            "premium_expires_ts": premium_expires_ts,
            "premium_expires_label": premium_expires_label,
            "free_resume_daily_limit": FREE_RESUME_DAILY_LIMIT,
            "latest_request": latest_request,
            "latest_request_created_label": latest_request_created_label,
            "status": (request.query_params.get("status") or "").strip().lower(),
            "razorpay_enabled": razorpay_enabled,
            "razorpay_amount_paise": rzp_amount_paise,
            "razorpay_amount_inr": format_premium_price_inr(rzp_amount_paise),
            "razorpay_days": rzp_days,
        },
        headers={"Cache-Control": "no-store"},
    )


@router.get("/forgot-password", response_class=HTMLResponse)
def forgot_password_page(request: Request):
    return templates.TemplateResponse(request=request, name="forgot_password.html", context={"request": request})


@router.get("/reset-password", response_class=HTMLResponse)
def reset_password_page(request: Request, token: str = ""):
    return templates.TemplateResponse(request=request, name="reset_password.html", context={"request": request, "token": token})


@router.api_route("/resume", methods=["GET", "HEAD"], response_class=HTMLResponse)
def resume(request: Request, background_tasks: BackgroundTasks):
    background_tasks.add_task(log_event, "page_view", "resume_page", metadata={"path": "/resume"})
    user_email = (request.session.get("user_email") or "").strip().lower()
    memory = get_user_memory(user_email)
    saved_resumes = get_user_saved_resumes(user_email) if user_email else []

    # If user doesn't have custom saved resumes yet, provide the sample LaTeX resume
    # so the resume selection tab is populated and immediately usable
    if not saved_resumes:
        sample_id = seed_default_sample_resume() if user_email else 1
        saved_resumes = [{
            "id": sample_id or 1,
            "title": "Sample Candidate - Data Engineer & Python Developer (LaTeX)",
            "resume_type": "latex",
            "raw_content": DEFAULT_SAMPLE_RESUME,
            "target_role": "Data Engineer & Python Developer",
            "created_ts": int(time.time()),
            "is_sample": True
        }]

    return templates.TemplateResponse(
        request=request,
        name="upload.html",
        context={
            "request": request,
            "user_plan": current_user_plan(request),
            "resume_quota": resume_quota_state(request),
            "quota_error": (request.query_params.get("quota_error") or "").strip(),
            "general_error": (request.query_params.get("error") or "").strip(),
            "memory": memory,
            "saved_resumes": saved_resumes,
        },
    )


@router.api_route("/interview", methods=["GET", "HEAD"], response_class=HTMLResponse)
def interview(request: Request, background_tasks: BackgroundTasks):
    background_tasks.add_task(log_event, "page_view", "interview_page", metadata={"path": "/interview"})
    shared_practice = request.query_params.get("practice") == "1"
    req_sid = (request.query_params.get("session_id") or "").strip()
    user_email = (request.session.get("user_email") or "").strip().lower()
    session_id_val = req_sid or request.session.get("interview_id")
    if session_id_val and not shared_practice and not user_email:
        request.session["interview_after_login"] = str(session_id_val)[:128]
        login_url = "/login?" + urlencode({"resume_interview": request.session["interview_after_login"]})
        return RedirectResponse(login_url, status_code=303, headers={"Cache-Control": "no-store"})

    payload = interview_context_payload(request)
    if shared_practice:
        # A shared setup must not resume or clear the recipient's active interview.
        payload.update(questions=[], interview_id="", config={}, shared_practice=True)
        return templates.TemplateResponse(request=request, name="interview.html", context=payload)
    if session_id_val:
        import json
        with closing(db.get_conn()) as db_conn:
            cur = db_conn.cursor()
            db.execute(
                cur,
                "SELECT qa_history_json, config_json, finished, overall_score, hiring_result_json "
                "FROM interview_sessions WHERE session_id=? AND user_email=?",
                (session_id_val, user_email),
            )
            row = cur.fetchone()
            if not row:
                db.execute(
                    cur,
                    "SELECT session_id, topic, finished FROM interview_sessions "
                    "WHERE user_email=? ORDER BY created_at DESC, session_id DESC LIMIT 5",
                    (user_email,),
                )
                saved_interviews = [
                    {"url": "/interview?" + urlencode({"session_id": sid}), "topic": topic, "finished": bool(finished)}
                    for sid, topic, finished in cur.fetchall()
                ]
                payload.update(questions=[], interview_id="", config={}, interview_unavailable=True,
                               saved_interviews=saved_interviews)
                return templates.TemplateResponse(
                    request=request, name="interview.html", context=payload, status_code=404,
                    headers={"Cache-Control": "no-store"},
                )
        if req_sid and req_sid != request.session.get("interview_id"):
            payload.update(questions=["Loaded"], config={}, finished=False, final_score=None, hiring_result=None)
        if row:
            payload["interview_id"] = session_id_val
            try:
                payload["qa_history"] = json.loads(row[0]) if row[0] else []
            except Exception:
                payload["qa_history"] = []
            if row[1]:
                try:
                    parsed_cfg = json.loads(row[1])
                    if isinstance(parsed_cfg, dict):
                        payload["config"] = {k: v for k, v in parsed_cfg.items() if k != "resume_context"}
                        payload["questions"] = ["Loaded"]
                except Exception:
                    pass
            if row[2]:
                payload["finished"] = True
                payload["final_score"] = float(row[3] or 0.0)
                if row[4]:
                    try:
                        payload["hiring_result"] = json.loads(row[4])
                    except Exception:
                        pass
    return templates.TemplateResponse(request=request, name="interview.html", context=payload)


@router.get("/api/interview-progress", response_class=JSONResponse)
def api_interview_progress(request: Request, db_conn = Depends(db.get_db_dep)):
    user_email = (request.session.get("user_email") or "").strip().lower()
    if not user_email:
        return JSONResponse([])
    cur = db_conn.cursor()
    db.execute(cur, "SELECT overall_score, created_at FROM interview_sessions WHERE user_email=? AND overall_score > 0 ORDER BY created_at ASC LIMIT 20", (user_email,))
    rows = cur.fetchall()
    
    import time
    history = []
    for row in rows:
        ts = row[1]
        if ts is None:
            continue
        ts_val = float(ts)
        if ts_val > 9999999999:
            ts_val = ts_val / 1000.0
        history.append({
            "score": row[0],
            "date": time.strftime('%b %d', time.localtime(ts_val))
        })
    return JSONResponse(history)

@router.get("/coding", response_class=HTMLResponse)
def coding_page(request: Request, background_tasks: BackgroundTasks, problem: str = "", language: str = "", job_id: str = ""):
    background_tasks.add_task(log_event, "page_view", "coding_page", metadata={"path": "/coding"})
    selected_id = str(problem or DEFAULT_PROBLEMS[0]["id"])
    if language in SUPPORTED_LANGUAGES:
        request.session[f"lang_{selected_id}"] = language

    extra: Dict[str, Any] = {}
    user_email = request.session.get("user_email", "")
    job = {}
    if job_id:
        allowed_jobs = list(request.session.get("my_judge_jobs") or []) if not user_email else None
        job = get_judge_job(job_id, user_email, allowed_job_ids=allowed_jobs)
        if job:
            job_problem_id = str(job.get("problem_id") or "")
            if job_problem_id:
                selected_id = job_problem_id
            selected = get_problem(selected_id)
            job_lang = str(job.get("language") or "").lower()
            if job_lang in SUPPORTED_LANGUAGES:
                request.session[f"lang_{selected_id}"] = job_lang
            if str(job.get("status")) == "completed":
                result = job.get("result") or {}
                code_text = str(job.get("code_text") or "")
                if code_text:
                    request.session[f"code_{selected_id}_{job_lang or 'python'}"] = code_text
                extra.update(
                    {
                        "judge_job": job,
                        "result": result,
                        "code": code_text,
                        "language": job_lang or language or "python",
                        "explanation": str(job.get("explanation") or ""),
                        "timed_mode": str(job.get("timed_mode") or ""),
                        "followups": coding_followup_questions(selected, code_text, language=job_lang or "python"),
                        "code_review": review_code_heuristic(selected, code_text, result, language=job_lang or "python"),
                        "editorial": editorial_bundle(selected, result, code_text, language=job_lang or "python"),
                    }
                )
            elif str(job.get("status")) == "failed":
                extra.update(
                    {
                        "judge_job": job,
                        "premium_notice": "Judge queue failed for this submission. Please try again.",
                    }
                )
            else:
                extra["judge_job"] = job

    extra["search_snippet"] = SEARCH_SNIPPETS.get(selected_id)
    return templates.TemplateResponse(request=request, name="coding.html", context=coding_context_payload(request, selected_id, **extra))


@router.api_route("/coding/problems/{problem_id}", methods=["GET", "HEAD"], response_class=HTMLResponse)
def coding_problem_detail(request: Request, problem_id: str):
    custom_problems = list(get_custom_problems())
    problem = CURATED_CODING_PROBLEMS.get(problem_id)
    custom_hints = []
    custom_ed = {}
    if problem is None:
        custom_match = next((p for p in custom_problems if p.get("id") == problem_id), None)
        if custom_match is None:
            raise HTTPException(status_code=404)
        problem = custom_match
        custom_hints = [str(h).strip() for h in (problem.get("hints") or []) if str(h).strip()]
        custom_ed = problem.get("editorial") if isinstance(problem.get("editorial"), dict) else {}

    tags = set(problem.get("tags") or [])
    neighbors = STUDY_NEIGHBORS.get(problem_id, ())
    companions = next((keys for keys in PRACTICE_PATHS.values() if problem_id in keys), ())
    pool = list(CURATED_CODING_PROBLEMS.values()) + custom_problems
    candidates = [
        candidate for candidate in pool
        if candidate["id"] != problem_id and (
            candidate["id"] in neighbors or candidate["id"] in companions or tags.intersection(candidate.get("tags") or [])
        )
    ]
    # Reserve room for adjacent exercises before filling from broader tags.
    related = sorted(
        candidates,
        key=lambda other: (
            other["id"] in neighbors,
            other["id"] in companions,
            len(tags.intersection(other.get("tags") or [])),
            other["difficulty"] == problem["difficulty"],
        ),
        reverse=True,
    )[:3]
    tracks = [
        track for track in get_all_tracks()
        if problem_id in track.get("project", {}).get("problems", [])
    ]
    walkthrough = WALKTHROUGHS.get(problem_id)
    if not walkthrough and custom_ed.get("approach"):
        walkthrough = {
            "method": "Optimal Approach",
            "summary": custom_ed.get("approach", ""),
            "technique": ", ".join((problem.get("tags") or [])[:2]),
            "complexity": custom_ed.get("optimal_complexity", ""),
        }
    return templates.TemplateResponse(
        request=request,
        name="coding_problem_detail.html",
        context={
            "problem": problem, "related_problems": related, "tracks": tracks,
            "python_solution": PYTHON_SOLUTIONS.get(problem_id),
            "search_title": SEARCH_TITLES.get(problem_id),
            "search_snippet": SEARCH_SNIPPETS.get(problem_id),
            "hint": HINTS.get(problem_id) or (custom_hints[0] if custom_hints else None),
            "walkthrough": walkthrough,
        },
    )


@router.api_route("/coding/problems", methods=["GET", "HEAD"], response_class=HTMLResponse)
def coding_problem_list(request: Request, background_tasks: BackgroundTasks, q: str = "", difficulty: str = "All", company: str = "", status: str = "All", topic: str = "", frequency: str = "All", plan: str = "", week: str = ""):
    import datetime
    import random
    from collections import Counter
    from services.coding.coding_platform import get_user_problem_statuses
    from services.coding.coding_profile import (
        HIGH_FREQ_PROBLEM_IDS as _HIGH_FREQ_IDS,
        compute_coding_progress_and_plans,
        get_or_init_coding_profile,
    )

    if request.method == "GET":
        background_tasks.add_task(log_event, "page_view", "coding_problem_list", metadata={"path": "/coding/problems"})
    company = (company or "").strip()
    topic = (topic or "").strip()
    all_problems = get_all_problems()
    c_sets = company_sets()
    user_email = (request.session.get("user_email") or "").strip().lower()
    statuses = get_user_problem_statuses(
        user_email=user_email,
        session_attempts=request.session.get("coding_attempts", []),
    )

    progress, study_plans, problem_plans = compute_coding_progress_and_plans(all_problems, statuses)
    tag_counter: Counter = Counter()
    unsolved_ids = []
    for p in all_problems:
        if statuses.get(p["id"]) != "solved":
            unsolved_ids.append(p["id"])
        for t in p.get("tags") or []:
            tag_counter[str(t)] += 1
    pick_random_id = random.choice(unsolved_ids) if unsolved_ids else (all_problems[0]["id"] if all_problems else "")
    today_date = datetime.date.today()
    daily_challenge = all_problems[today_date.toordinal() % len(all_problems)] if all_problems else None
    daily_is_personalized = False
    if user_email and unsolved_ids:
        try:
            unsolved_set = set(unsolved_ids)
            weak_rows = weak_tags_for_user(user_email)
            weak_tag_names = {
                str(r.get("tag") or "").lower()
                for r in (weak_rows or [])
                if r.get("tag") and float(r.get("accept_rate", 0)) < 100.0
            }
            if weak_tag_names:
                weak_pool = [
                    p for p in all_problems
                    if p["id"] in unsolved_set
                    and any(str(t).lower() in weak_tag_names for t in (p.get("tags") or []))
                ]
                if weak_pool:
                    seed = today_date.toordinal() + sum(ord(ch) for ch in user_email)
                    daily_challenge = weak_pool[seed % len(weak_pool)]
                    daily_is_personalized = True
        except Exception:
            pass
    topic_counts = sorted(tag_counter.items(), key=lambda x: (-x[1], x[0]))

    problem_companies: dict[str, list[str]] = {}
    for cname, pids in c_sets.items():
        for pid in pids:
            problem_companies.setdefault(str(pid), []).append(cname)

    problem_freq: dict[str, tuple[str, int]] = {}
    for p in all_problems:
        pid = p["id"]
        if pid in _HIGH_FREQ_IDS:
            problem_freq[pid] = ("high", 90)
        elif pid in problem_companies:
            problem_freq[pid] = ("medium", 65)
        else:
            problem_freq[pid] = ("low", 35)

    plan = (plan or "").strip().lower()
    week = (week or "").strip().lower()
    playlist_stages = [
        {"slug": "w1-2", "label": "Weeks 1–2", "topics": ["Array", "String", "Hash Map"], "goal": "Lookup, counting and traversal patterns.", "criteria": "Solve 5 representative problems and explain the complexity aloud."},
        {"slug": "w3", "label": "Week 3", "topics": ["Two Pointers", "Sorting", "Binary Search"], "goal": "Choose the right ordering or search invariant.", "criteria": "Solve 5 problems and identify the invariant before coding."},
        {"slug": "w4", "label": "Week 4", "topics": ["Linked List", "Stack", "Queue"], "goal": "Trace pointer and push/pop state before coding.", "criteria": "Solve 4 problems and trace one solution on paper."},
        {"slug": "w5", "label": "Week 5", "topics": ["Tree", "Binary Tree", "BST"], "goal": "Compare recursive and iterative traversals.", "criteria": "Solve 4 traversal problems and compare both approaches."},
        {"slug": "w6", "label": "Week 6", "topics": ["Graph", "BFS", "DFS"], "goal": "Identify nodes, edges, visited state and the goal.", "criteria": "Solve 5 graph problems and explain visited-state handling."},
        {"slug": "w7", "label": "Week 7", "topics": ["Recursion", "DP"], "goal": "Define the state, base case and transition.", "criteria": "Solve 5 recursion/DP problems and write the transition first."},
        {"slug": "w8", "label": "Week 8 mocks", "topics": [], "goal": "Practise under interview conditions and review every miss.", "criteria": "Complete one timed mock, review every miss, then repeat it."},
    ]
    playlist_stage = next((stage for stage in playlist_stages if stage["slug"] == week), None)
    playlist_stage_progress = []
    for stage in playlist_stages:
        stage_pids = [p["id"] for p in all_problems if any(str(tag).lower() in {str(t).lower() for t in stage["topics"]} for tag in p.get("tags", []))]
        solved = sum(1 for pid in stage_pids if statuses.get(pid) == "solved")
        playlist_stage_progress.append({**stage, "total": len(stage_pids), "solved": solved, "pct": round((solved / len(stage_pids)) * 100) if stage_pids else 0})

    coding_profile = None
    coding_share_url = ""
    if request.session.get("user_id") and not is_admin_session(request) and user_email:
        try:
            mem = get_user_memory(user_email)
            coding_profile = get_or_init_coding_profile(
                user_email,
                user_name=request.session.get("user_name") or "",
                default_headline=mem.get("target_role") or "",
            )
            if coding_profile:
                coding_share_url = f"{str(request.base_url).rstrip('/')}/coding/u/{coding_profile['handle']}"
        except Exception:
            coding_profile = None

    qv = (q or "").strip().lower()
    dv = (difficulty or "All").strip().lower()
    sv = (status or "All").strip().lower()
    fv = (frequency or "All").strip().lower()
    tv = topic.lower()

    visible_ids: set[str] = set()
    for p in all_problems:
        pid = p["id"]
        if plan and plan not in problem_plans.get(pid, []):
            continue
        if playlist_stage and not any(str(tag).lower() in {str(t).lower() for t in playlist_stage["topics"]} for tag in p.get("tags", [])):
            continue
        if company and company not in problem_companies.get(pid, []):
            continue
        if qv and not (
            qv in p.get("title", "").lower()
            or qv in p.get("description", "").lower()
            or any(qv in str(t).lower() for t in p.get("tags", []))
        ):
            continue
        if dv and dv != "all" and str(p.get("difficulty", "")).lower() != dv:
            continue
        if tv and not any(tv == str(t).lower() for t in p.get("tags", [])):
            continue
        if fv and fv != "all" and problem_freq[pid][0] != fv:
            continue
        p_st = statuses.get(pid, "")
        if sv == "solved" and p_st != "solved":
            continue
        if sv == "attempted" and p_st != "attempted":
            continue
        if sv == "todo" and p_st == "solved":
            continue
        visible_ids.add(pid)

    has_extra_filters = bool(
        plan
        or playlist_stage
        or company
        or tv
        or (dv and dv != "all")
        or (fv and fv != "all")
        or (sv and sv != "all")
    )
    if request.method == "GET" and qv and not visible_ids and not has_extra_filters:
        background_tasks.add_task(record_search_miss, q)

    return templates.TemplateResponse(
        request=request,
        name="coding_problems.html",
        context={
            "practice_groups": PRACTICE_GROUPS,
            "request": request,
            "problems": all_problems,
            "visible_ids": visible_ids,
            "visible_count": len(visible_ids),
            "query": q,
            "difficulty": difficulty,
            "company": company,
            "status_filter": status,
            "frequency_filter": frequency,
            "topic_filter": topic,
            "plan_filter": plan,
            "week_filter": week,
            "playlist_stages": playlist_stages,
            "playlist_stage_progress": playlist_stage_progress,
            "study_plans": study_plans,
            "problem_plans": problem_plans,
            "topic_counts": topic_counts,
            "company_sets": c_sets,
            "problem_companies": problem_companies,
            "problem_freq": problem_freq,
            "statuses": statuses,
            "progress": progress,
            "pick_random_id": pick_random_id,
            "daily_challenge": daily_challenge,
            "daily_is_personalized": daily_is_personalized,
            "daily_date": today_date.isoformat(),
            "coding_profile": coding_profile,
            "coding_share_url": coding_share_url,
            "profile_status": (request.query_params.get("profile_status") or "").strip().lower(),
            "profile_msg": (request.query_params.get("profile_msg") or "").strip(),
        },
    )


@router.get("/book-call", response_class=HTMLResponse)
def book(request: Request, background_tasks: BackgroundTasks):
    from services.booking.booking_db import get_bookings_for_user

    background_tasks.add_task(log_event, "page_view", "book_call_page", metadata={"path": "/book-call"})
    user_email = request.session.get("user_email", "")
    prefill = {
        "name": request.query_params.get("name", "") or request.session.get("user_name", ""),
        "email": request.query_params.get("email", "") or user_email,
        "topic": request.query_params.get("topic", ""),
        "outcome": request.query_params.get("outcome", ""),
    }
    my_bookings = get_bookings_for_user(email=user_email, booking_ids=request.session.get("my_booking_ids", []))
    return templates.TemplateResponse(
        request=request,
        name="book_call.html",
        context={"request": request, "prefill": prefill, "my_bookings": my_bookings},
    )


@router.get("/career-map", response_class=HTMLResponse)
def career_map_page(request: Request, background_tasks: BackgroundTasks):
    background_tasks.add_task(log_event, "page_view", "career_map_page", metadata={"path": "/career-map"})
    user_email = (request.session.get("user_email") or "").strip().lower()
    headers = {"Cache-Control": "public, s-maxage=60, stale-while-revalidate=300"} if not user_email else None
    return templates.TemplateResponse(
        request=request,
        name="mindmap.html",
        context={
            "request": request,
            "user_plan": current_user_plan(request),
            "memory": get_user_memory(user_email),
        },
        headers=headers,
    )



def is_admin_or_demo(request: Request) -> bool:
    return is_admin_session(request)

# Admin login route is handled in routers/admin.py for unified GET/HEAD/POST routing

@router.get("/admin", response_class=HTMLResponse)
def admin(request: Request):
    if not is_admin_or_demo(request):
        return RedirectResponse("/admin-login")

    log_audit("admin", "admin_dashboard_view", "Viewed Admin 2.0 dashboard")
    return templates.TemplateResponse(
        request=request,
        name="admin_overview.html",
        context={
            **admin_context_payload(request, include_coding_problems=True),
            "active_admin_page": "overview",
        },
    )


@router.get("/admin/experiments", response_class=HTMLResponse)
def admin_experiments_page(request: Request):
    if not is_admin_or_demo(request):
        return RedirectResponse("/admin-login")
    log_audit("admin", "admin_experiments_view", "Viewed experiments page")
    return templates.TemplateResponse(
        request=request,
        name="admin_experiments.html",
        context={
            **admin_context_payload(request, include_coding_problems=True),
            "active_admin_page": "experiments",
        },
    )


@router.get("/admin/coding", response_class=HTMLResponse)
def admin_coding_page(request: Request):
    if not is_admin_or_demo(request):
        return RedirectResponse("/admin-login")
    log_audit("admin", "admin_coding_view", "Viewed coding page")
    return templates.TemplateResponse(
        request=request,
        name="admin_coding.html",
        context={
            **admin_context_payload(request, include_coding_problems=True),
            "active_admin_page": "coding",
            "import_status": (request.query_params.get("import") or "").strip(),
            "import_error": (request.query_params.get("error") or "").strip(),
            "review_status": (request.query_params.get("review") or "").strip().lower(),
            "pending_problems": get_pending_review_problems(),
            "search_misses": get_top_search_misses(limit=15),
            "plagiarism_alerts": plagiarism_alerts(limit=24),
        },
    )


@router.get("/admin/safety", response_class=HTMLResponse)
def admin_safety_page(request: Request):
    if not is_admin_or_demo(request):
        return RedirectResponse("/admin-login")
    log_audit("admin", "admin_safety_view", "Viewed safety page")
    return templates.TemplateResponse(
        request=request,
        name="admin_safety.html",
        context={
            **admin_context_payload(request, include_coding_problems=True),
            "active_admin_page": "safety",
        },
    )


@router.get("/admin/feedback", response_class=HTMLResponse)
def admin_product_feedback_page(request: Request, status: str = "", msg: str = "", error: str = ""):
    if not is_admin_session(request):
        return RedirectResponse("/admin-login", status_code=303)
    ensure_product_feedback_table()
    status_filter = status if status in {"new", "in_review", "planned", "completed"} else ""
    conn = db.get_conn()
    try:
        cur = conn.cursor()
        if status_filter:
            db.execute(
                cur,
                "SELECT id,user_email,category,rating,message,page_url,follow_up,status,admin_note,created_ts FROM product_feedback WHERE status=? ORDER BY created_ts DESC LIMIT 250",
                (status_filter,),
            )
        else:
            db.execute(
                cur,
                "SELECT id,user_email,category,rating,message,page_url,follow_up,status,admin_note,created_ts FROM product_feedback ORDER BY created_ts DESC LIMIT 250",
            )
        feedback_items = cur.fetchall()
    finally:
        conn.close()
    return templates.TemplateResponse(
        request=request,
        name="admin_feedback.html",
        context={
            **admin_context_payload(request, include_coding_problems=True),
            "request": request,
            "feedback_items": feedback_items,
            "status_filter": status_filter,
            "flash_msg": msg,
            "flash_error": error,
            "active_admin_page": "feedback",
        },
    )


@router.post("/admin/feedback/{feedback_id}/triage")
def admin_product_feedback_triage(
    feedback_id: int,
    request: Request,
    status: str = Form("new"),
    admin_note: str = Form(""),
    return_status: str = Form(""),
):
    if not is_admin_session(request):
        return RedirectResponse("/admin-login", status_code=303)
    filter_status = return_status if return_status in {"new", "in_review", "planned", "completed"} else ""
    if status not in {"new", "in_review", "planned", "completed"}:
        qs = urlencode({"status": filter_status, "error": "Invalid status."}) if filter_status else urlencode({"error": "Invalid status."})
        return RedirectResponse(f"/admin/feedback?{qs}", status_code=303)
    ensure_product_feedback_table()
    conn = db.get_conn()
    try:
        cur = conn.cursor()
        db.execute(
            cur,
            "UPDATE product_feedback SET status=?, admin_note=?, updated_ts=? WHERE id=?",
            (status, admin_note.strip()[:1000], int(time.time()), feedback_id),
        )
        conn.commit()
    finally:
        conn.close()
    actor = request.session.get("admin_user") or request.session.get("user_email") or "admin"
    log_audit(actor, "product_feedback_triaged", f"id={feedback_id},status={status}")
    qs = urlencode({"status": filter_status, "msg": "Feedback updated."}) if filter_status else urlencode({"msg": "Feedback updated."})
    return RedirectResponse(f"/admin/feedback?{qs}", status_code=303)


@router.get("/admin/bookings", response_class=HTMLResponse)
def admin_bookings_page(request: Request):
    if not is_admin_session(request):
        return RedirectResponse("/admin-login", status_code=303)
    log_audit("admin", "admin_bookings_view", "Viewed bookings page")
    payload = admin_context_payload(request)
    return templates.TemplateResponse(
        request=request,
        name="admin_bookings.html",
        context={
            **payload,
            "active_admin_page": "bookings",
        },
    )


@router.get("/admin/premium", response_class=HTMLResponse)
def admin_premium_page(request: Request):
    if not is_admin_session(request):
        return RedirectResponse("/admin-login", status_code=303)
    ensure_payment_tables()
    conn = db.get_conn()
    try:
        cur = conn.cursor()
        db.execute(
            cur,
            """
            SELECT id,user_email,upi_txn_ref,amount,screenshot_url,notes,status,rejection_reason,created_ts,reviewed_ts,reviewed_by
            FROM premium_requests
            ORDER BY
                CASE WHEN status='pending' THEN 0 ELSE 1 END,
                created_ts DESC
            LIMIT 250
            """,
        )
        premium_requests = cur.fetchall()
        db.execute(
            cur,
            "SELECT order_id,user_email,amount_paise,status,payment_id,created_ts,paid_ts,refund_id,refunded_ts FROM payment_orders ORDER BY created_ts DESC LIMIT 250",
        )
        payment_orders = cur.fetchall()
    finally:
        conn.close()
    log_audit("admin", "admin_premium_view", "Viewed premium approvals page")
    return templates.TemplateResponse(
        request=request,
        name="admin_premium.html",
        context={
            **admin_context_payload(request, include_coding_problems=True),
            "request": request,
            "premium_requests": premium_requests,
            "payment_orders": payment_orders,
            "premium_price_inr": format_premium_price_inr(get_premium_price_paise()),
            "active_admin_page": "premium",
            "status": (request.query_params.get("status") or "").strip().lower(),
        },
    )


@router.post("/admin/premium/price")
def admin_update_premium_price(request: Request, amount_inr: str = Form("")):
    if not is_admin_session(request):
        return RedirectResponse("/admin-login", status_code=303)

    amount_inr = amount_inr.strip()
    if not re.fullmatch(r"[0-9]{1,8}(?:\.[0-9]{1,2})?", amount_inr):
        return RedirectResponse("/admin/premium?status=invalid-price", status_code=303)
    amount_paise = int(Decimal(amount_inr) * 100)
    if not 100 <= amount_paise <= MAX_PREMIUM_PRICE_PAISE:
        return RedirectResponse("/admin/premium?status=invalid-price", status_code=303)

    set_setting(PREMIUM_PRICE_SETTING, str(amount_paise))
    actor = request.session.get("admin_user") or request.session.get("user_email") or "admin"
    log_audit(actor, "premium_price_updated", f"amount_paise={amount_paise}")
    return RedirectResponse("/admin/premium?status=price-saved", status_code=303)


@router.post("/admin/premium/revoke")
def admin_revoke_premium(
    request: Request,
    user_identifier: str = Form(""),
    confirm: str = Form(""),
):
    """Revoke one user's Premium entitlement without deleting billing history."""
    if not is_admin_session(request):
        return RedirectResponse("/admin-login", status_code=303)
    identifier = (user_identifier or "").strip()
    if not identifier or confirm != "1":
        return RedirectResponse("/admin/premium?status=invalid-revoke", status_code=303)

    conn = db.get_conn()
    try:
        cur = conn.cursor()
        if identifier.isdigit():
            db.execute(cur, "SELECT id,full_name,email,role,plan FROM users WHERE id=?", (int(identifier),))
        else:
            db.execute(
                cur,
                "SELECT id,full_name,email,role,plan FROM users WHERE LOWER(email)=LOWER(?) OR LOWER(full_name)=LOWER(?)",
                (identifier, identifier),
            )
        matches = cur.fetchall()
        if not matches:
            return RedirectResponse("/admin/premium?status=revoke-not-found", status_code=303)
        if len(matches) > 1:
            return RedirectResponse("/admin/premium?status=revoke-ambiguous", status_code=303)
        user_id, full_name, email, role, plan = matches[0]
        if role == "admin":
            return RedirectResponse("/admin/premium?status=revoke-admin", status_code=303)
        if plan not in ("pro", "premium", "enterprise"):
            return RedirectResponse("/admin/premium?status=not-premium", status_code=303)
        db.execute(
            cur,
            "UPDATE users SET plan='free', premium_since=0, premium_expires_ts=0 WHERE id=?",
            (user_id,),
        )
        conn.commit()
    finally:
        conn.close()
    actor = request.session.get("admin_user") or request.session.get("user_email") or "admin"
    log_audit(actor, "premium_subscription_revoked", f"user_id={user_id},email={email}")
    return RedirectResponse("/admin/premium?status=subscription-revoked", status_code=303)


@router.post("/admin/premium/{premium_request_id}/approve")
def admin_approve_premium(premium_request_id: int, request: Request):
    if not is_admin_session(request):
        return RedirectResponse("/admin-login")
    reviewer = (request.session.get("admin_user") or "admin").strip()
    now_ts = int(time.time())
    conn = db.get_conn()
    try:
        cur = conn.cursor()
        db.execute(
            cur,
            "SELECT user_email,status FROM premium_requests WHERE id=?",
            (premium_request_id,),
        )
        row = cur.fetchone()
        if not row:
            return RedirectResponse("/admin/premium?status=not-found", status_code=303)
        if (row[1] or "").strip().lower() != "pending":
            return RedirectResponse("/admin/premium?status=already-processed", status_code=303)
        user_email = (row[0] or "").strip().lower()
        db.execute(
            cur,
            """
            UPDATE premium_requests
            SET status='approved', rejection_reason='', reviewed_ts=?, reviewed_by=?
            WHERE id=? AND status='pending'
            """,
            (now_ts, reviewer, premium_request_id),
        )
        if cur.rowcount == 0:
            conn.rollback()
            return RedirectResponse("/admin/premium?status=already-processed", status_code=303)
        db.execute(
            cur,
            """
            UPDATE users
            SET plan='premium', premium_since=?, premium_expires_ts=0
            WHERE email=?
            """,
            (now_ts, user_email),
        )
        conn.commit()
    finally:
        conn.close()
    log_audit("admin", "premium_request_approved", f"id={premium_request_id},user={user_email}")
    return RedirectResponse("/admin/premium?status=approved", status_code=303)


@router.post("/admin/premium/{premium_request_id}/reject")
def admin_reject_premium(
    premium_request_id: int,
    request: Request,
    rejection_reason: str = Form(""),
):
    if not is_admin_session(request):
        return RedirectResponse("/admin-login")
    reviewer = (request.session.get("admin_user") or "admin").strip()
    now_ts = int(time.time())
    reason = (rejection_reason or "").strip()[:400] or "Verification failed"
    conn = db.get_conn()
    try:
        cur = conn.cursor()
        db.execute(cur, "SELECT status FROM premium_requests WHERE id=?", (premium_request_id,))
        row = cur.fetchone()
        if not row:
            return RedirectResponse("/admin/premium?status=not-found", status_code=303)
        if (row[0] or "").strip().lower() != "pending":
            return RedirectResponse("/admin/premium?status=already-processed", status_code=303)
        db.execute(
            cur,
            """
            UPDATE premium_requests
            SET status='rejected', rejection_reason=?, reviewed_ts=?, reviewed_by=?
            WHERE id=? AND status='pending'
            """,
            (reason, now_ts, reviewer, premium_request_id),
        )
        if cur.rowcount == 0:
            conn.rollback()
            return RedirectResponse("/admin/premium?status=already-processed", status_code=303)
        conn.commit()
    finally:
        conn.close()
    log_audit("admin", "premium_request_rejected", f"id={premium_request_id},reason={reason[:80]}")
    return RedirectResponse("/admin/premium?status=rejected", status_code=303)


@router.post("/admin/booking/{booking_id}/assign-mentor")
def admin_assign_mentor_for_booking(
    booking_id: int,
    request: Request,
    background_tasks: BackgroundTasks,
    mentor_email: str = Form(...),
):
    if not is_admin_session(request):
        return RedirectResponse("/admin-login")

    booking = get_booking(booking_id)
    if not booking:
        return RedirectResponse("/admin/bookings", status_code=303)

    mentor_email = mentor_email.strip()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", mentor_email):
        qs = urlencode({"mail": "failed", "reason": "invalid_email"})
        return RedirectResponse(f"/admin/bookings?{qs}", status_code=303)

    assign_mentor_email(booking_id, mentor_email)

    brief = booking[8] if len(booking) > 8 else ""
    topic = booking[3]
    link = booking[5]
    if not brief:
        brief = build_pre_session_brief(
            booking[1],
            booking[2],
            topic,
            booking[4],
            (booking[6] if len(booking) > 6 else ""),
            (booking[7] if len(booking) > 7 else ""),
            link,
        )

    mentor_body = f"""
New Mentorship Booking Assigned

{brief}

Suggested Prep Checklist:
- Review candidate goal and expected outcome
- Prepare one targeted mock question on {topic}
- End session with 3 measurable next steps
"""
    background_tasks.add_task(
        send_mail,
        mentor_email,
        link=link,
        subject=f"New Mentorship Booking: {topic}",
        body=mentor_body,
    )
    log_audit("admin", "mentor_assigned_booking", f"booking_id={booking_id},mentor={mentor_email},sent=queued")
    qs = urlencode({"mail": "queued", "mentor": mentor_email})
    return RedirectResponse(f"/admin/bookings?{qs}", status_code=303)


@router.post("/admin/feedback")
def admin_add_feedback(
    request: Request,
    source: str = Form(...),
    severity: str = Form(...),
    message: str = Form(...),
):
    if not is_admin_session(request):
        return RedirectResponse("/admin-login")
    add_feedback(source, severity, message, "open")
    log_audit("admin", "feedback_added", f"{source}:{severity}")
    if severity.lower() in ("high", "critical"):
        add_safety_event("high", "flagged_feedback", message[:250])
    return RedirectResponse("/admin/safety", status_code=303)


@router.post("/admin/feedback/{feedback_id}/status")
def admin_feedback_status(feedback_id: int, request: Request, status: str = Form(...)):
    if not is_admin_session(request):
        return RedirectResponse("/admin-login")
    update_feedback_status(feedback_id, status)
    log_audit("admin", "feedback_status_updated", f"id={feedback_id},status={status}")
    return RedirectResponse("/admin/safety", status_code=303)


@router.post("/admin/experiments/save")
def admin_save_experiment(
    request: Request,
    feature: str = Form(...),
    prompt_version: str = Form(...),
    model_name: str = Form(...),
    enabled: str = Form("off"),
):
    if not is_admin_session(request):
        return RedirectResponse("/admin-login")
    is_enabled = str(enabled).lower() in ("on", "true", "1", "yes")
    upsert_experiment(feature, prompt_version, model_name, is_enabled)
    log_audit("admin", "experiment_saved", f"{feature}|{prompt_version}|{model_name}|{is_enabled}")
    return RedirectResponse("/admin/experiments", status_code=303)


@router.post("/admin/abtest/save")
def admin_save_ab_test(
    request: Request,
    experiment_name: str = Form(...),
    variant_a: str = Form(...),
    variant_b: str = Form(...),
    winner: str = Form(""),
):
    if not is_admin_session(request):
        return RedirectResponse("/admin-login")
    # Validate winner is one of the variants or empty
    winner = (winner or "").strip()
    if winner and winner not in (variant_a, variant_b):
        winner = ""
    upsert_ab_test(experiment_name, variant_a, variant_b, winner)
    log_audit("admin", "ab_test_saved", f"{experiment_name}|winner={winner}")
    return RedirectResponse("/admin/experiments", status_code=303)


@router.post("/admin/experiments/{feature}/delete")
def admin_delete_experiment(feature: str, request: Request):
    if not is_admin_session(request):
        return RedirectResponse("/admin-login")
    delete_experiment(feature)
    log_audit("admin", "experiment_deleted", feature)
    return RedirectResponse("/admin/experiments", status_code=303)


@router.post("/admin/abtest/{experiment_name}/delete")
def admin_delete_ab_test(experiment_name: str, request: Request):
    if not is_admin_session(request):
        return RedirectResponse("/admin-login")
    delete_ab_test(experiment_name)
    log_audit("admin", "ab_test_deleted", experiment_name)
    return RedirectResponse("/admin/experiments", status_code=303)


@router.post("/admin/safety/report")
def admin_report_safety(
    request: Request,
    level: str = Form(...),
    event_type: str = Form(...),
    payload: str = Form(""),
):
    if not is_admin_session(request):
        return RedirectResponse("/admin-login")
    add_safety_event(level, event_type, payload)
    log_audit("admin", "safety_event_added", f"{level}|{event_type}")
    return RedirectResponse("/admin/safety", status_code=303)


@router.get("/admin/export")
def admin_export(request: Request, format: str = "json"):
    if not is_admin_session(request):
        return RedirectResponse("/admin-login")
    data = get_bookings()
    fmt = (format or "json").lower()
    if fmt == "csv":
        content = export_all_csv(data)
        log_audit("admin", "admin_export", "csv")
        return PlainTextResponse(
            content=content,
            media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=admin_export.csv"},
        )
    content = export_all_json(data)
    log_audit("admin", "admin_export", "json")
    return PlainTextResponse(
        content=content,
        media_type="application/json",
        headers={"Content-Disposition": "attachment; filename=admin_export.json"},
    )

@router.post("/admin-delete/{booking_id}")
def delete_booking(booking_id: int, request: Request):

    if not is_admin_session(request):
        return RedirectResponse("/admin-login", status_code=303)

    conn = db.get_conn()
    try:
        cur = conn.cursor()
        db.execute(cur, "DELETE FROM bookings WHERE id=?", (booking_id,))
        conn.commit()
    finally:
        conn.close()
    log_audit("admin", "booking_deleted", f"id={booking_id}")

    return RedirectResponse("/admin/bookings", status_code=303)

@router.get("/admin-logout")
def admin_logout(request: Request):
    request.session.clear()
    log_audit("admin", "admin_logout", "Session closed")
    return RedirectResponse("/admin-login", status_code=303)


import os

import uvicorn

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)



@router.get("/admin/demo", response_class=HTMLResponse)
@router.get("/admin/demo/{subpath:path}", response_class=HTMLResponse)
def admin_demo_redirect(request: Request, subpath: str = ""):
    if not is_admin_session(request):
        return RedirectResponse("/admin-login", status_code=303)
    target = f"/admin/{subpath}" if subpath else "/admin"
    return RedirectResponse(target, status_code=303)
