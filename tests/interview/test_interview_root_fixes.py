"""Regression tests for mock interview recovery and grading."""

import json
import shutil
import subprocess
from pathlib import Path
from unittest.mock import Mock

import pytest
from bs4 import BeautifulSoup
from starlette.testclient import TestClient

from core.app import init_all_tables
from core.config import PUBLIC_BASE_URL, templates
from main import app
from routers import interview
from services.interview import interview_engine


def test_public_base_url_configured():
    assert PUBLIC_BASE_URL.startswith("http")
    assert not PUBLIC_BASE_URL.endswith("/")
    assert templates.env.globals["PUBLIC_BASE_URL"] == PUBLIC_BASE_URL


@pytest.fixture
def interview_client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "")
    monkeypatch.setenv("SQLITE_PATH", str(tmp_path / "interviews.sqlite"))
    monkeypatch.setattr(interview, "generate_ideal_answer", lambda question: "Explain the trade-offs.")
    monkeypatch.setattr(interview, "analyze_answer", Mock(return_value={"overall": 8.0}))
    init_all_tables()
    client = TestClient(app)
    signup = client.post(
        "/signup",
        data={
            "full_name": "Interview Candidate",
            "email": "interview-regression@example.test",
            "password": "InterviewTest123!",
            "confirm_password": "InterviewTest123!",
        },
        follow_redirects=False,
    )
    assert signup.status_code == 303
    return client


def create_interview(client, drill_questions=None):
    if drill_questions is None:
        response = client.post("/generate", data={"topic": "Python", "max_rounds": 3}, follow_redirects=False)
    else:
        response = client.post(
            "/interview/from-resume",
            data={"questions_json": json.dumps(drill_questions)},
            follow_redirects=False,
        )
    assert response.status_code == 303
    return response.headers["location"].split("session_id=", 1)[1]


def start(client, interview_id):
    response = client.post("/interview/start", json={"interview_id": interview_id})
    assert response.status_code == 200
    return response.json()


def send(client, interview_id, message):
    response = client.post("/interview/chat-json", json={"interview_id": interview_id, "message": message})
    assert response.status_code == 200
    return response.json()


def test_setup_choices_submit_one_topic_and_round_and_remember_the_last_topic(interview_client):
    def setup():
        page = interview_client.get("/interview/new")
        form = BeautifulSoup(page.text, "html.parser").select_one("#ivSetupForm")
        assert form["method"] == "post"
        assert form["action"] == "/generate"
        return form

    form = setup()
    topics = form.select('input[type="radio"][name="topic"]')
    assert {item["value"]: item["data-round-type"] for item in topics} == {
        "Python": "technical", "SQL": "technical", "React": "technical",
        "System Design": "system_design", "Behavioral": "behavioral",
    }
    assert {item["value"] for item in form.select('input[name="round_type"]')} == {
        "technical", "system_design", "behavioral", "mixed",
    }
    assert [item["value"] for item in form.select("input[checked]")] == ["Python", "technical"]
    chosen = form.select_one('input[value="System Design"]')
    result = interview_client.post(form["action"], data={
        "topic": chosen["value"], "round_type": chosen["data-round-type"], "max_rounds": 3,
    })
    room = BeautifulSoup(result.text, "html.parser")
    assert room.select_one("#ivChat-container")["data-interview-id"]
    assert "System Design" in room.select_one(".iv-status-copy").get_text()
    assert [item["value"] for item in setup().select("input[checked]")] == ["System Design", "system_design"]


def test_interview_setup_only_offers_file_picker_to_signed_in_candidates(interview_client):
    guest = BeautifulSoup(TestClient(app).get("/interview").text, "html.parser")
    assert guest.select_one('#ivSetupForm .iv-resume-controls a[href="/login"]')
    assert not guest.select('#ivSetupForm option[value="__upload__"]')
    assert guest.select_one('#ivSetupForm .iv-actions a[href="/login"]')
    signed_in = BeautifulSoup(interview_client.get("/interview").text, "html.parser")
    assert signed_in.select_one('#ivSetupForm option[value="__upload__"]')
    assert signed_in.select_one('#sharedResumeFileInput[type="file"]')
    assert signed_in.select_one('#ivSetupForm button[type="submit"]')


