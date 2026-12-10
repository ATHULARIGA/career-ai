"""Account-bound organizer and candidate flows, independent of practice cookies."""
import json
import time
from datetime import datetime, timezone
from typing import Optional
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import RedirectResponse, Response

from core.config import templates
from core.security import is_premium_user
from db.backend import get_db_dep
from db.repositories.assessments import ensure_assessment_schema, rows, write
from services.interview.assessments import generate_deck, optional_probe, pending_probe, report_pdf, summarize
from services.interview.interview_feedback import analyze_answer
from services.resume.resume_parser import extract_text

BASE = "/interview/assessments"


def prepare_schema(request: Request, conn=Depends(get_db_dep)):
    if request.session.get("user_id"):
        ensure_assessment_schema(conn)


router = APIRouter(prefix=BASE, dependencies=[Depends(prepare_schema)])
PRIVATE = {"Cache-Control": "private, no-store", "Referrer-Policy": "no-referrer"}


def account(request):
    uid = request.session.get("user_id")
    if not uid or not request.session.get("user_email"):
        raise HTTPException(401, "Sign in and reopen the assessment link.")
    return uid


def page(request, mode, **data):
    return templates.TemplateResponse(request=request, name="assessment.html", headers=PRIVATE,
                                      context=dict(mode=mode, base=BASE, **data))


def redirect(path):
    return RedirectResponse(BASE + path, status_code=303)


def load(conn, aid):
    found = rows(conn, "SELECT * FROM interview_assessments WHERE id=?", aid)
    if not found:
        raise HTTPException(404, "Assessment unavailable")
    a = found[0]
    a["settings"] = json.loads(a["settings"])
    a["until"] = datetime.fromtimestamp(a["expires"], timezone.utc).strftime("%d %b %Y, %H:%M UTC")
    return a


def attempts(conn, a, uid=None):
    query = """SELECT id,name,email,consented,deadline,submitted,answers,attempt_no
               FROM interview_assessment_attempts WHERE assessment_id=?"""
    args = [a["id"]]
    if uid is not None:
        query += " AND candidate_id=?"
        args.append(uid)
    now = int(time.time())
    return [summarize(r, a["settings"]["count"], now)
            for r in rows(conn, query + " ORDER BY consented DESC,attempt_no DESC", *args)]


@router.get("")
def home(request: Request, conn=Depends(get_db_dep)):
    if not request.session.get("user_id"):
        return page(request, "login")
    uid = account(request)
    mine = rows(conn, "SELECT id,title FROM interview_assessments WHERE owner_id=? ORDER BY created DESC", uid)
    taken = rows(conn, """SELECT t.id,a.title FROM interview_assessment_attempts t
                          JOIN interview_assessments a ON a.id=t.assessment_id
                          WHERE t.candidate_id=? ORDER BY t.consented DESC""", uid)
    return page(request, "home", mine=mine, taken=taken, premium=is_premium_user(request))


@router.post("")
def create(request: Request, title: str = Form(..., max_length=100), topics: str = Form(..., max_length=240),
           company: str = Form("", max_length=80), difficulty: str = Form("intermediate"),
           persona: str = Form("Neutral"), count: int = Form(3, ge=1, le=10),
           minutes: int = Form(30, ge=1, le=180), limit: int = Form(1, ge=1, le=5),
           days: int = Form(7, ge=1, le=90), target: int = Form(70, ge=0, le=100),
           required: bool = Form(False), conn=Depends(get_db_dep)):
    uid = account(request)
    subjects = list(dict.fromkeys(s.strip() for s in topics.split(",") if s.strip()))
    if not title.strip() or not subjects or len(subjects) > count:
        raise HTTPException(422, "Enter a title and allow at least one question per topic.")
    if difficulty not in ("beginner", "intermediate", "advanced") or persona not in ("Friendly", "Neutral", "Pressure Test"):
        raise HTTPException(422, "Invalid interview settings")
    if (count > 3 or persona == "Pressure Test") and not is_premium_user(request):
        raise HTTPException(403, "More than three questions and Pressure Test require Premium.")
    settings = dict(topics=subjects, company=company.strip(), difficulty=difficulty, persona=persona,
                    count=count, minutes=minutes, limit=limit, target=target, required=required)
    deck = generate_deck(settings)
    if not deck:
        raise HTTPException(503, "Question generation failed. No assessment was created. Please retry.")
    aid, now = uuid4().hex, int(time.time())
    write(conn, "INSERT INTO interview_assessments(id,owner_id,title,settings,created,expires) VALUES(?,?,?,?,?,?)",
          aid, uid, title.strip(), json.dumps(settings), now, now + days * 86400)
    for i, item in enumerate(deck):
        write(conn, """INSERT INTO interview_assessment_questions(assessment_id,position,question,reference_text)
                      VALUES(?,?,?,?)""", aid, i, item["question"], item["reference"])
    conn.commit()
    return redirect(f"/{aid}/results")


