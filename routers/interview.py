import asyncio
import datetime
import inspect
import json
import re
import uuid
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, Request, UploadFile
from fastapi.responses import (
    HTMLResponse,
    JSONResponse,
    RedirectResponse,
    Response,
)

from core import *
from core.security import require_ai_account
from core.database import (
    delete_user_cheatsheet,
    get_user_card_states,
    get_user_cheatsheets,
    save_card_feedback,
    save_user_card_states,
    save_user_cheatsheet,
    update_cheatsheet_revised,
)
from db.repositories.cheatsheets import get_global_cheatsheet_deck
from services.interview.blueprints import (
    build_plan,
    load_blueprint,
    load_deck,
    resolve_tech_key,
    score_jd_relevance,
)
from services.interview.cheatsheet_generator import (
    build_standalone_cheatsheet_html,
    bundled_cheatsheet_names,
    has_bundled_cheatsheet,
    compute_resume_hash,
    extract_technologies_from_resume,
    get_cheatsheet_for_technology,
)
from services.interview.ideal_generator import generate_ideal_answer
from services.interview.interview_engine import (
    candidate_turn_kind,
    clarify_interview_question,
    generate_interviewer_response,
    generate_opener,
    score_candidate_questions,
)
from services.interview.interview_feedback import analyze_answer, evaluate_answer_with_llm, hiring_decision

_DEFAULT_ANALYZE_ANSWER = analyze_answer

router = APIRouter()

@router.post("/interview/from-resume", response_class=HTMLResponse)
def interview_from_resume(request: Request, questions_json: str = Form("[]")):
    if not (request.session.get("user_email") or "").strip():
        request.session["interview_after_login"] = ""
        return RedirectResponse("/login", status_code=303)
    try:
        parsed = json.loads(questions_json or "[]")
        if not isinstance(parsed, list):
            parsed = []
    except Exception:
        parsed = []

    questions = [normalize_question(q) for q in parsed if str(q).strip()]
    if not questions:
        return templates.TemplateResponse(request=request, name="interview.html", context=interview_context_payload(request))

    request.session["questions"] = questions
    request.session["ideal"] = []
    request.session["current"] = 0
    request.session["answers"] = []
    request.session["scores"] = []
    request.session["timeline"] = []
    request.session["finished"] = False
    request.session["final_score"] = None
    request.session["hiring_result"] = None
    request.session["last_feedback"] = None
    request.session["next_followup"] = None
    request.session["chat_phase"] = "warmup"
    request.session["chat_topics_covered"] = 0

    import uuid as _uuid

    user_email = (request.session.get("user_email") or "").strip().lower()
    new_session_id = str(_uuid.uuid4())
    request.session["interview_id"] = new_session_id

    resume_report = get_latest_resume_report_for_user(user_email) or request.session.get("last_resume_report", {})
    resume_ctx = (resume_report.get("fixed_resume_md", "") or resume_report.get("resume_text", ""))[:2000]
    request.session.pop("resume_context", None)
    request.session.pop("last_resume_report", None)
    drill_config = {
        "topic": "Resume Focus",
        "role": "Role-based",
        "company": "",
        "round_type": "technical",
        "difficulty": "intermediate",
        "red_team": False,
        "max_rounds": len(questions),
        "skill_gaps": [],
        "resume_context": resume_ctx,
        "user_email": user_email,
        "fixed_questions": True,
        "drill_question": questions[0],
        "drill_questions": questions,
    }
    request.session["interview_config"] = {
        k: v for k, v in drill_config.items() if k not in ("resume_context", "drill_questions")
    }

    if user_email:
        db_conn = db.get_conn()
        try:
            cur = db_conn.cursor()
            db.execute(
                cur,
                "INSERT INTO interview_sessions (session_id, user_email, topic, difficulty, overall_score, qa_history_json, config_json, chat_phase, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (new_session_id, user_email, "Resume Focus", "intermediate", 0.0, "[]", json.dumps(drill_config), "warmup", int(time.time())),
            )
            db_conn.commit()
            log_event(
                "interview_started",
                "mock_interview",
                user_id=user_email,
                cohort="resume_drill",
                role=str(drill_config.get("role", "")),
                metadata={"topic": "Resume Focus", "difficulty": "intermediate", "source": "from_resume"},
            )
        finally:
            db_conn.close()

    return RedirectResponse(url=f"/interview?session_id={new_session_id}", status_code=303)

@router.get("/interview/new")
def new_interview(request: Request):
    keys_to_clear = [
        "questions", "ideal", "current", "answers", "scores",
        "timeline", "finished", "final_score", "hiring_result",
        "last_feedback", "next_followup", "interview_config",
        "interview_id", "chat_phase", "chat_topics_covered",
    ]
    for key in keys_to_clear:
        request.session.pop(key, None)
    return RedirectResponse(url="/interview", status_code=303)

import db.backend as db

_PHASE_RANK = {
    "warmup": 0,
    "interview": 1,
    "closing": 2,
    "questions_for_me": 3,
    "done": 4,
}


def _recover_legacy_cookie_state(
    request: Request,
    db_conn,
    session_id_val: str,
    session_email: str,
    *,
    raw_chat: Optional[str],
    is_finished: bool,
    saved_score: float,
    raw_hr: Optional[str],
    raw_cfg: Optional[str],
    db_phase: str,
    fallback_config: dict,
) -> tuple[bool, float, Optional[str], Optional[str], str]:
    """
    Atomically recover legacy phase or warmup-ended verdict from a matching signed session cookie.
    Never overwrites new-format/recovered rows (config_json present), already-finished rows,
    newer transcripts, or mismatched interview IDs/owners.
    """
    if is_finished or (raw_cfg and str(raw_cfg).strip()):
        return is_finished, saved_score, raw_hr, raw_cfg, db_phase

    cookie_sid = str(request.session.get("interview_id") or "").strip()
    if not cookie_sid or cookie_sid != str(session_id_val or "").strip():
        return is_finished, saved_score, raw_hr, raw_cfg, db_phase

    cookie_finished = request.session.get("finished") is True
    cookie_hr = request.session.get("hiring_result")
    cookie_phase = str(request.session.get("chat_phase") or "").strip()
    cfg_json = json.dumps(fallback_config if isinstance(fallback_config, dict) else {})

    cur = db_conn.cursor()
    if cookie_finished and isinstance(cookie_hr, dict):
        cookie_score = float(request.session.get("final_score") or 0.0)
        hr_json = json.dumps(cookie_hr)
        if raw_chat is None:
            db.execute(
                cur,
                "UPDATE interview_sessions SET finished=1, chat_phase='done', overall_score=?, hiring_result_json=?, config_json=? "
                "WHERE session_id=? AND user_email=? AND (finished IS NULL OR finished = 0) AND (config_json IS NULL OR config_json = '') AND chat_history_json IS NULL",
                (cookie_score, hr_json, cfg_json, session_id_val, session_email),
            )
        else:
            db.execute(
                cur,
                "UPDATE interview_sessions SET finished=1, chat_phase='done', overall_score=?, hiring_result_json=?, config_json=? "
                "WHERE session_id=? AND user_email=? AND (finished IS NULL OR finished = 0) AND (config_json IS NULL OR config_json = '') AND chat_history_json=?",
                (cookie_score, hr_json, cfg_json, session_id_val, session_email, raw_chat),
            )
        if getattr(cur, "rowcount", 0) == 1:
            db_conn.commit()
            return True, cookie_score, hr_json, cfg_json, "done"
        db_conn.rollback()
        return is_finished, saved_score, raw_hr, raw_cfg, db_phase

    current_rank = _PHASE_RANK.get(db_phase or "warmup", 0)
    cookie_rank = _PHASE_RANK.get(cookie_phase, -1)
    if cookie_rank > current_rank:
        if raw_chat is None:
            db.execute(
                cur,
                "UPDATE interview_sessions SET chat_phase=?, config_json=? "
                "WHERE session_id=? AND user_email=? AND (finished IS NULL OR finished = 0) AND (config_json IS NULL OR config_json = '') AND chat_history_json IS NULL",
                (cookie_phase, cfg_json, session_id_val, session_email),
            )
        else:
            db.execute(
                cur,
                "UPDATE interview_sessions SET chat_phase=?, config_json=? "
                "WHERE session_id=? AND user_email=? AND (finished IS NULL OR finished = 0) AND (config_json IS NULL OR config_json = '') AND chat_history_json=?",
                (cookie_phase, cfg_json, session_id_val, session_email, raw_chat),
            )
        if getattr(cur, "rowcount", 0) == 1:
            db_conn.commit()
            return False, saved_score, raw_hr, cfg_json, cookie_phase
        db_conn.rollback()

    return is_finished, saved_score, raw_hr, raw_cfg, db_phase


@router.post("/interview/start", response_class=JSONResponse)
async def interview_start(request: Request):
    """Called by the frontend on page load to get the opener message."""
    # Gap 1: auth check — user must own this session
    session_email = (request.session.get("user_email") or "").strip().lower()
    if not session_email:
        return JSONResponse({"error": "Sign in to resume your interview."}, status_code=401)

    try:
        body = await request.json()
    except Exception:
        body = {}
    if not isinstance(body, dict):
        body = {}

    config = request.session.get("interview_config", {})
    persona = str(config.get("persona", "Neutral"))
    req_interview_id = str(body.get("interview_id") or "").strip()
    session_id_val = req_interview_id or request.session.get("interview_id")

    if session_id_val:
        db_conn = db.get_conn()
        try:
            cur = db_conn.cursor()
            db.execute(
                cur,
                "SELECT chat_history_json, finished, overall_score, qa_history_json, hiring_result_json, config_json, chat_phase FROM interview_sessions WHERE session_id=? AND user_email=?",
                (session_id_val, session_email),
            )
            row = cur.fetchone()
            if row:
                raw_chat, is_finished, saved_score, raw_qa, raw_hr = row[0], bool(row[1]), float(row[2] or 0.0), row[3], row[4]
                raw_cfg = row[5] if len(row) > 5 else None
                db_phase = str((row[6] if len(row) > 6 else "") or "").strip()
                if raw_cfg:
                    try:
                        parsed_cfg = json.loads(raw_cfg)
                        if isinstance(parsed_cfg, dict):
                            config = parsed_cfg
                            persona = str(config.get("persona", "Neutral"))
                    except Exception:
                        pass
                else:
                    is_finished, saved_score, raw_hr, raw_cfg, db_phase = _recover_legacy_cookie_state(
                        request,
                        db_conn,
                        session_id_val,
                        session_email,
                        raw_chat=raw_chat,
                        is_finished=is_finished,
                        saved_score=saved_score,
                        raw_hr=raw_hr,
                        raw_cfg=raw_cfg,
                        db_phase=db_phase,
                        fallback_config=config if isinstance(config, dict) else {},
                    )
                try:
                    existing_history = json.loads(raw_chat) if raw_chat else []
                except Exception:
                    existing_history = []
                if is_finished:
                    try:
                        saved_qa = json.loads(raw_qa) if raw_qa else []
                    except Exception:
                        saved_qa = []
                    try:
                        saved_hr = json.loads(raw_hr) if raw_hr else {}
                    except Exception:
                        saved_hr = {}
                    return JSONResponse({
                        "resumed": True,
                        "finished": True,
                        "final_score": float(saved_score or 0.0),
                        "hiring_result": saved_hr if isinstance(saved_hr, dict) else {},
                        "qa_history": saved_qa if isinstance(saved_qa, list) else [],
                        "history": existing_history if isinstance(existing_history, list) else [],
                    })
                if isinstance(existing_history, list) and len(existing_history) > 0:
                    last_interviewer = next(
                        (
                            str(turn.get("text") or "")
                            for turn in reversed(existing_history)
                            if isinstance(turn, dict) and turn.get("speaker") == "interviewer" and turn.get("text")
                        ),
                        "",
                    )
                    reply = last_interviewer or str(existing_history[0].get("text") or "")
                    phase = db_phase or ("warmup" if req_interview_id else str(request.session.get("chat_phase") or "warmup"))
                    return JSONResponse({"reply": reply, "phase": phase, "resumed": True, "history": existing_history})
        except Exception as exc:
            logger.warning("interview_start DB read failed: %s", exc)
            return JSONResponse({"error": "Failed to load interview session. Please retry."}, status_code=503)
        finally:
            db_conn.close()

    opener = generate_opener(config, persona)

    if session_id_val:
        db_conn = db.get_conn()
        try:
            cur = db_conn.cursor()
            history = [{"speaker": "interviewer", "text": opener}]
            db.execute(
                cur,
                "UPDATE interview_sessions SET chat_history_json=? WHERE session_id=? AND user_email=? AND (chat_history_json IS NULL OR chat_history_json = '' OR chat_history_json = '[]')",
                (json.dumps(history), session_id_val, session_email),
            )
            db_conn.commit()
        except Exception as exc:
            db_conn.rollback()
            logger.warning("interview_start DB update failed: %s", exc)
        finally:
            db_conn.close()

    if not req_interview_id or req_interview_id == request.session.get("interview_id"):
        request.session["chat_phase"] = "warmup"
        request.session["chat_topics_covered"] = 0
    return JSONResponse({"reply": opener, "phase": "warmup"})