def test_grading_outage_leaves_interview_retryable(interview_client, monkeypatch):
    sid = create_interview(interview_client)
    start(interview_client, sid)
    monkeypatch.setattr(interview, "generate_interviewer_response", Mock(return_value="How do you test your work?"))
    send(interview_client, sid, "I maintain a data pipeline.")
    with monkeypatch.context() as outage:
        outage.setattr(interview, "analyze_answer", Mock(side_effect=RuntimeError("Temporary grading outage")))
        response = interview_client.post("/interview/finish", json={"interview_id": sid})

    assert response.status_code == 503
    assert response.json()["qa_history"][0]["grading_unavailable"] is True
    assert response.json()["qa_history"][0]["score"] is None
    saved = start(interview_client, sid)
    assert not saved.get("finished")
    assert any(turn["text"] == "I maintain a data pipeline." for turn in saved["history"])

    retried = interview_client.post("/interview/finish", json={"interview_id": sid})
    assert retried.status_code == 200
    assert retried.json()["final_score"] == 8.0
    assert start(interview_client, sid)["finished"] is True


def test_scoring_uses_persisted_candidate_questions_after_reload(interview_client, monkeypatch):
    monkeypatch.setattr(interview, "generate_interviewer_response", Mock(return_value="How do you test your work?"))
    scorer = Mock(return_value={"score": 9, "notes": "Specific question"})
    monkeypatch.setattr(interview, "score_candidate_questions", scorer)
    sid = create_interview(interview_client)
    start(interview_client, sid)
    for answer in range(4):
        result = send(interview_client, sid, f"Technical answer {answer}")
    assert result["phase"] == "closing"
    question = "How does the team detect stale records?"
    assert send(interview_client, sid, question)["phase"] == "questions_for_me"
    assert start(interview_client, sid)["phase"] == "questions_for_me"
    assert send(interview_client, sid, "No further questions.")["phase"] == "done"

    fin = interview_client.post(
        "/interview/finish",
        json={"interview_id": sid, "candidate_questions": "No further questions."},
    )
    assert fin.status_code == 200
    assert scorer.call_args.args[0] == f"{question} No further questions."
    assert fin.json()["questions_score"]["score"] == 9
    assert len(fin.json()["qa_history"]) == 4


def test_shared_practice_never_resumes_or_clears_active_interview(interview_client):
    sid = create_interview(interview_client)
    start(interview_client, sid)
    page = interview_client.get("/interview", params={
        "practice": "1", "topic": "SQL", "session_id": sid, "role": "UntrustedRole",
    })
    assert page.status_code == 200
    assert "Shared interview setup" in page.text
    assert 'id="ivChat-container"' not in page.text
    assert "UntrustedRole" not in page.text
    assert f'data-interview-id="{sid}"' in interview_client.get("/interview").text


def test_clarification_keeps_last_round_open_and_grades_the_actual_answer(interview_client, monkeypatch):
    session_id = create_interview(interview_client)
    opener = start(interview_client, session_id)["reply"]
    question = "How would you find the top five customers by total purchases?"
    next_reply = Mock(side_effect=["What is your first step?", "How would you check the result?", question, "Any questions for me?"])
    monkeypatch.setattr(interview, "generate_interviewer_response", next_reply)
    greeting = send(interview_client, session_id, "Hey hi Alex how are you")
    assert greeting["phase"] == "warmup"
    assert "doing well" in greeting["reply"]
    intro, prompt = opener.split("\n\n", 1)
    assert intro not in greeting["reply"]
    assert greeting["reply"].endswith(prompt)
    for answer in ("I work with data.", "I would check the inputs.", "I would verify the totals."):
        assert send(interview_client, session_id, answer)["phase"] == "interview"

    message = "Before answering, can you share the scheme of the tables and some sample data"
    clarification = "Use sales(customer_id, amount). Sample rows: (1, 20), (1, 5), and (2, 10)."
    clarify = Mock(return_value=clarification)
    monkeypatch.setattr(interview_engine, "_chat_completion", clarify)
    payload = {"interview_id": session_id, "message": message, "client_turn_id": "clarification-1"}
    response = interview_client.post("/interview/chat-json", json=payload)
    assert response.json() == {"reply": clarification, "phase": "interview", "topics_covered": 3}
    prompt = clarify.call_args.args[0]
    assert question in prompt[0]["content"]
    assert prompt[-1] == {"role": "user", "content": message}
    reloaded = start(interview_client, session_id)
    assert reloaded["phase"] == "interview"
    assert reloaded["history"][-1]["text"] == clarification
    retried = interview_client.post("/interview/chat-json", json=payload).json()
    assert retried["deduplicated"] is True
    assert retried["topics_covered"] == 3
    clarify.assert_called_once()

    answer = "I would group by customer_id, sum amount and return the five highest totals."
    assert send(interview_client, session_id, answer)["phase"] == "closing"
    feedback = send(interview_client, session_id, "Can you give me feedback about my interview?")
    assert feedback["phase"] == "done"
    assert "score your interview" in feedback["reply"]
    curiosity = Mock()
    monkeypatch.setattr(interview, "score_candidate_questions", curiosity)
    finish = interview_client.post("/interview/finish", json={"interview_id": session_id})
    assert finish.status_code == 200
    rounds = finish.json()["qa_history"]
    assert len(rounds) == 4
    assert rounds[-1]["question"] == question
    assert rounds[-1]["user_answer"] == answer
    assert clarification in interview.analyze_answer.call_args.kwargs["question"]
    curiosity.assert_not_called()


