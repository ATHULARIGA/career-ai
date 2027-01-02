from fastapi import APIRouter, File, Form, Request, UploadFile
from fastapi.responses import HTMLResponse, PlainTextResponse, RedirectResponse

from core import *
from core.config import PUBLIC_BASE_URL
from datetime import date
from services.analytics.acquisition import campaign_funnel

router = APIRouter()


def is_admin_or_demo(request: Request) -> bool:
    return is_admin_session(request)

@router.post("/admin/coding-problem/add")
def admin_add_coding_problem(
    request: Request,
    title: str = Form(...),
    difficulty: str = Form("Easy"),
    tags: str = Form(""),
    description: str = Form(...),
    constraints: str = Form(""),
    examples: str = Form(""),
    sample_tests: str = Form(...),
    hidden_tests: str = Form(""),
    starter_py: str = Form(""),
    starter_js: str = Form(""),
    starter_java: str = Form(""),
    starter_cpp: str = Form(""),
):
    if not is_admin_session(request):
        return RedirectResponse("/admin-login")

    payload = _parse_problem_admin_payload(
        title=title,
        difficulty=difficulty,
        tags=tags,
        description=description,
        constraints=constraints,
        examples=examples,
        sample_tests=sample_tests,
        hidden_tests=hidden_tests,
        starter_py=starter_py,
        starter_js=starter_js,
        starter_java=starter_java,
        starter_cpp=starter_cpp,
    )
    if not payload["sample_tests"]:
        log_audit("admin", "coding_problem_add_failed", "sample_tests_empty")
        return RedirectResponse("/admin/coding", status_code=303)

    problem_id = add_custom_problem(
        title=payload["title"],
        difficulty=payload["difficulty"],
        description=payload["description"],
        tags=payload["tags"],
        constraints=payload["constraints"],
        examples=payload["examples"],
        sample_tests=payload["sample_tests"],
        hidden_tests=payload["hidden_tests"],
        starter_py=payload["starter_py"],
        starter_js=payload["starter_js"],
        starter_java=payload["starter_java"],
        starter_cpp=payload["starter_cpp"],
    )
    log_audit("admin", "coding_problem_added", f"id={problem_id},title={title.strip()}")
    return RedirectResponse("/admin/coding", status_code=303)


@router.post("/admin/coding-problem/{problem_id}/edit")
def admin_edit_coding_problem(
    problem_id: str,
    request: Request,
    title: str = Form(...),
    difficulty: str = Form("Easy"),
    tags: str = Form(""),
    description: str = Form(...),
    constraints: str = Form(""),
    examples: str = Form(""),
    sample_tests: str = Form(...),
    hidden_tests: str = Form(""),
    starter_py: str = Form(""),
    starter_js: str = Form(""),
    starter_java: str = Form(""),
    starter_cpp: str = Form(""),
):
    if not is_admin_session(request):
        return RedirectResponse("/admin-login")
    payload = _parse_problem_admin_payload(
        title=title,
        difficulty=difficulty,
        tags=tags,
        description=description,
        constraints=constraints,
        examples=examples,
        sample_tests=sample_tests,
        hidden_tests=hidden_tests,
        starter_py=starter_py,
        starter_js=starter_js,
        starter_java=starter_java,
        starter_cpp=starter_cpp,
    )
    if not payload["sample_tests"]:
        log_audit("admin", "coding_problem_edit_failed", f"id={problem_id}|sample_tests_empty")
        return RedirectResponse("/admin/coding", status_code=303)
    changed = update_custom_problem(
        problem_id=problem_id,
        title=payload["title"],
        difficulty=payload["difficulty"],
        description=payload["description"],
        tags=payload["tags"],
        constraints=payload["constraints"],
        examples=payload["examples"],
        sample_tests=payload["sample_tests"],
        hidden_tests=payload["hidden_tests"],
        starter_py=payload["starter_py"],
        starter_js=payload["starter_js"],
        starter_java=payload["starter_java"],
        starter_cpp=payload["starter_cpp"],
    )
    log_audit("admin", "coding_problem_edited", f"id={problem_id},changed={changed}")
    return RedirectResponse("/admin/coding", status_code=303)


@router.post("/admin/coding-problem/{problem_id}/delete")
def admin_delete_coding_problem(problem_id: str, request: Request):
    if not is_admin_session(request):
        return RedirectResponse("/admin-login")
    changed = delete_custom_problem(problem_id)
    log_audit("admin", "coding_problem_deleted", f"id={problem_id},changed={changed}")
    return RedirectResponse("/admin/coding", status_code=303)