# ---------------------------------------------------------------------------
# Gap 2: helper — truncate history to opener + last N turns
# ---------------------------------------------------------------------------
def _trim_history(history: list[Any], keep_recent: int = 9) -> list[Any]:
    """Always keep the opener (turn 0) + the most recent keep_recent turns."""
    if len(history) <= keep_recent + 1:
        return history
    opener = history[:1]
    recent = history[-(keep_recent):]
    return opener + recent


def _summarize_trimmed_turns(history: list[Any], keep_recent: int = 9) -> str:
    """Summarize dropped middle turns so long sessions retain topic continuity."""
    if len(history) <= keep_recent + 1:
        return ""
    middle = history[1 : len(history) - keep_recent]
    notes: list[str] = []
    for turn in middle:
        if not isinstance(turn, dict) or turn.get("kind"):
            continue
        text = " ".join(str(turn.get("text") or "").split())
        if not text:
            continue
        speaker = turn.get("speaker")
        if speaker == "interviewer":
            notes.append(f"Q: {text[:110]}")
        elif speaker == "candidate":
            notes.append(f"A: {text[:80]}")
        if len(notes) >= 6:
            break
    return " | ".join(notes)[:550]


def _looks_like_candidate_question(message: str) -> bool:
    """Detect whether the candidate asked a closing question even without '?'."""
    text = " ".join((message or "").lower().replace("’", "'").split()).strip()
    if not text:
        return False
    declines = {
        "no", "nope", "none", "no questions", "no further questions",
        "nothing else", "i'm good", "i am good", "all good", "that's all",
        "nothing from my side", "no questions from my side", "thanks", "thank you",
    }
    stripped_punct = text.rstrip(".! ")
    if stripped_punct in declines or stripped_punct.startswith(("no, ", "nope, ", "no thanks", "not really")):
        return False
    if "?" in text:
        return True
    first_word = text.split(maxsplit=1)[0]
    if first_word in {"how", "what", "why", "where", "when", "who", "which", "can", "could", "would", "do", "does", "did", "is", "are", "will"}:
        return True
    return bool(re.search(r"\b(?:tell me|curious about|wonder|wondering|wanted to ask|ask about|explain how|what does|how does|how do|is there|are there)\b", text))


def _call_compatible(fn: Any, *args: Any, **kwargs: Any) -> Any:
    """Invoke fn passing extra context kwargs only when supported by its signature."""
    try:
        sig = inspect.signature(fn)
        params = sig.parameters
        if any(p.kind == inspect.Parameter.VAR_KEYWORD for p in params.values()):
            return fn(*args, **kwargs)
        filtered = {k: v for k, v in kwargs.items() if k in params}
        return fn(*args, **filtered)
    except (ValueError, TypeError):
        return fn(*args, **kwargs)


def _interview_questions(history: list[dict]) -> list[dict]:
    return [turn for turn in history if turn.get("speaker") == "interviewer" and not turn.get("kind")]


# ---------------------------------------------------------------------------
# Gap 3: explicit phase transition logic
# ---------------------------------------------------------------------------
def _next_phase(current_phase: str, topics_covered: int, max_rounds: int) -> str:
    """
    Phase machine:
      warmup            → interview  (after candidate's first response)
      interview         → closing    (after max_rounds topics covered)
      closing           → questions_for_me (after candidate submits their questions)
      questions_for_me  → done
      done              → done (terminal; reject further messages on the caller side)
    Edge: any other value maps to interview (graceful fallback)
    """
    if current_phase == "warmup":
        return "interview"
    if current_phase == "interview":
        if topics_covered >= max_rounds:
            return "closing"
        return "interview"
    if current_phase == "closing":
        return "questions_for_me"
    if current_phase == "questions_for_me":
        return "done"
    # Graceful fallback: e.g. "End Interview" clicked during warmup
    if current_phase in ("done",):
        return "done"
    return "interview"


@router.post("/interview/chat-json", response_class=JSONResponse)
async def interview_chat_json(request: Request):
    """Process one candidate turn and return next interviewer message."""
    # Gap 1: auth check
    session_email = (request.session.get("user_email") or "").strip().lower()
    if not session_email:
        return JSONResponse({"error": "Sign in to resume your interview."}, status_code=401)

    current_phase = request.session.get("chat_phase", "warmup")
    config = request.session.get("interview_config", {})
    persona = str(config.get("persona", "Neutral"))
    max_rounds = int(config.get("max_rounds", 5))

    try:
        body = await request.json()
    except Exception:
        return JSONResponse({"error": "invalid JSON body"}, status_code=400)

    candidate_message = str(body.get("message", "")).strip()
    # Gap 6: empty message → 400
    if not candidate_message:
        return JSONResponse({"error": "empty message"}, status_code=400)
    client_turn_id = str(body.get("client_turn_id") or "").strip()[:80]
    req_interview_id = str(body.get("interview_id") or "").strip()
    try:
        answer_time_sec = max(0.0, min(1800.0, float(body.get("answer_time_sec") or 0.0)))
    except (TypeError, ValueError):
        answer_time_sec = 0.0

    conversation_history = body.get("conversation_history", [])
    # Validate types to prevent injection of bad history shapes
    if not isinstance(conversation_history, list):
        conversation_history = []
    conversation_history = [t for t in conversation_history if isinstance(t, dict)]

    # Authoritative server-side transcript load: never let a stale/empty client array erase stored turns
    session_id_val = req_interview_id or request.session.get("interview_id")
    expected_raw = None
    has_session_row = False
    is_finished = False
    if session_id_val:
        db_conn = db.get_conn()
        try:
            cur = db_conn.cursor()
            db.execute(cur, "SELECT user_email, chat_history_json, finished, config_json, chat_phase FROM interview_sessions WHERE session_id=?", (session_id_val,))
            owner_row = cur.fetchone()
            if owner_row and owner_row[0] and owner_row[0].strip().lower() != session_email:
                return JSONResponse({"error": "forbidden"}, status_code=403)
            if owner_row:
                has_session_row = True
                expected_raw = owner_row[1] if len(owner_row) > 1 else None
                is_finished = bool(owner_row[2]) if len(owner_row) > 2 else False
                raw_cfg = owner_row[3] if len(owner_row) > 3 else None
                raw_db_phase = owner_row[4] if len(owner_row) > 4 else None
                db_phase = str(raw_db_phase or "").strip()
                expected_phase_raw = raw_db_phase
                if raw_cfg:
                    try:
                        parsed_cfg = json.loads(raw_cfg)
                        if isinstance(parsed_cfg, dict):
                            config = parsed_cfg
                            persona = str(config.get("persona", "Neutral"))
                            max_rounds = int(config.get("max_rounds", 5))
                    except Exception:
                        pass
                else:
                    is_finished, _, _, raw_cfg, db_phase = _recover_legacy_cookie_state(
                        request,
                        db_conn,
                        session_id_val,
                        session_email,
                        raw_chat=expected_raw,
                        is_finished=is_finished,
                        saved_score=0.0,
                        raw_hr=None,
                        raw_cfg=raw_cfg,
                        db_phase=db_phase,
                        fallback_config=config if isinstance(config, dict) else {},
                    )
                    if db_phase and db_phase != str(raw_db_phase or "").strip():
                        expected_phase_raw = db_phase
                if db_phase:
                    current_phase = db_phase
                elif req_interview_id:
                    current_phase = "warmup"
            if expected_raw:
                try:
                    stored_history = json.loads(expected_raw)
                except Exception:
                    stored_history = []
                if isinstance(stored_history, list) and len(stored_history) > 0:
                    conversation_history = [t for t in stored_history if isinstance(t, dict)]
                    if client_turn_id:
                        for idx, turn in enumerate(conversation_history):
                            if turn.get("speaker") == "candidate" and turn.get("client_turn_id") == client_turn_id:
                                reply_turn = (
                                    conversation_history[idx + 1]
                                    if idx + 1 < len(conversation_history)
                                    and conversation_history[idx + 1].get("speaker") == "interviewer"
                                    else None
                                )
                                if reply_turn is not None:
                                    prior_questions = _interview_questions(conversation_history[:idx])
                                    dedup_topics = max(0, sum(not q.get("follow_up") for q in prior_questions) - 1)
                                    if config.get("drill_questions") and turn.get("phase") in ("warmup", "interview") and not turn.get("kind"):
                                        dedup_topics = len(prior_questions)
                                    dedup_phase = "done" if is_finished else current_phase
                                    reply_txt = str(reply_turn.get("text") or "")
                                    if not req_interview_id or req_interview_id == request.session.get("interview_id"):
                                        request.session["chat_phase"] = dedup_phase
                                        request.session["chat_topics_covered"] = dedup_topics
                                    return JSONResponse({
                                        "reply": reply_txt,
                                        "phase": dedup_phase,
                                        "topics_covered": dedup_topics,
                                        "deduplicated": True,
                                    })
        except Exception as exc:
            logger.warning("interview_chat_json DB read failed: %s", exc)
            return JSONResponse({"error": "Failed to load interview session. Please retry."}, status_code=503)
        finally:
            db_conn.close()

    # Reject new replies after session is completed (after deduplication check above)
    if is_finished or current_phase == "done":
        return JSONResponse({"error": "session already completed", "phase": "done"}, status_code=400)

    kind = candidate_turn_kind(candidate_message)
    helping = current_phase in ("warmup", "interview") and kind != "answer"
    finish_for_feedback = current_phase in ("closing", "questions_for_me") and kind == "feedback_request"

    cand_turn = {"speaker": "candidate", "text": candidate_message, "phase": current_phase}
    if helping or finish_for_feedback:
        cand_turn["kind"] = kind
    elif answer_time_sec > 0:
        cand_turn["answer_time_sec"] = round(answer_time_sec, 1)
    if client_turn_id:
        cand_turn["client_turn_id"] = client_turn_id
    conversation_history.append(cand_turn)

    # Assistance remains in the transcript without counting as a new question.
    interviewer_turns = _interview_questions(conversation_history)
    topics_covered = max(0, sum(not q.get("follow_up") for q in interviewer_turns) - 1)

    next_phase = _next_phase(current_phase, topics_covered, max_rounds)
    drill_questions = config.get("drill_questions") or []
    next_drill_question = None
    if drill_questions and not helping and current_phase in ("warmup", "interview"):
        topics_covered = len(interviewer_turns)
        if topics_covered < len(drill_questions):
            next_drill_question = drill_questions[topics_covered]
            next_phase = "interview"
        else:
            next_phase = "closing"

    # Gap 2: truncate history before sending to AI (keep opener + last 9) and preserve topic summary
    trimmed = _trim_history(conversation_history, keep_recent=9)
    prior_summary = _summarize_trimmed_turns(conversation_history, keep_recent=9)

    follow_up = False
    if helping:
        next_phase = current_phase
        question = str(interviewer_turns[-1].get("text") or "") if interviewer_turns else generate_opener(config, persona)
        reply = await asyncio.to_thread(
            clarify_interview_question, trimmed, question, str(config.get("topic") or "the interview topic"), persona, kind,
        )
    elif finish_for_feedback:
        next_phase = "done"
        reply = "I'll score your interview and show feedback based on the answers you gave."
    elif next_phase == "done":
        reply = "Thanks for taking the time to talk today. Let's look at your feedback."
        if _looks_like_candidate_question(candidate_message):
            answer = await asyncio.to_thread(
                generate_interviewer_response,
                conversation_history=trimmed,
                config={**config, "user_email": session_email, "prior_summary": prior_summary},
                persona=persona,
                phase="questions_for_me",
            )
            reply = f"{answer}\n\n{reply}"
    elif next_drill_question is not None:
        reply = next_drill_question
    else:
        allow_probe = (
            current_phase == next_phase == "interview" and not drill_questions
            and bool(interviewer_turns) and not interviewer_turns[-1].get("follow_up")
        )
        reply = await asyncio.to_thread(
            generate_interviewer_response,
            conversation_history=trimmed,
            config={**config, "allow_probe": allow_probe, "user_email": session_email, "prior_summary": prior_summary},
            persona=persona,
            phase=next_phase,
        )

        follow_up = allow_probe and reply.startswith("FOLLOW_UP:")
        reply = reply.removeprefix("FOLLOW_UP:").strip()

    reply_turn = {"speaker": "interviewer", "text": reply}
    if follow_up:
        reply_turn["follow_up"] = True
    if helping:
        reply_turn["kind"] = kind
    conversation_history.append(reply_turn)

    # Persist full (un-trimmed) conversation to DB atomically with optimistic concurrency check
    if session_id_val and has_session_row:
        db_conn = db.get_conn()
        try:
            cur = db_conn.cursor()
            history_cond = "chat_history_json IS NULL" if expected_raw is None else "chat_history_json=?"
            phase_cond = "chat_phase IS NULL" if expected_phase_raw is None else "chat_phase=?"
            update_params = [json.dumps(conversation_history), next_phase, session_id_val, session_email]
            if expected_raw is not None:
                update_params.append(expected_raw)
            if expected_phase_raw is not None:
                update_params.append(expected_phase_raw)
            db.execute(
                cur,
                f"UPDATE interview_sessions SET chat_history_json=?, chat_phase=? WHERE session_id=? AND user_email=? AND (finished IS NULL OR finished = 0) AND {history_cond} AND {phase_cond}",
                tuple(update_params),
            )
            if cur.rowcount == 0:
                db.execute(cur, "SELECT finished FROM interview_sessions WHERE session_id=?", (session_id_val,))
                fin_row = cur.fetchone()
                db_conn.rollback()
                if fin_row and fin_row[0]:
                    return JSONResponse({"error": "session already completed", "phase": "done"}, status_code=400)
                return JSONResponse(
                    {"error": "Another reply was saved concurrently. Please refresh and retry."},
                    status_code=409,
                )
            db_conn.commit()
        except Exception as exc:
            try:
                db_conn.rollback()
            except Exception:
                pass
            logger.warning("interview_chat_json DB save failed: %s", exc)
            return JSONResponse({"error": "Failed to save your reply. Please retry."}, status_code=503)
        finally:
            db_conn.close()

    if not req_interview_id or req_interview_id == request.session.get("interview_id"):
        request.session["chat_phase"] = next_phase
        request.session["chat_topics_covered"] = topics_covered

    return JSONResponse({"reply": reply, "phase": next_phase, "topics_covered": topics_covered})


