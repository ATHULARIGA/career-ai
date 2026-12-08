"""Minimal idempotent migration adding simulator persistence columns and backfilling legacy interview state."""

from __future__ import annotations

import json
import os
import sys
from typing import Any

# Allow direct invocation: python scripts/migrate_interview_sessions.py
_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

import db.backend as db


def _infer_phase_from_history(history: list[Any], fallback_phase: str = "warmup") -> str:
    if not isinstance(history, list) or not history:
        return fallback_phase or "warmup"
    has_candidate = any(isinstance(t, dict) and t.get("speaker") == "candidate" for t in history)
    if not has_candidate:
        return "warmup"
    last_interviewer = next(
        (
            str(t.get("text") or "").lower()
            for t in reversed(history)
            if isinstance(t, dict) and t.get("speaker") == "interviewer"
        ),
        "",
    )
    # Match only the exact server-generated terminal reply from phase == "done",
    # not the questions_for_me fallback ("Great. Thanks for your time today — you'll hear back...")
    if (
        "thanks so much for your time today" in last_interviewer
        and "hear back from us within a few days" in last_interviewer
    ):
        return "done"
    if "great. thanks for your time today" in last_interviewer and "hear back from us" in last_interviewer:
        return "questions_for_me"
    if "any questions for me" in last_interviewer or "do you have any questions" in last_interviewer:
        return "closing"
    return "interview"


def _build_legacy_hiring_result(qa_history: list[Any], overall_score: float) -> dict[str, Any]:
    from services.interview.interview_feedback import hiring_decision

    scored_timeline = [
        {"overall": float(item["score"]), "score": float(item["score"])}
        for item in qa_history
        if isinstance(item, dict) and item.get("score") is not None
    ]
    if not scored_timeline and overall_score > 0:
        scored_timeline = [{"overall": float(overall_score), "score": float(overall_score)}]
    res = hiring_decision(scored_timeline)
    res.setdefault("curiosity_score", {"score": 5, "notes": ""})
    return res


def migrate_interview_sessions_columns() -> None:
    conn = db.get_conn()
    try:
        cur = conn.cursor()
        cols = db.list_columns(conn, "interview_sessions")
        additions = [
            ("chat_history_json", "TEXT"),
            ("finished", "INTEGER DEFAULT 0"),
            ("hiring_result_json", "TEXT"),
            ("config_json", "TEXT"),
            ("chat_phase", "TEXT DEFAULT 'warmup'"),
        ]
        for col_name, col_type in additions:
            if col_name not in cols:
                db.execute(cur, f"ALTER TABLE interview_sessions ADD COLUMN {col_name} {col_type}")
        conn.commit()

        # Backfill legacy rows only (rows without config_json), leaving partially scored and new-format sessions intact
        db.execute(
            cur,
            "SELECT session_id, overall_score, qa_history_json, chat_history_json, finished, hiring_result_json, chat_phase, config_json FROM interview_sessions",
        )
        rows = cur.fetchall()
        for row in rows:
            sid, score_val, raw_qa, raw_chat, is_fin, raw_hr, raw_phase, raw_cfg = row
            if raw_cfg and str(raw_cfg).strip():
                # New-format simulator session: preserve its current state untouched
                continue
            try:
                qa_list = json.loads(raw_qa) if raw_qa else []
            except Exception:
                qa_list = []
            try:
                chat_list = json.loads(raw_chat) if raw_chat else []
            except Exception:
                chat_list = []
            # Mark legacy rows finished when overall_score > 0 OR qa_history_json holds /interview/finish entries
            # (partial /evaluate rows have overall_score=0 and lack 'grading_unavailable'/'rubric' keys)
            has_finish_qa = isinstance(qa_list, list) and len(qa_list) > 0 and any(
                isinstance(item, dict) and ("grading_unavailable" in item or "rubric" in item)
                for item in qa_list
            )
            has_final_legacy_score = bool((score_val is not None and float(score_val) > 0) or has_finish_qa)
            if has_final_legacy_score and not is_fin:
                hr_json = raw_hr
                if not hr_json:
                    hr_json = json.dumps(_build_legacy_hiring_result(qa_list if isinstance(qa_list, list) else [], float(score_val or 0.0)))
                db.execute(
                    cur,
                    "UPDATE interview_sessions SET finished=1, chat_phase='done', hiring_result_json=? WHERE session_id=?",
                    (hr_json, sid),
                )
            elif not is_fin and isinstance(chat_list, list) and len(chat_list) > 0 and (raw_phase or "") in ("", "warmup"):
                inferred = _infer_phase_from_history(chat_list, str(raw_phase or "warmup"))
                if inferred != (raw_phase or ""):
                    db.execute(
                        cur,
                        "UPDATE interview_sessions SET chat_phase=? WHERE session_id=?",
                        (inferred, sid),
                    )
        conn.commit()
    finally:
        conn.close()


if __name__ == "__main__":
    migrate_interview_sessions_columns()
    print("interview_sessions columns migrated successfully.")
