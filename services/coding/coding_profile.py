"""Opt-in shareable DSA & Coding Achievement profiles for recruiters and hiring teams."""

from __future__ import annotations

import datetime
import hashlib
import re
import secrets
import time
from typing import Any, Optional

import db.backend as db
from services.coding.coding_platform import (
    _conn,
    get_all_problems,
    get_user_problem_statuses,
    get_user_submission_summary,
    interview_readiness_score,
    submission_ts_column,
    topic_mastery_report,
)

RESERVED_HANDLES = {
    "admin",
    "api",
    "challenge",
    "coding",
    "demo",
    "edit",
    "help",
    "judge",
    "login",
    "logout",
    "me",
    "new",
    "null",
    "problems",
    "profile",
    "root",
    "rounds",
    "sample",
    "settings",
    "share",
    "signup",
    "system",
    "u",
    "undefined",
    "user",
}

HIGH_FREQ_PROBLEM_IDS = {
    "two-sum-indices",
    "lru-cache-ops",
    "valid-parentheses",
    "longest-substring-no-repeat",
    "coin-change-min",
    "merge-two-sorted",
    "climbing-stairs",
    "max-subarray-sum",
    "group-anagrams",
    "contains-duplicate",
    "top-k-frequent-elements",
    "three-sum",
    "container-with-most-water",
    "trapping-rain-water",
    "best-time-buy-sell-stock",
    "minimum-window-substring",
    "daily-temperatures",
    "search-rotated-sorted-array",
    "koko-eating-bananas",
    "reverse-linked-list",
    "merge-k-sorted-lists",
    "invert-binary-tree",
    "binary-tree-level-order",
    "validate-bst",
    "merge-intervals",
    "meeting-rooms-ii",
    "number-of-islands",
    "rotting-oranges",
    "course-schedule",
    "house-robber",
    "word-break",
    "longest-increasing-subsequence",
    "edit-distance",
    "subarray-sum-equals-k",
}

_SCHEMA_DB_SIGNATURE: Optional[tuple[str, str]] = None


def ensure_coding_profile_tables(conn=None) -> None:
    """Create the coding_profiles table and unique handle index idempotently."""
    global _SCHEMA_DB_SIGNATURE
    sig = (str(getattr(db, "DATABASE_URL", "") or ""), str(getattr(db, "SQLITE_PATH", "") or ""))
    if conn is None and _SCHEMA_DB_SIGNATURE == sig and not db.is_testing():
        return

    owns_conn = conn is None
    active_conn = conn if conn is not None else _conn()
    try:
        cur = active_conn.cursor()
        db.execute(
            cur,
            """
            CREATE TABLE IF NOT EXISTS coding_profiles(
                user_email TEXT PRIMARY KEY,
                handle TEXT NOT NULL UNIQUE,
                display_name TEXT NOT NULL DEFAULT '',
                headline TEXT NOT NULL DEFAULT '',
                github_url TEXT NOT NULL DEFAULT '',
                linkedin_url TEXT NOT NULL DEFAULT '',
                is_public INTEGER NOT NULL DEFAULT 0,
                created_ts INTEGER NOT NULL,
                updated_ts INTEGER NOT NULL
            )
            """,
        )
        db.execute(
            cur,
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_coding_profiles_handle ON coding_profiles(handle)",
        )
        if owns_conn:
            active_conn.commit()
        if not db.is_testing():
            _SCHEMA_DB_SIGNATURE = sig
    finally:
        if owns_conn:
            active_conn.close()


def reset_coding_profile_schema_cache() -> None:
    global _SCHEMA_DB_SIGNATURE
    _SCHEMA_DB_SIGNATURE = None


def sanitize_handle(raw: str) -> str:
    """Normalize a requested handle into lowercase [a-z0-9-] slugs."""
    slug = re.sub(r"[^a-z0-9]+", "-", (raw or "").strip().lower()).strip("-")
    slug = re.sub(r"-{2,}", "-", slug)
    return slug[:40].strip("-")


def validate_handle(raw: str) -> tuple[bool, str, str]:
    slug = sanitize_handle(raw)
    if len(slug) < 3:
        return False, "", "Handle must be at least 3 characters (letters, numbers, and hyphens)."
    if slug in RESERVED_HANDLES:
        return False, "", "That handle is reserved. Please choose another handle."
    return True, slug, ""