@router.post("/interview/finish", response_class=JSONResponse)
async def interview_finish(request: Request, db_conn=Depends(db.get_db_dep)):
    """Score the full conversation and return verdict + breakdown."""

    # Gap 1: auth check
    session_email = (request.session.get("user_email") or "").strip().lower()
    if not session_email:
        return JSONResponse({"error": "Sign in to resume your interview."}, status_code=401)

    config = request.session.get("interview_config", {})
    role = str(config.get("role", "Engineer"))
    company = str(config.get("company", "the company"))
    session_id_val = request.session.get("interview_id")

    try:
        body = await request.json()
    except Exception:
        body = {}

    req_interview_id = str(body.get("interview_id") or "").strip() if isinstance(body, dict) else ""
    session_id_val = req_interview_id or session_id_val

    conversation_history = body.get("conversation_history", []) if isinstance(body, dict) else []
    if not isinstance(conversation_history, list):
        conversation_history = []

    candidate_questions_text = str(body.get("candidate_questions", "") if isinstance(body, dict) else "").strip()

    # Authoritative transcript load & ownership check against DB before scoring
    expected_finish_raw = None
    has_finish_row = False
    used_saved_transcript = False
    if session_id_val:
        try:
            cur = db_conn.cursor()
            db.execute(
                cur,
                "SELECT user_email, chat_history_json, finished, overall_score, qa_history_json, hiring_result_json, config_json, chat_phase FROM interview_sessions WHERE session_id=?",
                (session_id_val,),
            )
            row = cur.fetchone()
            if row and row[0] and row[0].strip().lower() != session_email:
                return JSONResponse({"error": "forbidden"}, status_code=403)
            fin_is_finished = False
            fin_score = 0.0
            fin_qa = None
            fin_hr = None
            if row:
                has_finish_row = True
                expected_finish_raw = row[1] if len(row) > 1 else None
                fin_is_finished = bool(row[2]) if len(row) > 2 else False
                fin_score = float(row[3] or 0.0) if len(row) > 3 else 0.0
                fin_qa = row[4] if len(row) > 4 else None
                fin_hr = row[5] if len(row) > 5 else None
                raw_cfg = row[6] if len(row) > 6 else None
                fin_db_phase = str((row[7] if len(row) > 7 else "") or "").strip()
                if raw_cfg:
                    try:
                        parsed_cfg = json.loads(raw_cfg)
                        if isinstance(parsed_cfg, dict):
                            config = parsed_cfg
                            role = str(config.get("role", "Engineer"))
                            company = str(config.get("company", "the company"))
                    except Exception:
                        pass
                else:
                    fin_is_finished, fin_score, fin_hr, raw_cfg, _ = _recover_legacy_cookie_state(
                        request,
                        db_conn,
                        session_id_val,
                        session_email,
                        raw_chat=expected_finish_raw,
                        is_finished=fin_is_finished,
                        saved_score=fin_score,
                        raw_hr=fin_hr,
                        raw_cfg=raw_cfg,
                        db_phase=fin_db_phase,
                        fallback_config=config if isinstance(config, dict) else {},
                    )
            if fin_is_finished:
                try:
                    saved_qa = json.loads(fin_qa) if fin_qa else []
                except Exception:
                    saved_qa = []
                try:
                    saved_hr = json.loads(fin_hr) if fin_hr else {}
                except Exception:
                    saved_hr = {}
                saved_hr = saved_hr if isinstance(saved_hr, dict) else {}
                return JSONResponse({
                    "final_score": float(fin_score or 0.0),
                    "hiring_result": saved_hr,
                    "qa_history": saved_qa if isinstance(saved_qa, list) else [],
                    "questions_score": saved_hr.get("curiosity_score", {"score": 5, "notes": ""}),
                    "partial": False,
                })
            if expected_finish_raw:
                try:
                    stored_history = json.loads(expected_finish_raw)
                except Exception:
                    stored_history = []
                if isinstance(stored_history, list) and len(stored_history) > 0:
                    conversation_history = stored_history
                    used_saved_transcript = True
        except Exception as exc:
            logger.warning("interview_finish DB read failed: %s", exc)
            return JSONResponse({"error": "Failed to load interview transcript for scoring. Please retry."}, status_code=503)

    # Gap 6: graceful error on empty conversation
    if not conversation_history:
        return JSONResponse({
            "error": "no conversation to score",
            "final_score": 0.0,
            "hiring_result": {"decision": "No Hire", "confidence": "Low", "summary": "No interview data.", "panel_notes": []},
            "qa_history": [],
            "questions_score": {"score": 0, "notes": "No conversation provided."},
        }, status_code=200)

    # Extract candidate turns (ignore non-dict items)
    conversation_history = [t for t in conversation_history if isinstance(t, dict)]
    candidate_turns = [t for t in conversation_history if t.get("speaker") == "candidate"]
    closing_phases = ("closing", "questions_for_me")
    excluded_phases = (*closing_phases, "done")
    if used_saved_transcript and (not candidate_turns or any("phase" in turn for turn in candidate_turns)):
        candidate_questions_text = " ".join(
            str(turn.get("text") or "").strip()
            for turn in candidate_turns
            if turn.get("phase") in closing_phases and not turn.get("kind")
        ).strip()
    scorable_turns = [turn for turn in candidate_turns if turn.get("phase") not in excluded_phases and not turn.get("kind")]

    # Gap 5: wrap scoring in a timeout — if it exceeds 45s return partial results
    qa_history = []
    scored_timeline = []
    partial = False

    # Keep each technical question and its follow-up in one scored exchange.
    exchanges = []
    exchange = {"question": f"Tell me about your approach to {config.get('topic', 'General')}.",
                "clarifications": [], "answers": [], "answer_times": []}
    follow_up_question = None
    for turn in conversation_history:
        speaker = turn.get("speaker")
        kind = turn.get("kind")
        if speaker == "interviewer":
            if kind == "clarification":
                exchange["clarifications"].append(str(turn.get("text") or ""))
            elif not kind:
                if turn.get("follow_up"):
                    follow_up_question = turn.get("text", "")
                else:
                    if exchange["answers"]:
                        exchanges.append(exchange)
                    exchange = {"question": turn.get("text", ""), "clarifications": [], "answers": [], "answer_times": []}
                    follow_up_question = None
        elif speaker == "candidate" and not kind and turn.get("phase") not in excluded_phases:
            if follow_up_question:
                exchange["question"] += "\nFollow-up: " + follow_up_question
                follow_up_question = None
            elif exchange["answers"]:
                # Legacy transcripts can contain consecutive answers without a new interviewer turn.
                exchanges.append(exchange)
                exchange = {**exchange, "clarifications": list(exchange["clarifications"]), "answers": [], "answer_times": []}
            exchange["answers"].append(turn.get("text", ""))
            try:
                t_sec = float(turn.get("answer_time_sec") or 0.0)
            except (TypeError, ValueError):
                t_sec = 0.0
            if t_sec > 0:
                exchange["answer_times"].append(t_sec)
    if exchange["answers"]:
        exchanges.append(exchange)

    round_topic = str(config.get("topic") or "General")
    round_type_val = str(config.get("round_type") or "technical")
    diff_val = str(config.get("difficulty") or "intermediate")

    async def score_all():
        nonlocal partial
        deadline = asyncio.get_event_loop().time() + 45.0
        using_real_analyzer = analyze_answer is _DEFAULT_ANALYZE_ANSWER
        sem = asyncio.Semaphore(4)

        async def _prep_exchange(exch: dict[str, Any]) -> tuple[str, Any]:
            if asyncio.get_event_loop().time() > deadline:
                return "", None
            q_txt = exch["question"]
            if exch["clarifications"]:
                context = "\n\n".join(exch["clarifications"])
                q_txt = f"{q_txt}\n\nClarification given to the candidate:\n{context}"
            ans_txt = "\nAdditional detail: ".join(exch["answers"])
            async with sem:
                try:
                    ideal_val = await asyncio.to_thread(
                        _call_compatible,
                        generate_ideal_answer,
                        q_txt,
                        role=role,
                        difficulty=diff_val,
                        company=company,
                        round_type=round_type_val,
                    ) if q_txt else "N/A"
                except Exception:
                    ideal_val = ""
                llm_eval_val = None
                if using_real_analyzer and ans_txt.strip():
                    try:
                        llm_eval_val = await asyncio.to_thread(
                            evaluate_answer_with_llm,
                            q_txt,
                            ans_txt,
                            ideal_val or "",
                            round_type_val,
                            role,
                            diff_val,
                            company,
                            round_topic,
                        )
                    except Exception:
                        llm_eval_val = None
                return ideal_val, llm_eval_val

        precomputed = await asyncio.gather(*(_prep_exchange(ex) for ex in exchanges)) if exchanges else []

        for candidate_count, exchange in enumerate(exchanges, start=1):
            if asyncio.get_event_loop().time() > deadline:
                partial = True
                break

            last_interviewer_q = exchange["question"]
            answer = "\nAdditional detail: ".join(exchange["answers"])
            question_for_grading = last_interviewer_q
            if exchange["clarifications"]:
                context = "\n\n".join(exchange["clarifications"])
                question_for_grading += f"\n\nClarification given to the candidate:\n{context}"
            ideal, pre_llm_eval = precomputed[candidate_count - 1]
            ans_time_total = round(sum(exchange.get("answer_times") or []), 1)
            try:
                extra_kw: dict[str, Any] = {
                    "role": role,
                    "difficulty": diff_val,
                    "company": company,
                    "topic": round_topic,
                }
                if using_real_analyzer:
                    extra_kw["llm_eval"] = pre_llm_eval
                result = await asyncio.to_thread(
                    _call_compatible,
                    analyze_answer,
                    question=question_for_grading,
                    answer=answer,
                    ideal_answer=ideal,
                    round_type=round_type_val,
                    answer_time_sec=ans_time_total,
                    **extra_kw,
                )
            except Exception as exc:
                logger.warning("analyze_answer failed on round %s: %s", candidate_count, exc)
                result = {"overall": None, "rubric": {}, "strengths": [], "improvements": ["Automated grading unavailable for this answer."]}

            score = result.get("overall")
            qa_history.append({
                "round": candidate_count,
                "question": last_interviewer_q,
                "user_answer": answer,
                "ideal_answer": ideal,
                "score": score,
                "grading_unavailable": score is None,
                "rubric": result.get("rubric", {}),
                "strengths": result.get("strengths", []),
                "improvements": result.get("improvements", []),
                "weak_topics": result.get("weak_topics", []),
                "grading_method": result.get("grading_method", "heuristic"),
                "voice_pace": result.get("voice_pace", {}),
            })
            if score is not None:
                scored_timeline.append({"overall": score, "score": score})

    await score_all()
    if not scored_timeline and scorable_turns:
        return JSONResponse(
            {"error": "Grading is temporarily unavailable. Please retry scoring.",
             "qa_history": qa_history},
            status_code=503,
        )

    # Score questions-for-me
    q_score = {"score": 5, "notes": ""}
    if candidate_questions_text:
        try:
            q_score = await asyncio.to_thread(score_candidate_questions, candidate_questions_text, role, company)
        except Exception as exc:
            logger.warning("score_candidate_questions failed: %s", exc)

    # Final verdict
    total = sum(float(s.get("overall", s.get("score", 0))) for s in scored_timeline)
    count = max(1, len(scored_timeline))
    final_score = round(total / count, 1)
    hiring_result = hiring_decision(scored_timeline)
    hiring_result["curiosity_score"] = q_score

    # Save to DB atomically: reject if transcript changed or already finished while scoring
    if session_id_val and has_finish_row:
        try:
            cur = db_conn.cursor()
            if expected_finish_raw is None:
                db.execute(
                    cur,
                    "UPDATE interview_sessions SET qa_history_json=?, overall_score=?, finished=1, chat_phase='done', hiring_result_json=? WHERE session_id=? AND user_email=? AND (finished IS NULL OR finished = 0) AND chat_history_json IS NULL",
                    (json.dumps(qa_history), final_score, json.dumps(hiring_result), session_id_val, session_email),
                )
            else:
                db.execute(
                    cur,
                    "UPDATE interview_sessions SET qa_history_json=?, overall_score=?, finished=1, chat_phase='done', hiring_result_json=? WHERE session_id=? AND user_email=? AND (finished IS NULL OR finished = 0) AND chat_history_json=?",
                    (json.dumps(qa_history), final_score, json.dumps(hiring_result), session_id_val, session_email, expected_finish_raw),
                )
            if cur.rowcount == 0:
                db_conn.rollback()
                return JSONResponse({"error": "A new reply was saved while scoring. Please retry scoring."}, status_code=409)
            db_conn.commit()
            log_event(
                "interview_completed",
                "mock_interview",
                user_id=session_email,
                role=role,
                metadata={
                    "topic": round_topic,
                    "score": final_score,
                    "decision": (hiring_result or {}).get("decision", ""),
                    "source": "simulator_finish",
                },
            )
        except Exception as e:
            try:
                db_conn.rollback()
            except Exception:
                pass
            logger.warning("interview_finish DB save failed: %s", e)
            return JSONResponse({"error": "Failed to save interview verdict. Please retry."}, status_code=503)

    if not req_interview_id or req_interview_id == request.session.get("interview_id"):
        request.session["finished"] = True
        request.session["chat_phase"] = "done"
        request.session["final_score"] = final_score
        request.session["hiring_result"] = hiring_result

    return JSONResponse({
        "final_score": final_score,
        "hiring_result": hiring_result,
        "qa_history": qa_history,
        "questions_score": q_score,
        "partial": partial,  # Gap 5: flag to frontend if scoring was cut short
    })