@pytest.mark.parametrize("question_count", [1, 2])
def test_resume_drill_asks_saved_questions_in_order(interview_client, monkeypatch, question_count):
    questions = [
        "How did you use the accounting ledger in Project Marigold?",
        "What validation did you implement in Project Indigo?",
    ][:question_count]
    sid = create_interview(interview_client, drill_questions=questions)
    first = start(interview_client, sid)
    assert first["reply"].endswith(questions[0])
    # A new session in another tab replaces the shared cookie.
    create_interview(interview_client)
    model = Mock(return_value="What would you like to ask about the team?")
    monkeypatch.setattr(interview, "generate_interviewer_response", model)
    for question in questions[1:]:
        continued = send(interview_client, sid, "A project-specific answer.")
        assert continued["reply"] == question
        assert continued["phase"] == "interview"
        assert start(interview_client, sid)["reply"] == question
    model.assert_not_called()
    last = send(interview_client, sid, "My final technical answer.")
    assert last["phase"] == "closing"
    assert model.call_args.kwargs["phase"] == "closing"


def test_reload_of_done_interview_resumes_scoring_without_enabling_composer():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node is required for the mock interview JavaScript check")

    template = Path(__file__).resolve().parents[2] / "templates/interview/interview.html"
    script = """
const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const template = fs.readFileSync(process.argv[1], 'utf8');
const start = template.indexOf('async function startConversation()');
const source = template.slice(start, template.indexOf('function showSendError(', start));
const enabledStates = [];
let scoring = 0;
const context = vm.createContext({
  document: {getElementById: () => ({dataset: {interviewId: 'saved-interview'}})},
  fetch: async () => ({ok: true, json: async () => ({
    resumed: true, phase: 'done', history: [{speaker:'interviewer', text: 'Thank you.'}],
  })}),
  addMessage() {}, clearTranscriptRetryBanner() {}, hideLoader() {}, showLoader() {}, updatePhaseLabel() {},
  handleInterviewAuth() { return false; },
  showTranscriptRetryBanner(message) { throw Error(message); },
  showVerdict() { throw Error('No stored verdict is available'); },
  interviewerSpeaks() { throw Error('The interview is already over'); },
  startSilenceTimer() { throw Error('The interview is already over'); },
  setComposerEnabled(enabled) { enabledStates.push(enabled); },
  triggerFinish() { scoring++; },
});
(async () => {
  await vm.runInContext(source + '\\nstartConversation()', context);
  assert.equal(context.currentPhase, 'done');
  assert.equal(scoring, 1);
  assert.deepEqual(enabledStates, [false]);
})().catch(error => { console.error(error); process.exitCode = 1; });
"""
    subprocess.run([node, "-e", script, str(template)], check=True, timeout=15)