@router.post("/admin/coding-problem/{problem_id}/approve")
def admin_approve_coding_problem(problem_id: str, request: Request):
    if not is_admin_session(request):
        return RedirectResponse("/admin-login", status_code=303)
    changed = set_custom_problem_status(problem_id, "published")
    log_audit("admin", "coding_problem_approved", f"id={problem_id},changed={changed}")
    return RedirectResponse("/admin/coding?review=approved", status_code=303)


@router.post("/admin/coding-problem/{problem_id}/reject")
def admin_reject_coding_problem(problem_id: str, request: Request):
    if not is_admin_session(request):
        return RedirectResponse("/admin-login", status_code=303)
    changed = set_custom_problem_status(problem_id, "rejected")
    log_audit("admin", "coding_problem_rejected", f"id={problem_id},changed={changed}")
    return RedirectResponse("/admin/coding?review=rejected", status_code=303)


@router.get("/admin/coding/export")
def admin_export_coding_problems(request: Request, format: str = "json"):
    if not is_admin_session(request):
        return RedirectResponse("/admin-login")
    fmt = (format or "json").strip().lower()
    if fmt == "csv":
        content = export_problems_csv()
        return PlainTextResponse(
            content=content,
            media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=coding_problems.csv"},
        )
    content = export_problems_json()
    return PlainTextResponse(
        content=content,
        media_type="application/json",
        headers={"Content-Disposition": "attachment; filename=coding_problems.json"},
    )


@router.post("/admin/coding/import")
async def admin_import_coding_problems(request: Request, file: UploadFile = File(...)):
    import asyncio
    from core.helpers import read_upload_bounded

    if not is_admin_session(request):
        return RedirectResponse("/admin-login", status_code=303)
    try:
        raw_bytes = await read_upload_bounded(file, MAX_UPLOAD_BYTES)
        raw = raw_bytes.decode("utf-8", errors="ignore")
        stats = await asyncio.to_thread(import_problems_from_json, raw)
    except Exception:
        return RedirectResponse("/admin/coding?error=import_failed", status_code=303)
    msg = f"created={stats.get('created', 0)},updated={stats.get('updated', 0)},failed={stats.get('failed', 0)}"
    log_audit("admin", "coding_problem_imported", msg)
    return RedirectResponse(f"/admin/coding?import={msg}", status_code=303)