@router.post("/generate", response_class=HTMLResponse)
def generate(
    request: Request,
    topic: str = Form(...),
    role: str = Form(""),
    company: str = Form(""),
    round_type: str = Form("technical"),
    difficulty: str = Form("intermediate"),
    persona: str = Form("Neutral"),
    max_rounds: int = Form(5),
    selected_resume: str = Form(""),
    db_conn = Depends(db.get_db_dep),
):
    if not (request.session.get("user_email") or "").strip():
        request.session["interview_after_login"] = ""
        return RedirectResponse("/login", status_code=303)
    start = time.time()
    is_premium = is_premium_user(request)
    max_rounds = max(3, min(8, int(max_rounds)))
    if persona == "Pressure Test" and not is_premium:
        return templates.TemplateResponse(
            request=request,
            name="interview.html",
            context=interview_context_payload(request, premium_notice="Pressure Test mode is Premium only."),
        )
    if max_rounds > 3 and not is_premium:
        return templates.TemplateResponse(
            request=request,
            name="interview.html",
            context=interview_context_payload(request, premium_notice="More than 3 rounds requires Premium."),
        )
    user_email = (request.session.get("user_email") or "").strip().lower()

    if selected_resume:
        request.session["selected_resume_id"] = selected_resume.strip()

    resume_report, resume_context, resolved_role = resolve_resume_context(
        selected_resume or request.session.get("selected_resume_id", ""),
        user_email,
        request,
    )
    role = role.strip() or resolved_role or ""

    if user_email and (role.strip() or company.strip() or topic.strip()):
        prior_memory = get_user_memory(user_email)
        save_user_memory(
            user_email,
            target_role=role or prior_memory.get("target_role", ""),
            target_company=company or prior_memory.get("target_company", ""),
            focus_area=topic or prior_memory.get("focus_area", ""),
        )
    gaps = resume_report.get("keyword_gaps", []) if isinstance(resume_report, dict) else []
    skill_gaps = [str(g.get("keyword", "")).strip() for g in gaps if isinstance(g, dict) and g.get("keyword")]
    past_weaknesses = get_user_weaknesses(user_email) if user_email else []
    skill_gaps = list(set(skill_gaps + past_weaknesses))[:5]

    target_count = max(1, min(3, max_rounds))
    seeded = bank_questions(topic=topic, role=role, round_type=round_type, limit=target_count)
    questions = [normalize_question(q) for q in seeded if str(q).strip()]
    deduped = []
    seen = set()
    for q in questions:
        key = q.lower()
        if key in seen:
            continue
        seen.add(key)
        deduped.append(q)
    questions = deduped[:target_count]
    if not questions:
        questions = [f"Tell me about your approach to {topic}."]

    session_id_val = str(uuid.uuid4())
    request.session["interview_id"] = session_id_val
    gen_config = {
        "topic": topic,
        "role": role,
        "company": company,
        "round_type": round_type,
        "difficulty": difficulty,
        "persona": persona,
        "max_rounds": max_rounds,
        "skill_gaps": skill_gaps,
        "resume_context": (resume_context or "")[:2000],
        "selected_resume_id": selected_resume or request.session.get("selected_resume_id", ""),
        "user_email": user_email,
        "fixed_questions": False,
    }
    if user_email:
        cur = db_conn.cursor()
        now = int(time.time())
        db.execute(
            cur,
            "INSERT INTO interview_sessions (session_id, user_email, topic, difficulty, overall_score, qa_history_json, config_json, chat_phase, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (session_id_val, user_email, topic, difficulty, 0.0, "[]", json.dumps(gen_config), "warmup", now),
        )
        db_conn.commit()

    request.session["questions"] = questions
    request.session["current"] = 0
    request.session["timeline"] = []
    request.session["finished"] = False
    request.session["final_score"] = None
    request.session["hiring_result"] = None
    request.session["last_feedback"] = None
    request.session["next_followup"] = None
    request.session["chat_phase"] = "warmup"
    request.session["chat_topics_covered"] = 0
    request.session.pop("resume_context", None)
    request.session.pop("last_resume_report", None)
    request.session["interview_config"] = {
        k: v for k, v in gen_config.items() if k not in ("resume_context", "user_email")
    }
    log_event(
        "interview_started",
        "mock_interview",
        cohort="unknown",
        role=role or "",
        metadata={
            "topic": topic,
            "company": company,
            "round_type": round_type,
            "difficulty": difficulty,
            "persona": persona,
            "max_rounds": max_rounds,
        },
    )
    log_model_health(
        "mock_interview_question_gen",
        "openai/gpt-4o-mini",
        success=True,
        latency_ms=(time.time() - start) * 1000.0,
    )

    return RedirectResponse(url=f"/interview?session_id={session_id_val}", status_code=303)

def _next_adaptive_difficulty(overall_score: float) -> str:
    if overall_score >= 8:
        return "advanced"
    if overall_score <= 5:
        return "beginner"
    return "intermediate"


def _append_next_question(request: Request, config: dict, questions: list, current: int, difficulty: str) -> list:
    if bool(config.get("fixed_questions", False)):
        return questions

    user_email = (request.session.get("user_email") or "").strip().lower()
    resume_report = get_latest_resume_report_for_user(user_email) if user_email else {}
    resume_context = (resume_report.get("fixed_resume_md", "") or resume_report.get("resume_text", ""))[:2000] if resume_report else ""
    next_q = generate_questions(
        topic=str(config.get("topic", "General")),
        role=str(config.get("role", "")),
        company=str(config.get("company", "")),
        round_type=str(config.get("round_type", "technical")),
        difficulty=difficulty,
        persona=str(config.get("persona", "Neutral")),
        skill_gaps=list(config.get("skill_gaps", [])),
        num_questions=1,
        resume_context=resume_context,
    )
    next_q = [normalize_question(q) for q in next_q if str(q).strip()]
    if not next_q:
        next_q = bank_questions(
            topic=str(config.get("topic", "General")),
            role=str(config.get("role", "")),
            round_type=str(config.get("round_type", "")),
            limit=1,
        )

    updated = list(questions) + ([next_q[0]] if next_q else [])
    for idx in range(min(current, len(updated))):
        if isinstance(updated[idx], str) and len(updated[idx]) > 35:
            updated[idx] = updated[idx][:32] + "..."
    request.session["questions"] = updated
    return updated


def _load_and_append_session_history(db_conn, session_id_val: Optional[str], round_entry: dict) -> list:
    if not session_id_val:
        return []
    cur = db_conn.cursor()
    db.execute(cur, "SELECT qa_history_json FROM interview_sessions WHERE session_id=?", (session_id_val,))
    row = cur.fetchone()
    if not row:
        return []
    try:
        history = json.loads(row[0])
    except Exception:
        history = []
    history.append(round_entry)
    return history


@router.post("/evaluate", response_class=HTMLResponse, dependencies=[Depends(require_ai_account)])
def evaluate(
    request: Request,
    question: str = Form(...),
    answer: str = Form(...),
    answer_time_sec: float = Form(0.0),
    db_conn=Depends(db.get_db_dep),
):
    start = time.time()
    request.session.pop("resume_versions", None)
    request.session.pop("audit_logs", None)

    questions = request.session.get("questions", [])
    if not questions:
        return templates.TemplateResponse(request=request, name="interview.html", context=interview_context_payload(request))

    current = request.session.get("current", 0)
    timeline = request.session.get("timeline", [])
    config = request.session.get("interview_config", {})
    max_rounds = int(config.get("max_rounds", max(len(questions), 5)))

    import concurrent.futures

    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
        future_ideal = executor.submit(generate_ideal_answer, question)
        future_followup = executor.submit(
            generate_follow_up,
            question=question,
            answer=answer,
            topic=str(config.get("topic", "General")),
            role=str(config.get("role", "")),
            round_type=str(config.get("round_type", "technical")),
            persona=str(config.get("persona", "Neutral")),
        )
        try:
            ideal_answer = future_ideal.result(timeout=10)
        except Exception as exc:
            print(f"IDEAL GENERATION ERROR: {exc}")
            ideal_answer = "Ideal answer unavailable. Explain your approach clearly with tradeoffs and impact."
        ideal_answer = normalize_question(ideal_answer)

        result = analyze_answer(
            question=question,
            answer=answer,
            ideal_answer=ideal_answer,
            round_type=str(config.get("round_type", "technical")),
            answer_time_sec=float(answer_time_sec or 0),
        )
        try:
            next_followup = future_followup.result(timeout=10)
        except Exception:
            next_followup = None

    timeline = timeline + [{"overall": result.get("overall", 0), "voice_pace": result.get("voice_pace", {})}]
    current += 1
    adaptive_difficulty = _next_adaptive_difficulty(float(result.get("overall", 0)))
    config["adaptive_difficulty"] = adaptive_difficulty
    request.session["current"] = current
    request.session["timeline"] = timeline
    request.session["interview_config"] = config
    request.session["next_followup"] = next_followup

    finished = current >= max_rounds
    final_score = float(request.session.get("final_score", 0) or 0)
    hiring_result = request.session.get("hiring_result")

    session_id_val = request.session.get("interview_id")
    round_entry = {
        "round": len(timeline),
        "question": question,
        "user_answer": answer,
        "ideal_answer": ideal_answer,
        "score": result.get("overall", 0),
        "feedback": result.get("improvements", ["Solid performance"])[0] if result.get("improvements") else "Solid performance",
    }
    full_history = _load_and_append_session_history(db_conn, session_id_val, round_entry)

    if not finished:
        questions = _append_next_question(request, config, questions, current, adaptive_difficulty)
    else:
        eval_timeline = full_history or timeline
        total = sum(float(s.get("overall", s.get("score", 0))) for s in eval_timeline)
        final_score = round(total / max(1, len(eval_timeline)), 1)
        hiring_result = hiring_decision(eval_timeline)
        request.session["final_score"] = final_score
        request.session["hiring_result"] = hiring_result
        request.session["finished"] = True
        current = max(0, min(current - 1, len(questions) - 1))
        request.session["current"] = current

    if session_id_val and full_history:
        cur = db_conn.cursor()
        db.execute(
            cur,
            "UPDATE interview_sessions SET qa_history_json=?, overall_score=? WHERE session_id=?",
            (json.dumps(full_history), final_score, session_id_val),
        )
        db_conn.commit()
        log_event(
            "interview_completed" if finished else "interview_progress",
            "mock_interview",
            role=str(config.get("role", "")),
            metadata={
                "topic": str(config.get("topic", "General")),
                "score": final_score,
                "decision": (hiring_result or {}).get("decision", ""),
            },
        )

    log_event("interview_round_scored", "mock_interview", role=str(config.get("role", "")), metadata={"round": current, "overall": result.get("overall", 0)})
    log_model_health("mock_interview_eval", "embedding+heuristics", success=True, latency_ms=(time.time() - start) * 1000.0)

    return templates.TemplateResponse(request=request, name="interview.html", context=interview_context_payload(
        request,
        questions=questions,
        current=current,
        feedback=result,
        finished=finished,
        final_score=final_score,
        hiring_result=hiring_result,
        next_followup=next_followup,
    ))
    