def test_probe_keeps_topic_open_once_and_survives_reload(interview_client, monkeypatch):
    sid = create_interview(interview_client)
    start(interview_client, sid)
    model = Mock(side_effect=["How did you reduce latency?", "FOLLOW_UP: How did you measure that 30%?",
                              "How do you handle outages?", "How do you test changes?", "Any questions?"])
    monkeypatch.setattr(interview, "generate_interviewer_response", model)
    send(interview_client, sid, "I work on APIs.")
    payload = dict(interview_id=sid, message="I cut latency by 30%.", client_turn_id="latency")
    reply = interview_client.post("/interview/chat-json", json=payload).json()
    assert reply["reply"] == "How did you measure that 30%?"
    assert model.call_args.kwargs["config"]["allow_probe"]
    assert start(interview_client, sid)["phase"] == "interview"
    retry = interview_client.post("/interview/chat-json", json=payload).json()
    assert retry["deduplicated"] and retry["topics_covered"] == reply["topics_covered"] == 1
    assert send(interview_client, sid, "I compared p95.")["topics_covered"] == 1
    assert not model.call_args.kwargs["config"]["allow_probe"]
    assert send(interview_client, sid, "I roll back.")["phase"] == "interview"
    assert send(interview_client, sid, "I run integration tests.")["phase"] == "closing"
    finished = interview_client.post("/interview/finish", json={"interview_id": sid})
    assert finished.status_code == 200
    graded = finished.json()["qa_history"]
    assert len(graded) == 4
    assert "How did you measure that 30%?" in graded[1]["question"]
    assert "I cut latency by 30%." in graded[1]["user_answer"]
    assert "I compared p95." in graded[1]["user_answer"]


def test_signed_out_interview_requires_login_and_restores_owned_session(interview_client):
    sid = create_interview(interview_client)
    opener = start(interview_client, sid)["reply"]
    resume_path = f"/interview?session_id={sid}"
    guest = TestClient(app, follow_redirects=False)
    for path in ("/interview/start", "/interview/chat-json", "/interview/finish"):
        assert guest.post(path, json={"interview_id": sid}).status_code == 401

    for path, form in (("/generate", {"topic": "Python"}),
                       ("/interview/from-resume", {"questions_json": '["Question?"]'})):
        response = guest.post(path, data=form)
        assert response.status_code == 303 and response.headers["location"] == "/login"

    response = guest.get(resume_path)
    login_path = f"/login?resume_interview={sid}"
    assert response.status_code == 303 and response.headers["location"] == login_path

    # Simulate the return cookie being lost between opening the interview and signing in.
    guest.cookies.clear()
    login_page = guest.get(login_path)
    assert "Sign in to continue to your mock interview." in login_page.text
    assert f'action="{login_path}"' in login_page.text
    assert f'href="/auth/google?resume_interview={sid}"' in login_page.text
    login = guest.post(login_path, data={
        "email": "interview-regression@example.test", "password": "InterviewTest123!",
    })
    assert login.status_code == 303 and login.headers["location"] == resume_path
    assert guest.get(login_path).headers["location"] == resume_path
    assert f'data-interview-id="{sid}"' in guest.get(resume_path).text
    assert start(guest, sid)["history"][0]["text"] == opener

    other = TestClient(app, follow_redirects=False)
    other.get(resume_path)
    signup = other.post("/signup", data={
        "full_name": "Other Candidate", "email": "other-interview@example.test",
        "password": "InterviewTest123!", "confirm_password": "InterviewTest123!",
    })
    assert signup.headers["location"] == resume_path
    own_sid = create_interview(other)
    unavailable = other.get(resume_path)
    assert unavailable.status_code == 404
    assert f'href="/interview?session_id={own_sid}"' in unavailable.text
    assert f'href="{resume_path}"' not in unavailable.text
    assert "This interview is unavailable for this account." in unavailable.text
    assert 'id="ivChat-container"' not in unavailable.text


