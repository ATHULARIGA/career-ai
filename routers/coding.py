from __future__ import annotations

import math
import re
import threading

from fastapi import APIRouter, BackgroundTasks, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse

from core import *
from core.security import require_ai_account
from services.coding.coding_platform import daily_goal_progress, get_problem_timeline, get_user_problem_statuses
from core.helpers import (
    _apply_timed_mode_selection,
    _clear_timed_mode,
    _daily_goal_from_attempts,
    _mark_timed_mode_submitted,
    _timed_mode_state,
)

router = APIRouter()
vanity_router = APIRouter()

_VANITY_HANDLE_RE = re.compile(r"^[a-zA-Z0-9]+(?:-[a-zA-Z0-9]+)*$")
_VANITY_RESERVED_PATHS = {
    "account",
    "admin",
    "book-call",
    "career-map",
    "feedback",
    "forgot-password",
    "health",
    "interview",
    "pricing",
    "privacy",
    "reset-password",
    "resume",
    "roadmap",
    "robots.txt",
    "sitemap.xml",
    "static",
    "terms",
}


_SESSION_COOKIE_JSON_BUDGET = 2600


def _session_json_size(session: dict) -> int:
    try:
        return len(json.dumps(dict(session), separators=(",", ":")).encode("utf-8"))
    except Exception:
        return 0


def _trim_session_for_cookie_budget(
    request: Request,
    preserve_keys: set[str] | None = None,
    budget: int = _SESSION_COOKIE_JSON_BUDGET,
) -> None:
    """Keep signed session cookies safely under the 4KB browser limit."""
    keep = preserve_keys or set()
    if _session_json_size(request.session) <= budget:
        return
    # 1) Drop oldest custom_input_* and code_* drafts first.
    for prefix in ("custom_input_", "code_"):
        keys = [k for k in list(request.session.keys()) if k.startswith(prefix) and k not in keep]
        for k in keys:
            request.session.pop(k, None)
            if _session_json_size(request.session) <= budget:
                return
    # 2) Drop oldest run attempts from coding_attempts.
    attempts = [a for a in list(request.session.get("coding_attempts") or []) if isinstance(a, dict)]
    for idx in range(len(attempts) - 1, -1, -1):
        if attempts[idx].get("mode") == "run":
            attempts.pop(idx)
            request.session["coding_attempts"] = attempts
            if _session_json_size(request.session) <= budget:
                return
    # 3) Trim preserved draft keys if still over budget.
    for k in list(keep):
        if k in request.session:
            request.session.pop(k, None)
            if _session_json_size(request.session) <= budget:
                return
    # 4) Last resort: drop oldest coding_attempts entries.
    while attempts and _session_json_size(request.session) > budget:
        attempts.pop()
        request.session["coding_attempts"] = attempts


def _submit_login_url(problem_id: str) -> str:
    from urllib.parse import quote

    return f"/login?next={quote(f'/coding?problem={problem_id}', safe='')}"


def _is_logged_in_for_submit(request: Request) -> bool:
    return bool((request.session.get("user_email") or "").strip())


def _append_session_attempt(
    request: Request,
    entry: dict,
    max_total: int = 12,
    max_runs: int = 3,
) -> list:
    """Prepend a compact session attempt while keeping run entries from evicting submits."""
    compact_entry = {k: v for k, v in entry.items() if k != "title"}
    raw_existing = request.session.get("coding_attempts", [])
    existing = [a for a in (raw_existing if isinstance(raw_existing, list) else []) if isinstance(a, dict)]
    attempts = [compact_entry, *[{k: v for k, v in a.items() if k != "title"} for a in existing]]
    kept: list = []
    run_count = 0
    for att in attempts:
        if att.get("mode") == "run":
            if run_count >= max_runs:
                continue
            run_count += 1
        kept.append(att)
    if len(kept) > max_total:
        over = len(kept) - max_total
        for idx in range(len(kept) - 1, -1, -1):
            if over <= 0:
                break
            if kept[idx].get("mode") == "run":
                kept.pop(idx)
                over -= 1
        kept = kept[:max_total]
    request.session["coding_attempts"] = kept
    if compact_entry.get("mode") == "submit":
        from core.helpers import invalidate_user_insights_cache

        invalidate_user_insights_cache(request.session.get("user_email", ""))
    pid = str(compact_entry.get("problem_id") or "")
    lang = str(compact_entry.get("language") or "")
    preserve: set[str] = set()
    if pid and lang:
        preserve.add(f"code_{pid}_{lang}")
    if pid:
        preserve.add(f"custom_input_{pid}")
    _trim_session_for_cookie_budget(request, preserve_keys=preserve)
    return list(request.session.get("coding_attempts", []))


def _timeline_for_response(user_email: str, problem_id: str, session_attempts: list) -> list:
    if user_email:
        return get_problem_timeline(user_email, problem_id, limit=20)
    return [a for a in (session_attempts or []) if a.get("problem_id") == problem_id][:20]


def _streak_days_for_response(user_email: str, session_attempts: list) -> int:
    if user_email and CODING_DEEP_INSIGHTS:
        try:
            return int((daily_goal_progress(user_email) or {}).get("streak_days") or 0)
        except Exception:
            pass
    return int((_daily_goal_from_attempts(session_attempts or []) or {}).get("streak_days") or 0)


def _store_session_coding_draft(
    request: Request,
    problem_id: str,
    language: str,
    code: str,
    custom_input: str = "",
    prefix: str = "code",
) -> None:
    """Persist short drafts in session without exceeding 4KB browser cookie limits."""
    keep_keys: set[str] = set()
    code_key = f"{prefix}_{problem_id}_{language}"
    if len(code or "") <= 1200:
        request.session[code_key] = code or ""
        keep_keys.add(code_key)
    else:
        request.session.pop(code_key, None)
    if prefix == "code":
        input_key = f"custom_input_{problem_id}"
        if len(custom_input or "") <= 300:
            request.session[input_key] = custom_input or ""
            keep_keys.add(input_key)
        else:
            request.session.pop(input_key, None)
    _trim_session_for_cookie_budget(request, preserve_keys=keep_keys)


@router.get("/coding/run", response_class=RedirectResponse)
def coding_run_get():
    return RedirectResponse("/coding", status_code=303)


@router.post("/coding/run", response_class=HTMLResponse)
def coding_run(
    request: Request,
    problem_id: str = Form(...),
    code: str = Form(...),
    language: str = Form("python"),
    custom_input: str = Form(""),
    explanation: str = Form(""),
    timed_mode: str = Form(""),
):
    selected = get_problem(problem_id)
    if not _is_logged_in_for_submit(request):
        request.session["coding_after_login"] = f"/coding?problem={selected['id']}"
        return RedirectResponse(_submit_login_url(selected["id"]), status_code=303)
    if language not in SUPPORTED_LANGUAGES:
        language = "python"
    code = code or ""
    custom_input = custom_input or ""
    if len(code) > CODING_MAX_CODE_CHARS:
        return templates.TemplateResponse(
            request=request,
            name="coding.html",
            context=coding_context_payload(
                request,
                selected["id"],
                language=language,
                code=code[:CODING_MAX_CODE_CHARS],
                premium_notice=f"Code too large. Max {CODING_MAX_CODE_CHARS} characters.",
            ),
        )
    if len(custom_input) > CODING_MAX_CUSTOM_INPUT_CHARS:
        custom_input = custom_input[:CODING_MAX_CUSTOM_INPUT_CHARS]
    timed_state = _apply_timed_mode_selection(request, selected["id"], timed_mode)
    request.session[f"lang_{selected['id']}"] = language
    _store_session_coding_draft(request, selected["id"], language, code, custom_input=custom_input)
    result = evaluate_submission(selected, code, language=language, mode="run", custom_input=custom_input)
    _append_session_attempt(
        request,
        {
            "problem_id": selected["id"],
            "title": selected["title"],
            "language": language,
            "status": result["status"],
            "score": f"{result['passed']}/{result['total']}",
            "runtime_ms": result["runtime_ms"],
            "mode": "run",
            "timestamp": int(time.time()),
        },
    )
    save_submission(
        problem_id=selected["id"],
        language=language,
        mode="run",
        status=result["status"],
        passed=result["passed"],
        total=result["total"],
        runtime_ms=result["runtime_ms"],
        user_email=request.session.get("user_email", ""),
        explanation=explanation,
    )
    save_attempt_timeline(
        problem_id=selected["id"],
        language=language,
        mode="run",
        status=result["status"],
        passed=result["passed"],
        total=result["total"],
        runtime_ms=result["runtime_ms"],
        code=code,
        user_email=request.session.get("user_email", ""),
        explanation=explanation,
        result=result,
    )
    log_event(
        "coding_run",
        "coding_platform",
        role=selected["title"],
        metadata={"status": result["status"], "score": f"{result['passed']}/{result['total']}", "language": language},
    )
    return templates.TemplateResponse(
        request=request,
        name="coding.html",
        context=coding_context_payload(
            request,
            selected["id"],
            language=language,
            code=code,
            result=result,
            last_custom_input=custom_input,
            explanation=explanation,
            timed_mode=timed_mode,
            timed_state=timed_state,
            followups=coding_followup_questions(selected, code, language=language),
            editorial=editorial_bundle(selected, result, code, language=language),
        ),
    )