# BOOK CALL
def _build_gcal_url(topic: str, dt_str: str, link: str, brief: str, timezone_name: str = "") -> str:
    from urllib.parse import quote
    try:
        from services.booking.booking_db import to_utc_datetime

        dt_utc = to_utc_datetime(dt_str.strip(), timezone_name)
        dt_end_utc = dt_utc + datetime.timedelta(minutes=45)
        dates = f"{dt_utc.strftime('%Y%m%dT%H%M%SZ')}/{dt_end_utc.strftime('%Y%m%dT%H%M%SZ')}"
    except Exception:
        dates = ""
    details = f"Join Meeting: {link}\n\n{brief}"
    return (
        "https://calendar.google.com/calendar/render?action=TEMPLATE"
        f"&text={quote('ResuMate 1:1 Session - ' + topic)}"
        + (f"&dates={dates}" if dates else "")
        + f"&details={quote(details)}&location={quote(link)}"
    )


@router.post("/schedule", response_class=HTMLResponse)
def schedule(request: Request,
             background_tasks: BackgroundTasks,
             name: str = Form(...),
             email: str = Form(...),
             topic: str = Form(...),
             datetime: str = Form(...),
             outcome: str = Form(""),
             context_notes: str = Form(""),
             timezone: str = Form(""),
             website: str = Form("")):
    from urllib.parse import quote
    import datetime as dt_mod
    from services.booking.booking_db import get_bookings_for_user, is_slot_booked, to_utc_datetime

    user_email = (request.session.get("user_email") or "").strip().lower()
    prefill = {"name": name, "email": email, "topic": topic, "outcome": outcome}
    my_bookings = get_bookings_for_user(email=user_email, booking_ids=request.session.get("my_booking_ids", []))

    blocked, retry = is_rate_limited(request, "schedule_booking", identity=user_email or "anon", max_attempts=15, window_sec=300, block_sec=600)
    if blocked:
        return templates.TemplateResponse(
            request=request,
            name="book_call.html",
            status_code=429,
            context={"request": request, "error": f"Too many booking attempts. Try again in {retry}s.", "prefill": prefill, "my_bookings": my_bookings},
        )
    record_auth_failure(request, "schedule_booking", identity=user_email or "anon", window_sec=300)

    if (website or "").strip():
        log_event("honeypot_triggered", "mentorship", metadata={"ip": getattr(request.client, "host", "unknown")})
        return templates.TemplateResponse(request=request, name="book_call.html", context={"request": request, "error": "Request blocked.", "prefill": {}, "my_bookings": my_bookings})

    # Validate future time in booking timezone (with 5-min grace) and prevent double-booking
    try:
        parsed_utc = to_utc_datetime((datetime or "").strip(), timezone)
        if parsed_utc < (dt_mod.datetime.now(dt_mod.timezone.utc) - dt_mod.timedelta(minutes=5)):
            return templates.TemplateResponse(
                request=request,
                name="book_call.html",
                status_code=400,
                context={"request": request, "error": "Please select a future date and time.", "prefill": prefill, "my_bookings": my_bookings},
            )
    except ValueError:
        return templates.TemplateResponse(
            request=request,
            name="book_call.html",
            status_code=400,
            context={"request": request, "error": "Invalid date/time format.", "prefill": prefill, "my_bookings": my_bookings},
        )

    if is_slot_booked(datetime, timezone_name=timezone):
        return templates.TemplateResponse(
            request=request,
            name="book_call.html",
            status_code=409,
            context={"request": request, "error": "That time slot is already booked. Please choose another time.", "prefill": prefill, "my_bookings": my_bookings},
        )

    start = time.time()

    safe_topic = re.sub(r'[^a-zA-Z0-9]+', '-', topic.strip()).strip('-') or 'session'
    room = f"mock-{safe_topic}-{int(time.time())}"
    link = f"https://meet.jit.si/{room}"

    checklist = [
        "Bring one real project example with measurable impact.",
        f"Prepare one challenge around: {topic}.",
        f"Define success criteria: {outcome or 'clear interview improvement goal'}.",
        "Keep resume and JD open during the session.",
    ]
    action_plan = [
        "Revise two weak answers using STAR + metrics.",
        "Run one timed mock round within 48 hours.",
        "Update resume bullets based on mentor feedback.",
    ]
    brief = build_pre_session_brief(name, email, topic, datetime, outcome, context_notes, link)
    booking_id = save_booking(name, email, topic, datetime, link, outcome=outcome, context_notes=context_notes, brief=brief, timezone=timezone)
    if booking_id:
        my_ids = list(request.session.get("my_booking_ids") or [])
        if booking_id not in my_ids:
            my_ids.insert(0, booking_id)
        request.session["my_booking_ids"] = my_ids[:20]

    # User confirmation mail
    user_body = f"""
Your mentorship session is booked.

Date/Time: {datetime}{(' (' + timezone + ')') if timezone else ''}

Meeting Link:
{link}

Target Outcome:
{outcome or "Not provided"}

Pre-Session Brief:
{brief}

Prep Checklist:
- {checklist[0]}
- {checklist[1]}
- {checklist[2]}
- {checklist[3]}
"""
    import os as _os_mod
    if _os_mod.getenv("VERCEL") or _os_mod.getenv("AWS_LAMBDA_FUNCTION_NAME"):
        try:
            send_mail(email, link, "Mentorship Session Confirmed", user_body)
        except Exception:
            pass
    else:
        background_tasks.add_task(send_mail, email, link, "Mentorship Session Confirmed", user_body)

    mentor_notified = False
    log_event(
        "mentor_booking_created",
        "mentorship",
        user_id=email,
        role=topic,
        metadata={"name": name, "datetime": datetime, "outcome": outcome},
    )
    log_model_health("mentorship_booking", "app_internal", success=True, latency_ms=(time.time() - start) * 1000.0)

    my_bookings = get_bookings_for_user(email=user_email, booking_ids=request.session.get("my_booking_ids", []))
    rebook_url = f"/book-call?name={quote(name)}&email={quote(email)}&topic={quote(topic)}&outcome={quote(outcome)}"
    google_cal_url = _build_gcal_url(topic, datetime, link, brief, timezone_name=timezone)
    ics_url = f"/book-call/{booking_id}/ics" if booking_id else ""

    return templates.TemplateResponse(
        request=request,
        name="book_call.html",
        context={
            "request": request,
            "prefill": prefill,
            "link": link,
            "brief": brief,
            "checklist": checklist,
            "action_plan": action_plan,
            "mentor_notified": mentor_notified,
            "rebook_url": rebook_url,
            "google_cal_url": google_cal_url,
            "ics_url": ics_url,
            "my_bookings": my_bookings,
            "user_plan": current_user_plan(request),
            "user_role": request.session.get("user_role") or "user",
        },
    )


def _owns_booking(request: Request, booking: Any) -> bool:
    if not booking:
        return False
    b_id = booking.get("id") if isinstance(booking, dict) else booking[0]
    b_email = str((booking.get("email") if isinstance(booking, dict) else booking[2]) or "").strip().lower()
    user_email = str(request.session.get("user_email") or "").strip().lower()
    my_ids = [int(x) for x in (request.session.get("my_booking_ids") or []) if str(x).isdigit()]
    return (b_id in my_ids) or (bool(user_email) and user_email == b_email)


@router.get("/book-call/{booking_id}/ics")
def download_booking_ics(request: Request, booking_id: int):
    import re
    from services.booking.booking_db import get_booking, get_booking_timezone

    b = get_booking(booking_id)
    if not b:
        return Response("Booking not found", status_code=404)
    if not _owns_booking(request, b):
        return Response("Forbidden", status_code=403)
    raw_topic = b.get("topic") if isinstance(b, dict) else b[3]
    dt_raw = b.get("datetime") if isinstance(b, dict) else b[4]
    raw_link = b.get("link") if isinstance(b, dict) else b[5]
    raw_tz = (b.get("timezone") if isinstance(b, dict) else get_booking_timezone(booking_id)) or ""
    topic = re.sub(r"[\r\n]+", " ", str(raw_topic or "")).strip()
    link = re.sub(r"[\r\n]+", "", str(raw_link or "")).strip()
    try:
        from services.booking.booking_db import to_utc_datetime

        dt_utc = to_utc_datetime(str(dt_raw).strip(), str(raw_tz).strip())
        dt_end_utc = dt_utc + datetime.timedelta(minutes=45)
        dt_start_ics = dt_utc.strftime("%Y%m%dT%H%M%SZ")
        dt_end_ics = dt_end_utc.strftime("%Y%m%dT%H%M%SZ")
    except Exception:
        dt_start_ics = dt_end_ics = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    ics = "\r\n".join([
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//ResuMate//Mentorship//EN",
        "BEGIN:VEVENT",
        f"UID:resumate-booking-{booking_id}@resumate",
        f"DTSTAMP:{datetime.datetime.utcnow().strftime('%Y%m%dT%H%M%SZ')}",
        f"DTSTART:{dt_start_ics}",
        f"DTEND:{dt_end_ics}",
        f"SUMMARY:ResuMate 1:1 Session - {topic}",
        f"DESCRIPTION:Join Meeting: {link}",
        f"LOCATION:{link}",
        "END:VEVENT",
        "END:VCALENDAR",
        "",
    ])
    return Response(
        content=ics,
        media_type="text/calendar; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="resumate-session-{booking_id}.ics"'},
    )


@router.post("/book-call/{booking_id}/reschedule", response_class=RedirectResponse)
def reschedule_booking_route(request: Request, booking_id: int, new_datetime: str = Form(...)):
    from services.booking.booking_db import (
        get_booking,
        get_booking_timezone,
        is_slot_booked,
        reschedule_booking,
        to_utc_datetime,
    )

    b = get_booking(booking_id)
    if not b or not _owns_booking(request, b):
        return RedirectResponse("/book-call", status_code=303)

    tz_name = (b.get("timezone") if isinstance(b, dict) else get_booking_timezone(booking_id)) or ""
    clean_dt = (new_datetime or "").strip()
    try:
        parsed_utc = to_utc_datetime(clean_dt, tz_name)
        if parsed_utc < (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(minutes=5)):
            return RedirectResponse("/book-call", status_code=303)
    except ValueError:
        return RedirectResponse("/book-call", status_code=303)

    if not is_slot_booked(clean_dt, exclude_booking_id=booking_id, timezone_name=tz_name):
        reschedule_booking(booking_id, clean_dt)
    return RedirectResponse("/book-call", status_code=303)


@router.post("/book-call/{booking_id}/cancel", response_class=RedirectResponse)
def cancel_booking_route(request: Request, booking_id: int):
    from services.booking.booking_db import cancel_booking, get_booking

    b = get_booking(booking_id)
    if _owns_booking(request, b):
        cancel_booking(booking_id)
    return RedirectResponse("/book-call", status_code=303)