def validate_optional_url(raw: str, label: str = "URL") -> tuple[bool, str, str]:
    cleaned = (raw or "").strip()
    if not cleaned:
        return True, "", ""
    if not cleaned.startswith(("https://", "http://")):
        return False, "", f"{label} must start with https:// or http://"
    return True, cleaned[:300], ""


def generate_default_handle(name: str, email: str) -> str:
    """Create a deterministic, friendly starter handle from name or email."""
    base_source = (name or "").strip() or (email.split("@", 1)[0] if "@" in email else "candidate")
    base = sanitize_handle(base_source)[:24].strip("-") or "candidate"
    if base in RESERVED_HANDLES or len(base) < 3:
        base = "candidate"
    suffix = hashlib.sha256((email or secrets.token_hex(8)).encode("utf-8")).hexdigest()[:4]
    candidate = f"{base}-{suffix}"
    if candidate in RESERVED_HANDLES:
        candidate = f"dev-{suffix}"
    return candidate


def _row_to_profile(row: Any) -> dict[str, Any]:
    return {
        "user_email": str(row[0] or "").strip().lower(),
        "handle": str(row[1] or "").strip().lower(),
        "display_name": str(row[2] or "").strip(),
        "headline": str(row[3] or "").strip(),
        "github_url": str(row[4] or "").strip(),
        "linkedin_url": str(row[5] or "").strip(),
        "is_public": bool(int(row[6] or 0)),
        "created_ts": int(row[7] or 0),
        "updated_ts": int(row[8] or 0),
    }


def get_coding_profile_by_email(user_email: str) -> Optional[dict[str, Any]]:
    email = (user_email or "").strip().lower()
    if not email:
        return None
    ensure_coding_profile_tables()
    conn = _conn()
    try:
        cur = conn.cursor()
        db.execute(
            cur,
            """
            SELECT user_email, handle, display_name, headline, github_url, linkedin_url, is_public, created_ts, updated_ts
            FROM coding_profiles
            WHERE user_email=?
            LIMIT 1
            """,
            (email,),
        )
        row = cur.fetchone()
        return _row_to_profile(row) if row else None
    finally:
        conn.close()


def get_coding_profile_by_handle(handle: str) -> Optional[dict[str, Any]]:
    cleaned = sanitize_handle(handle)
    if not cleaned:
        return None
    ensure_coding_profile_tables()
    conn = _conn()
    try:
        cur = conn.cursor()
        db.execute(
            cur,
            """
            SELECT user_email, handle, display_name, headline, github_url, linkedin_url, is_public, created_ts, updated_ts
            FROM coding_profiles
            WHERE LOWER(handle)=?
            LIMIT 1
            """,
            (cleaned,),
        )
        row = cur.fetchone()
        return _row_to_profile(row) if row else None
    finally:
        conn.close()


def get_or_init_coding_profile(
    user_email: str,
    user_name: str = "",
    default_headline: str = "",
) -> Optional[dict[str, Any]]:
    """Return a user's coding profile, initializing a private draft row if absent."""
    email = (user_email or "").strip().lower()
    if not email:
        return None
    ensure_coding_profile_tables()
    existing = get_coding_profile_by_email(email)
    if existing:
        return existing

    now_ts = int(time.time())
    clean_name = (user_name or "").strip()[:80] or email.split("@", 1)[0].replace(".", " ").title()
    clean_headline = (default_headline or "").strip()[:140]
    base_handle = generate_default_handle(clean_name, email)

    conn = _conn()
    try:
        cur = conn.cursor()
        candidate = base_handle
        for attempt in range(6):
            if attempt > 0:
                candidate = f"{base_handle[:32]}-{secrets.token_hex(2)}"
            db.execute(cur, "SELECT 1 FROM coding_profiles WHERE LOWER(handle)=? LIMIT 1", (candidate,))
            if cur.fetchone():
                continue
            try:
                db.execute(
                    cur,
                    """
                    INSERT INTO coding_profiles(
                        user_email, handle, display_name, headline, github_url, linkedin_url, is_public, created_ts, updated_ts
                    ) VALUES(?,?,?,?,?,?,?,?,?)
                    """,
                    (email, candidate, clean_name, clean_headline, "", "", 0, now_ts, now_ts),
                )
                conn.commit()
                return {
                    "user_email": email,
                    "handle": candidate,
                    "display_name": clean_name,
                    "headline": clean_headline,
                    "github_url": "",
                    "linkedin_url": "",
                    "is_public": False,
                    "created_ts": now_ts,
                    "updated_ts": now_ts,
                }
            except Exception:
                conn.rollback()
                # Another concurrent request may have initialized the exact user row.
                db.execute(
                    cur,
                    """
                    SELECT user_email, handle, display_name, headline, github_url, linkedin_url, is_public, created_ts, updated_ts
                    FROM coding_profiles
                    WHERE user_email=?
                    LIMIT 1
                    """,
                    (email,),
                )
                row = cur.fetchone()
                if row:
                    return _row_to_profile(row)
        return None
    finally:
        conn.close()