def test_admin_panel_session_does_not_add_admin_to_public_header(interview_client, monkeypatch):
    monkeypatch.setenv("ADMIN_USERNAME", "test-panel-admin")
    monkeypatch.setenv("ADMIN_PASSWORD", "TestPanel123!")
    panel = TestClient(app, follow_redirects=False)
    login = panel.post("/admin-login", data={"username": "test-panel-admin", "password": "TestPanel123!"})
    assert login.headers["location"] == "/admin"
    landing = panel.get("/")
    assert landing.status_code == 200
    assert 'href="/admin">Admin</a>' not in landing.text
    assert panel.get("/admin").status_code == 200

    sid = create_interview(interview_client)
    destination = panel.get(f"/interview?session_id={sid}").headers["location"]
    assert destination == f"/login?resume_interview={sid}"
    assert "Sign in to continue to your mock interview." in panel.get(destination).text


def test_llm_rubric_grading_calibration_and_heuristic_safety(monkeypatch):
    from services.interview import interview_feedback as fb

    # 1. Calibrated LLM rubric mode takes precedence when providers respond
    monkeypatch.setattr(fb, "get_ai_providers", lambda **kw: [("mock", ["m"], "Mock")])
    monkeypatch.setattr(
        fb,
        "invoke_json_llm",
        lambda *a, **kw: {
            "correctness": 8.5,
            "structure": 8.0,
            "clarity": 9.0,
            "technical_depth": 8.0,
            "impact": 7.5,
            "communication": 8.5,
            "strengths": ["Explained B-tree index selectivity cleanly."],
            "improvements": ["Discuss write amplification on heavily updated tables."],
            "weak_topics": [],
        },
    )
    llm_res = fb.analyze_answer(
        "How do Postgres indexes speed up lookups?",
        "I used B-tree indexes on high-cardinality columns and verified selectivity via EXPLAIN ANALYZE.",
        "",
        round_type="technical",
        answer_time_sec=25.0,
        role="Backend Engineer",
        difficulty="advanced",
        topic="PostgreSQL",
    )
    assert llm_res["grading_method"] == "llm_rubric"
    assert llm_res["overall"] == 8.2
    assert "B-tree" in llm_res["strengths"][0]

    # 2. Offline heuristic guards: never grade against unavailable ideal error text, don't inflate non-answers or bare digits
    monkeypatch.setattr(fb, "get_ai_providers", lambda **kw: [])
    called_grader = []
    monkeypatch.setattr(fb, "grade_answer", lambda *a, **kw: called_grader.append(a) or {"correctness": 9.0})

    idk = fb.analyze_answer(
        "Explain MVCC",
        "I don't know",
        "Ideal answer unavailable. Focus on clear structure.",
        round_type="technical",
        difficulty="advanced",
        topic="PostgreSQL",
    )
    assert not called_grader
    assert idk["grading_method"] == "heuristic"
    assert idk["overall"] <= 2.5
    assert "PostgreSQL" in idk["weak_topics"]

    bare_digits = fb.analyze_answer("How does HTTP work?", "Step 1 then step 2 then step 3 on port 8080.", "")
    real_impact = fb.analyze_answer(
        "How did you optimize DB performance?",
        "Because sequential scans saturated I/O, we added a partial index and connection pool cache, which reduced p99 latency by 45% across 1200 rps.",
        "",
        answer_time_sec=10.0,
    )
    assert real_impact["rubric"]["impact"] > bare_digits["rubric"]["impact"]
    assert bare_digits["rubric"]["impact"] <= 5.0

    # Natural speech pace (~140 wpm) should be Good pace, not Suspiciously fast
    spoken = fb.analyze_answer("Tell me about caching.", "word " * 70, "", answer_time_sec=30.0)
    assert spoken["voice_pace"]["wpm"] == 140.0
    assert spoken["voice_pace"]["pace_band"] == "Good pace"