@router.get("/mindmap")
def mindmap_get_redirect():
    return RedirectResponse("/career-map", status_code=303)


@router.post("/mindmap", dependencies=[Depends(require_ai_account)])
def create_mindmap(request: Request, role: str = Form(...)):
    start = time.time()
    clean_role = (role or "").strip()
    blocked, retry = is_rate_limited(request, "mindmap", identity=(request.session.get("user_email") or "anon"), max_attempts=30, window_sec=60, block_sec=300)
    if blocked:
        return JSONResponse(content={"error": f"Rate limit exceeded. Try again in {retry}s."}, status_code=429)
    record_auth_failure(request, "mindmap", identity=(request.session.get("user_email") or "anon"), window_sec=60)

    # Pre-curated tracks cost 0 AI tokens and are free to explore without limit
    curated_keywords = ["python", "react", "frontend", "data scientist", "data science", "devops", "cloud architect"]
    is_curated = any(k in clean_role.lower() for k in curated_keywords)

    if not is_premium_user(request) and not is_curated:
        day_key = time.strftime("%Y-%m-%d")
        used_day = request.session.get("roadmap_day")
        used_count = int(request.session.get("roadmap_count", 0) or 0)
        if used_day != day_key:
            used_day = day_key
            used_count = 0
        if used_count >= 1:
            return JSONResponse(
                content={"error": "Custom roadmap generation is unavailable for the rest of today on your current plan.", "premium_required": True},
                status_code=403,
            )
        request.session["roadmap_day"] = used_day
        request.session["roadmap_count"] = used_count + 1
    try:
        user_email = (request.session.get("user_email") or "").strip().lower()
        if user_email and (role or "").strip():
            prior_memory = get_user_memory(user_email)
            save_user_memory(
                user_email,
                target_role=role,
                target_company=prior_memory.get("target_company", ""),
                focus_area=prior_memory.get("focus_area", ""),
            )
        data = generate_mindmap(role)
        log_event("roadmap_generated", "career_roadmap", role=role, metadata={"node_count": len(data.get("children", []))})
        log_model_health("career_roadmap", "openai/gpt-4o-mini", success=True, latency_ms=(time.time() - start) * 1000.0)
        return JSONResponse(content=data)
    except Exception as e:
        print(f"Error generating mindmap: {e}")
        log_event("roadmap_failed", "career_roadmap", role=role, metadata={"error": str(e)})
        log_model_health("career_roadmap", "openai/gpt-4o-mini", success=False, latency_ms=(time.time() - start) * 1000.0, fallback_used=True, error_message=str(e))
        from services.roadmap.mindmap_generator import get_curated_fallback
        fallback_data = get_curated_fallback(role)
        return JSONResponse(content=fallback_data, status_code=200)

@router.post("/skill-info", dependencies=[Depends(require_ai_account)])
def skill_info(request: Request, skill: str = Form(...)):
    blocked, retry = is_rate_limited(request, "skill_info", identity="anon", max_attempts=40, window_sec=60, block_sec=180)
    if blocked:
        return JSONResponse(content={"error": f"Rate limit exceeded. Try again in {retry}s."}, status_code=429)
    record_auth_failure(request, "skill_info", identity="anon", window_sec=60)
    from services.roadmap.mindmap_generator import get_skill_info
    try:
        info = get_skill_info(skill)
        return JSONResponse(content=info, status_code=200)
    except Exception as e:
        print(f"Skill info error: {e}")
        return JSONResponse(content={
            "description": f"Core competency in {skill} is essential for engineering workflows.",
            "resources": [
                {"label": f"{skill} Documentation", "url": f"https://www.google.com/search?q={skill}+documentation"}
            ]
        }, status_code=200)

@router.post("/interview/lifeline", dependencies=[Depends(require_ai_account)])
def get_lifeline(request: Request, question: str = Form(...)):
    user_email = (request.session.get("user_email") or "").strip().lower()
    blocked, retry = is_rate_limited(request, "lifeline", identity=user_email or "anon", max_attempts=30, window_sec=60, block_sec=180)
    if blocked:
        return JSONResponse(content={"error": f"Rate limit exceeded. Try again in {retry}s."}, status_code=429)
    record_auth_failure(request, "lifeline", identity=user_email or "anon", window_sec=60)
    resume_report = get_latest_resume_report_for_user(user_email) if user_email else {}
    if not resume_report:
        resume_report = request.session.get("last_resume_report", {})
    
    resume_context = ""
    if resume_report:
        sim = resume_report.get("recruiter_simulation", {})
        strengths = sim.get("strengths", [])
        if strengths:
            resume_context = "Candidate Strengths:\n- " + "\n- ".join(strengths)
        
        rewrites = resume_report.get("targeted_rewrites", [])
        if rewrites:
            bullets = [r.get("after") for r in rewrites if r.get("after")]
            if bullets:
                resume_context += "\n\nKey Achievements:\n- " + "\n- ".join(bullets[:3])
                
    hints = generate_lifeline_hints(question, resume_context=resume_context)
    return JSONResponse(content={"hints": hints})


# ---------------------------------------------------------------------------
# Technology Cheatsheet & Resume Selection Endpoints
# ---------------------------------------------------------------------------
@router.get("/api/interview/resumes", response_class=JSONResponse)
def api_interview_resumes(request: Request):
    """Returns all available resumes for selection and the active selection."""
    try:
        user_email = (request.session.get("user_email") or "").strip().lower()
        resumes = get_selectable_resumes_for_user(user_email, request)
        selected_id = request.session.get("selected_resume_id", "")
        available_ids = [r["id"] for r in resumes]
        if selected_id not in available_ids:
            selected_id = available_ids[0] if available_ids else "latest"
        return JSONResponse({
            "resumes": resumes,
            "selected_resume_id": selected_id,
        })
    except Exception as e:
        logger.exception("api_interview_resumes failed: %s", e)
        return JSONResponse({"error": "Failed to load resumes. Please try again."}, status_code=500)


@router.post("/api/interview/select-resume", response_class=JSONResponse, dependencies=[Depends(require_ai_account)])
async def api_interview_select_resume(request: Request):
    """Switches the active resume context and re-tailors technologies and cheat sheets."""
    try:
        try:
            body = await request.json()
        except Exception:
            return JSONResponse({"error": "Invalid JSON body"}, status_code=400)

        resume_id = str(body.get("resume_id", "")).strip()
        if not resume_id:
            return JSONResponse({"error": "resume_id is required"}, status_code=400)

        user_email = (request.session.get("user_email") or "").strip().lower()
        selectable = get_selectable_resumes_for_user(user_email, request)
        available_ids = [r["id"] for r in selectable]

        if resume_id == "__upload__":
            return JSONResponse({"error": "Upload option selected, please upload a file"}, status_code=400)

        if resume_id not in available_ids:
            return JSONResponse({"error": "Selected resume not found"}, status_code=404)

        request.session["selected_resume_id"] = resume_id
        report, resume_text, target_role = resolve_resume_context(resume_id, user_email, request)

        resume_techs = extract_technologies_from_resume(resume_text, report)
        active_tech = resume_techs[0] if resume_techs else "FastAPI"

        cheatsheet = await asyncio.to_thread(get_cheatsheet_for_technology, active_tech, resume_text=resume_text, target_role=target_role)

        attach_cheatsheet_progress(request, cheatsheet)

        return JSONResponse({
            "success": True,
            "selected_resume_id": resume_id,
            "target_role": target_role,
            "resume_technologies": resume_techs,
            "active_technology": active_tech,
            "cheatsheet": cheatsheet,
        })
    except Exception as e:
        logger.exception("api_interview_select_resume failed: %s", e)
        return JSONResponse({"error": f"Failed to switch resume: {e!s}"}, status_code=500)


@router.post("/api/interview/upload-resume", response_class=JSONResponse, dependencies=[Depends(require_ai_account)])
async def api_interview_upload_resume(
    request: Request,
    file: UploadFile = File(...),
    target_role: str = Form(""),
):
    """Uploads a new resume (PDF, TXT, TEX, MD), extracts text, sets it active, and returns tailored data."""
    try:
        filename = (file.filename or "uploaded_resume.pdf").strip()
        lower_name = filename.lower()

        from core.helpers import read_upload_bounded
        try:
            content = await read_upload_bounded(file, MAX_UPLOAD_BYTES)
        except ValueError as size_err:
            return JSONResponse({"error": str(size_err)}, status_code=413)
        if not content:
            return JSONResponse({"error": "The uploaded file was empty. Please select a valid resume."}, status_code=400)

        text = ""
        resume_type = "pdf"
        if lower_name.endswith(".pdf"):
            resume_type = "pdf"
            try:
                from services.resume.resume_parser import extract_text
                text = await asyncio.to_thread(extract_text, filename, content)
            except Exception as e:
                return JSONResponse({"error": f"Failed to parse PDF resume: {e!s}"}, status_code=400)
        elif lower_name.endswith((".tex", ".latex")):
            resume_type = "latex"
            try:
                raw_str = content.decode("utf-8", errors="ignore")
                from core.helpers import extract_text_from_latex
                text = extract_text_from_latex(raw_str)
            except Exception:
                text = content.decode("utf-8", errors="ignore")
        elif lower_name.endswith((".txt", ".md")):
            resume_type = "text"
            text = content.decode("utf-8", errors="ignore")
        else:
            return JSONResponse({"error": "Unsupported file format. Please upload a PDF, TXT, LaTeX, or Markdown file."}, status_code=400)

        if not text.strip():
            return JSONResponse({"error": "Could not extract readable text from the file. Please ensure it is not a scanned image."}, status_code=400)

        user_email = (request.session.get("user_email") or "").strip().lower()
        clean_title = filename.rsplit(".", 1)[0][:60]

        role = (target_role or "").strip()
        if not role:
            lowered = text.lower()
            if "data engineer" in lowered:
                role = "Data Engineer"
            elif "frontend" in lowered or "react" in lowered:
                role = "Frontend Developer"
            elif "backend" in lowered:
                role = "Backend Developer"
            elif "machine learning" in lowered or "data scientist" in lowered:
                role = "Machine Learning Engineer"
            elif "devops" in lowered or "cloud" in lowered:
                role = "DevOps Engineer"
            else:
                role = "Software Engineer"

        from core.database import save_user_resume
        new_saved_id = 0
        if user_email:
            try:
                new_saved_id = save_user_resume(
                    user_email=user_email,
                    title=clean_title,
                    resume_type=resume_type,
                    raw_content=text,
                    target_role=role,
                )
            except Exception as e:
                logger.warning("Failed to save user resume to db: %s", e)

        resume_id = f"saved_{new_saved_id}" if new_saved_id else f"uploaded_{uuid.uuid4().hex[:8]}"

        request.session["interview_uploaded_resume"] = {
            "id": resume_id,
            "title": clean_title,
            "text": text[:1500],
            "target_role": role,
        }
        request.session["selected_resume_id"] = resume_id

        resume_techs = extract_technologies_from_resume(text, {"resume_text": text, "target_role": role})
        active_tech = resume_techs[0] if resume_techs else "FastAPI"
        cheatsheet = await asyncio.to_thread(get_cheatsheet_for_technology, active_tech, resume_text=text, target_role=role)
        attach_cheatsheet_progress(request, cheatsheet)

        selectable = get_selectable_resumes_for_user(user_email, request)

        return JSONResponse({
            "success": True,
            "selected_resume_id": resume_id,
            "title": clean_title,
            "target_role": role,
            "resumes": selectable,
            "resume_technologies": resume_techs,
            "active_technology": active_tech,
            "cheatsheet": cheatsheet,
        })
    except Exception as e:
        logger.exception("api_interview_upload_resume failed: %s", e)
        return JSONResponse({"error": f"Failed to upload resume: {e!s}"}, status_code=500)