@router.get("/{aid}/results")
def results(request: Request, aid: str, conn=Depends(get_db_dep)):
    a = load(conn, aid)
    if a["owner_id"] != account(request):
        raise HTTPException(403, "Organizer access required")
    return page(request, "results", a=a, entries=attempts(conn, a),
                questions=rows(conn, "SELECT question FROM interview_assessment_questions WHERE assessment_id=? ORDER BY position", aid))


@router.get("/{aid}")
def invite(request: Request, aid: str, conn=Depends(get_db_dep)):
    a = load(conn, aid)
    history = attempts(conn, a, account(request)) if request.session.get("user_id") else []
    return page(request, "invite", a=a, history=history, expired=time.time() >= a["expires"])


@router.post("/{aid}/start")
def start(request: Request, aid: str, name: str = Form(..., max_length=100), consent: bool = Form(False),
          resume: Optional[UploadFile] = File(None), conn=Depends(get_db_dep)):
    uid = account(request)
    a = load(conn, aid)
    if not consent or not name.strip():
        raise HTTPException(422, "Name and consent are required")
    history = attempts(conn, a, uid)
    if history and not history[0]["closed"]:
        return redirect("/attempt/" + history[0]["id"])
    if len(history) >= a["settings"]["limit"]:
        raise HTTPException(409, "Attempt limit reached")
    resume_text = ""
    if resume and resume.filename:
        data = resume.file.read(2_000_001)
        if len(data) > 2_000_000:
            raise HTTPException(413, "Upload a PDF or text file up to 2 MB.")
        try:
            if resume.filename.lower().endswith(".txt"):
                resume_text = data.decode("utf-8")
            else:
                resume_text = extract_text(resume.filename, data)
            resume_text = resume_text.replace(chr(0), "").strip()[:30000]
        except Exception:
            raise HTTPException(422, "Upload a readable PDF or UTF-8 text file.")
        if not resume_text:
            raise HTTPException(422, "No resume text found")
    if a["settings"]["required"] and not resume_text:
        raise HTTPException(422, "Resume required")
    now, tid = int(time.time()), uuid4().hex
    deadline = min(a["expires"], now + a["settings"]["minutes"] * 60)
    if now >= deadline:
        raise HTTPException(410, "Assessment expired")
    inserted = write(conn, """INSERT INTO interview_assessment_attempts
        (id,assessment_id,candidate_id,name,email,attempt_no,consented,deadline,resume_text)
        VALUES(?,?,?,?,?,?,?,?,?) ON CONFLICT(assessment_id,candidate_id,attempt_no) DO NOTHING""",
        tid, aid, uid, name.strip(), request.session["user_email"], len(history)+1, now, deadline, resume_text)
    conn.commit()
    return redirect("/attempt/" + tid if inserted else "/" + aid)


def access(conn, tid, uid, allow_owner=False):
    found = rows(conn, "SELECT * FROM interview_assessment_attempts WHERE id=?", tid)
    if not found:
        raise HTTPException(404, "Attempt unavailable")
    row = found[0]
    a = load(conn, row["assessment_id"])
    attempt = summarize(row, a["settings"]["count"], int(time.time()))
    if uid != row["candidate_id"] and not (allow_owner and attempt["closed"] and uid == a["owner_id"]):
        raise HTTPException(403, "Private attempt")
    return a, attempt, row["answers"]