def _coding_page(request: Request, problem_id: str, **kwargs) -> HTMLResponse:
    return templates.TemplateResponse(
        request=request,
        name="coding.html",
        context=coding_context_payload(request, problem_id, **kwargs),
    )


def _coding_result_response(
    request: Request,
    selected: dict,
    language: str,
    code: str,
    result: dict,
    explanation: str,
    timed_mode: str,
    timed_state: dict,
) -> HTMLResponse:
    return _coding_page(
        request,
        selected["id"],
        language=language,
        code=code,
        result=result,
        explanation=explanation,
        timed_mode=timed_mode,
        timed_state=timed_state,
        followups=coding_followup_questions(selected, code, language=language),
        code_review=review_code_heuristic(selected, code, result, language=language),
        editorial=editorial_bundle(selected, result, code, language=language),
    )


def _record_coding_submission(
    request: Request,
    selected: dict,
    language: str,
    code: str,
    explanation: str,
    idem_key: str,
    result: dict,
) -> None:
    user_email = request.session.get("user_email", "")
    _append_session_attempt(
        request,
        {
            "problem_id": selected["id"],
            "title": selected["title"],
            "language": language,
            "status": result["status"],
            "score": f"{result['passed']}/{result['total']}",
            "runtime_ms": result["runtime_ms"],
            "mode": "submit",
            "timestamp": int(time.time()),
        },
    )
    save_submission(
        problem_id=selected["id"],
        language=language,
        mode="submit",
        status=result["status"],
        passed=result["passed"],
        total=result["total"],
        runtime_ms=result["runtime_ms"],
        user_email=user_email,
        explanation=explanation,
        session_idem=idem_key,
    )
    save_attempt_timeline(
        problem_id=selected["id"],
        language=language,
        mode="submit",
        status=result["status"],
        passed=result["passed"],
        total=result["total"],
        runtime_ms=result["runtime_ms"],
        code=code,
        user_email=user_email,
        explanation=explanation,
        result=result,
    )
    store_idempotent_response(
        idem_key=idem_key,
        user_email=user_email,
        problem_id=selected["id"],
        language=language,
        mode="submit",
        response=result,
    )


@router.post("/coding/submit", response_class=HTMLResponse)
def coding_submit(
    request: Request,
    background_tasks: BackgroundTasks,
    problem_id: str = Form(...),
    code: str = Form(...),
    language: str = Form("python"),
    explanation: str = Form(""),
    timed_mode: str = Form(""),
    idem_key: str = Form(""),
):
    selected = get_problem(problem_id)
    if not _is_logged_in_for_submit(request):
        return RedirectResponse(_submit_login_url(selected["id"]), status_code=303)
    if language not in SUPPORTED_LANGUAGES:
        language = "python"
    code = code or ""
    if len(code) > CODING_MAX_CODE_CHARS:
        return _coding_page(
            request,
            selected["id"],
            language=language,
            code=code[:CODING_MAX_CODE_CHARS],
            premium_notice=f"Code too large. Max {CODING_MAX_CODE_CHARS} characters.",
        )

    timed_state = _apply_timed_mode_selection(request, selected["id"], timed_mode)
    if timed_state.get("enabled") and timed_state.get("expired"):
        return _coding_page(
            request,
            selected["id"],
            language=language,
            code=code,
            explanation=explanation,
            timed_mode=timed_mode,
            timed_state=timed_state,
            premium_notice="Timed interview mode expired. Start a new timed session to submit.",
        )
    if timed_state.get("enabled") and timed_state.get("submitted"):
        return _coding_page(
            request,
            selected["id"],
            language=language,
            code=code,
            explanation=explanation,
            timed_mode=timed_mode,
            timed_state=timed_state,
            premium_notice="Timed interview mode allows only one submit attempt.",
        )

    if cached := fetch_idempotent_response(
        idem_key,
        user_email=request.session.get("user_email", ""),
        problem_id=selected["id"],
        language=language,
    ):
        return _coding_result_response(request, selected, language, code, cached, explanation, timed_mode, timed_state)

    request.session[f"lang_{selected['id']}"] = language
    _store_session_coding_draft(request, selected["id"], language, code)

    if CODING_ASYNC_JUDGE:
        job_id = enqueue_judge_job(
            user_email=request.session.get("user_email", ""),
            problem_id=selected["id"],
            language=language,
            mode="submit",
            code_text=code,
            custom_input="",
            explanation=explanation,
            idem_key=idem_key,
            timed_mode=timed_mode,
        )
        my_jobs = [j for j in list(request.session.get("my_judge_jobs") or []) if j != job_id]
        request.session["my_judge_jobs"] = ([job_id] + my_jobs)[:20]
        background_tasks.add_task(process_judge_job, job_id)
        if timed_state.get("enabled"):
            _mark_timed_mode_submitted(request, selected["id"], job_id=job_id)
            timed_state = _timed_mode_state(request, selected["id"])
        log_event("coding_submit_queued", "coding_platform", role=selected["title"], metadata={"job_id": job_id, "language": language})
        return _coding_page(
            request,
            selected["id"],
            language=language,
            code=code,
            explanation=explanation,
            timed_mode=timed_mode,
            timed_state=timed_state,
            judge_job={"job_id": job_id, "status": "queued", "problem_id": selected["id"], "language": language},
        )

    result = evaluate_submission(selected, code, language=language, mode="submit")
    _record_coding_submission(request, selected, language, code, explanation, idem_key, result)
    if timed_state.get("enabled"):
        _mark_timed_mode_submitted(request, selected["id"])
        timed_state = _timed_mode_state(request, selected["id"])
    log_event(
        "coding_submit",
        "coding_platform",
        role=selected["title"],
        metadata={"status": result["status"], "score": f"{result['passed']}/{result['total']}", "language": language},
    )
    return _coding_result_response(request, selected, language, code, result, explanation, timed_mode, timed_state)


def _is_valid_same_origin(request: Request) -> bool:
    from urllib.parse import urlparse

    expected_host = (request.headers.get("host") or request.url.netloc or "").strip().lower()
    if not expected_host:
        return True
    origin = (request.headers.get("origin") or "").strip()
    if origin:
        parsed = urlparse(origin)
        return bool(parsed.netloc) and parsed.netloc.lower() == expected_host
    referer = (request.headers.get("referer") or "").strip()
    if referer:
        parsed = urlparse(referer)
        return bool(parsed.netloc) and parsed.netloc.lower() == expected_host
    return True


def _check_coding_rate_limit(request: Request, scope: str, max_attempts: int, window_sec: int = 60, block_sec: int = 120):
    identity = (request.session.get("user_email") or "anon").strip().lower()
    blocked, retry = is_rate_limited(request, scope, identity=identity, max_attempts=max_attempts, window_sec=window_sec, block_sec=block_sec)
    if blocked:
        return JSONResponse(
            {"ok": False, "error": f"Too many requests. Please wait {retry}s and try again."},
            status_code=429,
            headers={"Retry-After": str(max(1, int(retry or 1)))},
        )
    record_auth_failure(request, scope, identity=identity, window_sec=window_sec)
    return None