def update_coding_profile(
    user_email: str,
    *,
    handle: str = "",
    display_name: str = "",
    headline: str = "",
    github_url: str = "",
    linkedin_url: str = "",
    is_public: bool = False,
) -> tuple[bool, str, Optional[dict[str, Any]]]:
    """Validate and persist a candidate's public DSA profile settings."""
    email = (user_email or "").strip().lower()
    if not email:
        return False, "Sign in to manage your shareable coding profile.", None

    current = get_or_init_coding_profile(email, user_name=display_name, default_headline=headline)
    if not current:
        return False, "Could not initialize coding profile.", None

    requested_handle = (handle or current["handle"]).strip()
    ok_h, slug, err_h = validate_handle(requested_handle)
    if not ok_h:
        return False, err_h, current

    ok_gh, clean_gh, err_gh = validate_optional_url(github_url, "GitHub URL")
    if not ok_gh:
        return False, err_gh, current

    ok_li, clean_li, err_li = validate_optional_url(linkedin_url, "LinkedIn URL")
    if not ok_li:
        return False, err_li, current

    clean_name = (display_name or "").strip()[:80] or current["display_name"] or email.split("@", 1)[0].title()
    clean_headline = (headline or "").strip()[:140]
    now_ts = int(time.time())

    conn = _conn()
    try:
        cur = conn.cursor()
        db.execute(
            cur,
            "SELECT user_email FROM coding_profiles WHERE LOWER(handle)=? AND user_email!=? LIMIT 1",
            (slug, email),
        )
        if cur.fetchone():
            return False, "That handle is already claimed by another user.", current

        db.execute(
            cur,
            """
            UPDATE coding_profiles
            SET handle=?, display_name=?, headline=?, github_url=?, linkedin_url=?, is_public=?, updated_ts=?
            WHERE user_email=?
            """,
            (slug, clean_name, clean_headline, clean_gh, clean_li, 1 if is_public else 0, now_ts, email),
        )
        conn.commit()
    finally:
        conn.close()

    updated = {
        "user_email": email,
        "handle": slug,
        "display_name": clean_name,
        "headline": clean_headline,
        "github_url": clean_gh,
        "linkedin_url": clean_li,
        "is_public": bool(is_public),
        "created_ts": current["created_ts"],
        "updated_ts": now_ts,
    }
    return True, "Coding profile updated.", updated