@router.get("/attempt/{tid}")
def take(request: Request, tid: str, pdf: bool = False, conn=Depends(get_db_dep)):
    uid = account(request)
    a, t, _ = access(conn, tid, uid, True)
    questions = rows(conn, "SELECT question FROM interview_assessment_questions WHERE assessment_id=? ORDER BY position", a["id"])
    if pdf:
        if not t["closed"]:
            raise HTTPException(409, "Submit first")
        return Response(report_pdf(a["title"], t, questions, a["settings"]["target"]), media_type="application/pdf",
                        headers={**PRIVATE, "Content-Disposition": 'attachment; filename="interview-report.pdf"'})
    return page(request, "report" if t["closed"] else "take", a=a, t=t, questions=questions,
                probing=pending_probe(t["answers"]), owner=uid == a["owner_id"], seconds=t["deadline"] - int(time.time()))


@router.post("/attempt/{tid}/answer")
def answer(request: Request, tid: str, position: int = Form(...), answer: str = Form("", max_length=6000),
           follow_up: bool = Form(False), skip: bool = Form(False),
           conn=Depends(get_db_dep)):
    received = int(time.time())
    a, t, snapshot = access(conn, tid, account(request))
    answers = t["answers"]
    if (follow_up != pending_probe(answers) or (skip and not follow_up)
            or t["submitted"] is not None or received >= t["deadline"]
            or position != len(answers) - int(follow_up) or position >= a["settings"]["count"]):
        raise HTTPException(409, "Attempt changed or time expired. Reload to see the saved state.")
    if not skip and not answer.strip():
        raise HTTPException(422, "Enter an answer")
    q = rows(conn, """SELECT question,reference_text FROM interview_assessment_questions
                       WHERE assessment_id=? AND position=?""", a["id"], position)[0]
    conn.rollback()  # Release the read transaction while evaluating the response.
    entry = answers[-1] if follow_up else {"answer": answer.strip()}
    if follow_up:
        entry["follow_up_answer"] = "" if skip else answer.strip()
    if not skip:
        evidence = entry["answer"]
        if follow_up:
            evidence += "\nAdditional detail from candidate: " + entry["follow_up_answer"]
        try:
            evaluation = analyze_answer(q["question"], evidence, q["reference_text"])
            entry.update({k: evaluation[k] for k in ("overall", "rubric", "strengths", "improvements")})
        except Exception:
            raise HTTPException(503, "Scoring unavailable. Go back and retry the answer.")
    if not follow_up:
        if t["deadline"] - int(time.time()) > 30:
            probe = optional_probe(q["question"], entry["answer"], a["settings"]["persona"])
            if probe:
                entry["follow_up"] = probe
        answers.append(entry)
    changed = write(conn, """UPDATE interview_assessment_attempts SET answers=?
        WHERE id=? AND submitted IS NULL AND answers=? AND deadline>?""",
        json.dumps(answers), tid, snapshot, received)
    if not changed:
        conn.rollback()
        raise HTTPException(409, "Time expired or another tab updated this attempt. Reload to review.")
    conn.commit()
    return redirect("/attempt/" + tid)


@router.post("/attempt/{tid}/submit")
def submit(request: Request, tid: str, conn=Depends(get_db_dep)):
    a, t, snapshot = access(conn, tid, account(request))
    if not t["closed"]:
        if pending_probe(t["answers"]) or len(t["answers"]) != a["settings"]["count"]:
            raise HTTPException(409, "Answer all questions first")
        now = int(time.time())
        write(conn, """UPDATE interview_assessment_attempts SET submitted=?
                       WHERE id=? AND submitted IS NULL AND answers=? AND deadline>?""", now, tid, snapshot, now)
        conn.commit()
    return redirect("/attempt/" + tid)