@router.get("/coding/api/problem/{problem_id}", response_class=JSONResponse)
def coding_api_problem(request: Request, problem_id: str, language: str = ""):
    try:
        problems = get_all_problems()
    except Exception:
        problems = list(DEFAULT_PROBLEMS)
    selected = next((p for p in problems if p.get("id") == problem_id), None)
    if not selected:
        raise HTTPException(status_code=404, detail="Problem not found")
    cur_idx = next((i for i, p in enumerate(problems) if p.get("id") == selected["id"]), 0)
    prev_id = problems[(cur_idx - 1) % len(problems)]["id"] if problems else selected["id"]
    next_id = problems[(cur_idx + 1) % len(problems)]["id"] if problems else selected["id"]

    lang = (language or request.session.get(f"lang_{selected['id']}") or "python").strip().lower()
    if lang not in SUPPORTED_LANGUAGES:
        lang = "python"
    timed_state = _timed_mode_state(request, selected["id"])
    last_custom_input = request.session.get(f"custom_input_{selected['id']}", "")
    user_email = (request.session.get("user_email") or "").strip().lower()
    attempts = request.session.get("coding_attempts", [])

    desc_html = templates.env.get_template("coding/_desc_pane.html").render(
        problem=selected,
        timed_state=timed_state,
    )
    testcase_html = templates.env.get_template("coding/_testcase_pane.html").render(
        problem=selected,
        last_custom_input=last_custom_input,
    )
    return JSONResponse({
        "ok": True,
        "id": selected["id"],
        "title": selected["title"],
        "difficulty": selected["difficulty"],
        "prev_id": prev_id,
        "next_id": next_id,
        "language": lang,
        "starters": selected.get("starter_codes") or {},
        "sample_tests": list(selected.get("sample_tests") or []),
        "desc_html": desc_html,
        "testcase_html": testcase_html,
        "custom_input": last_custom_input,
        "timed_enabled": bool(timed_state.get("enabled")),
        "timeline": _timeline_for_response(user_email, selected["id"], attempts),
    })


@router.post("/coding/api/run", response_class=JSONResponse)
def coding_api_run(
    request: Request,
    problem_id: str = Form(...),
    code: str = Form(""),
    language: str = Form("python"),
    custom_input: str = Form(""),
    explanation: str = Form(""),
    timed_mode: str = Form(""),
):
    if not _is_valid_same_origin(request):
        return JSONResponse({"ok": False, "error": "Cross-origin request denied."}, status_code=403)
    selected = get_problem(problem_id)
    if not _is_logged_in_for_submit(request):
        request.session["coding_after_login"] = f"/coding?problem={selected['id']}"
        return JSONResponse(
            {
                "ok": False,
                "error": "You need to log in / sign up to run or submit.",
                "login_required": True,
                "login_url": _submit_login_url(selected["id"]),
            },
            status_code=401,
        )
    if limited := _check_coding_rate_limit(request, "coding_api_run", max_attempts=30, window_sec=60, block_sec=120):
        return limited
    if language not in SUPPORTED_LANGUAGES:
        language = "python"
    code = (code or "")[:CODING_MAX_CODE_CHARS]
    custom_input = (custom_input or "")[:CODING_MAX_CUSTOM_INPUT_CHARS]
    timed_state = _apply_timed_mode_selection(request, selected["id"], timed_mode)
    request.session[f"lang_{selected['id']}"] = language
    _store_session_coding_draft(request, selected["id"], language, code, custom_input=custom_input)
    result = evaluate_submission(selected, code, language=language, mode="run", custom_input=custom_input)
    attempts = _append_session_attempt(
        request,
        {
            "problem_id": selected["id"],
            "title": selected["title"],
            "language": language,
            "status": result["status"],
            "score": f"{result['passed']}/{result['total']}",
            "runtime_ms": result["runtime_ms"],
            "mode": "run",
            "timestamp": int(time.time()),
        },
    )
    save_submission(
        problem_id=selected["id"],
        language=language,
        mode="run",
        status=result["status"],
        passed=result["passed"],
        total=result["total"],
        runtime_ms=result["runtime_ms"],
        user_email=request.session.get("user_email", ""),
        explanation=explanation,
    )
    save_attempt_timeline(
        problem_id=selected["id"],
        language=language,
        mode="run",
        status=result["status"],
        passed=result["passed"],
        total=result["total"],
        runtime_ms=result["runtime_ms"],
        code=code,
        user_email=request.session.get("user_email", ""),
        explanation=explanation,
        result=result,
    )
    user_email = request.session.get("user_email", "")
    statuses = get_user_problem_statuses(user_email=user_email, session_attempts=attempts)
    solved_count = sum(1 for v in statuses.values() if v == "solved")
    return JSONResponse({
        "ok": True,
        "result": result,
        "editorial": editorial_bundle(selected, result, code, language=language),
        "followups": coding_followup_questions(selected, code, language=language),
        "timed_state": timed_state,
        "solved_count": solved_count,
        "streak_days": _streak_days_for_response(user_email, attempts),
        "timeline": _timeline_for_response(user_email, selected["id"], attempts),
    })


def _browser_ticket_serializer():
    from itsdangerous import URLSafeTimedSerializer

    return URLSafeTimedSerializer(session_secret, salt="resumate-browser-submit-v1")


_USED_BROWSER_TICKETS: dict[str, int] = {}


def _make_browser_submit_ticket(request: Request, problem_id: str, language: str) -> str:
    import secrets

    return _browser_ticket_serializer().dumps({
        "p": problem_id,
        "l": language,
        "u": (request.session.get("user_email") or "").strip().lower(),
        "j": secrets.token_hex(8),
    })


_USED_BROWSER_TICKETS_LOCK = threading.Lock()


def _verify_browser_submit_ticket(request: Request, token: str, problem_id: str, language: str) -> bool:
    from itsdangerous import BadSignature, SignatureExpired

    if not token:
        return False
    now_ts = int(time.time())
    try:
        data = _browser_ticket_serializer().loads(token, max_age=300)
    except (BadSignature, SignatureExpired):
        return False
    if (
        not isinstance(data, dict)
        or data.get("p") != problem_id
        or data.get("l") != language
        or data.get("u") != (request.session.get("user_email") or "").strip().lower()
    ):
        return False
    jti = str(data.get("j") or "")
    if not jti:
        return False
    with _USED_BROWSER_TICKETS_LOCK:
        for k, exp in list(_USED_BROWSER_TICKETS.items()):
            if exp < now_ts:
                _USED_BROWSER_TICKETS.pop(k, None)
        if jti in _USED_BROWSER_TICKETS:
            return False
        _USED_BROWSER_TICKETS[jti] = now_ts + 310
    return True