def compute_coding_progress_and_plans(
    all_problems: list[dict[str, Any]],
    statuses: dict[str, str],
) -> tuple[dict[str, Any], list[dict[str, Any]], dict[str, list[str]]]:
    """Shared calculation of difficulty progress and curated study plans."""
    by_diff = {"Easy": [0, 0], "Medium": [0, 0], "Hard": [0, 0]}
    for p in all_problems:
        diff_label = str(p.get("difficulty") or "Easy").capitalize()
        if diff_label not in by_diff:
            diff_label = "Hard"
        by_diff[diff_label][1] += 1
        if statuses.get(p["id"]) == "solved":
            by_diff[diff_label][0] += 1

    total_count = len(all_problems)
    solved_count = sum(1 for p in all_problems if statuses.get(p["id"]) == "solved")
    attempted_count = sum(1 for p in all_problems if statuses.get(p["id"]) == "attempted")
    progress = {
        "total": total_count,
        "solved": solved_count,
        "attempted": attempted_count,
        "pct": round((solved_count / total_count) * 100) if total_count else 0,
        "by_difficulty": by_diff,
    }

    plan_specs = [
        ("top-interview", "Top Interview", "Must-know high-frequency questions", lambda p: p["id"] in HIGH_FREQ_PROBLEM_IDS),
        ("easy-starter", "Easy Starter", "Build core fluency step by step", lambda p: str(p.get("difficulty", "")).lower() == "easy"),
        ("graphs-dp", "Graphs & DP", "Master recursion, BFS/DFS & DP", lambda p: any(t in ("DP", "Graph", "DFS", "BFS") for t in p.get("tags", []))),
        ("arrays-window", "Arrays & Window", "Two pointers, sliding window & maps", lambda p: any(t in ("Array", "Two Pointers", "Sliding Window", "Hash Map") for t in p.get("tags", []))),
        (
            "dsa-8-week",
            "8-Week DSA Playlist",
            "Arrays to graphs, recursion, DP & timed mocks",
            lambda p: any(
                t
                in (
                    "Array",
                    "String",
                    "Hash Map",
                    "Two Pointers",
                    "Sorting",
                    "Binary Search",
                    "Linked List",
                    "Stack",
                    "Queue",
                    "Tree",
                    "Binary Tree",
                    "BST",
                    "Graph",
                    "DFS",
                    "BFS",
                    "Recursion",
                    "DP",
                )
                for t in p.get("tags", [])
            ),
        ),
    ]
    study_plans: list[dict[str, Any]] = []
    problem_plans: dict[str, list[str]] = {}
    for slug, title, subtitle, pred in plan_specs:
        pids = [p["id"] for p in all_problems if pred(p)]
        if slug == "easy-starter":
            pids = pids[:25]
        solved_in_plan = sum(1 for pid in pids if statuses.get(pid) == "solved")
        pct = round((solved_in_plan / len(pids)) * 100) if pids else 0
        study_plans.append(
            {
                "slug": slug,
                "title": title,
                "subtitle": subtitle,
                "total": len(pids),
                "solved": solved_in_plan,
                "pct": pct,
            }
        )
        for pid in pids:
            problem_plans.setdefault(pid, []).append(slug)

    return progress, study_plans, problem_plans


def _format_utc_day(ts: int) -> str:
    if not ts or int(ts) <= 0:
        return "Verified"
    return datetime.datetime.fromtimestamp(int(ts), datetime.timezone.utc).strftime("%b %d, %Y")


def _compute_streak_and_active_days(user_email: str) -> tuple[int, int]:
    """Compute current consecutive UTC-day coding streak and total active days."""
    email = (user_email or "").strip().lower()
    if not email:
        return 0, 0
    conn = _conn()
    try:
        ts_col = submission_ts_column(conn)
        if not ts_col:
            return 0, 0
        cur = conn.cursor()
        db.execute(
            cur,
            f"SELECT {ts_col} FROM coding_submissions WHERE user_email=? AND {ts_col}>0 ORDER BY {ts_col} DESC LIMIT 1500",
            (email,),
        )
        days = {
            datetime.datetime.fromtimestamp(int(r[0]), datetime.timezone.utc).date()
            for r in (cur.fetchall() or [])
            if r and r[0]
        }
    except Exception:
        return 0, 0
    finally:
        conn.close()

    if not days:
        return 0, 0
    today = datetime.datetime.now(datetime.timezone.utc).date()
    anchor = today if today in days else (today - datetime.timedelta(days=1))
    streak = 0
    while (anchor - datetime.timedelta(days=streak)) in days:
        streak += 1
    return streak, len(days)


