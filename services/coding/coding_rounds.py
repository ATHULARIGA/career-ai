"""Shareable, scheduled coding rounds with bank or custom questions and organizer reporting."""

from __future__ import annotations

import json
import secrets
import time
from typing import Any

import db.backend as db
from services.booking.email_sender import send_mail
from services.coding.coding_platform import (
    DIFFICULTIES,
    _starter_defaults,
    evaluate_submission,
    get_problem,
    parse_test_lines,
)

_ROUNDS_SCHEMA_READY = False


def reset_coding_rounds_schema_cache() -> None:
    global _ROUNDS_SCHEMA_READY
    _ROUNDS_SCHEMA_READY = False


def ensure_coding_rounds_tables() -> None:
    global _ROUNDS_SCHEMA_READY
    if _ROUNDS_SCHEMA_READY:
        return
    conn = db.get_conn()
    try:
        cur = conn.cursor()
        db.execute(
            cur,
            """
            CREATE TABLE IF NOT EXISTS coding_rounds(
                round_id TEXT PRIMARY KEY,
                organizer_token TEXT NOT NULL,
                title TEXT NOT NULL,
                organizer_name TEXT,
                organizer_email TEXT,
                duration_min INTEGER NOT NULL DEFAULT 45,
                starts_ts INTEGER NOT NULL DEFAULT 0,
                expires_ts INTEGER NOT NULL DEFAULT 0,
                questions_json TEXT NOT NULL,
                created_ts INTEGER NOT NULL
            )
            """,
        )
        db.execute(
            cur,
            """
            CREATE TABLE IF NOT EXISTS coding_round_attempts(
                attempt_id TEXT PRIMARY KEY,
                round_id TEXT NOT NULL,
                candidate_name TEXT NOT NULL,
                candidate_email TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'in_progress',
                started_ts INTEGER NOT NULL,
                finished_ts INTEGER NOT NULL DEFAULT 0,
                solved_count INTEGER NOT NULL DEFAULT 0,
                total_problems INTEGER NOT NULL DEFAULT 0,
                score_pct INTEGER NOT NULL DEFAULT 0,
                results_json TEXT,
                code_json TEXT,
                email_sent INTEGER NOT NULL DEFAULT 0
            )
            """,
        )
        db.execute(cur, "CREATE INDEX IF NOT EXISTS idx_coding_round_attempts_round ON coding_round_attempts(round_id, started_ts DESC)")
        conn.commit()
        _ROUNDS_SCHEMA_READY = True
    finally:
        conn.close()


def _row_to_dict(cur, row) -> dict[str, Any]:
    if row is None:
        return {}
    if isinstance(row, dict):
        return dict(row)
    cols = [d[0] for d in (cur.description or [])]
    return {cols[i]: row[i] for i in range(len(cols))}


def build_custom_round_question(
    title: str,
    difficulty: str,
    description: str,
    sample_tests_raw: str,
    hidden_tests_raw: str = "",
    constraints_raw: str = "",
    index: int = 1,
) -> dict[str, Any] | None:
    clean_title = (title or "").strip()
    clean_desc = (description or "").strip()
    if not clean_title or not clean_desc:
        return None
    sample_tests = parse_test_lines(sample_tests_raw)
    hidden_tests = parse_test_lines(hidden_tests_raw)
    if not sample_tests:
        sample_tests = [{"input": "", "expected": ""}]
    diff = (difficulty or "Medium").strip().capitalize()
    if diff not in DIFFICULTIES:
        diff = "Medium"
    constraints = [line.strip() for line in (constraints_raw or "").splitlines() if line.strip()]
    examples = [
        {"input": t["input"], "output": t["expected"], "explanation": ""}
        for t in sample_tests[:2]
    ]
    return {
        "source": "custom",
        "id": f"round-custom-{index}-{secrets.token_hex(3)}",
        "title": clean_title,
        "difficulty": diff,
        "description": clean_desc,
        "tags": ["Custom"],
        "constraints": constraints or ["Follow the problem statement and return exact output."],
        "examples": examples,
        "sample_tests": sample_tests,
        "hidden_tests": hidden_tests,
        "starter_codes": _starter_defaults(),
    }