@router.post("/coding/api/submit", response_class=JSONResponse)
def coding_api_submit(
    request: Request,
    background_tasks: BackgroundTasks,
    problem_id: str = Form(...),
    code: str = Form(""),
    language: str = Form("python"),
    explanation: str = Form(""),
    timed_mode: str = Form(""),
    idem_key: str = Form(""),
):
    if not _is_valid_same_origin(request):
        return JSONResponse({"ok": False, "error": "Cross-origin request denied."}, status_code=403)
    selected = get_problem(problem_id)
    if not _is_logged_in_for_submit(request):
        return JSONResponse(
            {
                "ok": False,
                "error": "Please log in to submit your solution.",
                "login_required": True,
                "login_url": _submit_login_url(selected["id"]),
            },
            status_code=401,
        )
    if limited := _check_coding_rate_limit(request, "coding_api_submit", max_attempts=15, window_sec=60, block_sec=120):
        return limited
    if language not in SUPPORTED_LANGUAGES:
        language = "python"
    code = (code or "")[:CODING_MAX_CODE_CHARS]
    timed_state = _apply_timed_mode_selection(request, selected["id"], timed_mode)
    if timed_state.get("enabled") and timed_state.get("expired"):
        return JSONResponse({"ok": False, "error": "Timed interview mode expired. Start a new timed session to submit.", "timed_state": timed_state}, status_code=400)
    if timed_state.get("enabled") and timed_state.get("submitted"):
        return JSONResponse({"ok": False, "error": "Timed interview mode allows only one submit attempt.", "timed_state": timed_state}, status_code=400)

    if cached := fetch_idempotent_response(
        idem_key,
        user_email=request.session.get("user_email", ""),
        problem_id=selected["id"],
        language=language,
    ):
        user_email = request.session.get("user_email", "")
        attempts = request.session.get("coding_attempts", [])
        statuses = get_user_problem_statuses(user_email=user_email, session_attempts=attempts)
        return JSONResponse({
            "ok": True,
            "result": cached,
            "editorial": editorial_bundle(selected, cached, code, language=language),
            "followups": coding_followup_questions(selected, code, language=language),
            "timed_state": timed_state,
            "solved_count": sum(1 for v in statuses.values() if v == "solved"),
            "streak_days": _streak_days_for_response(user_email, attempts),
            "timeline": _timeline_for_response(user_email, selected["id"], attempts),
        })

    request.session[f"lang_{selected['id']}"] = language
    _store_session_coding_draft(request, selected["id"], language, code)

    if CODING_ASYNC_JUDGE:
        job_id = enqueue_judge_job(
            user_email=request.session.get("user_email", ""),
            problem_id=selected["id"],
            language=language,
            mode="submit",
            code_text=code,
            custom_input="",
            explanation=explanation,
            idem_key=idem_key,
            timed_mode=timed_mode,
        )
        my_jobs = [j for j in list(request.session.get("my_judge_jobs") or []) if j != job_id]
        request.session["my_judge_jobs"] = ([job_id] + my_jobs)[:20]
        background_tasks.add_task(process_judge_job, job_id)
        if timed_state.get("enabled"):
            _mark_timed_mode_submitted(request, selected["id"], job_id=job_id)
            timed_state = _timed_mode_state(request, selected["id"])
        return JSONResponse({
            "ok": True,
            "judge_job": {"job_id": job_id, "status": "queued", "problem_id": selected["id"], "language": language},
            "timed_state": timed_state,
        })

    result = evaluate_submission(selected, code, language=language, mode="submit")
    browser_fallback_enabled = os.getenv("CODING_BROWSER_SUBMIT_FALLBACK", "1") != "0"
    if (
        browser_fallback_enabled
        and result.get("failure_reason") == "service_unavailable"
        and language in ("python", "javascript")
    ):
        all_tests = list(selected.get("sample_tests", [])) + list(selected.get("hidden_tests", []))
        if all_tests:
            return JSONResponse({
                "ok": True,
                "result": result,
                "browser_fallback": {
                    "problem_id": selected["id"],
                    "language": language,
                    "inputs": [str(tc.get("input", "")) for tc in all_tests],
                    "ticket": _make_browser_submit_ticket(request, selected["id"], language),
                },
                "timed_state": timed_state,
            })

    _record_coding_submission(request, selected, language, code, explanation, idem_key, result)
    if timed_state.get("enabled"):
        _mark_timed_mode_submitted(request, selected["id"])
        timed_state = _timed_mode_state(request, selected["id"])
    user_email = request.session.get("user_email", "")
    attempts = request.session.get("coding_attempts", [])
    statuses = get_user_problem_statuses(user_email=user_email, session_attempts=attempts)
    solved_count = sum(1 for v in statuses.values() if v == "solved")
    return JSONResponse({
        "ok": True,
        "result": result,
        "editorial": editorial_bundle(selected, result, code, language=language),
        "followups": coding_followup_questions(selected, code, language=language),
        "timed_state": timed_state,
        "solved_count": solved_count,
        "streak_days": _streak_days_for_response(user_email, attempts),
        "timeline": _timeline_for_response(user_email, selected["id"], attempts),
    })


@router.post("/coding/api/submit-browser-verify", response_class=JSONResponse)
def coding_api_submit_browser_verify(
    request: Request,
    problem_id: str = Form(...),
    code: str = Form(""),
    language: str = Form("python"),
    outputs_json: str = Form("[]"),
    errors_json: str = Form("[]"),
    runtimes_json: str = Form("[]"),
    ticket: str = Form(""),
    explanation: str = Form(""),
    timed_mode: str = Form(""),
    idem_key: str = Form(""),
):
    from services.coding.coding_platform import (
        build_failure_debug,
        classify_failure_reason,
        estimate_complexity,
        first_diff_index,
        normalize_runtime_error,
    )

    if not _is_valid_same_origin(request):
        return JSONResponse({"ok": False, "error": "Cross-origin request denied."}, status_code=403)
    if os.getenv("CODING_BROWSER_SUBMIT_FALLBACK", "1") == "0":
        return JSONResponse({"ok": False, "error": "Browser submit fallback is disabled."}, status_code=403)

    selected = get_problem(problem_id)
    if not _is_logged_in_for_submit(request):
        return JSONResponse(
            {
                "ok": False,
                "error": "Please log in to submit your solution.",
                "login_required": True,
                "login_url": _submit_login_url(selected["id"]),
            },
            status_code=401,
        )
    if limited := _check_coding_rate_limit(request, "coding_api_submit_verify", max_attempts=15, window_sec=60, block_sec=120):
        return limited
    if language not in ("python", "javascript"):
        return JSONResponse({"ok": False, "error": "Unsupported language for browser fallback."}, status_code=400)

    if not _verify_browser_submit_ticket(request, (ticket or "").strip(), selected["id"], language):
        return JSONResponse({"ok": False, "error": "Browser verification ticket expired or missing. Please click Submit again."}, status_code=400)

    timed_state = _apply_timed_mode_selection(request, selected["id"], timed_mode)
    if timed_state.get("enabled") and timed_state.get("expired"):
        return JSONResponse({"ok": False, "error": "Timed interview mode expired.", "timed_state": timed_state}, status_code=400)
    if timed_state.get("enabled") and timed_state.get("submitted"):
        return JSONResponse({"ok": False, "error": "Timed interview mode allows only one submit attempt.", "timed_state": timed_state}, status_code=400)

    try:
        raw_outputs = json.loads(outputs_json or "[]")
        raw_errors = json.loads(errors_json or "[]")
        raw_runtimes = json.loads(runtimes_json or "[]")
    except (ValueError, TypeError):
        return JSONResponse({"ok": False, "error": "Invalid verification payload."}, status_code=400)

    if not isinstance(raw_outputs, list) or not isinstance(raw_errors, list) or not isinstance(raw_runtimes, list):
        return JSONResponse({"ok": False, "error": "Invalid verification payload."}, status_code=400)

    code = (code or "")[:CODING_MAX_CODE_CHARS]
    sample_tests = list(selected.get("sample_tests", []))
    hidden_tests = list(selected.get("hidden_tests", []))
    all_tests = sample_tests + hidden_tests
    sample_count = len(sample_tests)

    case_results = []
    passed = 0
    total_time = 0.0
    for i, tc in enumerate(all_tests, start=1):
        idx = i - 1
        raw_err = raw_errors[idx] if idx < len(raw_errors) else ""
        err_raw = "" if raw_err is None else str(raw_err).strip()
        raw_out = raw_outputs[idx] if idx < len(raw_outputs) else ""
        out_raw = "" if raw_out is None else str(raw_out).strip()
        try:
            raw_rt = float(raw_runtimes[idx] if idx < len(raw_runtimes) else 0.0)
            elapsed = max(0.0, min(30000.0, raw_rt)) if math.isfinite(raw_rt) else 0.0
        except (ValueError, TypeError):
            elapsed = 0.0
        total_time += elapsed
        ok = not bool(err_raw)
        expected = str(tc.get("expected", "")).strip()
        actual = out_raw if ok else normalize_runtime_error(err_raw)
        is_pass = ok and out_raw == expected
        hidden = i > sample_count
        if is_pass:
            passed += 1
        shown_actual = "Hidden output" if (hidden and ok) else actual
        case_results.append({
            "index": i,
            "input": str(tc.get("input", "")) if not hidden else "Hidden test case",
            "expected": expected if not hidden else "Hidden expected output",
            "actual": shown_actual,
            "diff_index": -1 if hidden else first_diff_index(expected, shown_actual),
            "passed": is_pass,
            "time_ms": round(elapsed, 1),
            "hidden": hidden,
        })

    result: Dict[str, Any] = {
        "mode": "submit",
        "language": language,
        "passed": passed,
        "total": len(all_tests),
        "status": "Accepted" if passed == len(all_tests) else "Wrong Answer",
        "runtime_ms": round(total_time, 1),
        "sandbox_source": "browser",
        "cases": case_results,
    }
    failure_reason = classify_failure_reason(result)
    if passed < len(all_tests):
        if failure_reason == "service_unavailable":
            result["status"] = "Service Unavailable"
        elif failure_reason in ("timeout", "time_limit"):
            result["status"] = "Time Limit Exceeded"
        elif failure_reason in ("runtime_error", "syntax_error"):
            result["status"] = "Runtime Error"
    result["failure_reason"] = failure_reason
    result["complexity"] = estimate_complexity(code, language, selected.get("constraints", []))
    result["failure_debug"] = build_failure_debug(result)

    _record_coding_submission(request, selected, language, code, explanation, idem_key, result)
    if timed_state.get("enabled"):
        _mark_timed_mode_submitted(request, selected["id"])
        timed_state = _timed_mode_state(request, selected["id"])
    user_email = request.session.get("user_email", "")
    attempts = request.session.get("coding_attempts", [])
    statuses = get_user_problem_statuses(user_email=user_email, session_attempts=attempts)
    solved_count = sum(1 for v in statuses.values() if v == "solved")
    return JSONResponse({
        "ok": True,
        "result": result,
        "editorial": editorial_bundle(selected, result, code, language=language),
        "followups": coding_followup_questions(selected, code, language=language),
        "timed_state": timed_state,
        "solved_count": solved_count,
        "streak_days": _streak_days_for_response(user_email, attempts),
        "timeline": _timeline_for_response(user_email, selected["id"], attempts),
    })