def _recent_accepted_problems(user_email: str, problem_map: dict[str, dict[str, Any]], limit: int = 24) -> list[dict[str, Any]]:
    """Return unique solved problems ordered from most recently accepted."""
    email = (user_email or "").strip().lower()
    if not email:
        return []
    conn = _conn()
    try:
        ts_col = submission_ts_column(conn)
        cur = conn.cursor()
        select_ts = ts_col if ts_col else "0"
        db.execute(
            cur,
            f"""
            SELECT problem_id, language, runtime_ms, {select_ts}
            FROM coding_submissions
            WHERE user_email=? AND status='Accepted'
            ORDER BY id DESC
            LIMIT 400
            """,
            (email,),
        )
        rows = cur.fetchall() or []
    except Exception:
        rows = []
    finally:
        conn.close()

    seen: dict[str, dict[str, Any]] = {}
    ordered_ids: list[str] = []
    for pid_raw, lang_raw, runtime_raw, ts_raw in rows:
        pid = str(pid_raw or "").strip()
        if not pid:
            continue
        if pid not in seen:
            prob = problem_map.get(pid) or {}
            seen[pid] = {
                "problem_id": pid,
                "title": str(prob.get("title") or pid.replace("-", " ").title()),
                "difficulty": str(prob.get("difficulty") or "Medium"),
                "tags": list(prob.get("tags") or [])[:3],
                "language": str(lang_raw or "python"),
                "runtime_ms": round(float(runtime_raw or 0.0), 1),
                "solved_ts": int(ts_raw or 0),
                "solved_date": _format_utc_day(int(ts_raw or 0)),
                "solve_count": 1,
            }
            ordered_ids.append(pid)
        else:
            seen[pid]["solve_count"] += 1

    return [seen[pid] for pid in ordered_ids[: max(1, int(limit))]]


def build_coding_achievement_bundle(profile: dict[str, Any]) -> dict[str, Any]:
    """Assemble recruiter-safe verified coding stats (no private email leaked)."""
    user_email = str(profile.get("user_email") or "").strip().lower()
    all_problems = get_all_problems()
    problem_map = {p["id"]: p for p in all_problems}
    statuses = get_user_problem_statuses(user_email=user_email)
    progress, study_plans, _ = compute_coding_progress_and_plans(all_problems, statuses)
    summary = get_user_submission_summary(user_email, limit=50)
    readiness = (
        {"score": 0.0, "band": "Not started", "accept_rate": 0.0, "consistency": 0.0, "speed_score": 0.0}
        if int(summary.get("total") or 0) == 0
        else interview_readiness_score(user_email)
    )
    topics = topic_mastery_report(user_email, window_days=365)
    streak_days, active_days = _compute_streak_and_active_days(user_email)
    solved_items = _recent_accepted_problems(user_email, problem_map, limit=24)

    display_name = profile.get("display_name") or "ResuMate Candidate"
    initials = "".join(part[0].upper() for part in display_name.split()[:2] if part) or "R"

    return {
        "profile": {
            "handle": profile["handle"],
            "display_name": display_name,
            "initials": initials[:2],
            "headline": profile.get("headline") or "Software & Data Structures Practice",
            "github_url": profile.get("github_url") or "",
            "linkedin_url": profile.get("linkedin_url") or "",
            "is_public": bool(profile.get("is_public")),
            "updated_date": _format_utc_day(int(profile.get("updated_ts") or 0)),
        },
        "progress": progress,
        "summary": summary,
        "readiness": readiness,
        "streak_days": streak_days,
        "active_days": active_days,
        "topics": topics,
        "study_plans": study_plans,
        "solved_items": solved_items,
    }