def resolve_round_questions(questions_spec: list[dict[str, Any]]) -> list[dict[str, Any]]:
    resolved: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for item in questions_spec or []:
        if not isinstance(item, dict):
            continue
        if item.get("source") == "bank":
            pid = str(item.get("id") or "").strip()
            if not pid or pid in seen_ids:
                continue
            prob = dict(get_problem(pid))
            if prob.get("id") == pid:
                seen_ids.add(pid)
                resolved.append(prob)
        else:
            pid = str(item.get("id") or "").strip()
            if not pid or pid in seen_ids:
                continue
            seen_ids.add(pid)
            resolved.append(dict(item))
    return resolved


def create_coding_round(
    title: str,
    organizer_name: str,
    organizer_email: str,
    duration_min: int,
    bank_problem_ids: list[str],
    custom_questions: list[dict[str, Any]] | None = None,
    starts_ts: int = 0,
    expires_ts: int = 0,
) -> dict[str, Any]:
    ensure_coding_rounds_tables()
    questions_spec: list[dict[str, Any]] = []
    seen: set[str] = set()
    for pid in bank_problem_ids or []:
        clean_pid = str(pid or "").strip()
        if clean_pid and clean_pid not in seen:
            prob = get_problem(clean_pid)
            if prob.get("id") == clean_pid:
                seen.add(clean_pid)
                questions_spec.append({"source": "bank", "id": clean_pid})
    for cq in custom_questions or []:
        if isinstance(cq, dict) and cq.get("title"):
            questions_spec.append(cq)

    if not questions_spec:
        raise ValueError("Please select at least one question from the list or create a custom question.")

    round_id = f"r_{secrets.token_urlsafe(6).replace('-', '').replace('_', '')[:10]}"
    organizer_token = secrets.token_urlsafe(16)
    safe_duration = max(5, min(240, int(duration_min or 45)))
    now_ts = int(time.time())
    clean_title = (title or "").strip() or "Coding Round"
    clean_org_name = (organizer_name or "").strip()
    clean_org_email = (organizer_email or "").strip().lower()

    conn = db.get_conn()
    cur = conn.cursor()
    db.execute(
        cur,
        """
        INSERT INTO coding_rounds(
            round_id, organizer_token, title, organizer_name, organizer_email,
            duration_min, starts_ts, expires_ts, questions_json, created_ts
        ) VALUES (?,?,?,?,?,?,?,?,?,?)
        """,
        (
            round_id,
            organizer_token,
            clean_title,
            clean_org_name,
            clean_org_email,
            safe_duration,
            max(0, int(starts_ts or 0)),
            max(0, int(expires_ts or 0)),
            json.dumps(questions_spec),
            now_ts,
        ),
    )
    conn.commit()
    conn.close()
    return get_coding_round(round_id)


def get_coding_round(round_id: str) -> dict[str, Any] | None:
    ensure_coding_rounds_tables()
    clean_id = (round_id or "").strip()
    if not clean_id:
        return None
    conn = db.get_conn()
    cur = conn.cursor()
    db.execute(cur, "SELECT * FROM coding_rounds WHERE round_id=?", (clean_id,))
    row = cur.fetchone()
    data = _row_to_dict(cur, row)
    conn.close()
    if not data:
        return None
    try:
        spec = json.loads(data.get("questions_json") or "[]")
    except Exception:
        spec = []
    data["questions"] = resolve_round_questions(spec)
    return data


def start_round_attempt(round_obj: dict[str, Any], candidate_name: str, candidate_email: str) -> dict[str, Any]:
    ensure_coding_rounds_tables()
    attempt_id = f"att_{secrets.token_urlsafe(8).replace('-', '').replace('_', '')[:12]}"
    now_ts = int(time.time())
    total_problems = len(round_obj.get("questions") or [])
    conn = db.get_conn()
    cur = conn.cursor()
    db.execute(
        cur,
        """
        INSERT INTO coding_round_attempts(
            attempt_id, round_id, candidate_name, candidate_email,
            status, started_ts, finished_ts, solved_count, total_problems, score_pct,
            results_json, code_json, email_sent
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)
        """,
        (
            attempt_id,
            round_obj["round_id"],
            (candidate_name or "").strip() or "Candidate",
            (candidate_email or "").strip().lower(),
            "in_progress",
            now_ts,
            0,
            0,
            total_problems,
            0,
            json.dumps({}),
            json.dumps({}),
            0,
        ),
    )
    conn.commit()
    conn.close()
    return get_round_attempt(attempt_id) or {}


