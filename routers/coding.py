from fastapi import APIRouter, BackgroundTasks, Form, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse

from core import *
from core.helpers import (
    _apply_timed_mode_selection,
    _clear_timed_mode,
    _mark_timed_mode_submitted,
    _timed_mode_state,
)

router = APIRouter()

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
    request.session[f"code_{selected['id']}_{language}"] = code
    request.session[f"custom_input_{selected['id']}"] = custom_input
    result = evaluate_submission(selected, code, language=language, mode="run", custom_input=custom_input)
    attempts = request.session.get("coding_attempts", [])
    attempts.insert(
        0,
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
    request.session["coding_attempts"] = attempts[:30]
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
    attempts = request.session.get("coding_attempts", [])
    attempts.insert(
        0,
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
    request.session["coding_attempts"] = attempts[:30]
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

    if cached := fetch_idempotent_response(idem_key):
        return _coding_result_response(request, selected, language, code, cached, explanation, timed_mode, timed_state)

    request.session[f"lang_{selected['id']}"] = language
    request.session[f"code_{selected['id']}_{language}"] = code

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


@router.get("/coding/judge-status/{job_id}")
def coding_judge_status(request: Request, job_id: str):
    job = get_judge_job(job_id, request.session.get("user_email", ""))
    if not job:
        return JSONResponse({"ok": False, "status": "not_found"}, status_code=404)
    status = str(job.get("status") or "queued")
    payload: Dict[str, Any] = {"ok": True, "status": status, "job_id": job_id}
    if status == "completed":
        pid = str(job.get("problem_id") or "")
        lang = str(job.get("language") or "python")
        payload["redirect_url"] = f"/coding?problem={pid}&language={lang}&job_id={job_id}"
    elif status == "failed":
        payload["error"] = str(job.get("error_text") or "Judge failed.")
    return JSONResponse(payload)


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
    request.session[f"ch_code_{selected['id']}_{language}"] = code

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