@router.post("/coding/api/ai-review", response_class=JSONResponse, dependencies=[Depends(require_ai_account)])
def coding_api_ai_review(
    request: Request,
    problem_id: str = Form(...),
    code: str = Form(""),
    language: str = Form("python"),
):
    from services.coding.coding_platform import ai_code_review

    blocked, retry = is_rate_limited(request, "coding_ai_review", identity=(request.session.get("user_email") or "anon"), max_attempts=30, window_sec=60, block_sec=180)
    if blocked:
        return JSONResponse({"ok": False, "error": f"Rate limit exceeded. Try again in {retry}s."}, status_code=429)
    record_auth_failure(request, "coding_ai_review", identity=(request.session.get("user_email") or "anon"), window_sec=60)

    selected = get_problem(problem_id)
    if language not in SUPPORTED_LANGUAGES:
        language = "python"
    review = ai_code_review(selected, (code or "")[:CODING_MAX_CODE_CHARS], language=language)
    return JSONResponse({"ok": True, "review": review})


@router.get("/coding/judge-status/{job_id}")
def coding_judge_status(request: Request, job_id: str):
    user_email = request.session.get("user_email", "")
    allowed_jobs = list(request.session.get("my_judge_jobs") or []) if not user_email else None
    job = get_judge_job(job_id, user_email, allowed_job_ids=allowed_jobs)
    if not job:
        return JSONResponse({"ok": False, "status": "not_found"}, status_code=404)
    status = str(job.get("status") or "queued")
    payload: Dict[str, Any] = {"ok": True, "status": status, "job_id": job_id}
    if status == "completed":
        pid = str(job.get("problem_id") or "")
        lang = str(job.get("language") or "python")
        result = job.get("result") or {}
        attempts = request.session.get("coding_attempts", [])
        # The background judge cannot update a guest's session. Reflect its
        # result once, even if the browser polls the same completed job again.
        if not user_email and job.get("mode") == "submit" and result.get("status") and not any(
            attempt.get("job_id") == job_id for attempt in attempts
        ):
            attempts = _append_session_attempt(
                request,
                {
                    "job_id": job_id,
                    "problem_id": pid,
                    "language": lang,
                    "mode": "submit",
                    "status": result["status"],
                    "score": f"{result.get('passed', 0)}/{result.get('total', 0)}",
                    "runtime_ms": result.get("runtime_ms", 0),
                    "timestamp": job["created_ts"],
                },
            )
        statuses = get_user_problem_statuses(user_email=user_email, session_attempts=attempts)
        payload["redirect_url"] = f"/coding?problem={pid}&language={lang}&job_id={job_id}"
        payload["result"] = result
        payload["solved_count"] = sum(1 for v in statuses.values() if v == "solved")
        payload["streak_days"] = _streak_days_for_response(user_email, attempts)
        payload["timeline"] = _timeline_for_response(user_email, pid, attempts)
        if (
            os.getenv("CODING_BROWSER_SUBMIT_FALLBACK", "1") != "0"
            and job.get("mode") == "submit"
            and result.get("failure_reason") == "service_unavailable"
            and lang in ("python", "javascript")
        ):
            sel = get_problem(pid)
            all_tests = list(sel.get("sample_tests", [])) + list(sel.get("hidden_tests", []))
            if all_tests:
                payload["browser_fallback"] = {
                    "problem_id": sel["id"],
                    "language": lang,
                    "inputs": [str(tc.get("input", "")) for tc in all_tests],
                    "ticket": _make_browser_submit_ticket(request, sel["id"], lang),
                }
    elif status == "failed":
        payload["error"] = str(job.get("error_text") or "Judge failed.")
    return JSONResponse(payload)


@router.post("/coding/timed/set")
def coding_timed_set(
    request: Request,
    problem_id: str = Form(...),
    timed_mode: str = Form("off"),
    language: str = Form("python"),
):
    selected = get_problem(problem_id)
    if language not in SUPPORTED_LANGUAGES:
        language = "python"
    _apply_timed_mode_selection(request, selected["id"], timed_mode)
    _trim_session_for_cookie_budget(
        request,
        preserve_keys={f"code_{selected['id']}_{language}"},
    )
    return RedirectResponse(
        f"/coding?problem={selected['id']}&language={language}",
        status_code=303,
    )


@router.post("/coding/timed/reset")
def coding_timed_reset(request: Request, problem_id: str = Form(...)):
    selected = get_problem(problem_id)
    _clear_timed_mode(request, selected["id"])
    return RedirectResponse(f"/coding?problem={selected['id']}", status_code=303)


@router.post("/coding/hint", response_class=HTMLResponse)
def coding_hint(
    request: Request,
    problem_id: str = Form(...),
    code: str = Form(""),
    language: str = Form("python"),
    level: int = Form(1),
):
    selected = get_problem(problem_id)
    if language not in SUPPORTED_LANGUAGES:
        language = "python"
    code = (code or "")[:CODING_MAX_CODE_CHARS]
    timed_state = _timed_mode_state(request, selected["id"])
    if timed_state.get("enabled") and not timed_state.get("expired"):
        return templates.TemplateResponse(
            request=request,
            name="coding.html",
            context=coding_context_payload(
                request,
                selected["id"],
                language=language,
                code=code,
                timed_state=timed_state,
                premium_notice="Hints are disabled in timed interview mode.",
            ),
        )
    previous = evaluate_submission(selected, code or "", language=language, mode="run", custom_input="")
    hint = hint_ladder(selected, code or "", previous, level=level)
    save_attempt_timeline(
        problem_id=selected["id"],
        language=language,
        mode="hint",
        status="Hint Viewed",
        passed=int(previous.get("passed") or 0),
        total=int(previous.get("total") or 0),
        runtime_ms=float(previous.get("runtime_ms") or 0.0),
        code=code or "",
        user_email=request.session.get("user_email", ""),
        explanation="",
        result=previous,
    )
    return templates.TemplateResponse(
        request=request,
        name="coding.html",
        context=coding_context_payload(
            request,
            selected["id"],
            language=language,
            code=code,
            result=previous,
            hint_result=hint,
            timed_state=timed_state,
            followups=coding_followup_questions(selected, code, language=language),
            editorial=editorial_bundle(selected, previous, code or "", language=language),
        ),
    )


@router.post("/coding/interviewer", response_class=HTMLResponse)
def coding_interviewer(
    request: Request,
    problem_id: str = Form(...),
    code: str = Form(""),
    language: str = Form("python"),
):
    selected = get_problem(problem_id)
    if language not in SUPPORTED_LANGUAGES:
        language = "python"
    code = (code or "")[:CODING_MAX_CODE_CHARS]
    timed_state = _timed_mode_state(request, selected["id"])
    followups = coding_followup_questions(selected, code, language=language)
    save_attempt_timeline(
        problem_id=selected["id"],
        language=language,
        mode="interviewer",
        status="Interviewer Follow-up",
        passed=0,
        total=0,
        runtime_ms=0.0,
        code=code or "",
        user_email=request.session.get("user_email", ""),
        explanation="",
        result={},
    )
    return templates.TemplateResponse(
        request=request,
        name="coding.html",
        context=coding_context_payload(
            request,
            selected["id"],
            language=language,
            code=code,
            followups=followups,
            interviewer_mode=True,
            timed_state=timed_state,
        ),
    )