def get_round_attempt(attempt_id: str) -> dict[str, Any] | None:
    ensure_coding_rounds_tables()
    clean_id = (attempt_id or "").strip()
    if not clean_id:
        return None
    conn = db.get_conn()
    cur = conn.cursor()
    db.execute(cur, "SELECT * FROM coding_round_attempts WHERE attempt_id=?", (clean_id,))
    row = cur.fetchone()
    data = _row_to_dict(cur, row)
    conn.close()
    if not data:
        return None
    for key, fallback in (("results_json", {}), ("code_json", {})):
        try:
            data[key.replace("_json", "")] = json.loads(data.get(key) or "{}")
        except Exception:
            data[key.replace("_json", "")] = fallback
    return data


def record_round_problem_submission(
    round_obj: dict[str, Any],
    attempt: dict[str, Any],
    problem: dict[str, Any],
    code: str,
    language: str,
    mode: str,
) -> tuple[dict[str, Any], dict[str, Any]]:
    eval_mode = "run" if mode == "run" else "submit"
    result = evaluate_submission(problem, code, language=language, mode=eval_mode)

    results_map = dict(attempt.get("results") or {})
    code_map = dict(attempt.get("code") or {})
    pid = str(problem["id"])
    code_map[pid] = {"language": language, "code": code}

    if eval_mode == "submit" and attempt.get("status") != "completed":
        prev = dict(results_map.get(pid) or {})
        attempts_count = int(prev.get("attempts") or 0) + 1
        was_accepted = prev.get("status") == "Accepted"
        new_status = "Accepted" if (was_accepted or result.get("status") == "Accepted") else result.get("status", "Wrong Answer")
        results_map[pid] = {
            "title": problem.get("title", pid),
            "difficulty": problem.get("difficulty", ""),
            "status": new_status,
            "attempts": attempts_count,
            "passed": max(int(prev.get("passed") or 0), int(result.get("passed") or 0)),
            "total": int(result.get("total") or 0),
            "runtime_ms": float(result.get("runtime_ms") or 0.0),
            "language": language,
        }

    if attempt.get("status") != "completed":
        solved_count = sum(1 for v in results_map.values() if v.get("status") == "Accepted")
        total_problems = max(1, len(round_obj.get("questions") or []))
        score_pct = round((solved_count / total_problems) * 100)
        conn = db.get_conn()
        try:
            cur = conn.cursor()
            # Re-read current JSON maps inside transaction to avoid overwriting concurrent problem submissions.
            db.execute(cur, "SELECT results_json, code_json FROM coding_round_attempts WHERE attempt_id=?", (attempt["attempt_id"],))
            cur_row = cur.fetchone()
            if cur_row:
                cur_dict = _row_to_dict(cur, cur_row)
                try:
                    latest_results = json.loads(cur_dict.get("results_json") or "{}")
                except Exception:
                    latest_results = {}
                try:
                    latest_code = json.loads(cur_dict.get("code_json") or "{}")
                except Exception:
                    latest_code = {}
                latest_code[pid] = code_map[pid]
                if eval_mode == "submit" and pid in results_map:
                    latest_results[pid] = results_map[pid]
                results_map = latest_results
                code_map = latest_code
                solved_count = sum(1 for v in results_map.values() if v.get("status") == "Accepted")
                score_pct = round((solved_count / total_problems) * 100)
            db.execute(
                cur,
                """
                UPDATE coding_round_attempts
                SET results_json=?, code_json=?, solved_count=?, total_problems=?, score_pct=?
                WHERE attempt_id=?
                """,
                (
                    json.dumps(results_map),
                    json.dumps(code_map),
                    solved_count,
                    total_problems,
                    score_pct,
                    attempt["attempt_id"],
                ),
            )
            conn.commit()
        finally:
            conn.close()

    return (get_round_attempt(attempt["attempt_id"]) or attempt), result