@router.delete("/api/interview/resume", response_class=JSONResponse, dependencies=[Depends(require_ai_account)])
def api_interview_delete_resume(request: Request, resume_id: str = ""):
    """Deletes an uploaded or saved resume from the interview/cheatsheet selector and re-tailors to the next available resume."""
    try:
        target_id = (resume_id or "").strip()
        if not target_id or target_id == "__upload__":
            return JSONResponse({"error": "Invalid resume_id"}, status_code=400)

        user_email = (request.session.get("user_email") or "").strip().lower()
        deleted = False

        uploaded = request.session.get("interview_uploaded_resume")
        if isinstance(uploaded, dict) and uploaded.get("id") == target_id:
            request.session.pop("interview_uploaded_resume", None)
            deleted = True

        if target_id.startswith("saved_"):
            if not user_email:
                return JSONResponse({"error": "Sign in to delete saved resumes."}, status_code=401)
            try:
                raw_id = int(target_id[len("saved_"):])
            except ValueError:
                return JSONResponse({"error": "Invalid saved resume id"}, status_code=400)
            from core.database import delete_user_saved_resume

            if delete_user_saved_resume(raw_id, user_email):
                deleted = True

        if not deleted:
            return JSONResponse({"error": "Resume not found or could not be deleted."}, status_code=404)

        selectable = get_selectable_resumes_for_user(user_email, request)
        next_id = selectable[0]["id"] if selectable else ""
        request.session["selected_resume_id"] = next_id

        resume_report, resume_text, target_role = resolve_resume_context(next_id, user_email, request)
        resume_techs = extract_technologies_from_resume(resume_text, resume_report) if resume_text else [
            "FastAPI", "Python", "PostgreSQL", "Docker", "React"
        ]
        active_tech = resume_techs[0] if resume_techs else "FastAPI"
        cheatsheet = get_cheatsheet_for_technology(active_tech, resume_text=resume_text, target_role=target_role)
        attach_cheatsheet_progress(request, cheatsheet)

        return JSONResponse({
            "success": True,
            "deleted_resume_id": target_id,
            "selected_resume_id": next_id,
            "target_role": target_role,
            "resumes": selectable,
            "resume_technologies": resume_techs,
            "active_technology": active_tech,
            "cheatsheet": cheatsheet,
        })
    except Exception as e:
        logger.exception("api_interview_delete_resume failed: %s", e)
        return JSONResponse({"error": f"Failed to delete resume: {e!s}"}, status_code=500)


@router.get("/api/interview/technologies", response_class=JSONResponse)
def api_interview_technologies(request: Request, resume_id: str = ""):
    """Returns detected resume technologies, saved custom technologies, and user role."""
    if not (request.session.get("user_email") or "").strip():
        if resume_id.strip():
            return JSONResponse({"error": "Selected resume not found"}, status_code=404)
        return JSONResponse({
            "resume_technologies": bundled_cheatsheet_names(), "custom_technologies": [],
            "saved_revised": {}, "target_role": "", "selected_resume_id": "", "has_resume": False,
        })
    try:
        user_email = (request.session.get("user_email") or "").strip().lower()
        selected_id = resume_id.strip() or request.session.get("selected_resume_id", "")
        if resume_id.strip():
            selectable_ids = [r["id"] for r in get_selectable_resumes_for_user(user_email, request)]
            if selected_id not in selectable_ids:
                return JSONResponse({"error": "Resume not found or access denied"}, status_code=404)
        resume_report, resume_text, target_role = resolve_resume_context(selected_id, user_email, request)

        resume_techs = extract_technologies_from_resume(resume_text, resume_report)
        excluded = request.session.get("excluded_technologies", [])
        if excluded:
            resume_techs = [t for t in resume_techs if t.lower() not in [x.lower() for x in excluded]]

        saved_records = get_user_cheatsheets(user_email) if user_email else request.session.get("session_custom_cheatsheets", [])
        custom_techs = [c["tech_name"] for c in saved_records if isinstance(c, dict) and c.get("is_custom") and c.get("tech_name") and c["tech_name"].lower() not in [x.lower() for x in excluded]]
        saved_revised = {c["tech_name"]: c.get("revised_indices", []) for c in saved_records if isinstance(c, dict) and c.get("tech_name")}

        for tech in resume_techs:
            if tech not in saved_revised:
                session_revised = request.session.get(f"revised_{tech.lower()}", [])
                if session_revised:
                    saved_revised[tech] = session_revised

        return JSONResponse({
            "resume_technologies": resume_techs,
            "custom_technologies": custom_techs,
            "saved_revised": saved_revised,
            "target_role": target_role,
            "selected_resume_id": selected_id,
            "has_resume": bool(resume_text),
        })
    except Exception as e:
        logger.exception("api_interview_technologies failed: %s", e)
        return JSONResponse({"error": "Failed to load technologies. Please try again."}, status_code=500)


@router.get("/api/interview/cheatsheet", response_class=JSONResponse)
def api_interview_cheatsheet(request: Request, tech: str = "", resume_id: str = "", force_ai: bool = False):
    """Returns the interview cheat sheet for a specific technology, tailored for the resume."""
    if not (request.session.get("user_email") or "").strip():
        if resume_id.strip():
            return JSONResponse({"error": "Selected resume not found"}, status_code=404)
        if not tech.strip():
            return JSONResponse({"error": "Technology name is required"}, status_code=400)
        if force_ai or not has_bundled_cheatsheet(tech):
            return JSONResponse({"error": "Sign in to generate a tailored deck."}, status_code=401)
        deck = get_cheatsheet_for_technology(tech, allow_ai=False)
        state_key = deck["tech_name"].lower()
        deck["revised_indices"] = request.session.get(f"revised_{state_key}", [])
        deck["card_states"] = dict(request.session.get(f"study_{state_key}", {}))
        return JSONResponse(deck)
    try:
        tech_name = tech.strip()
        if not tech_name:
            return JSONResponse({"error": "Technology name is required"}, status_code=400)

        user_email = (request.session.get("user_email") or "").strip().lower()
        selected_id = resume_id.strip() or request.session.get("selected_resume_id", "")
        if resume_id.strip():
            selectable_ids = [r["id"] for r in get_selectable_resumes_for_user(user_email, request)]
            if selected_id not in selectable_ids:
                return JSONResponse({"error": "Resume not found or access denied"}, status_code=404)
        resume_report, resume_text, target_role = resolve_resume_context(selected_id, user_email, request)

        saved_records = get_user_cheatsheets(user_email) if user_email else request.session.get("session_custom_cheatsheets", [])
        revised_indices = []
        cached_payload = None
        was_custom = False
        current_resume_hash = compute_resume_hash(resume_text) if resume_text else ""

        for rec in saved_records:
            if rec.get("tech_name", "").lower() == tech_name.lower():
                revised_indices = rec.get("revised_indices", [])
                was_custom = bool(rec.get("is_custom"))
                cs_obj = rec.get("cheatsheet")
                if (
                    not force_ai
                    and isinstance(cs_obj, dict)
                    and cs_obj.get("cards")
                    and cs_obj.get("source") != "template"
                    and cs_obj.get("deck_version", 1) >= 4
                    and len(cs_obj.get("cards", [])) >= 12
                    and cs_obj.get("resume_hash", "") == current_resume_hash
                ):
                    cached_payload = dict(cs_obj)
                break

        if not revised_indices:
            revised_indices = request.session.get(f"revised_{tech_name.lower()}", [])

        if cached_payload:
            payload = cached_payload
        else:
            payload = get_cheatsheet_for_technology(
                tech_name, resume_text=resume_text, target_role=target_role, force_ai=force_ai
            )
            if user_email:
                if payload.get("source") in ("curated", "ai_generated"):
                    save_user_cheatsheet(user_email, payload["tech_name"], payload, is_custom=was_custom, revised_indices=revised_indices)
            else:
                # Keep session cookie compact: store only lightweight metadata, not the full deck
                request.session[f"revised_{payload['tech_name'].lower()}"] = revised_indices

        payload["revised_indices"] = revised_indices
        card_states = (
            get_user_card_states(user_email, payload["tech_name"])
            if user_email
            else dict(request.session.get(f"study_{payload['tech_name'].lower()}", {}))
        )
        # Mock Interview -> Cheatsheet loop: flag cards matching past mock weaknesses as missed
        if user_email:
            weaknesses = [str(w).lower() for w in (get_user_weaknesses(user_email) or []) if w]
            if weaknesses:
                for sc in payload.get("structured_cards") or []:
                    cid = sc.get("id", "")
                    if not cid or card_states.get(cid) in ("got_it", "shaky"):
                        continue
                    hay = f"{sc.get('title', '')} {sc.get('category', '')}".lower()
                    if any(w in hay for w in weaknesses):
                        card_states[cid] = "missed"
        payload["card_states"] = card_states
        payload["selected_resume_id"] = selected_id
        return JSONResponse(payload)
    except Exception as e:
        logger.exception("api_interview_cheatsheet failed: %s", e)
        return JSONResponse({"error": f"Failed to load cheat sheet: {e!s}"}, status_code=500)


@router.post("/api/interview/cheatsheet/add", response_class=JSONResponse, dependencies=[Depends(require_ai_account)])
async def api_interview_cheatsheet_add(request: Request):
    """Adds a custom technology and generates its cheat sheet tailored to the candidate."""
    try:
        user_email = (request.session.get("user_email") or "").strip().lower()
        blocked, retry = is_rate_limited(
            request,
            "cheatsheet_add",
            identity=user_email or "anon",
            max_attempts=25,
            window_sec=300,
            block_sec=300,
        )
        if blocked:
            return JSONResponse({"error": f"Rate limit exceeded. Try again in {retry}s."}, status_code=429)

        try:
            body = await request.json()
        except Exception:
            return JSONResponse({"error": "Invalid JSON body"}, status_code=400)

        tech_name = str(body.get("tech", "")).strip()
        if not tech_name or len(tech_name) > 60:
            return JSONResponse({"error": "Technology name must be between 1 and 60 characters"}, status_code=400)

        clean_tech = re.sub(r"[^\w\s\.\+\#\-\/]", "", tech_name).strip()
        if not clean_tech:
            return JSONResponse({"error": "Invalid technology name"}, status_code=400)

        user_email = (request.session.get("user_email") or "").strip().lower()
        selected_id = str(body.get("resume_id", "")).strip() or request.session.get("selected_resume_id", "")
        resume_report, resume_text, target_role = resolve_resume_context(selected_id, user_email, request)

        payload = await asyncio.to_thread(get_cheatsheet_for_technology, clean_tech, resume_text=resume_text, target_role=target_role)
        payload["revised_indices"] = []
        payload["selected_resume_id"] = selected_id

        # Re-enable if previously excluded
        excluded = request.session.get("excluded_technologies", [])
        if clean_tech.lower() in [x.lower() for x in excluded]:
            request.session["excluded_technologies"] = [x for x in excluded if x.lower() != clean_tech.lower()]

        if payload.get("source") in ("curated", "ai_generated"):
            if user_email:
                save_user_cheatsheet(user_email, payload["tech_name"], payload, is_custom=True, revised_indices=[])
            else:
                session_custom = request.session.get("session_custom_cheatsheets", [])
                filtered = [c for c in session_custom if c.get("tech_name", "").lower() != payload["tech_name"].lower()]
                filtered.append({
                    "tech_name": payload["tech_name"],
                    "is_custom": True,
                })
                request.session["session_custom_cheatsheets"] = filtered

        return JSONResponse(payload)
    except Exception as e:
        logger.exception("api_interview_cheatsheet_add failed: %s", e)
        return JSONResponse({"error": f"Failed to generate cheat sheet: {e!s}"}, status_code=500)


@router.post("/api/interview/cheatsheet/revise", response_class=JSONResponse)
async def api_interview_cheatsheet_revise(request: Request):
    """Updates revision status for a card in a technology cheat sheet."""
    try:
        try:
            body = await request.json()
        except Exception:
            return JSONResponse({"error": "Invalid JSON body"}, status_code=400)

        tech_name = str(body.get("tech", "")).strip()
        card_index = body.get("card_index")
        revised = bool(body.get("revised", True))

        if not tech_name or card_index is None:
            return JSONResponse({"error": "Technology name and card_index are required"}, status_code=400)

        try:
            idx = int(card_index)
        except (ValueError, TypeError):
            return JSONResponse({"error": "card_index must be an integer"}, status_code=400)

        user_email = (request.session.get("user_email") or "").strip().lower()

        if user_email:
            records = get_user_cheatsheets(user_email)
            curr_indices = []
            found = False
            for rec in records:
                if rec.get("tech_name", "").lower() == tech_name.lower():
                    curr_indices = list(rec.get("revised_indices", []))
                    found = True
                    break
            if revised:
                if idx not in curr_indices:
                    curr_indices.append(idx)
            else:
                if idx in curr_indices:
                    curr_indices.remove(idx)

            if found:
                update_cheatsheet_revised(user_email, tech_name, curr_indices)
            else:
                save_user_cheatsheet(user_email, tech_name, {}, is_custom=False, revised_indices=curr_indices)
        else:
            key = f"revised_{tech_name.lower()}"
            curr_indices = list(request.session.get(key, []))
            if revised:
                if idx not in curr_indices:
                    curr_indices.append(idx)
            else:
                if idx in curr_indices:
                    curr_indices.remove(idx)
            request.session[key] = curr_indices

        return JSONResponse({"success": True, "tech": tech_name, "revised_indices": curr_indices})
    except Exception as e:
        logger.exception("api_interview_cheatsheet_revise failed: %s", e)
        return JSONResponse({"error": f"Failed to update revision status: {e!s}"}, status_code=500)