def _challenge_context(request: Request, challenge: dict, problem_id: str = "", language: str = "python", code: str = "", result: dict = None):
    from services.coding.coding_platform import CHALLENGE_PRESETS, score_timed_challenge, starter_for_language

    pids = list(challenge.get("problem_ids") or [])
    if not problem_id or problem_id not in pids:
        problem_id = pids[0] if pids else ""
    selected = get_problem(problem_id) if problem_id else get_problem("fizzbuzz")
    if language not in SUPPORTED_LANGUAGES:
        language = "python"

    now = int(time.time())
    ends_ts = int(challenge.get("ends_ts") or now)
    remaining_sec = max(0, ends_ts - now)
    if remaining_sec == 0 and not challenge.get("finished"):
        challenge["finished"] = True
        challenge["finished_ts"] = ends_ts
        request.session["coding_challenge"] = challenge

    challenge_problems = [get_problem(pid) for pid in pids]
    active_code = code if code else request.session.get(f"ch_code_{selected['id']}_{language}") or starter_for_language(selected, language)
    report = score_timed_challenge(challenge) if challenge.get("finished") else None

    return {
        "request": request,
        "challenge": challenge,
        "challenge_problems": challenge_problems,
        "problem": selected,
        "selected_problem_id": selected["id"],
        "language": language,
        "code": active_code,
        "result": result,
        "remaining_sec": remaining_sec,
        "report": report,
        "presets": list(CHALLENGE_PRESETS.values()),
    }


@router.get("/coding/challenge", response_class=HTMLResponse)
def coding_challenge_page(request: Request, problem: str = "", language: str = "python"):
    from services.coding.coding_platform import build_timed_challenge

    challenge = request.session.get("coding_challenge")
    if not isinstance(challenge, dict) or not challenge.get("problem_ids"):
        challenge = build_timed_challenge("interview")
        request.session["coding_challenge"] = challenge

    return templates.TemplateResponse(
        request=request,
        name="coding_challenge.html",
        context=_challenge_context(request, challenge, problem_id=problem, language=language),
    )


@router.post("/coding/challenge/start", response_class=RedirectResponse)
def coding_challenge_start(request: Request, preset: str = Form("interview")):
    from services.coding.coding_platform import build_timed_challenge

    challenge = build_timed_challenge(preset)
    request.session["coding_challenge"] = challenge
    log_event("coding_challenge_started", "coding_platform", metadata={"preset": preset, "challenge_id": challenge["challenge_id"]})
    return RedirectResponse("/coding/challenge", status_code=303)


@router.post("/coding/challenge/submit", response_class=HTMLResponse)
def coding_challenge_submit(
    request: Request,
    problem_id: str = Form(...),
    code: str = Form(""),
    language: str = Form("python"),
    mode: str = Form("submit"),
):
    from services.coding.coding_platform import build_timed_challenge

    challenge = request.session.get("coding_challenge")
    if not isinstance(challenge, dict) or not challenge.get("problem_ids"):
        challenge = build_timed_challenge("interview")

    if language not in SUPPORTED_LANGUAGES:
        language = "python"
    selected = get_problem(problem_id)
    code = (code or "")[:CODING_MAX_CODE_CHARS]
    _store_session_coding_draft(request, selected["id"], language, code, prefix="ch_code")

    eval_mode = "run" if mode == "run" else "submit"
    result = evaluate_submission(selected, code, language=language, mode=eval_mode)

    if eval_mode == "submit" and not challenge.get("finished"):
        results_map = dict(challenge.get("results") or {})
        prev = dict(results_map.get(selected["id"]) or {})
        attempts = int(prev.get("attempts") or 0) + 1
        was_accepted = prev.get("status") == "Accepted"
        new_status = "Accepted" if (was_accepted or result.get("status") == "Accepted") else result.get("status", "Wrong Answer")
        results_map[selected["id"]] = {
            "status": new_status,
            "attempts": attempts,
            "passed": max(int(prev.get("passed") or 0), int(result.get("passed") or 0)),
            "total": int(result.get("total") or 0),
            "runtime_ms": float(result.get("runtime_ms") or 0.0),
        }
        challenge["results"] = results_map
        save_submission(
            problem_id=selected["id"],
            language=language,
            mode="submit",
            status=result["status"],
            passed=result["passed"],
            total=result["total"],
            runtime_ms=result["runtime_ms"],
            user_email=request.session.get("user_email", ""),
        )

    request.session["coding_challenge"] = challenge
    return templates.TemplateResponse(
        request=request,
        name="coding_challenge.html",
        context=_challenge_context(request, challenge, problem_id=selected["id"], language=language, code=code, result=result),
    )


@router.post("/coding/challenge/finish", response_class=HTMLResponse)
def coding_challenge_finish(request: Request):
    from services.coding.coding_platform import build_timed_challenge

    challenge = request.session.get("coding_challenge")
    if not isinstance(challenge, dict) or not challenge.get("problem_ids"):
        challenge = build_timed_challenge("interview")

    if not challenge.get("finished"):
        challenge["finished"] = True
        challenge["finished_ts"] = int(time.time())
        request.session["coding_challenge"] = challenge
        log_event("coding_challenge_finished", "coding_platform", metadata={"challenge_id": challenge.get("challenge_id")})

    return templates.TemplateResponse(
        request=request,
        name="coding_challenge.html",
        context=_challenge_context(request, challenge),
    )


def _parse_optional_ts(raw: str) -> int:
    val = (raw or "").strip()
    if not val:
        return 0
    try:
        return int(datetime.datetime.fromisoformat(val).timestamp())
    except Exception:
        return 0


def _round_urls(request: Request, round_obj: dict) -> tuple[str, str]:
    base = str(request.base_url).rstrip("/")
    rid = round_obj["round_id"]
    token = round_obj["organizer_token"]
    return f"{base}/coding/round/{rid}", f"{base}/coding/rounds/{rid}/results?token={token}"


def _round_take_context(
    request: Request,
    round_obj: dict,
    attempt: dict | None = None,
    problem_id: str = "",
    language: str = "python",
    code: str | None = None,
    result: dict | None = None,
    error_msg: str = "",
) -> dict:
    questions = round_obj.get("questions") or []
    selected = questions[0] if questions else None
    for q in questions:
        if q.get("id") == problem_id:
            selected = q
            break
    if language not in SUPPORTED_LANGUAGES:
        language = "python"

    remaining_sec = int(round_obj.get("duration_min") or 45) * 60
    if attempt:
        elapsed = max(0, int(time.time()) - int(attempt.get("started_ts") or time.time()))
        remaining_sec = max(0, int(round_obj.get("duration_min") or 45) * 60 - elapsed)

    if selected and code is None:
        saved = ((attempt or {}).get("code") or {}).get(selected["id"], {})
        if saved and saved.get("language") == language and saved.get("code") is not None:
            code = saved["code"]
        else:
            starters = selected.get("starter_codes") or selected.get("starter_code") or {}
            code = starters.get(language) or ""

    now_ts = int(time.time())
    starts_ts = int(round_obj.get("starts_ts") or 0)
    expires_ts = int(round_obj.get("expires_ts") or 0)
    not_started = bool(starts_ts and now_ts < starts_ts)
    expired = bool(expires_ts and now_ts > expires_ts)

    return {
        "round": round_obj,
        "questions": questions,
        "selected": selected,
        "attempt": attempt,
        "language": language,
        "supported_languages": SUPPORTED_LANGUAGES,
        "code": code or "",
        "result": result,
        "remaining_sec": remaining_sec,
        "not_started": not_started,
        "expired": expired,
        "starts_str": datetime.datetime.fromtimestamp(starts_ts).strftime("%Y-%m-%d %H:%M") if starts_ts else "",
        "expires_str": datetime.datetime.fromtimestamp(expires_ts).strftime("%Y-%m-%d %H:%M") if expires_ts else "",
        "error_msg": error_msg,
    }


@router.get("/coding/rounds/new", response_class=HTMLResponse)
def coding_rounds_new_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="coding_round_create.html",
        context={
            "problems": get_all_problems(),
            "default_email": request.session.get("user_email", ""),
            "my_rounds": request.session.get("my_coding_rounds", []),
            "error_msg": "",
        },
    )