def test_real_grading_weakness_loop_timing_and_closing_intent(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "")
    monkeypatch.setenv("SQLITE_PATH", str(tmp_path / "loop_test.sqlite"))
    init_all_tables()

    from core.database import get_user_weaknesses
    from services.interview import ideal_generator as ig
    from services.interview import interview_feedback as fb

    client = TestClient(app)
    email = "loop-candidate@example.test"
    assert client.post(
        "/signup",
        data={
            "full_name": "Loop User",
            "email": email,
            "password": "LoopPass123!",
            "confirm_password": "LoopPass123!",
        },
        follow_redirects=False,
    ).status_code == 303

    monkeypatch.setattr(
        interview_engine,
        "_chat_completion",
        lambda messages, **kw: "We use a weekly primary rotation." if "wrapping up" in messages[0]["content"].lower()
        else "How would you debug slow indexed lookups?",
    )
    monkeypatch.setattr(ig, "get_ai_providers", lambda **kw: [("mock", ["m"], "Mock")])
    monkeypatch.setattr(ig, "invoke_json_llm", lambda *a, **kw: {"answer": "Inspect EXPLAIN ANALYZE buffers and composite index ordering."})
    monkeypatch.setattr(fb, "get_ai_providers", lambda **kw: [("mock", ["m"], "Mock")])
    monkeypatch.setattr(
        fb,
        "invoke_json_llm",
        lambda *a, **kw: {
            "correctness": 4.5,
            "structure": 5.5,
            "clarity": 6.0,
            "technical_depth": 4.0,
            "impact": 4.5,
            "communication": 6.0,
            "strengths": ["Named PostgreSQL as the primary store."],
            "improvements": ["Explain composite index column order and sequential scan thresholds."],
            "weak_topics": ["Indexing"],
        },
    )

    gen = client.post(
        "/generate",
        data={"topic": "PostgreSQL", "round_type": "technical", "difficulty": "advanced", "persona": "Neutral", "max_rounds": 3},
        follow_redirects=False,
    )
    sid = gen.headers["location"].split("session_id=", 1)[1]
    assert client.post("/interview/start", json={"interview_id": sid}).status_code == 200

    for i in range(4):
        res = client.post(
            "/interview/chat-json",
            json={"interview_id": sid, "message": f"I used PostgreSQL tables in service {i}.", "answer_time_sec": 12.5},
        )
        assert res.status_code == 200
    assert res.json()["phase"] == "closing"

    # Question during closing transitions to questions_for_me and gets answered
    closing_res = client.post(
        "/interview/chat-json",
        json={"interview_id": sid, "message": "How is on-call handled?"},
    )
    assert closing_res.status_code == 200
    assert closing_res.json()["phase"] == "questions_for_me"
    assert "primary rotation" in closing_res.json()["reply"]

    # Follow-up question without trailing '?' in questions_for_me -> done still elicits a real reply
    final_q_res = client.post(
        "/interview/chat-json",
        json={"interview_id": sid, "message": "I wanted to ask about your release process."},
    )
    assert final_q_res.status_code == 200
    assert final_q_res.json()["phase"] == "done"
    assert "primary rotation" in final_q_res.json()["reply"]

    fin = client.post("/interview/finish", json={"interview_id": sid})
    assert fin.status_code == 200
    qa = fin.json()["qa_history"]
    assert qa[0]["grading_method"] == "llm_rubric"
    assert qa[0]["voice_pace"]["timing_available"] is True
    assert qa[0]["voice_pace"]["wpm"] > 0

    # Mock Interview -> Next Interview skill_gaps & Cheat Sheet missed loop
    assert "Indexing" in get_user_weaknesses(email)
    cs = client.get("/api/interview/cheatsheet?tech=PostgreSQL")
    assert cs.status_code == 200
    states = cs.json()["card_states"]
    assert any(v == "missed" for v in states.values())


def test_history_summary_rag_email_and_difficulty_calibrated_responses(interview_client, monkeypatch):
    seen_configs = []

    def fake_gen(conversation_history, config, persona="Neutral", phase="interview"):
        seen_configs.append({"config": dict(config), "history_len": len(conversation_history), "phase": phase})
        return f"Question step {len(seen_configs)}?"

    monkeypatch.setattr(interview, "generate_interviewer_response", fake_gen)
    res = interview_client.post(
        "/generate",
        data={"topic": "System Design", "round_type": "system_design", "difficulty": "advanced", "max_rounds": 3},
        follow_redirects=False,
    )
    sid = res.headers["location"].split("session_id=", 1)[1]
    start(interview_client, sid)

    # Send initial substantive answers, then clarifications, then more answers so earlier Q&As land in middle slice
    for i in range(2):
        interview_client.post("/interview/chat-json", json={"interview_id": sid, "message": f"Initial design decision {i}."})
    for c_i in range(3):
        interview_client.post("/interview/chat-json", json={"interview_id": sid, "message": f"Could you clarify requirement {c_i}?"})
    for i in range(2, 4):
        interview_client.post("/interview/chat-json", json={"interview_id": sid, "message": f"Detailed architecture answer {i}."})

    assert seen_configs[-1]["config"]["user_email"] == "interview-regression@example.test"
    assert seen_configs[-1]["history_len"] <= 10
    assert "Initial design decision" in seen_configs[-1]["config"]["prior_summary"]

    # Difficulty & round_type fallback differentiation when AI is offline
    monkeypatch.setattr(interview_engine, "_chat_completion", lambda *a, **kw: None)
    history = [{"speaker": "interviewer", "text": "Opener?"}, {"speaker": "candidate", "text": "Done"}]
    adv_sd = interview_engine.generate_interviewer_response(history, {"topic": "Kafka", "round_type": "system_design", "difficulty": "advanced"})
    beh_fb = interview_engine.generate_interviewer_response(history, {"topic": "Leadership", "round_type": "behavioral", "difficulty": "intermediate"})
    assert "failover" in adv_sd.lower() or "regions" in adv_sd.lower()
    assert "time you" in beh_fb.lower() or "mistake" in beh_fb.lower()