@router.get("/admin/users", response_class=HTMLResponse)
def admin_users_page(request: Request, q: str = "", role: str = "", msg: str = "", error: str = "", page: int = 1):
    if not is_admin_session(request):
        return RedirectResponse("/admin-login", status_code=303)

    page_size = 25
    page = max(1, int(page or 1))
    total = get_admin_users_count(search=q, role_filter=role)
    total_pages = max(1, (total + page_size - 1) // page_size)
    if page > total_pages:
        page = total_pages
    offset = (page - 1) * page_size
    users_list = get_admin_users_list(search=q, role_filter=role, limit=page_size, offset=offset)
    payload = admin_context_payload(request, minimal=True)

    current_email = (request.session.get("user_email") or "").strip().lower()
    current_user_id = request.session.get("user_id")

    return templates.TemplateResponse(
        request=request,
        name="admin_users.html",
        context={
            **payload,
            "users": users_list,
            "search_query": q,
            "role_filter": role,
            "current_email": current_email,
            "current_user_id": current_user_id,
            "active_admin_page": "users",
            "flash_msg": msg,
            "flash_error": error,
            "page": page,
            "page_size": page_size,
            "total_users": total,
            "total_pages": total_pages,
        },
    )


@router.post("/admin/users/{user_id}/role")
def admin_update_user_role(
    user_id: int,
    request: Request,
    new_role: str = Form(...),
):
    if not is_admin_session(request):
        return RedirectResponse("/admin-login")

    actor = request.session.get("user_email") or request.session.get("admin_user") or "admin"
    current_id = request.session.get("user_id")

    # Safeguard against self-demotion
    if current_id and int(current_id) == int(user_id) and new_role != "admin":
        import urllib.parse
        return RedirectResponse("/admin/users?error=" + urllib.parse.quote("You cannot revoke your own admin access."), status_code=303)

    ok, msg = update_user_role(user_id, new_role, actor)
    import urllib.parse
    param = "msg" if ok else "error"
    return RedirectResponse(f"/admin/users?{param}={urllib.parse.quote(msg)}", status_code=303)


def _report_dates(request, period):
    if not request.scope.get("query_string"):
        return None, None
    start, end = (request.query_params.get(key) for key in ("start", "end"))
    if not start and not end:
        return None, None
    start, end = date.fromisoformat(start or ""), date.fromisoformat(end or "")
    if period != "daily" or not 0 <= (end - start).days < 90:
        raise ValueError
    return start, end


@router.get("/admin/reports", response_class=HTMLResponse)
def admin_reports_page(request: Request, period: str = "daily"):
    if not is_admin_or_demo(request):
        return RedirectResponse("/admin-login")

    period = (period or "daily").lower().strip()
    if period not in ("daily", "monthly", "yearly"):
        period = "daily"

    try:
        start, end = _report_dates(request, period)
    except ValueError:
        return PlainTextResponse("Choose a daily range of 1 to 90 days.", status_code=400)
    report_data = get_periodic_report(period, start, end)
    payload = admin_context_payload(request, minimal=True)

    return templates.TemplateResponse(
        request=request,
        name="admin_reports.html",
        context={
            **payload,
            "report": report_data, "start": start, "end": end,
            "selected_period": period,
            "active_admin_page": "reports",
        },
    )


@router.get("/admin/reports/export")
def admin_reports_export(request: Request, period: str = "daily", format: str = "csv"):
    if not is_admin_session(request):
        return RedirectResponse("/admin-login")

    period = (period or "daily").lower().strip()
    if period not in ("daily", "monthly", "yearly"):
        period = "daily"

    try:
        start, end = _report_dates(request, period)
    except ValueError:
        return PlainTextResponse("Choose a daily range of 1 to 90 days.", status_code=400)
    fmt = (format or "csv").lower().strip()
    actor = request.session.get("user_email") or request.session.get("admin_user") or "admin"
    log_audit(actor, "admin_report_exported", f"period={period},format={fmt}")

    if fmt == "json":
        content = export_periodic_report_json(period, start, end)
        return PlainTextResponse(
            content=content,
            media_type="application/json",
            headers={"Content-Disposition": f"attachment; filename=admin_report_{period}.json"},
        )
    else:
        content = export_periodic_report_csv(period, start, end)
        return PlainTextResponse(
            content=content,
            media_type="text/csv",
            headers={"Content-Disposition": f"attachment; filename=admin_report_{period}.csv"},
        )


@router.get("/admin/traffic", response_class=HTMLResponse)
def admin_traffic_page(
    request: Request,
    q: str = "",
    range: str = "all",
    country: str = "",
    status: str = "",
    type: str = "all",
    method: str = "",
    limit: int = 50,
    page: int = 1,
    refresh: str = "",
    pruned: str = "",
):
    if not is_admin_or_demo(request):
        return RedirectResponse("/admin-login")

    force_refresh = str(refresh or "").strip().lower() in ("1", "true", "yes")
    traffic_data = get_visitor_traffic_analytics(
        search_ip=q,
        limit=limit,
        range_key=range,
        country=country,
        status_group=status,
        traffic_type=type,
        method=method,
        page=page,
        refresh=force_refresh,
    )
    payload = admin_context_payload(request, minimal=True)
    headers = {"Cache-Control": "no-store"} if force_refresh else {}

    return templates.TemplateResponse(
        request=request,
        name="admin_traffic.html",
        context={
            **payload,
            "traffic": traffic_data,
            "search_query": traffic_data["filters"]["q"],
            "filters": traffic_data["filters"],
            "pruned_count": pruned if pruned.isdigit() else "",
            "active_admin_page": "traffic",
        },
        headers=headers,
    )


@router.post("/admin/traffic/prune")
def admin_traffic_prune(request: Request, retention_days: int = Form(30)):
    if not is_admin_session(request):
        return RedirectResponse("/admin-login", status_code=303)
    from services.analytics.admin_analytics import prune_old_visitor_traffic

    days = max(7, min(365, int(retention_days or 30)))
    deleted = prune_old_visitor_traffic(retention_days=days)
    actor = request.session.get("user_email") or request.session.get("admin_user") or "admin"
    log_audit(actor, "visitor_traffic_pruned", f"retention_days={days},deleted={deleted}")
    return RedirectResponse(f"/admin/traffic?pruned={deleted}", status_code=303)


@router.get("/admin/acquisition", response_class=HTMLResponse)
def admin_acquisition_page(request: Request):
    if not is_admin_session(request):
        return RedirectResponse("/admin-login", status_code=303)
    return templates.TemplateResponse(
        request=request,
        name="admin_acquisition.html",
        context={
            **admin_context_payload(request, minimal=True),
            "active_admin_page": "acquisition",
            "campaigns": campaign_funnel(PUBLIC_BASE_URL),
        },
    )


@router.get("/admin/traffic/export")
def admin_traffic_export(
    request: Request,
    format: str = "csv",
    q: str = "",
    range: str = "all",
    country: str = "",
    status: str = "",
    type: str = "all",
    method: str = "",
):
    if not is_admin_session(request):
        return RedirectResponse("/admin-login")

    fmt = (format or "csv").lower().strip()
    actor = request.session.get("user_email") or request.session.get("admin_user") or "admin"
    log_audit(actor, "admin_traffic_exported", f"format={fmt},range={range},country={country},status={status},type={type}")

    if fmt == "json":
        content = export_visitor_traffic_json(
            search_ip=q,
            range_key=range,
            country=country,
            status_group=status,
            traffic_type=type,
            method=method,
        )
        return PlainTextResponse(
            content=content,
            media_type="application/json",
            headers={"Content-Disposition": "attachment; filename=visitor_traffic.json"},
        )
    else:
        content = export_visitor_traffic_csv(
            search_ip=q,
            range_key=range,
            country=country,
            status_group=status,
            traffic_type=type,
            method=method,
        )
        return PlainTextResponse(
            content=content,
            media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=visitor_traffic.csv"},
        )


@router.api_route("/admin-login", methods=["GET", "HEAD"], response_class=HTMLResponse)
def admin_login_page(request: Request):
    if is_admin_session(request):
        return RedirectResponse("/admin", status_code=303)
    log_event("admin_login_page_view", "admin")
    return templates.TemplateResponse(request=request, name="admin_login.html", context={"request": request})


@router.post("/admin-login")
def admin_login(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    website: str = Form(""),
):
    if (website or "").strip():
        return templates.TemplateResponse(
            request=request,
            name="admin_login.html",
            context={"request": request, "error": "Request blocked."},
        )
    blocked, retry = is_rate_limited(request, "admin_login", identity=username, max_attempts=5, window_sec=300, block_sec=900)
    if blocked:
        return templates.TemplateResponse(
            request=request,
            name="admin_login.html",
            context={"request": request, "error": f"Too many attempts. Try again in {retry}s."},
        )

    # 1. Master admin credentials from environment
    import hmac

    admin_username, admin_password, admin_email = get_admin_settings()
    identity = username.strip().lower().encode("utf-8")
    matches_env_user = any(
        hmac.compare_digest(identity, candidate.lower().encode("utf-8"))
        for candidate in (admin_username, admin_email)
        if candidate
    )
    if (
        admin_password
        and matches_env_user
        and hmac.compare_digest(password.encode("utf-8"), admin_password.encode("utf-8"))
    ):
        request.session.clear()
        request.session["admin"] = True
        request.session["admin_source"] = "env"
        request.session["admin_user"] = admin_username or admin_email
        request.session["user_role"] = "admin"
        request.session["user_plan"] = "premium"
        record_auth_success(request, "admin_login", identity=username)
        log_audit("admin", "admin_login_success", "Master admin authenticated.")
        return RedirectResponse("/admin", status_code=303)

    # 2. Database user with role='admin'
    import db.backend as db
    conn = db.get_conn()
    try:
        cur = conn.cursor()
        db.execute(
            cur,
            "SELECT id, full_name, email, password_hash, role, plan FROM users WHERE LOWER(email)=? AND role='admin'",
            (username.strip().lower(),),
        )
        admin_user = cur.fetchone()
    finally:
        conn.close()

    if admin_user and verify_password(admin_user[3], password):
        request.session.clear()
        request.session["admin"] = True
        request.session["admin_source"] = "db"
        request.session["admin_user"] = admin_user[2]
        request.session["user_id"] = int(admin_user[0])
        request.session["user_name"] = admin_user[1]
        request.session["user_email"] = admin_user[2]
        request.session["user_role"] = "admin"
        request.session["user_plan"] = "premium"
        record_auth_success(request, "admin_login", identity=username)
        log_audit("admin", "admin_login_success", f"Admin user {admin_user[2]} authenticated.")
        return RedirectResponse("/admin", status_code=303)

    record_auth_failure(request, "admin_login", identity=username)
    log_audit("admin", "admin_login_failed", f"username={username}")
    return templates.TemplateResponse(
        request=request,
        name="admin_login.html",
        context={"request": request, "error": "Invalid credentials or account does not have admin privileges."},
    )


@router.get("/admin/demo/users", response_class=HTMLResponse)
def admin_demo_users_page(request: Request, q: str = "", role: str = "", msg: str = "", error: str = ""):
    if not is_admin_session(request):
        return RedirectResponse("/admin-login", status_code=303)
    return RedirectResponse("/admin/users", status_code=303)


@router.get("/admin/demo/reports", response_class=HTMLResponse)
def admin_demo_reports_page(request: Request, period: str = "daily"):
    if not is_admin_session(request):
        return RedirectResponse("/admin-login", status_code=303)
    return RedirectResponse("/admin/reports", status_code=303)


@router.get("/admin/demo/traffic", response_class=HTMLResponse)
def admin_demo_traffic_page(request: Request, q: str = ""):
    if not is_admin_session(request):
        return RedirectResponse("/admin-login", status_code=303)
    return RedirectResponse("/admin/traffic", status_code=303)