def build_demo_coding_profile() -> dict[str, Any]:
    """Return a realistic public showcase profile rendered at /coding/u/demo."""
    all_problems = get_all_problems()
    total_count = len(all_problems)
    easy_total = sum(1 for p in all_problems if str(p.get("difficulty", "")).lower() == "easy")
    med_total = sum(1 for p in all_problems if str(p.get("difficulty", "")).lower() == "medium")
    hard_total = max(1, total_count - easy_total - med_total)

    demo_solved_ids = [
        ("lru-cache-ops", "python", 34.2, "Dec 14, 2026"),
        ("merge-k-sorted-lists", "cpp", 18.6, "Dec 13, 2026"),
        ("coin-change-min", "python", 41.0, "Dec 12, 2026"),
        ("longest-substring-no-repeat", "javascript", 27.5, "Dec 11, 2026"),
        ("top-k-frequent-elements", "python", 29.1, "Dec 10, 2026"),
        ("max-subarray-sum", "python", 19.4, "Dec 09, 2026"),
        ("valid-parentheses", "javascript", 15.8, "Dec 08, 2026"),
        ("two-sum-indices", "python", 14.2, "Dec 07, 2026"),
    ]
    problem_map = {p["id"]: p for p in all_problems}
    solved_items = []
    for pid, lang, rt, solved_date in demo_solved_ids:
        prob = problem_map.get(pid) or {}
        solved_items.append(
            {
                "problem_id": pid,
                "title": str(prob.get("title") or pid.replace("-", " ").title()),
                "difficulty": str(prob.get("difficulty") or "Medium"),
                "tags": list(prob.get("tags") or ["Algorithms"])[:3],
                "language": lang,
                "runtime_ms": rt,
                "solved_ts": 0,
                "solved_date": solved_date,
                "solve_count": 1,
            }
        )

    easy_solved = min(10, easy_total)
    med_solved = min(6, med_total)
    hard_solved = min(2, hard_total)
    solved_total = easy_solved + med_solved + hard_solved

    return {
        "profile": {
            "handle": "demo",
            "display_name": "Alex Rivera",
            "initials": "AR",
            "headline": "Senior Backend & Distributed Systems Candidate · Python & C++",
            "github_url": "https://github.com/example-dev",
            "linkedin_url": "https://linkedin.com/in/alex-rivera-demo",
            "is_public": True,
            "updated_date": "Dec 14, 2026",
        },
        "progress": {
            "total": max(total_count, solved_total),
            "solved": solved_total,
            "attempted": 2,
            "pct": round((solved_total / max(1, total_count)) * 100),
            "by_difficulty": {
                "Easy": [easy_solved, easy_total],
                "Medium": [med_solved, med_total],
                "Hard": [hard_solved, hard_total],
            },
        },
        "summary": {
            "total": 26,
            "accepted": 22,
            "accept_rate": 84.6,
            "avg_runtime_ms": 25.4,
            "by_language": [
                {"language": "python", "total": 16, "accepted": 14, "accept_rate": 87.5},
                {"language": "javascript", "total": 6, "accepted": 5, "accept_rate": 83.3},
                {"language": "cpp", "total": 4, "accepted": 3, "accept_rate": 75.0},
            ],
            "recent": [],
        },
        "readiness": {"score": 86.4, "band": "High", "accept_rate": 84.6, "consistency": 100.0, "speed_score": 100.0},
        "streak_days": 9,
        "active_days": 14,
        "topics": [
            {"tag": "Hash Map", "attempts": 8, "accepted": 7, "accept_rate": 87.5, "mastery_score": 91.3, "level": "Strong"},
            {"tag": "Array", "attempts": 10, "accepted": 9, "accept_rate": 90.0, "mastery_score": 93.0, "level": "Strong"},
            {"tag": "DP", "attempts": 5, "accepted": 4, "accept_rate": 80.0, "mastery_score": 78.5, "level": "Strong"},
            {"tag": "Sliding Window", "attempts": 4, "accepted": 3, "accept_rate": 75.0, "mastery_score": 70.5, "level": "Developing"},
            {"tag": "Design", "attempts": 3, "accepted": 2, "accept_rate": 66.7, "mastery_score": 60.2, "level": "Developing"},
        ],
        "study_plans": [
            {"slug": "top-interview", "title": "Top Interview", "subtitle": "Must-know high-frequency questions", "total": 34, "solved": 12, "pct": 35},
            {"slug": "easy-starter", "title": "Easy Starter", "subtitle": "Build core fluency step by step", "total": 25, "solved": 10, "pct": 40},
            {"slug": "graphs-dp", "title": "Graphs & DP", "subtitle": "Master recursion, BFS/DFS & DP", "total": 18, "solved": 4, "pct": 22},
            {"slug": "arrays-window", "title": "Arrays & Window", "subtitle": "Two pointers, sliding window & maps", "total": 24, "solved": 11, "pct": 46},
            {"slug": "dsa-8-week", "title": "8-Week DSA Playlist", "subtitle": "Arrays to graphs, recursion, DP & timed mocks", "total": 52, "solved": 18, "pct": 35},
        ],
        "solved_items": solved_items,
    }