@router.post("/api/interview/cheatsheet/rate", response_class=JSONResponse)
async def api_interview_cheatsheet_rate(request: Request):
    """Stores active-recall study rating (missed | shaky | got_it) per stable card_id."""
    try:
        body = await request.json()
    except Exception:
        return JSONResponse({"error": "Invalid JSON body"}, status_code=400)

    tech_name = str(body.get("tech", "")).strip()
    card_id = str(body.get("card_id", "")).strip()
    rating = str(body.get("rating", "")).strip().lower()
    card_index = body.get("card_index")
    if not tech_name or not card_id or rating not in ("missed", "shaky", "got_it"):
        return JSONResponse({"error": "tech, card_id, and valid rating (missed|shaky|got_it) required"}, status_code=400)

    user_email = (request.session.get("user_email") or "").strip().lower()
    if user_email:
        states = get_user_card_states(user_email, tech_name)
        states[card_id] = rating
        save_user_card_states(user_email, tech_name, states)
    else:
        skey = f"study_{tech_name.lower()}"
        states = dict(request.session.get(skey, {}))
        states[card_id] = rating
        request.session[skey] = states

    # Keep legacy revised_indices synced for got_it
    revised_indices = None
    if card_index is not None:
        try:
            idx = int(card_index)
            if user_email:
                records = get_user_cheatsheets(user_email)
                curr = []
                found = False
                for rec in records:
                    if rec.get("tech_name", "").lower() == tech_name.lower():
                        curr = list(rec.get("revised_indices", []))
                        found = True
                        break
                if rating == "got_it" and idx not in curr:
                    curr.append(idx)
                elif rating != "got_it" and idx in curr:
                    curr.remove(idx)
                if found:
                    update_cheatsheet_revised(user_email, tech_name, curr)
                elif curr:
                    save_user_cheatsheet(user_email, tech_name, {}, is_custom=False, revised_indices=curr)
                revised_indices = curr
            else:
                rkey = f"revised_{tech_name.lower()}"
                curr = list(request.session.get(rkey, []))
                if rating == "got_it" and idx not in curr:
                    curr.append(idx)
                elif rating != "got_it" and idx in curr:
                    curr.remove(idx)
                request.session[rkey] = curr
                revised_indices = curr
        except (ValueError, TypeError):
            pass

    return JSONResponse({"success": True, "card_states": states, "revised_indices": revised_indices})


@router.post("/api/interview/cheatsheet/plan", response_class=JSONResponse)
async def api_interview_cheatsheet_plan(request: Request):
    """Builds a time-boxed study plan for a technology blueprint."""
    try:
        body = await request.json()
    except Exception:
        return JSONResponse({"error": "Invalid JSON body"}, status_code=400)

    tech_name = str(body.get("tech", "")).strip()
    try:
        minutes = max(10, min(600, int(body.get("minutes_available", 60))))
    except (ValueError, TypeError):
        return JSONResponse({"error": "minutes_available must be an integer"}, status_code=400)
    level = str(body.get("level", "senior")).strip().lower()
    jd_text = str(body.get("jd_text", "")).strip()
    norm_key = resolve_tech_key(tech_name)
    user_email = (request.session.get("user_email") or "").strip().lower()
    bp = None
    cards: list[dict[str, Any]] = []

    saved_ai_cards: list[dict[str, Any]] = []
    if user_email:
        for rec in get_user_cheatsheets(user_email):
            if rec.get("tech_name", "").lower() == tech_name.lower():
                cs_obj = rec.get("cheatsheet") or {}
                if cs_obj.get("source") == "ai_generated" and cs_obj.get("structured_cards"):
                    saved_ai_cards = list(cs_obj.get("structured_cards") or [])
                break

    if saved_ai_cards and has_bundled_cheatsheet(tech_name):
        # User regenerated a curated deck with new AI topic IDs; align plan IDs to their deck.
        cards = saved_ai_cards
    else:
        bp = load_blueprint(norm_key)
        dk = load_deck(norm_key) if bp else None
        cards = list((dk or {}).get("cards") or [])

    if not bp or not cards:
        global_entry = get_global_cheatsheet_deck(norm_key)
        if not global_entry and tech_name.strip().lower() != norm_key:
            global_entry = get_global_cheatsheet_deck(tech_name.strip().lower())
        if global_entry:
            g_bp = global_entry.get("blueprint") or {}
            g_cards = (global_entry.get("deck") or {}).get("cards") or []
            if isinstance(g_bp, dict) and g_bp.get("areas") and (saved_ai_cards or g_cards) and not (saved_ai_cards and has_bundled_cheatsheet(tech_name)):
                bp = g_bp
                cards = saved_ai_cards or list(g_cards)

    if not cards:
        if saved_ai_cards:
            cards = saved_ai_cards
        else:
            cs = await asyncio.to_thread(get_cheatsheet_for_technology, tech_name, allow_ai=False)
            cards = list(cs.get("structured_cards") or [])

    if cards and (not bp or not bp.get("areas")):
        topics = []
        for idx, c in enumerate(cards):
            tid = str(c.get("topic_id") or c.get("id") or f"topic-{idx + 1}")
            cat = str(c.get("category") or "").strip().lower()
            tier = str(c.get("tier") or ("must" if (cat != "q&a" and idx < 6) else "common"))
            if tier not in ("must", "common", "deep"):
                tier = "common"
            t_level = str(c.get("level") or ("mid" if idx < 6 else "senior"))
            if t_level not in ("entry", "mid", "senior"):
                t_level = "mid"
            topics.append({"id": tid, "tier": tier, "level": t_level, "weight": 8 if idx < 4 else 5})
        bp = {"tech": norm_key or tech_name.lower(), "areas": [{"id": "core", "name": "Core Topics", "topics": topics}]}

    if not bp or not cards:
        return JSONResponse({"plan_ids": [], "minutes_available": minutes, "level": level})

    jd_weights = score_jd_relevance(cards, jd_text, tech_key=norm_key) if jd_text else {}

    state_key = norm_key or tech_name.lower()
    states = (
        get_user_card_states(user_email, state_key)
        if user_email
        else request.session.get(f"study_{state_key}", {})
    )
    topic_plan_ids = build_plan(bp, state=states, jd_weights=jd_weights, minutes_available=minutes, level=level)
    topic_to_card_id: dict[str, str] = {}
    for c in cards:
        cid = str(c.get("id") or "")
        refs = (
            ([c.get("topic_id")] if c.get("topic_id") else [])
            + list(c.get("covers") or [])
            + list(c.get("partially_covers") or [])
        )
        for ref in refs:
            if ref and ref not in topic_to_card_id and cid:
                topic_to_card_id[str(ref)] = cid
    plan_ids = [topic_to_card_id.get(tid, tid) for tid in topic_plan_ids]
    return JSONResponse({"plan_ids": plan_ids, "topic_ids": topic_plan_ids, "minutes_available": minutes, "level": level})


@router.post("/api/interview/cheatsheet/jd", response_class=JSONResponse)
async def api_interview_cheatsheet_jd(request: Request):
    """Scores and ranks a technology's cards against a pasted job description."""
    try:
        body = await request.json()
    except Exception:
        return JSONResponse({"error": "Invalid JSON body"}, status_code=400)

    tech_name = str(body.get("tech", "")).strip()
    jd_text = str(body.get("jd_text", "")).strip()
    if not tech_name:
        return JSONResponse({"error": "tech is required"}, status_code=400)

    user_email = (request.session.get("user_email") or "").strip()
    if not user_email and not has_bundled_cheatsheet(tech_name):
        return JSONResponse({"error": "Sign in to generate a tailored deck."}, status_code=401)
    cs = await asyncio.to_thread(get_cheatsheet_for_technology, tech_name, allow_ai=bool(user_email))
    cards = cs.get("structured_cards") or []
    jd_weights = score_jd_relevance(cards, jd_text, tech_key=resolve_tech_key(tech_name))
    matched_topics = {tid for tid, w in jd_weights.items() if w > 1.0}
    matched_ids = [
        str(c.get("id") or c.get("topic_id") or "")
        for c in cards
        if any(
            ref in matched_topics
            for ref in (
                ([c.get("topic_id")] if c.get("topic_id") else [])
                + list(c.get("covers") or [])
                + list(c.get("partially_covers") or [])
                + [c.get("id")]
            )
        )
    ]
    return JSONResponse({"jd_weights": jd_weights, "matched_ids": matched_ids})


@router.post("/api/interview/cheatsheet/feedback", response_class=JSONResponse)
async def api_interview_cheatsheet_feedback(request: Request):
    """Records card-level feedback ('issue' or 'asked' in real interviews)."""
    try:
        body = await request.json()
    except Exception:
        return JSONResponse({"error": "Invalid JSON body"}, status_code=400)

    tech_name = str(body.get("tech", "")).strip()
    card_id = str(body.get("card_id", "")).strip()
    feedback_type = str(body.get("feedback_type", "")).strip().lower()
    note = str(body.get("note", "")).strip()
    if not tech_name or not card_id or feedback_type not in ("issue", "asked"):
        return JSONResponse({"error": "tech, card_id, and feedback_type (issue|asked) required"}, status_code=400)

    user_email = (request.session.get("user_email") or "").strip().lower()
    save_card_feedback(user_email, tech_name, card_id, feedback_type, note=note)
    return JSONResponse({"success": True, "card_id": card_id, "feedback_type": feedback_type})


@router.delete("/api/interview/cheatsheet", response_class=JSONResponse)
def api_interview_cheatsheet_delete(request: Request, tech: str = ""):
    """Removes a custom or resume technology from the candidate's list."""
    try:
        tech_name = tech.strip()
        if not tech_name:
            return JSONResponse({"error": "Technology name is required"}, status_code=400)

        user_email = (request.session.get("user_email") or "").strip().lower()
        if user_email:
            delete_user_cheatsheet(user_email, tech_name)
        else:
            session_custom = request.session.get("session_custom_cheatsheets", [])
            session_custom = [c for c in session_custom if c.get("tech_name", "").lower() != tech_name.lower()]
            request.session["session_custom_cheatsheets"] = session_custom

        excluded = request.session.get("excluded_technologies", [])
        if tech_name.lower() not in [x.lower() for x in excluded]:
            excluded.append(tech_name)
            request.session["excluded_technologies"] = excluded

        return JSONResponse({"success": True, "deleted": tech_name})
    except Exception as e:
        logger.exception("api_interview_cheatsheet_delete failed: %s", e)
        return JSONResponse({"error": f"Failed to delete technology: {e!s}"}, status_code=500)


@router.get("/interview/cheatsheet/export", response_class=HTMLResponse)
def interview_cheatsheet_export(request: Request, tech: str = "FastAPI", resume_id: str = ""):
    """Downloads a standalone, fully offline-compatible HTML cheat sheet."""
    user_email = (request.session.get("user_email") or "").strip().lower()
    if not user_email and not has_bundled_cheatsheet(tech.strip() or "FastAPI"):
        return RedirectResponse("/login", status_code=303)
    try:
        tech_name = tech.strip() or "FastAPI"
        user_email = (request.session.get("user_email") or "").strip().lower()
        selected_id = resume_id.strip() or request.session.get("selected_resume_id", "")
        _, resume_text, target_role = resolve_resume_context(selected_id, user_email, request) if user_email else ({}, "", "")
        target_role = target_role or "Software Engineer"

        cheatsheet = get_cheatsheet_for_technology(
            tech_name, resume_text=resume_text, target_role=target_role, allow_ai=bool(user_email),
        )
        html_content = build_standalone_cheatsheet_html(
            tech_name=cheatsheet["tech_name"],
            cards=cheatsheet["cards"],
            target_role=target_role,
        )
        slug = re.sub(r"[^a-zA-Z0-9]+", "_", cheatsheet["tech_name"].lower()).strip("_")
        headers = {"Content-Disposition": f'attachment; filename="{slug}_interview_cheatsheet.html"'}
        return HTMLResponse(content=html_content, headers=headers)
    except Exception as e:
        import html as _html
        logger.exception("interview_cheatsheet_export failed: %s", e)
        return HTMLResponse(content=f"<html><body><h1>Export Error</h1><p>{_html.escape(str(e))}</p></body></html>", status_code=500)