@router.post("/coding/rounds", response_class=HTMLResponse)
def coding_rounds_create(
    request: Request,
    title: str = Form("Coding Round"),
    organizer_name: str = Form(""),
    organizer_email: str = Form(""),
    duration_min: int = Form(45),
    starts_at: str = Form(""),
    expires_at: str = Form(""),
    problem_ids: list[str] = Form(default=[]),
    custom_questions_json: str = Form(""),
    custom_title: str = Form(""),
    custom_difficulty: str = Form("Medium"),
    custom_description: str = Form(""),
    custom_sample_tests: str = Form(""),
    custom_hidden_tests: str = Form(""),
    custom_constraints: str = Form(""),
):
    from services.coding.coding_rounds import build_custom_round_question, create_coding_round

    custom_questions = []
    if (custom_questions_json or "").strip():
        try:
            raw_list = json.loads(custom_questions_json)
            if isinstance(raw_list, list):
                for idx, item in enumerate(raw_list, start=1):
                    if isinstance(item, dict):
                        built = build_custom_round_question(
                            title=str(item.get("title") or ""),
                            difficulty=str(item.get("difficulty") or "Medium"),
                            description=str(item.get("description") or ""),
                            sample_tests_raw=str(item.get("sample_tests") or ""),
                            hidden_tests_raw=str(item.get("hidden_tests") or ""),
                            constraints_raw=str(item.get("constraints") or ""),
                            index=idx,
                        )
                        if built:
                            custom_questions.append(built)
        except Exception:
            pass

    if (custom_title or "").strip() and (custom_description or "").strip():
        built = build_custom_round_question(
            title=custom_title,
            difficulty=custom_difficulty,
            description=custom_description,
            sample_tests_raw=custom_sample_tests,
            hidden_tests_raw=custom_hidden_tests,
            constraints_raw=custom_constraints,
            index=len(custom_questions) + 1,
        )
        if built:
            custom_questions.append(built)

    try:
        round_obj = create_coding_round(
            title=title,
            organizer_name=organizer_name,
            organizer_email=organizer_email,
            duration_min=duration_min,
            bank_problem_ids=problem_ids,
            custom_questions=custom_questions,
            starts_ts=_parse_optional_ts(starts_at),
            expires_ts=_parse_optional_ts(expires_at),
        )
    except ValueError as exc:
        return templates.TemplateResponse(
            request=request,
            name="coding_round_create.html",
            status_code=400,
            context={
                "problems": get_all_problems(),
                "default_email": organizer_email or request.session.get("user_email", ""),
                "my_rounds": request.session.get("my_coding_rounds", []),
                "error_msg": str(exc),
            },
        )

    my_rounds = list(request.session.get("my_coding_rounds") or [])
    my_rounds.insert(
        0,
        {
            "round_id": round_obj["round_id"],
            "title": round_obj["title"],
            "organizer_token": round_obj["organizer_token"],
            "created_ts": round_obj["created_ts"],
            "question_count": len(round_obj.get("questions") or []),
            "duration_min": round_obj["duration_min"],
        },
    )
    request.session["my_coding_rounds"] = my_rounds[:15]
    log_event("coding_round_created", "coding_platform", metadata={"round_id": round_obj["round_id"], "questions": len(round_obj.get("questions") or [])})
    return RedirectResponse(f"/coding/rounds/{round_obj['round_id']}/results?token={round_obj['organizer_token']}&created=1", status_code=303)


@router.get("/coding/rounds/{round_id}/results", response_class=HTMLResponse)
def coding_round_results_page(request: Request, round_id: str, token: str = "", created: str = ""):
    from services.coding.coding_rounds import get_coding_round, list_round_attempts

    round_obj = get_coding_round(round_id)
    if not round_obj:
        return HTMLResponse("<h1>Coding round not found</h1>", status_code=404)

    session_tokens = {r.get("round_id"): r.get("organizer_token") for r in (request.session.get("my_coding_rounds") or []) if isinstance(r, dict)}
    effective_token = (token or "").strip() or session_tokens.get(round_id, "")
    if effective_token != round_obj.get("organizer_token"):
        return HTMLResponse("<h1>Invalid or missing organizer token</h1><p>Use the organizer results link provided when the coding round was created.</p>", status_code=403)

    attempts = list_round_attempts(round_id)
    completed = [a for a in attempts if a.get("status") == "completed"]
    avg_score = round(sum(int(a.get("score_pct") or 0) for a in completed) / len(completed)) if completed else 0
    candidate_url, results_url = _round_urls(request, round_obj)

    return templates.TemplateResponse(
        request=request,
        name="coding_round_results.html",
        context={
            "round": round_obj,
            "attempts": attempts,
            "completed_count": len(completed),
            "avg_score": avg_score,
            "candidate_url": candidate_url,
            "results_url": results_url,
            "just_created": created == "1",
        },
    )


def _owns_round_attempt(request: Request, round_id: str, attempt_obj: Optional[dict]) -> bool:
    if not attempt_obj or attempt_obj.get("round_id") != round_id:
        return False
    sess_aid = str(request.session.get(f"round_attempt_{round_id}") or "")
    if sess_aid and attempt_obj.get("attempt_id") == sess_aid:
        return True
    user_email = str(request.session.get("user_email") or "").strip().lower()
    cand_email = str(attempt_obj.get("candidate_email") or "").strip().lower()
    if user_email and cand_email and user_email == cand_email:
        return True
    return False


@router.get("/coding/round/{round_id}", response_class=HTMLResponse)
def coding_round_take_page(request: Request, round_id: str, attempt: str = "", problem: str = "", language: str = "python"):
    from services.coding.coding_rounds import get_coding_round, get_round_attempt

    round_obj = get_coding_round(round_id)
    if not round_obj:
        return HTMLResponse("<h1>Coding round not found</h1>", status_code=404)

    attempt_id = (attempt or "").strip() or str(request.session.get(f"round_attempt_{round_id}") or "")
    attempt_obj = get_round_attempt(attempt_id) if attempt_id else None
    if not _owns_round_attempt(request, round_id, attempt_obj):
        attempt_obj = None

    return templates.TemplateResponse(
        request=request,
        name="coding_round_take.html",
        context=_round_take_context(request, round_obj, attempt=attempt_obj, problem_id=problem, language=language),
    )


@router.post("/coding/round/{round_id}/start", response_class=RedirectResponse)
def coding_round_start(
    request: Request,
    round_id: str,
    candidate_name: str = Form(...),
    candidate_email: str = Form(""),
):
    from services.coding.coding_rounds import get_coding_round, start_round_attempt

    round_obj = get_coding_round(round_id)
    if not round_obj:
        return RedirectResponse("/coding/problems", status_code=303)

    now_ts = int(time.time())
    if (round_obj.get("starts_ts") and now_ts < int(round_obj["starts_ts"])) or (
        round_obj.get("expires_ts") and now_ts > int(round_obj["expires_ts"])
    ):
        return RedirectResponse(f"/coding/round/{round_id}", status_code=303)

    attempt_obj = start_round_attempt(round_obj, candidate_name, candidate_email)
    request.session[f"round_attempt_{round_id}"] = attempt_obj["attempt_id"]
    return RedirectResponse(f"/coding/round/{round_id}?attempt={attempt_obj['attempt_id']}", status_code=303)