def test_practice_tab_js_end_interview_restore_and_tts_silence_guard():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node is required for the mock interview JavaScript check")

    template = Path(__file__).resolve().parents[2] / "templates/interview/interview.html"
    script = r"""
const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const html = fs.readFileSync(process.argv[1], 'utf8');

// Extract endInterview, triggerFinish, startSilenceTimer, clearSilenceTimer
const endFnStart = html.indexOf('async function endInterview()');
const endFnSrc = html.slice(endFnStart, html.indexOf('function showFinishRetryBanner(', endFnStart));
const trigStart = html.indexOf('async function triggerFinish()');
const trigSrc = html.slice(trigStart, html.indexOf('// ── Render verdict', trigStart));
const silStart = html.indexOf('function startSilenceTimer()');
const silSrc = html.slice(silStart, html.indexOf('// ── UI helpers', silStart));

let scheduledCbs = [];
const labelEl = { textContent: '' };
const verdictEl = { style: { display: 'none' } };
const endBtnEl = { style: { display: '' } };
const context = vm.createContext({
  currentPhase: 'interview',
  scoringInProgress: false,
  isRecording: false,
  isSpeakingTts: true,
  silenceTimer: null,
  PERSONA: 'Friendly',
  candidateQuestionsText: '',
  conversationHistory: [],
  confirm: () => true,
  stopMic() {},
  setComposerEnabled() {},
  showLoader() {},
  hideLoader() {},
  handleInterviewAuth: () => false,
  showFinishRetryBanner() {},
  showVerdict() {},
  updatePhaseLabel() { labelEl.textContent = context.currentPhase === 'interview' ? 'In progress' : context.currentPhase; },
  interviewerSpeaks() { throw Error('Must not interrupt while TTS/mic active'); },
  fetch: async () => ({ ok: false, status: 503, json: async () => ({ error: 'Scoring outage' }) }),
  window: {},
  setTimeout(cb, ms) { scheduledCbs.push({ cb, ms }); return scheduledCbs.length; },
  clearTimeout() {},
  document: {
    getElementById(id) {
      if (id === 'ivPhaseLabel') return labelEl;
      if (id === 'ivVerdict') return verdictEl;
      if (id === 'ivEndBtn') return endBtnEl;
      if (id === 'ivSilence') return { textContent: '', style: {} };
      if (id === 'ivFinishRetryBanner') return null;
      if (id === 'ivChat-container') return { dataset: { interviewId: 'test-1' } };
      return null;
    }
  },
});

(async () => {
  vm.runInContext(endFnSrc + '\n' + trigSrc + '\n' + silSrc, context);
  await vm.runInContext('endInterview()', context);
  assert.equal(context.currentPhase, 'interview');
  assert.equal(labelEl.textContent, 'In progress');

  vm.runInContext('startSilenceTimer()', context);
  assert.equal(scheduledCbs.length, 1);
  scheduledCbs[0].cb();
  assert.equal(scheduledCbs.length, 2);
})().catch(err => { console.error(err); process.exitCode = 1; });
"""
    subprocess.run([node, "-e", script, str(template)], check=True, timeout=15)