def finish_round_attempt(round_obj: dict[str, Any], attempt: dict[str, Any]) -> dict[str, Any]:
    ensure_coding_rounds_tables()
    if attempt.get("status") == "completed":
        return attempt

    now_ts = int(time.time())
    results_map = dict(attempt.get("results") or {})
    total_problems = max(1, len(round_obj.get("questions") or []))
    solved_count = sum(1 for v in results_map.values() if v.get("status") == "Accepted")
    score_pct = round((solved_count / total_problems) * 100)

    conn = db.get_conn()
    try:
        cur = conn.cursor()
        db.execute(
            cur,
            """
            UPDATE coding_round_attempts
            SET status='completed', finished_ts=?, solved_count=?, total_problems=?, score_pct=?
            WHERE attempt_id=?
            """,
            (now_ts, solved_count, total_problems, score_pct, attempt["attempt_id"]),
        )
        conn.commit()
    finally:
        conn.close()
    return get_round_attempt(attempt["attempt_id"]) or attempt


def notify_organizer_of_result(round_obj: dict[str, Any], attempt: dict[str, Any], results_url: str) -> bool:
    org_email = (round_obj.get("organizer_email") or "").strip()
    if not org_email or int(attempt.get("email_sent") or 0) == 1:
        return False

    elapsed_sec = max(0, int(attempt.get("finished_ts") or time.time()) - int(attempt.get("started_ts") or time.time()))
    mins, secs = divmod(elapsed_sec, 60)
    time_used_str = f"{mins}m {secs:02d}s"
    results_map = attempt.get("results") or {}

    lines = [
        f"Coding Round Completed: {round_obj.get('title', 'Coding Round')}",
        "",
        f"Candidate: {attempt.get('candidate_name', 'Candidate')} ({attempt.get('candidate_email', 'N/A')})",
        f"Score: {attempt.get('solved_count', 0)}/{attempt.get('total_problems', 0)} solved ({attempt.get('score_pct', 0)}%)",
        f"Time Taken: {time_used_str}",
        "",
        "Problem Breakdown:",
    ]
    for idx, q in enumerate(round_obj.get("questions") or [], start=1):
        r = results_map.get(q["id"], {})
        status = r.get("status") or "Not Submitted"
        passed = r.get("passed", 0)
        total = r.get("total", len(q.get("sample_tests", [])) + len(q.get("hidden_tests", [])))
        lang = r.get("language") or "-"
        lines.append(f"  {idx}. {q.get('title')} ({q.get('difficulty')}) — {status} [{passed}/{total} tests, {lang}]")

    lines.extend(["", f"View full results and submitted code on the website:", results_url])

    # Atomically claim email_sent=0 -> 1 so concurrent /finish requests cannot email twice.
    conn = db.get_conn()
    try:
        cur = conn.cursor()
        db.execute(cur, "UPDATE coding_round_attempts SET email_sent=1 WHERE attempt_id=? AND email_sent=0", (attempt["attempt_id"],))
        claimed = cur.rowcount or 0
        conn.commit()
    finally:
        conn.close()
    if claimed == 0:
        return False

    subject = f"[ResuMate] {attempt.get('candidate_name', 'Candidate')} scored {attempt.get('solved_count', 0)}/{attempt.get('total_problems', 0)} on {round_obj.get('title', 'Coding Round')}"
    sent = send_mail(to=org_email, link=results_url, subject=subject, body="\n".join(lines))
    if not sent:
        conn = db.get_conn()
        try:
            cur = conn.cursor()
            db.execute(cur, "UPDATE coding_round_attempts SET email_sent=0 WHERE attempt_id=?", (attempt["attempt_id"],))
            conn.commit()
        finally:
            conn.close()
    return bool(sent)


def list_round_attempts(round_id: str) -> list[dict[str, Any]]:
    ensure_coding_rounds_tables()
    conn = db.get_conn()
    try:
        cur = conn.cursor()
        db.execute(cur, "SELECT * FROM coding_round_attempts WHERE round_id=? ORDER BY started_ts DESC", (round_id,))
        rows = cur.fetchall()
        out: list[dict[str, Any]] = []
        for row in rows:
            d = _row_to_dict(cur, row)
            for key, fallback in (("results_json", {}), ("code_json", {})):
                try:
                    d[key.replace("_json", "")] = json.loads(d.get(key) or "{}")
                except Exception:
                    d[key.replace("_json", "")] = fallback
            elapsed_sec = max(0, int((d.get("finished_ts") or time.time()) - int(d.get("started_ts") or time.time())))
            mins, secs = divmod(elapsed_sec, 60)
            d["time_used_str"] = f"{mins}m {secs:02d}s"
            out.append(d)
    finally:
        conn.close()
    return out