@router.post("/coding/round/{round_id}/submit", response_class=HTMLResponse)
def coding_round_submit(
    request: Request,
    round_id: str,
    attempt_id: str = Form(""),
    problem_id: str = Form(...),
    code: str = Form(""),
    language: str = Form("python"),
    mode: str = Form("submit"),
):
    from services.coding.coding_rounds import (
        get_coding_round,
        get_round_attempt,
        record_round_problem_submission,
    )

    round_obj = get_coding_round(round_id)
    if not round_obj:
        return HTMLResponse("<h1>Coding round not found</h1>", status_code=404)

    resolved_aid = (attempt_id or "").strip() or str(request.session.get(f"round_attempt_{round_id}") or "")
    attempt_obj = get_round_attempt(resolved_aid) if resolved_aid else None
    if not _owns_round_attempt(request, round_id, attempt_obj):
        return RedirectResponse(f"/coding/round/{round_id}", status_code=303)

    questions = round_obj.get("questions") or []
    selected = next((q for q in questions if q.get("id") == problem_id), questions[0] if questions else None)
    if not selected:
        return HTMLResponse("<h1>No questions configured for this round</h1>", status_code=400)

    if language not in SUPPORTED_LANGUAGES:
        language = "python"
    safe_code = (code or "")[:CODING_MAX_CODE_CHARS]

    now_ts = int(time.time())
    starts_ts = int(round_obj.get("starts_ts") or 0)
    expires_ts = int(round_obj.get("expires_ts") or 0)
    started_ts = int(attempt_obj.get("started_ts") or 0)
    duration_sec = int(round_obj.get("duration_min") or 45) * 60
    if starts_ts and now_ts < starts_ts:
        return templates.TemplateResponse(
            request=request,
            name="coding_round_take.html",
            status_code=403,
            context=_round_take_context(
                request, round_obj, attempt=attempt_obj, problem_id=selected["id"], language=language, code=safe_code,
                error_msg="This coding round has not started yet.",
            ),
        )
    if (expires_ts and now_ts > expires_ts) or (started_ts and (now_ts - started_ts) > duration_sec) or attempt_obj.get("status") == "finished":
        return templates.TemplateResponse(
            request=request,
            name="coding_round_take.html",
            status_code=403,
            context=_round_take_context(
                request, round_obj, attempt=attempt_obj, problem_id=selected["id"], language=language, code=safe_code,
                error_msg="Coding round time window has expired or attempt is already submitted.",
            ),
        )

    updated_attempt, result = record_round_problem_submission(round_obj, attempt_obj, selected, safe_code, language, mode)

    return templates.TemplateResponse(
        request=request,
        name="coding_round_take.html",
        context=_round_take_context(
            request,
            round_obj,
            attempt=updated_attempt,
            problem_id=selected["id"],
            language=language,
            code=safe_code,
            result=result,
        ),
    )


@router.get("/coding/round/{round_id}/finish", response_class=RedirectResponse)
def coding_round_finish_get(round_id: str):
    return RedirectResponse(f"/coding/round/{round_id}", status_code=303)


@router.post("/coding/round/{round_id}/finish", response_class=HTMLResponse)
def coding_round_finish(
    request: Request,
    background_tasks: BackgroundTasks,
    round_id: str,
    attempt_id: str = Form(""),
):
    from services.coding.coding_rounds import (
        finish_round_attempt,
        get_coding_round,
        get_round_attempt,
        notify_organizer_of_result,
    )

    round_obj = get_coding_round(round_id)
    if not round_obj:
        return HTMLResponse("<h1>Coding round not found</h1>", status_code=404)

    resolved_aid = (attempt_id or "").strip() or str(request.session.get(f"round_attempt_{round_id}") or "")
    attempt_obj = get_round_attempt(resolved_aid) if resolved_aid else None
    if not _owns_round_attempt(request, round_id, attempt_obj):
        return RedirectResponse(f"/coding/round/{round_id}", status_code=303)

    finished_attempt = finish_round_attempt(round_obj, attempt_obj)
    _, results_url = _round_urls(request, round_obj)
    if (round_obj.get("organizer_email") or "").strip():
        background_tasks.add_task(notify_organizer_of_result, round_obj, finished_attempt, results_url)

    return templates.TemplateResponse(
        request=request,
        name="coding_round_take.html",
        context=_round_take_context(request, round_obj, attempt=finished_attempt),
    )


def _coding_profile_share_url(request: Request, handle: str) -> str:
    base = str(request.base_url).rstrip("/")
    return f"{base}/coding/u/{handle}"


def _safe_profile_redirect(next_url: str) -> str:
    target = (next_url or "").strip()
    if target.startswith("/coding/problems") or target.startswith("/account"):
        return target
    return "/coding/problems"


@router.api_route("/coding/u/demo", methods=["GET", "HEAD"], response_class=HTMLResponse)
def coding_public_profile_demo(request: Request):
    from services.coding.coding_profile import build_demo_coding_profile

    bundle = build_demo_coding_profile()
    return templates.TemplateResponse(
        request=request,
        name="public_profile.html",
        context={
            "request": request,
            "is_demo": True,
            "is_owner": False,
            "is_private_owner_preview": False,
            "share_url": _coding_profile_share_url(request, "demo"),
            **bundle,
        },
    )


@router.api_route("/coding/u/{handle}", methods=["GET", "HEAD"], response_class=HTMLResponse)
def coding_public_profile(request: Request, handle: str):
    from services.coding.coding_profile import (
        build_coding_achievement_bundle,
        get_coding_profile_by_handle,
    )

    profile = get_coding_profile_by_handle(handle)
    viewer_email = (request.session.get("user_email") or "").strip().lower()
    is_owner = bool(profile and viewer_email and profile["user_email"] == viewer_email)

    if not profile or (not profile["is_public"] and not is_owner):
        return templates.TemplateResponse(
            request=request,
            name="public_profile.html",
            context={
                "request": request,
                "not_found": True,
                "requested_handle": (handle or "").strip(),
                "is_demo": False,
                "is_owner": False,
                "is_private_owner_preview": False,
                "share_url": "",
            },
            status_code=404,
        )

    bundle = build_coding_achievement_bundle(profile)
    is_private_owner_preview = is_owner and not profile["is_public"]
    headers = {"Cache-Control": "no-store"} if is_private_owner_preview else {}
    return templates.TemplateResponse(
        request=request,
        name="public_profile.html",
        context={
            "request": request,
            "not_found": False,
            "is_demo": False,
            "is_owner": is_owner,
            "is_private_owner_preview": is_private_owner_preview,
            "share_url": _coding_profile_share_url(request, profile["handle"]),
            **bundle,
        },
        headers=headers,
    )


@router.post("/coding/profile")
def save_coding_profile_settings(
    request: Request,
    handle: str = Form(""),
    display_name: str = Form(""),
    headline: str = Form(""),
    github_url: str = Form(""),
    linkedin_url: str = Form(""),
    is_public: str = Form(""),
    next_url: str = Form("/coding/problems"),
):
    from urllib.parse import urlencode
    from core.security import is_admin_session
    from services.coding.coding_profile import update_coding_profile

    wants_json = "application/json" in (request.headers.get("accept") or "").lower()
    user_email = (request.session.get("user_email") or "").strip().lower()
    if not request.session.get("user_id") or is_admin_session(request) or not user_email:
        if wants_json:
            return JSONResponse({"ok": False, "error": "Sign in required."}, status_code=401)
        return RedirectResponse("/login", status_code=303)

    fallback_name = (request.session.get("user_name") or "").strip()
    public_flag = str(is_public or "").strip().lower() in ("1", "true", "on", "yes")
    ok, msg, profile = update_coding_profile(
        user_email,
        handle=handle,
        display_name=display_name or fallback_name,
        headline=headline,
        github_url=github_url,
        linkedin_url=linkedin_url,
        is_public=public_flag,
    )
    share_url = _coding_profile_share_url(request, profile["handle"]) if profile else ""
    if wants_json:
        return JSONResponse(
            {"ok": ok, "message": msg, "profile": profile, "share_url": share_url},
            status_code=200 if ok else 400,
        )

    dest = _safe_profile_redirect(next_url)
    sep = "&" if "?" in dest else "?"
    status_code_param = "saved" if ok else "error"
    return RedirectResponse(
        f"{dest}{sep}{urlencode({'profile_status': status_code_param, 'profile_msg': msg})}",
        status_code=303,
    )


@vanity_router.api_route("/{handle}", methods=["GET", "HEAD"], response_class=HTMLResponse)
def coding_vanity_profile_redirect(request: Request, handle: str):
    """Redirect valid root-level /<handle> URLs to /coding/u/<handle> without exposing private profiles."""
    from services.coding.coding_profile import RESERVED_HANDLES, get_coding_profile_by_handle

    raw = (handle or "").strip()
    cleaned = raw.lower()
    if (
        len(raw) < 3
        or len(raw) > 40
        or not _VANITY_HANDLE_RE.fullmatch(raw)
        or cleaned in RESERVED_HANDLES
        or cleaned in _VANITY_RESERVED_PATHS
    ):
        raise HTTPException(status_code=404, detail="Not Found")

    try:
        profile = get_coding_profile_by_handle(cleaned)
    except Exception:
        profile = None

    viewer_email = (request.session.get("user_email") or "").strip().lower()
    is_owner = bool(profile and viewer_email and profile["user_email"] == viewer_email)
    if not profile or profile["handle"] != cleaned or (not profile["is_public"] and not is_owner):
        raise HTTPException(status_code=404, detail="Not Found")

    headers = {"Cache-Control": "no-store"} if (is_owner and not profile["is_public"]) else {}
    return RedirectResponse(f"/coding/u/{profile['handle']}", status_code=302, headers=headers)

