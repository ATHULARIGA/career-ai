"""Regression tests covering critical/high/mid security and reliability fixes."""

from pathlib import Path
from starlette.testclient import TestClient

import db.backend as db
from core.database import get_saved_resume_by_id, save_user_resume
from main import app
from services.coding import coding_platform, sandbox
from services.design import context_dev
from services.resume.scoring import build_fallback_modern_latex


def test_upload_and_evaluate_decorators_reachable(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", "")
    monkeypatch.setenv("SQLITE_PATH", str(tmp_path / "audit_decorators.db"))
    db.DATABASE_URL = ""
    db.SQLITE_PATH = str(tmp_path / "audit_decorators.db")
    db._USE_SQLITE_FALLBACK = True
    from core.app import init_all_tables

    init_all_tables()

    client = TestClient(app)
    res_upload = client.post(
        "/upload",
        data={
            "source_type": "latex",
            "latex_code": r"\documentclass{article}\begin{document}Python FastAPI SQL Engineer built distributed microservices.\end{document}",
            "target_role": "Backend Engineer",
        },
        follow_redirects=False,
    )
    assert res_upload.status_code in (200, 303), f"/upload failed: {res_upload.status_code}"
    assert res_upload.status_code != 422

    # Authenticated POST /evaluate reaches handler cleanly (not 422)
    signup_resp = client.post(
        "/signup",
        data={
            "full_name": "Eval User",
            "email": "evaluser@example.com",
            "password": "Password123!",
            "confirm_password": "Password123!",
        },
        follow_redirects=False,
    )
    assert signup_resp.status_code == 303, signup_resp.text[:300]
    res_eval = client.post(
        "/evaluate",
        data={"question": "Explain REST vs GraphQL", "answer": "REST uses resources."},
        follow_redirects=False,
    )
    assert res_eval.status_code == 200
    assert "interview" in res_eval.text.lower()


def test_login_does_not_bypass_admin_panel(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", "")
    monkeypatch.setenv("SQLITE_PATH", str(tmp_path / "audit_admin_bypass.db"))
    db.DATABASE_URL = ""
    db.SQLITE_PATH = str(tmp_path / "audit_admin_bypass.db")
    db._USE_SQLITE_FALLBACK = True
    from core.app import init_all_tables

    init_all_tables()

    monkeypatch.setenv("ADMIN_USERNAME", "rootadmin")
    monkeypatch.setenv("ADMIN_PASSWORD", "SecretPass123!")
    monkeypatch.setenv("ADMIN_EMAIL", "rootadmin@example.com")

    client = TestClient(app)
    login_resp = client.post(
        "/login",
        data={"email": "rootadmin@example.com", "password": "SecretPass123!"},
        follow_redirects=False,
    )
    assert login_resp.status_code == 303
    admin_resp = client.get("/admin", follow_redirects=False)
    assert admin_resp.status_code in (302, 303, 307)
    assert "/admin-login" in (admin_resp.headers.get("location") or "")


def test_saved_resume_idor_blocked(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", "")
    monkeypatch.setenv("SQLITE_PATH", str(tmp_path / "audit_idor_resumes.db"))
    db.DATABASE_URL = ""
    db.SQLITE_PATH = str(tmp_path / "audit_idor_resumes.db")
    db._USE_SQLITE_FALLBACK = True
    from core.database import init_user_tables

    init_user_tables()
    private_id = save_user_resume(
        user_email="victim@example.com",
        title="Victim Secret Resume",
        resume_type="text",
        raw_content="Proprietary confidential resume details for Victim",
        target_role="Security Architect",
    )
    assert private_id > 0
    # Anonymous caller must NOT retrieve another user's private saved resume
    assert get_saved_resume_by_id(private_id, "") is None
    assert get_saved_resume_by_id(private_id, "attacker@example.com") is None
    assert get_saved_resume_by_id(private_id, "victim@example.com") is not None

    client = TestClient(app)
    api_res = client.get(f"/api/v1/interview/technologies?resume_id=saved_{private_id}")
    assert api_res.status_code == 404


def test_booking_ics_idor_blocked(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", "")
    monkeypatch.setenv("SQLITE_PATH", str(tmp_path / "audit_idor_ics.db"))
    db.DATABASE_URL = ""
    db.SQLITE_PATH = str(tmp_path / "audit_idor_ics.db")
    db._USE_SQLITE_FALLBACK = True
    from services.booking.booking_db import init_booking_tables, save_booking

    init_booking_tables()
    bid = save_booking(
        name="Alice",
        email="alice@example.com",
        topic="System Design",
        datetime="2099-01-15T10:00",
        link="https://meet.jit.si/private-secret-room",
    )
    anon = TestClient(app)
    resp = anon.get(f"/book-call/{bid}/ics", follow_redirects=False)
    assert resp.status_code == 403
    assert "private-secret-room" not in resp.text


def test_judge_job_idor_blocked(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", "")
    monkeypatch.setenv("SQLITE_PATH", str(tmp_path / "audit_idor_judge.db"))
    db.DATABASE_URL = ""
    db.SQLITE_PATH = str(tmp_path / "audit_idor_judge.db")
    db._USE_SQLITE_FALLBACK = True
    coding_platform.init_coding_tables()
    job_id = coding_platform.enqueue_judge_job(
        user_email="",
        problem_id="reverse-string",
        language="python",
        mode="submit",
        code_text="def solve(x): return x[::-1]",
    )
    anon = TestClient(app)
    resp = anon.get(f"/coding/judge-status/{job_id}")
    assert resp.status_code == 404


def test_sandbox_hardened_and_no_pii_fallback():
    for bad in [
        "import posix\ndef solve(x): return ''",
        "def solve(x): return ().__class__.__base__.__subclasses__()",
        "def solve(x): return getattr(__builtins__, '__import__')('os')",
    ]:
        ok, _, err, _ = coding_platform.run_code_once(bad, "1", language="python")
        assert not ok
        assert "Sandbox Policy" in err

    latex = build_fallback_modern_latex("Jane Doe\njane@acme.org\nBuilt low-latency billing pipelines with Python.", "Backend Engineer")
    assert "athulariga" not in latex.lower()
    assert "illumifin" not in latex.lower()
    assert "Jane Doe" in latex


def test_context_dev_ssrf_and_css_injection_blocked():
    for bad_domain in ["127.0.0.1", "169.254.169.254", "localhost:8000", "evil.local"]:
        try:
            context_dev._sanitize_domain(bad_domain)
            assert False, f"Expected domain rejection for {bad_domain}"
        except ValueError:
            pass

    css = context_dev.tokens_to_css_variables({
        "colors": {
            "light": {"background": "red; } body { background: url(http://evil)", "text": "#111", "accent": "#f00", "border": "#ccc"},
            "dark": {"background": "#111", "text": "#eee", "accent": "#f00", "border": "#333"},
        },
        "typography": {"display_font": "Inter", "body_font": "Inter", "mono_font": "Mono", "h1_size": "48px", "h2_size": "32px", "p_size": "16px"},
        "spacing": {"xs": "4px", "sm": "8px", "md": "16px", "lg": "24px", "xl": "32px"},
        "shadows": {"sm": "none", "md": "none", "lg": "none"},
        "components": {"button_primary": {}, "card": {}},
    })
    assert "url(http://evil)" not in css


def test_state_changing_gets_removed_and_html_404(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", "")
    monkeypatch.setenv("SQLITE_PATH", str(tmp_path / "audit_state_get.db"))
    db.DATABASE_URL = ""
    db.SQLITE_PATH = str(tmp_path / "audit_state_get.db")
    db._USE_SQLITE_FALLBACK = True
    from core.app import init_all_tables

    init_all_tables()

    monkeypatch.setenv("ADMIN_USERNAME", "rootadmin")
    monkeypatch.setenv("ADMIN_PASSWORD", "SecretPass123!")
    client = TestClient(app)
    client.post("/admin-login", data={"username": "rootadmin", "password": "SecretPass123!"}, follow_redirects=False)
    assert client.get("/admin-delete/1", follow_redirects=False).status_code == 405
    assert client.get("/resume/1/test_fit/remove/0", follow_redirects=False).status_code == 405

    not_found_html = client.get("/nonexistent-page-xyz", headers={"accept": "text/html"})
    assert not_found_html.status_code == 404
    assert "<html" in not_found_html.text.lower()

    llms_resp = client.get("/llms.txt")
    assert llms_resp.status_code == 200
    assert "{PUBLIC_BASE_URL}" not in llms_resp.text


def test_latest_resume_runs_and_legacy_dashboard_and_compare_links(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", "")
    monkeypatch.setenv("SQLITE_PATH", str(tmp_path / "audit_history.db"))
    db.DATABASE_URL = ""
    db.SQLITE_PATH = str(tmp_path / "audit_history.db")
    db._USE_SQLITE_FALLBACK = True
    from core.app import init_all_tables
    from core.database import get_recent_resume_runs_for_user, save_resume_report_for_user

    init_all_tables()
    email = "hist@example.com"
    ids = []
    for idx in range(12):
        rid = save_resume_report_for_user(
            email,
            {"scores": {"Overall": 6.0 + idx * 0.1, "ATS": 7.0, "Status": "Ready"}, "keyword_coverage": 70},
            target_role=f"Role {idx + 1}",
        )
        ids.append(rid)

    runs = get_recent_resume_runs_for_user(email, limit=10)
    assert len(runs) == 10
    assert [r["target_role"] for r in runs][-2:] == ["Role 11", "Role 12"]
    assert runs[-1]["id"] == ids[-1]

    # Render dashboard.html with legacy report missing nested recruiter_simulation/benchmarking
    from core.config import templates
    from starlette.requests import Request

    req = Request({"type": "http", "method": "GET", "path": "/upload", "headers": [], "session": {}})
    html = templates.get_template("dashboard.html").render(
        request=req,
        report={"id": ids[-1], "scores": None, "recruiter_simulation": None, "benchmarking": "legacy"},
        analysis_inputs={"target_role": "Backend Engineer", "jd_mode": False},
        resume_versions=runs,
        progress=None,
        jd_mode=False,
        region="US",
        target_role="Backend Engineer",
        user_plan="free",
    )
    assert html.count("Compare delta") == 9


def test_booking_ics_timezone_conversion(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", "")
    monkeypatch.setenv("SQLITE_PATH", str(tmp_path / "audit_tz_ics.db"))
    db.DATABASE_URL = ""
    db.SQLITE_PATH = str(tmp_path / "audit_tz_ics.db")
    db._USE_SQLITE_FALLBACK = True
    from core.app import init_all_tables
    from services.booking.booking_db import save_booking

    init_all_tables()
    bid = save_booking(
        name="Asha",
        email="asha@example.com",
        topic="System Design",
        datetime="2099-01-15T10:00",
        link="https://meet.jit.si/tz-check-room",
        timezone="Asia/Kolkata",
    )
    client = TestClient(app)
    client.post(
        "/signup",
        data={"full_name": "Asha", "email": "asha@example.com", "password": "Password123!", "confirm_password": "Password123!"},
        follow_redirects=False,
    )
    resp = client.get(f"/book-call/{bid}/ics", follow_redirects=False)
    assert resp.status_code == 200
    assert "DTSTART:20990115T043000Z" in resp.text


def test_admin_demotion_revokes_session_and_account_delete_removes_chunks(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", "")
    monkeypatch.setenv("SQLITE_PATH", str(tmp_path / "audit_demote_delete.db"))
    db.DATABASE_URL = ""
    db.SQLITE_PATH = str(tmp_path / "audit_demote_delete.db")
    db._USE_SQLITE_FALLBACK = True
    from core.app import init_all_tables
    from core.security import hash_password, is_admin_session
    from db.repositories.vectors import ensure_vector_tables, upsert_document_chunks
    from starlette.requests import Request

    init_all_tables()
    ensure_vector_tables()
    conn = db.get_conn()
    cur = conn.cursor()
    db.execute(
        cur,
        "INSERT INTO users(full_name,email,password_hash,role,password_updated_ts,created_ts) VALUES(?,?,?,?,?,?)",
        ("Demote Admin", "demote@example.com", hash_password("Secret123!"), "admin", 1000, 1000),
    )
    db.execute(
        cur,
        "INSERT INTO users(full_name,email,password_hash,role,password_updated_ts,created_ts) VALUES(?,?,?,?,?,?)",
        ("Chunk User", "chunks@example.com", hash_password("Secret123!"), "user", 1000, 1000),
    )
    conn.commit()
    conn.close()

    req = Request({"type": "http", "method": "GET", "path": "/admin", "headers": [], "session": {"user_role": "admin", "user_email": "demote@example.com"}})
    assert is_admin_session(req) is True

    # Also verify real DB /admin-login session (sets admin=True + admin_source='db')
    admin_client = TestClient(app)
    monkeypatch.setenv("ADMIN_USERNAME", "master_env_only")
    monkeypatch.setenv("ADMIN_PASSWORD", "MasterPass999!")
    login_admin_resp = admin_client.post(
        "/admin-login",
        data={"username": "demote@example.com", "password": "Secret123!"},
        follow_redirects=False,
    )
    assert login_admin_resp.status_code == 303
    assert admin_client.get("/admin", follow_redirects=False).status_code == 200

    conn = db.get_conn()
    cur = conn.cursor()
    db.execute(cur, "UPDATE users SET role='user' WHERE email=?", ("demote@example.com",))
    conn.commit()
    conn.close()
    assert is_admin_session(req) is False
    demoted_check = admin_client.get("/admin", follow_redirects=False)
    assert demoted_check.status_code in (302, 303, 307)
    assert "/admin-login" in (demoted_check.headers.get("location") or "")

    upsert_document_chunks(
        "resume",
        "resume:1",
        ["Private resume text"],
        [[0.1, 0.2]],
        user_email="chunks@example.com",
    )
    client = TestClient(app)
    login_resp = client.post(
        "/login",
        data={"email": "chunks@example.com", "password": "Secret123!"},
        follow_redirects=False,
    )
    assert login_resp.status_code == 303
    del_resp = client.post("/account/delete", follow_redirects=False)
    assert del_resp.status_code == 303

    conn = db.get_conn()
    cur = conn.cursor()
    db.execute(cur, "SELECT COUNT(*) FROM document_chunks WHERE LOWER(user_email)=?", ("chunks@example.com",))
    assert cur.fetchone()[0] == 0
    conn.close()


def test_sandbox_isolation_and_interview_resume_and_reschedule_tz(monkeypatch, tmp_path):
    # 1. Sandbox rejects unrecognized or local provider when isolated execution is required
    monkeypatch.delenv("PYTEST_CURRENT_TEST", raising=False)
    monkeypatch.setenv("CODING_REQUIRE_ISOLATED_SANDBOX", "1")
    monkeypatch.setenv("CODING_SANDBOX_PROVIDER", "local")
    ok, _, err, _ = sandbox.run_sandboxed("def solve(x): return 1", "print(1)", "", language="python")
    assert not ok
    assert "Isolated execution provider" in err

    monkeypatch.setenv("CODING_SANDBOX_PROVIDER", "bogus_provider")
    ok2, _, err2, _ = sandbox.run_sandboxed("def solve(x): return 1", "print(1)", "", language="python")
    assert not ok2
    assert "Unsupported sandbox provider" in err2

    # 2. Rescheduling respects stored timezone (same instant in Asia/Kolkata vs existing booking)
    monkeypatch.setenv("DATABASE_URL", "")
    monkeypatch.setenv("SQLITE_PATH", str(tmp_path / "audit_reschedule_tz.db"))
    db.DATABASE_URL = ""
    db.SQLITE_PATH = str(tmp_path / "audit_reschedule_tz.db")
    db._USE_SQLITE_FALLBACK = True
    from core.app import init_all_tables
    from services.booking.booking_db import get_booking, save_booking

    init_all_tables()
    save_booking(
        name="Slot1",
        email="slot1@example.com",
        topic="System Design",
        datetime="2099-02-10T10:00",
        link="https://meet.jit.si/slot-1",
        timezone="Asia/Kolkata",
    )
    bid2 = save_booking(
        name="Slot2",
        email="slot2@example.com",
        topic="Backend",
        datetime="2099-02-10T15:00",
        link="https://meet.jit.si/slot-2",
        timezone="Asia/Kolkata",
    )
    client = TestClient(app)
    client.post(
        "/signup",
        data={"full_name": "Slot2", "email": "slot2@example.com", "password": "Password123!", "confirm_password": "Password123!"},
        follow_redirects=False,
    )
    # Attempting to reschedule bid2 to the already-booked 2099-02-10T10:00 Asia/Kolkata must be rejected
    client.post(f"/book-call/{bid2}/reschedule", data={"new_datetime": "2099-02-10T10:00"}, follow_redirects=False)
    b2 = get_booking(bid2)
    assert (b2.get("datetime") if isinstance(b2, dict) else b2[4]) == "2099-02-10T15:00"


def test_resume_drill_fresh_session_and_start_read_failure_preserves_history(monkeypatch, tmp_path):
    import json

    monkeypatch.setenv("DATABASE_URL", "")
    monkeypatch.setenv("SQLITE_PATH", str(tmp_path / "audit_drill_start.db"))
    db.DATABASE_URL = ""
    db.SQLITE_PATH = str(tmp_path / "audit_drill_start.db")
    db._USE_SQLITE_FALLBACK = True
    from core.app import init_all_tables

    init_all_tables()
    client = TestClient(app)
    client.post(
        "/signup",
        data={"full_name": "Drill User", "email": "drill@example.com", "password": "Password123!", "confirm_password": "Password123!"},
        follow_redirects=False,
    )
    # 1. Start a regular interview and populate 3 turns in DB
    gen_resp = client.post("/generate", data={"topic": "Python", "difficulty": "intermediate", "role": "Backend", "max_rounds": 3}, follow_redirects=False)
    assert gen_resp.status_code == 303
    assert gen_resp.headers["location"].startswith("/interview?session_id=")
    assert client.get(gen_resp.headers["location"]).status_code == 200
    start_resp = client.post("/interview/start")
    assert start_resp.status_code == 200
    chat_resp = client.post(
        "/interview/chat-json",
        json={
            "message": "I built REST APIs.",
            "conversation_history": [{"speaker": "interviewer", "text": start_resp.json()["reply"]}],
        },
    )
    assert chat_resp.status_code == 200

    conn = db.get_conn()
    cur = conn.cursor()
    db.execute(cur, "SELECT session_id, chat_history_json FROM interview_sessions WHERE user_email=?", ("drill@example.com",))
    old_sid, old_hist = cur.fetchone()
    conn.close()
    assert len(json.loads(old_hist)) >= 3

    # 2. Simulate transient DB read failure on /interview/start: must return 503 and preserve old_hist
    orig_exec = db.execute

    def failing_select(c, q, p=None):
        if "SELECT chat_history_json, finished" in q:
            raise RuntimeError("transient db error")
        return orig_exec(c, q, p)

    monkeypatch.setattr(db, "execute", failing_select)
    err_start = client.post("/interview/start")
    assert err_start.status_code == 503
    monkeypatch.setattr(db, "execute", orig_exec)

    conn = db.get_conn()
    cur = conn.cursor()
    db.execute(cur, "SELECT chat_history_json FROM interview_sessions WHERE session_id=?", (old_sid,))
    preserved = json.loads(cur.fetchone()[0])
    conn.close()
    assert len(preserved) >= 3

    # Even if client sends empty conversation_history after a failed load, server must append rather than overwrite
    follow_resp = client.post("/interview/chat-json", json={"message": "Also used Redis caching.", "conversation_history": []})
    assert follow_resp.status_code == 200
    conn = db.get_conn()
    cur = conn.cursor()
    db.execute(cur, "SELECT chat_history_json FROM interview_sessions WHERE session_id=?", (old_sid,))
    appended = json.loads(cur.fetchone()[0])
    conn.close()
    assert len(appended) >= 5
    assert any("REST APIs" in (t.get("text") or "") for t in appended)
    assert any("Redis caching" in (t.get("text") or "") for t in appended)

    # DB write failure on /interview/chat-json must return 503 and NOT silently return 200
    def failing_update(c, q, p=None):
        if "UPDATE interview_sessions SET chat_history_json" in q:
            raise RuntimeError("transient write error")
        return orig_exec(c, q, p)

    monkeypatch.setattr(db, "execute", failing_update)
    write_err_resp = client.post("/interview/chat-json", json={"message": "Should fail cleanly.", "conversation_history": []})
    assert write_err_resp.status_code == 503
    monkeypatch.setattr(db, "execute", orig_exec)

    # Concurrent overlapping writes: simulate stale expected_raw by mutating DB right before UPDATE
    import routers.interview as iv_mod

    orig_gen = iv_mod.generate_interviewer_response

    def concurrent_interleaver(**kwargs):
        c2 = db.get_conn()
        cur2 = c2.cursor()
        orig_exec(
            cur2,
            "UPDATE interview_sessions SET chat_history_json=? WHERE session_id=?",
            (json.dumps(appended + [{"speaker": "candidate", "text": "Winner reply"}]), old_sid),
        )
        c2.commit()
        c2.close()
        return orig_gen(**kwargs)

    monkeypatch.setattr(iv_mod, "generate_interviewer_response", concurrent_interleaver)
    stale_resp = client.post("/interview/chat-json", json={"message": "Stale overlapping reply", "conversation_history": []})
    assert stale_resp.status_code == 409
    monkeypatch.setattr(iv_mod, "generate_interviewer_response", orig_gen)

    conn = db.get_conn()
    cur = conn.cursor()
    db.execute(cur, "SELECT chat_history_json FROM interview_sessions WHERE session_id=?", (old_sid,))
    final_hist = json.loads(cur.fetchone()[0])
    conn.close()
    assert any("Winner reply" in (t.get("text") or "") for t in final_hist)
    assert not any("Stale overlapping reply" in (t.get("text") or "") for t in final_hist)

    # Deduplicate retries with same client_turn_id (lost response after commit)
    turn_id = "turn-dedup-123"
    r1 = client.post("/interview/chat-json", json={"message": "Idempotent answer.", "client_turn_id": turn_id, "conversation_history": []})
    assert r1.status_code == 200
    r2 = client.post("/interview/chat-json", json={"message": "Idempotent answer.", "client_turn_id": turn_id, "conversation_history": []})
    assert r2.status_code == 200
    assert r2.json().get("deduplicated") is True
    assert r2.json().get("reply") == r1.json().get("reply")

    conn = db.get_conn()
    cur = conn.cursor()
    db.execute(cur, "SELECT chat_history_json FROM interview_sessions WHERE session_id=?", (old_sid,))
    dedup_hist = json.loads(cur.fetchone()[0])
    conn.close()
    assert sum(1 for t in dedup_hist if t.get("client_turn_id") == turn_id) == 1

    # Temporary DB read error on /interview/finish must return 503 + error (not 200 0/10 verdict)
    def failing_finish_select(c, q, p=None):
        if "SELECT user_email, chat_history_json, finished" in q:
            raise RuntimeError("transient finish read error")
        return orig_exec(c, q, p)

    monkeypatch.setattr(db, "execute", failing_finish_select)
    fin_err = client.post("/interview/finish", json={"conversation_history": []})
    assert fin_err.status_code == 503
    assert fin_err.json().get("error")
    monkeypatch.setattr(db, "execute", orig_exec)

    # Temporary DB write error on /interview/finish must return 503 (not 200)
    def failing_finish_update(c, q, p=None):
        if "UPDATE interview_sessions SET qa_history_json" in q:
            raise RuntimeError("transient finish write error")
        return orig_exec(c, q, p)

    monkeypatch.setattr(db, "execute", failing_finish_update)
    fin_write_err = client.post("/interview/finish", json={"conversation_history": []})
    assert fin_write_err.status_code == 503
    monkeypatch.setattr(db, "execute", orig_exec)

    # /interview/finish must score the stored DB transcript even if client sends stale 1-turn history
    fin_resp = client.post(
        "/interview/finish",
        json={"conversation_history": [{"speaker": "candidate", "text": "Only stale turn"}]},
    )
    assert fin_resp.status_code == 200
    qa = fin_resp.json().get("qa_history") or []
    assert len(qa) == sum(1 for t in dedup_hist if t.get("speaker") == "candidate")

    # Completed session: /interview/start restores saved verdict; /interview/chat-json replays dedup turn (200) and rejects new replies (400)
    reload_finished = client.post("/interview/start", json={"interview_id": old_sid})
    assert reload_finished.status_code == 200
    assert reload_finished.json().get("finished") is True
    assert reload_finished.json().get("final_score") == fin_resp.json().get("final_score")

    replay_done = client.post("/interview/chat-json", json={"interview_id": old_sid, "message": "Idempotent answer.", "client_turn_id": turn_id, "conversation_history": []})
    assert replay_done.status_code == 200
    assert replay_done.json().get("deduplicated") is True

    new_after_done = client.post("/interview/chat-json", json={"interview_id": old_sid, "message": "Extra message after finish", "conversation_history": []})
    assert new_after_done.status_code == 400

    # 3. Starting a resume drill must create a fresh session_id, not reuse old_sid
    drill_resp = client.post("/interview/from-resume", data={"questions_json": json.dumps(["Explain your indexing pipeline."])})
    assert drill_resp.status_code == 200
    drill_start = client.post("/interview/start")
    assert drill_start.status_code == 200
    assert drill_start.json().get("resumed") is not True

    # Tab binding: sending a reply with explicit interview_id=old_sid (if unfinished) or a second active session targets that exact session
    gen2 = client.post("/generate", data={"topic": "SQL", "difficulty": "advanced", "role": "Data Engineer", "max_rounds": 3})
    assert gen2.status_code == 200
    conn = db.get_conn()
    cur = conn.cursor()
    db.execute(cur, "SELECT COUNT(*) FROM interview_sessions WHERE user_email=?", ("drill@example.com",))
    assert cur.fetchone()[0] == 3
    conn.close()


def test_simulator_prompt_includes_resume_and_difficulty_and_excludes_closing(monkeypatch, tmp_path):
    import json

    monkeypatch.setenv("DATABASE_URL", "")
    monkeypatch.setenv("SQLITE_PATH", str(tmp_path / "audit_sim_prompt.db"))
    db.DATABASE_URL = ""
    db.SQLITE_PATH = str(tmp_path / "audit_sim_prompt.db")
    db._USE_SQLITE_FALLBACK = True
    from core.app import init_all_tables
    import services.interview.interview_engine as ie

    init_all_tables()
    client = TestClient(app)
    client.post(
        "/signup",
        data={"full_name": "Sim User", "email": "sim@example.com", "password": "Password123!", "confirm_password": "Password123!"},
        follow_redirects=False,
    )
    sid_res = save_user_resume("sim@example.com", "Sim Resume", "text", "Built Rust and Kafka distributed stream processors.", "Systems Engineer")
    client.post("/generate", data={"topic": "Python", "difficulty": "advanced", "role": "Systems Engineer", "max_rounds": 3, "selected_resume": f"saved_{sid_res}"})

    captured_prompts = []

    def fake_completion(messages, **kwargs):
        captured_prompts.append(messages[0]["content"])
        return "Tell me about your Kafka partitioning strategy."

    monkeypatch.setattr(ie, "_chat_completion", fake_completion)
    client.post("/interview/start")
    client.post("/interview/chat-json", json={"message": "I partitioned by tenant key.", "conversation_history": []})
    assert captured_prompts
    assert "Difficulty: advanced" in captured_prompts[0]
    assert "Rust and Kafka" in captured_prompts[0]

    # Closing phase turn must be excluded from main qa_history scoring
    conn = db.get_conn()
    cur = conn.cursor()
    db.execute(cur, "SELECT session_id, chat_history_json FROM interview_sessions WHERE user_email=?", ("sim@example.com",))
    sid_val, raw_hist = cur.fetchone()
    hist = json.loads(raw_hist)
    hist.append({"speaker": "candidate", "text": "What is the team culture like?", "phase": "closing"})
    db.execute(cur, "UPDATE interview_sessions SET chat_history_json=? WHERE session_id=?", (json.dumps(hist), sid_val))
    conn.commit()
    conn.close()

    fin = client.post("/interview/finish", json={"interview_id": sid_val, "conversation_history": []})
    assert fin.status_code == 200
    qa = fin.json().get("qa_history") or []
    assert len(qa) == 1
    assert qa[0]["user_answer"] == "I partitioned by tenant key."


def test_multitab_settings_isolation_and_concurrent_finish_conflict(monkeypatch, tmp_path):
    import json

    monkeypatch.setenv("DATABASE_URL", "")
    monkeypatch.setenv("SQLITE_PATH", str(tmp_path / "audit_multitab.db"))
    db.DATABASE_URL = ""
    db.SQLITE_PATH = str(tmp_path / "audit_multitab.db")
    db._USE_SQLITE_FALLBACK = True
    from core.app import init_all_tables
    import routers.interview as iv_mod
    import services.interview.interview_engine as ie

    init_all_tables()
    client = TestClient(app)
    client.post(
        "/signup",
        data={"full_name": "Tab User", "email": "tabs@example.com", "password": "Password123!", "confirm_password": "Password123!"},
        follow_redirects=False,
    )
    res_a = save_user_resume("tabs@example.com", "Resume A", "text", "UniqueSkillAlpha Python service.", "Backend")
    res_b = save_user_resume("tabs@example.com", "Resume B", "text", "UniqueSkillBeta Go service.", "Platform")

    # Tab A: beginner + Resume A
    client.post("/generate", data={"topic": "Python", "difficulty": "beginner", "role": "Backend", "max_rounds": 3, "selected_resume": f"saved_{res_a}"})
    conn = db.get_conn()
    cur = conn.cursor()
    db.execute(cur, "SELECT session_id FROM interview_sessions WHERE user_email=? ORDER BY id DESC LIMIT 1", ("tabs@example.com",))
    sid_a = cur.fetchone()[0]
    conn.close()
    client.post("/interview/start", json={"interview_id": sid_a})

    # Tab B: advanced + Resume B (overwrites shared session cookie)
    client.post("/generate", data={"topic": "Go", "difficulty": "advanced", "role": "Platform", "max_rounds": 3, "selected_resume": f"saved_{res_b}"})
    conn = db.get_conn()
    cur = conn.cursor()
    db.execute(cur, "SELECT session_id FROM interview_sessions WHERE user_email=? ORDER BY id DESC LIMIT 1", ("tabs@example.com",))
    sid_b = cur.fetchone()[0]
    conn.close()
    client.post("/interview/start", json={"interview_id": sid_b})

    # Reply in Tab A must use Tab A's beginner + UniqueSkillAlpha config
    prompts_a = []
    orig_comp = ie._chat_completion

    def spy_comp(messages, **kwargs):
        prompts_a.append(messages[0]["content"])
        return "Tab A question"

    monkeypatch.setattr(ie, "_chat_completion", spy_comp)
    r_a = client.post("/interview/chat-json", json={"interview_id": sid_a, "message": "Answer in A", "conversation_history": []})
    assert r_a.status_code == 200
    assert "Difficulty: beginner" in prompts_a[-1]
    assert "UniqueSkillAlpha" in prompts_a[-1]
    monkeypatch.setattr(ie, "_chat_completion", orig_comp)

    # Concurrent reply while Tab A is scoring -> /interview/finish must return 409
    orig_analyze = iv_mod.analyze_answer

    def racing_analyze(**kwargs):
        c2 = db.get_conn()
        cur2 = c2.cursor()
        db.execute(cur2, "SELECT chat_history_json FROM interview_sessions WHERE session_id=?", (sid_a,))
        h2 = json.loads(cur2.fetchone()[0])
        h2.append({"speaker": "candidate", "text": "Late concurrent answer", "phase": "interview"})
        db.execute(cur2, "UPDATE interview_sessions SET chat_history_json=? WHERE session_id=?", (json.dumps(h2), sid_a))
        c2.commit()
        c2.close()
        return orig_analyze(**kwargs)

    monkeypatch.setattr(iv_mod, "analyze_answer", racing_analyze)
    race_fin = client.post("/interview/finish", json={"interview_id": sid_a, "conversation_history": []})
    assert race_fin.status_code == 409
    monkeypatch.setattr(iv_mod, "analyze_answer", orig_analyze)

    # Clean finish of Tab A must NOT block replies in still-open Tab B
    ok_fin_a = client.post("/interview/finish", json={"interview_id": sid_a, "conversation_history": []})
    assert ok_fin_a.status_code == 200
    r_b = client.post("/interview/chat-json", json={"interview_id": sid_b, "message": "Answer in B", "conversation_history": []})
    assert r_b.status_code == 200


def test_legacy_migration_backfill_and_drill_cookie_size(monkeypatch, tmp_path):
    import json
    import sqlite3
    import subprocess
    import sys

    db_file = tmp_path / "audit_legacy_mig.db"
    conn = sqlite3.connect(str(db_file))
    conn.execute(
        """
        CREATE TABLE interview_sessions(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT UNIQUE NOT NULL,
            user_email TEXT NOT NULL,
            topic TEXT,
            difficulty TEXT,
            overall_score REAL,
            qa_history_json TEXT,
            chat_history_json TEXT,
            created_at INTEGER
        )
        """
    )
    # 1. Legacy finished session (no finished/hiring_result_json columns yet)
    conn.execute(
        "INSERT INTO interview_sessions(session_id, user_email, topic, difficulty, overall_score, qa_history_json, chat_history_json, created_at) VALUES(?,?,?,?,?,?,?,?)",
        (
            "legacy-done-1",
            "legacy@example.com",
            "Python",
            "intermediate",
            8.0,
            json.dumps([{"round": 1, "question": "Q1", "user_answer": "A1", "ideal_answer": "I1", "score": 8.0}]),
            json.dumps([{"speaker": "interviewer", "text": "Opener"}, {"speaker": "candidate", "text": "A1"}, {"speaker": "interviewer", "text": "Followup"}]),
            1000,
        ),
    )
    # 2. Legacy in-progress session (already past warmup)
    conn.execute(
        "INSERT INTO interview_sessions(session_id, user_email, topic, difficulty, overall_score, qa_history_json, chat_history_json, created_at) VALUES(?,?,?,?,?,?,?,?)",
        (
            "legacy-prog-2",
            "legacy@example.com",
            "Python",
            "intermediate",
            0.0,
            "[]",
            json.dumps([{"speaker": "interviewer", "text": "Opener"}, {"speaker": "candidate", "text": "My intro"}, {"speaker": "interviewer", "text": "Topic Q1"}]),
            1000,
        ),
    )
    # 3. Legacy partially scored session (/evaluate in progress: overall_score=0.0, non-empty qa_history_json) must stay open
    conn.execute(
        "INSERT INTO interview_sessions(session_id, user_email, topic, difficulty, overall_score, qa_history_json, chat_history_json, created_at) VALUES(?,?,?,?,?,?,?,?)",
        (
            "legacy-partial-3",
            "legacy@example.com",
            "Python",
            "intermediate",
            0.0,
            json.dumps([{"round": 1, "question": "Q1", "user_answer": "Partial", "score": 7.5}]),
            "[]",
            1000,
        ),
    )
    # 4. Legacy completed 0/10 session (grading_unavailable=True in qa_history_json, overall_score=0.0) must be marked finished
    conn.execute(
        "INSERT INTO interview_sessions(session_id, user_email, topic, difficulty, overall_score, qa_history_json, chat_history_json, created_at) VALUES(?,?,?,?,?,?,?,?)",
        (
            "legacy-zero-fin-4",
            "legacy@example.com",
            "Python",
            "intermediate",
            0.0,
            json.dumps([{"round": 1, "question": "Q1", "user_answer": "A1", "ideal_answer": "I1", "score": None, "grading_unavailable": True, "rubric": {}}]),
            json.dumps([{"speaker": "interviewer", "text": "Opener"}, {"speaker": "candidate", "text": "A1"}]),
            1000,
        ),
    )
    # 5. Legacy questions_for_me fallback wording must stay open (not marked done)
    conn.execute(
        "INSERT INTO interview_sessions(session_id, user_email, topic, difficulty, overall_score, qa_history_json, chat_history_json, created_at) VALUES(?,?,?,?,?,?,?,?)",
        (
            "legacy-qfm-5",
            "legacy@example.com",
            "Python",
            "intermediate",
            0.0,
            "[]",
            json.dumps([
                {"speaker": "interviewer", "text": "Opener"},
                {"speaker": "candidate", "text": "My Q"},
                {"speaker": "interviewer", "text": "Great. Thanks for your time today \u2014 you'll hear back from us within a few days. Have a good rest of your day."},
            ]),
            1000,
        ),
    )
    conn.commit()
    conn.close()

    # Direct script invocation (python scripts/migrate_interview_sessions.py) must work
    env = {**__import__("os").environ, "DATABASE_URL": "", "SQLITE_PATH": str(db_file)}
    proc = subprocess.run([sys.executable, "scripts/migrate_interview_sessions.py"], env=env, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr

    monkeypatch.setenv("DATABASE_URL", "")
    monkeypatch.setenv("SQLITE_PATH", str(db_file))
    db.DATABASE_URL = ""
    db.SQLITE_PATH = str(db_file)
    db._USE_SQLITE_FALLBACK = True
    from core.app import init_all_tables
    from core.security import hash_password

    init_all_tables()
    conn = db.get_conn()
    cur = conn.cursor()
    db.execute(
        cur,
        "INSERT INTO users(full_name,email,password_hash,role,password_updated_ts,created_ts) VALUES(?,?,?,?,?,?)",
        ("Legacy User", "legacy@example.com", hash_password("Password123!"), "user", 1000, 1000),
    )
    conn.commit()
    conn.close()

    client = TestClient(app)
    client.post("/login", data={"email": "legacy@example.com", "password": "Password123!"}, follow_redirects=False)

    # Legacy scored session must restore verdict (finished=True, 8.0) and reject new chat
    s_done = client.post("/interview/start", json={"interview_id": "legacy-done-1"})
    assert s_done.status_code == 200
    assert s_done.json().get("finished") is True
    assert s_done.json().get("final_score") == 8.0
    assert client.post("/interview/chat-json", json={"interview_id": "legacy-done-1", "message": "Late msg", "conversation_history": []}).status_code == 400

    # Legacy in-progress session must NOT reset to warmup
    s_prog = client.post("/interview/start", json={"interview_id": "legacy-prog-2"})
    assert s_prog.status_code == 200
    assert s_prog.json().get("phase") == "interview"

    # Legacy partially scored session must stay open (finished=0)
    conn = db.get_conn()
    cur = conn.cursor()
    db.execute(cur, "SELECT finished FROM interview_sessions WHERE session_id=?", ("legacy-partial-3",))
    assert not cur.fetchone()[0]
    conn.close()

    # Legacy completed 0/10 session (grading_unavailable) must be marked finished and restore verdict
    s_zero = client.post("/interview/start", json={"interview_id": "legacy-zero-fin-4"})
    assert s_zero.status_code == 200
    assert s_zero.json().get("finished") is True
    assert client.post("/interview/chat-json", json={"interview_id": "legacy-zero-fin-4", "message": "Late", "conversation_history": []}).status_code == 400

    # Legacy questions_for_me fallback must stay open for its final reply (not marked done)
    s_qfm = client.post("/interview/start", json={"interview_id": "legacy-qfm-5"})
    assert s_qfm.status_code == 200
    assert s_qfm.json().get("finished") is not True
    assert s_qfm.json().get("phase") == "questions_for_me"
    r_qfm = client.post("/interview/chat-json", json={"interview_id": "legacy-qfm-5", "message": "Final question", "conversation_history": []})
    assert r_qfm.status_code == 200

    # Rerun migration while a new-format session is in questions_for_me: must NOT overwrite phase to done
    client.post("/generate", data={"topic": "Python", "difficulty": "intermediate", "role": "Backend", "max_rounds": 3})
    conn = db.get_conn()
    cur = conn.cursor()
    db.execute(cur, "SELECT session_id FROM interview_sessions WHERE user_email=? AND config_json IS NOT NULL ORDER BY id DESC LIMIT 1", ("legacy@example.com",))
    new_sid = cur.fetchone()[0]
    db.execute(
        cur,
        "UPDATE interview_sessions SET chat_phase='questions_for_me', chat_history_json=? WHERE session_id=?",
        (json.dumps([{"speaker": "interviewer", "text": "You'll hear back from us within a few days."}]), new_sid),
    )
    conn.commit()
    conn.close()

    proc2 = subprocess.run([sys.executable, "scripts/migrate_interview_sessions.py"], env=env, capture_output=True, text=True)
    assert proc2.returncode == 0, proc2.stderr

    conn = db.get_conn()
    cur = conn.cursor()
    db.execute(cur, "SELECT chat_phase, finished FROM interview_sessions WHERE session_id=?", (new_sid,))
    ph, fin_flag = cur.fetchone()
    conn.close()
    assert ph == "questions_for_me"
    assert not fin_flag

    # Resume drill with 2,000-char resume must keep Set-Cookie under 4,096 bytes
    long_resume = "Python FastAPI Distributed Systems " * 60
    save_user_resume("legacy@example.com", "Long Resume", "text", long_resume, "Staff Engineer")
    drill = client.post("/interview/from-resume", data={"questions_json": json.dumps(["Explain distributed locking."])})
    assert drill.status_code == 200
    set_cookie = drill.headers.get("set-cookie", "")
    assert len(set_cookie) < 4096


def test_legacy_cookie_recovery_questions_for_me_warmup_finish_and_stale_guards(monkeypatch, tmp_path):
    import base64
    import json
    import sqlite3
    import subprocess
    import sys
    from itsdangerous import TimestampSigner
    from core.config import session_secret

    def make_signed_cookie(payload: dict) -> str:
        raw = base64.b64encode(json.dumps(payload).encode("utf-8"))
        return TimestampSigner(session_secret).sign(raw).decode("utf-8")

    db_file = tmp_path / "audit_legacy_cookie_recovery.db"
    conn = sqlite3.connect(str(db_file))
    conn.execute(
        """
        CREATE TABLE interview_sessions(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT UNIQUE NOT NULL,
            user_email TEXT NOT NULL,
            topic TEXT,
            difficulty TEXT,
            overall_score REAL,
            qa_history_json TEXT,
            chat_history_json TEXT,
            created_at INTEGER
        )
        """
    )
    # 1. Legacy interview in questions_for_me with an ordinary AI reply (not the fallback text)
    conn.execute(
        "INSERT INTO interview_sessions(session_id, user_email, topic, difficulty, overall_score, qa_history_json, chat_history_json, created_at) VALUES(?,?,?,?,?,?,?,?)",
        (
            "leg-qfm-ai",
            "cookieuser@example.com",
            "Python",
            "intermediate",
            0.0,
            "[]",
            json.dumps([
                {"speaker": "interviewer", "text": "Opener"},
                {"speaker": "candidate", "text": "My answer"},
                {"speaker": "interviewer", "text": "Happy to tell you more about our engineering roadmap!"},
            ]),
            1000,
        ),
    )
    # 2. Legacy interview ended during warmup (0.0 score, empty qa_history_json, opener only)
    conn.execute(
        "INSERT INTO interview_sessions(session_id, user_email, topic, difficulty, overall_score, qa_history_json, chat_history_json, created_at) VALUES(?,?,?,?,?,?,?,?)",
        (
            "leg-warmup-end",
            "cookieuser@example.com",
            "Python",
            "intermediate",
            0.0,
            "[]",
            json.dumps([{"speaker": "interviewer", "text": "Opener"}]),
            1000,
        ),
    )
    # 3. Legacy interview for mismatch check
    conn.execute(
        "INSERT INTO interview_sessions(session_id, user_email, topic, difficulty, overall_score, qa_history_json, chat_history_json, created_at) VALUES(?,?,?,?,?,?,?,?)",
        (
            "leg-target-other",
            "cookieuser@example.com",
            "Python",
            "intermediate",
            0.0,
            "[]",
            json.dumps([{"speaker": "interviewer", "text": "Opener"}, {"speaker": "candidate", "text": "Intro"}]),
            1000,
        ),
    )
    conn.commit()
    conn.close()

    env = {**__import__("os").environ, "DATABASE_URL": "", "SQLITE_PATH": str(db_file)}
    proc = subprocess.run([sys.executable, "scripts/migrate_interview_sessions.py"], env=env, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr

    monkeypatch.setenv("DATABASE_URL", "")
    monkeypatch.setenv("SQLITE_PATH", str(db_file))
    db.DATABASE_URL = ""
    db.SQLITE_PATH = str(db_file)
    db._USE_SQLITE_FALLBACK = True
    from core.app import init_all_tables

    init_all_tables()

    # Case A: Mismatched interview_id cookie must be ignored
    c_mismatch = TestClient(app)
    c_mismatch.cookies.set(
        "session",
        make_signed_cookie({
            "user_email": "cookieuser@example.com",
            "interview_id": "leg-warmup-end",
            "finished": True,
            "final_score": 0.0,
            "hiring_result": {"decision": "No Hire", "confidence": "Low", "summary": "Incomplete"},
            "chat_phase": "questions_for_me",
        }),
    )
    mis_start = c_mismatch.post("/interview/start", json={"interview_id": "leg-target-other"})
    assert mis_start.status_code == 200
    assert mis_start.json().get("finished") is not True
    assert mis_start.json().get("phase") == "interview"

    # Case B: Normal AI reply in questions_for_me recovered from matching cookie -> next reply advances directly to done
    c_qfm = TestClient(app)
    c_qfm.cookies.set(
        "session",
        make_signed_cookie({
            "user_email": "cookieuser@example.com",
            "interview_id": "leg-qfm-ai",
            "chat_phase": "questions_for_me",
            "chat_topics_covered": 3,
            "interview_config": {"topic": "Python", "role": "Backend", "max_rounds": 3, "persona": "Neutral"},
        }),
    )
    s_qfm = c_qfm.post("/interview/start", json={"interview_id": "leg-qfm-ai"})
    assert s_qfm.status_code == 200
    assert s_qfm.json().get("phase") == "questions_for_me"
    next_qfm = c_qfm.post("/interview/chat-json", json={"interview_id": "leg-qfm-ai", "message": "Thanks, that answers everything!", "conversation_history": []})
    assert next_qfm.status_code == 200
    assert next_qfm.json().get("phase") == "done"

    # Stale cookie replay after recovery must NOT revert chat_phase back to interview/questions_for_me
    stale_qfm = TestClient(app)
    stale_qfm.cookies.set(
        "session",
        make_signed_cookie({
            "user_email": "cookieuser@example.com",
            "interview_id": "leg-qfm-ai",
            "finished": True,
            "final_score": 1.0,
            "hiring_result": {"decision": "Stale"},
        }),
    )
    assert stale_qfm.post("/interview/chat-json", json={"interview_id": "leg-qfm-ai", "message": "Should be done", "conversation_history": []}).status_code == 400

    # Case C: Warmup-ended session (0/10 Incomplete Session, empty qa_history) restored from matching cookie
    c_warmup = TestClient(app)
    warmup_cookie = make_signed_cookie({
        "user_email": "cookieuser@example.com",
        "interview_id": "leg-warmup-end",
        "finished": True,
        "final_score": 0.0,
        "hiring_result": {"decision": "No Hire", "confidence": "Low", "summary": "Incomplete Session", "panel_notes": []},
    })
    c_warmup.cookies.set("session", warmup_cookie)
    w_start = c_warmup.post("/interview/start", json={"interview_id": "leg-warmup-end"})
    assert w_start.status_code == 200
    assert w_start.json().get("finished") is True
    assert w_start.json().get("final_score") == 0.0
    assert w_start.json().get("hiring_result", {}).get("summary") == "Incomplete Session"

    # Subsequent reload without finished cookie still shows saved verdict & rejects new replies
    c_reload = TestClient(app)
    c_reload.cookies.set("session", make_signed_cookie({"user_email": "cookieuser@example.com", "interview_id": "leg-warmup-end"}))
    w_reload = c_reload.post("/interview/start", json={"interview_id": "leg-warmup-end"})
    assert w_reload.status_code == 200
    assert w_reload.json().get("finished") is True
    assert w_reload.json().get("final_score") == 0.0
    assert c_reload.post("/interview/chat-json", json={"interview_id": "leg-warmup-end", "message": "Too late", "conversation_history": []}).status_code == 400

    # Stale cookie attempting to overwrite an already-saved verdict must be ignored
    c_stale_verdict = TestClient(app)
    c_stale_verdict.cookies.set(
        "session",
        make_signed_cookie({
            "user_email": "cookieuser@example.com",
            "interview_id": "leg-warmup-end",
            "finished": True,
            "final_score": 9.9,
            "hiring_result": {"decision": "Strong Hire", "summary": "Tampered stale"},
        }),
    )
    w_after_stale = c_stale_verdict.post("/interview/start", json={"interview_id": "leg-warmup-end"})
    assert w_after_stale.json().get("final_score") == 0.0
    assert w_after_stale.json().get("hiring_result", {}).get("summary") == "Incomplete Session"


def test_multi_tab_phase_isolation_across_cookie_and_dedup(tmp_path, monkeypatch):
    """Completing an older tab must not write chat_phase='done' into the cookie for a newer tab."""
    import json
    import sqlite3
    from fastapi.testclient import TestClient
    import core.database as db
    from core.app import app, init_all_tables

    db_file = tmp_path / "tab_phase_isolation.db"
    monkeypatch.setenv("DATABASE_URL", "")
    monkeypatch.setenv("SQLITE_PATH", str(db_file))
    db.DATABASE_URL = ""
    db.SQLITE_PATH = str(db_file)
    db._USE_SQLITE_FALLBACK = True
    init_all_tables()

    conn = sqlite3.connect(str(db_file))
    conn.execute(
        "INSERT INTO interview_sessions(session_id, user_email, topic, difficulty, overall_score, qa_history_json, chat_history_json, config_json, chat_phase, created_at) VALUES(?,?,?,?,?,?,?,?,?,?)",
        (
            "tab-old",
            "tabphase@example.com",
            "Python",
            "intermediate",
            0.0,
            "[]",
            json.dumps([
                {"speaker": "interviewer", "text": "Opener"},
                {"speaker": "candidate", "text": "Answer", "phase": "interview"},
                {"speaker": "interviewer", "text": "Do you have any questions for me?"},
            ]),
            json.dumps({"role": "Backend Engineer", "company": "Acme", "persona": "Neutral", "max_rounds": 3}),
            "questions_for_me",
            1000,
        ),
    )
    conn.execute(
        "INSERT INTO interview_sessions(session_id, user_email, topic, difficulty, overall_score, qa_history_json, chat_history_json, created_at) VALUES(?,?,?,?,?,?,?,?)",
        (
            "tab-new",
            "tabphase@example.com",
            "System Design",
            "intermediate",
            0.0,
            "[]",
            json.dumps([{"speaker": "interviewer", "text": "New tab opener"}]),
            1001,
        ),
    )
    conn.commit()
    conn.close()

    # Reuse the signed cookie helper from the test module
    from itsdangerous import TimestampSigner
    import base64
    from core.config import session_secret

    def make_cookie(data: dict) -> str:
        payload = base64.b64encode(json.dumps(data).encode("utf-8"))
        return TimestampSigner(session_secret).sign(payload).decode("utf-8")

    client = TestClient(app)
    client.cookies.set("session", make_cookie({
        "user_email": "tabphase@example.com",
        "interview_id": "tab-new",
        "chat_phase": "warmup",
        "chat_topics_covered": 0,
    }))

    # Finish the older tab and also hit deduplicated replay on it
    r_old = client.post("/interview/chat-json", json={
        "interview_id": "tab-old",
        "message": "No more questions, thank you.",
        "client_turn_id": "turn-old-final",
        "conversation_history": [],
    })
    assert r_old.status_code == 200
    assert r_old.json().get("phase") == "done"

    r_dedup = client.post("/interview/chat-json", json={
        "interview_id": "tab-old",
        "message": "No more questions, thank you.",
        "client_turn_id": "turn-old-final",
        "conversation_history": [],
    })
    assert r_dedup.status_code == 200
    assert r_dedup.json().get("deduplicated") is True
    assert r_dedup.json().get("phase") == "done"

    # Reloading the newer tab must still see warmup, and its first reply must succeed
    r_new_start = client.post("/interview/start", json={"interview_id": "tab-new"})
    assert r_new_start.status_code == 200
    assert r_new_start.json().get("phase") == "warmup"

    monkeypatch.setattr(
        "routers.interview.generate_interviewer_response",
        lambda **kwargs: "Tell me about a system you designed.",
    )
    r_new_reply = client.post("/interview/chat-json", json={
        "interview_id": "tab-new",
        "message": "Hi, excited to be here.",
        "client_turn_id": "turn-new-1",
        "conversation_history": [],
    })
    assert r_new_reply.status_code == 200
    assert r_new_reply.json().get("phase") == "interview"


def test_paused_reply_rejected_409_after_legacy_phase_recovery(tmp_path, monkeypatch):
    """A reply generated before legacy phase recovery must return 409 and preserve questions_for_me."""
    import base64
    import json
    import sqlite3
    from fastapi.testclient import TestClient
    from itsdangerous import TimestampSigner
    import core.database as db
    from core.app import app, init_all_tables
    from core.config import session_secret

    db_file = tmp_path / "paused_legacy_cas.db"
    monkeypatch.setenv("DATABASE_URL", "")
    monkeypatch.setenv("SQLITE_PATH", str(db_file))
    db.DATABASE_URL = ""
    db.SQLITE_PATH = str(db_file)
    db._USE_SQLITE_FALLBACK = True
    init_all_tables()

    initial_history = [
        {"speaker": "interviewer", "text": "Opener"},
        {"speaker": "candidate", "text": "My background", "phase": "warmup"},
        {"speaker": "interviewer", "text": "What questions do you have for me?"},
    ]
    conn = sqlite3.connect(str(db_file))
    conn.execute(
        "INSERT INTO interview_sessions(session_id, user_email, topic, difficulty, overall_score, qa_history_json, chat_history_json, created_at) VALUES(?,?,?,?,?,?,?,?)",
        (
            "leg-paused-qfm",
            "casuser@example.com",
            "Python",
            "intermediate",
            0.0,
            "[]",
            json.dumps(initial_history),
            1000,
        ),
    )
    conn.commit()
    conn.close()

    def make_cookie(data: dict) -> str:
        payload = base64.b64encode(json.dumps(data).encode("utf-8"))
        return TimestampSigner(session_secret).sign(payload).decode("utf-8")

    # Client A starts /interview/chat-json before legacy phase recovery runs
    client_a = TestClient(app)
    client_a.cookies.set("session", make_cookie({
        "user_email": "casuser@example.com",
        "interview_id": "leg-paused-qfm",
    }))

    # Client B holds the legacy cookie with chat_phase='questions_for_me'
    client_b = TestClient(app)
    client_b.cookies.set("session", make_cookie({
        "user_email": "casuser@example.com",
        "interview_id": "leg-paused-qfm",
        "chat_phase": "questions_for_me",
        "interview_config": {"role": "SWE", "company": "Acme", "persona": "Neutral", "max_rounds": 3},
    }))

    recovered_inside_pause = {"done": False}

    def paused_generate(**kwargs):
        if not recovered_inside_pause["done"]:
            recovered_inside_pause["done"] = True
            r_b = client_b.post("/interview/start", json={"interview_id": "leg-paused-qfm"})
            assert r_b.status_code == 200
            assert r_b.json().get("phase") == "questions_for_me"
        return "Stale closing reply"

    monkeypatch.setattr("routers.interview.generate_interviewer_response", paused_generate)

    r_a = client_a.post("/interview/chat-json", json={
        "interview_id": "leg-paused-qfm",
        "message": "What is the team culture like?",
        "client_turn_id": "turn-retry-1",
        "conversation_history": [],
    })
    assert r_a.status_code == 409

    # Recovered phase and original transcript must remain intact
    conn = sqlite3.connect(str(db_file))
    row = conn.execute(
        "SELECT chat_phase, chat_history_json FROM interview_sessions WHERE session_id=?",
        ("leg-paused-qfm",),
    ).fetchone()
    conn.close()
    assert row[0] == "questions_for_me"
    assert len(json.loads(row[1])) == len(initial_history)

    # Retrying the same turn from questions_for_me advances to done exactly once
    r_retry = client_a.post("/interview/chat-json", json={
        "interview_id": "leg-paused-qfm",
        "message": "What is the team culture like?",
        "client_turn_id": "turn-retry-1",
        "conversation_history": [],
    })
    assert r_retry.status_code == 200
    assert r_retry.json().get("phase") == "done"

    conn = sqlite3.connect(str(db_file))
    row_after = conn.execute(
        "SELECT chat_phase, chat_history_json FROM interview_sessions WHERE session_id=?",
        ("leg-paused-qfm",),
    ).fetchone()
    conn.close()
    assert row_after[0] == "done"
    saved_turns = json.loads(row_after[1])
    assert len(saved_turns) == len(initial_history) + 2
    assert sum(1 for t in saved_turns if t.get("client_turn_id") == "turn-retry-1") == 1


def test_retry_dedup_preserves_questions_for_me_and_returns_done_only_when_done(tmp_path, monkeypatch):
    """Retrying a saved turn in questions_for_me must not advance phase to done; only finished/done rows return done."""
    import base64
    import json
    import sqlite3
    from fastapi.testclient import TestClient
    from itsdangerous import TimestampSigner
    import core.database as db
    from core.app import app, init_all_tables
    from core.config import session_secret

    db_file = tmp_path / "retry_dedup_qfm.db"
    monkeypatch.setenv("DATABASE_URL", "")
    monkeypatch.setenv("SQLITE_PATH", str(db_file))
    db.DATABASE_URL = ""
    db.SQLITE_PATH = str(db_file)
    db._USE_SQLITE_FALLBACK = True
    init_all_tables()

    def make_cookie(data: dict) -> str:
        payload = base64.b64encode(json.dumps(data).encode("utf-8"))
        return TimestampSigner(session_secret).sign(payload).decode("utf-8")

    # Seed two sessions in closing phase so the next reply advances into questions_for_me:
    # 1) ordinary AI reply, 2) questions_for_me fallback-style farewell phrasing
    conn = sqlite3.connect(str(db_file))
    for sid in ("retry-ai-qfm", "retry-fb-qfm"):
        conn.execute(
            "INSERT INTO interview_sessions(session_id, user_email, topic, difficulty, overall_score, qa_history_json, chat_history_json, config_json, chat_phase, created_at) VALUES(?,?,?,?,?,?,?,?,?,?)",
            (
                sid,
                "retryuser@example.com",
                "Python",
                "intermediate",
                0.0,
                "[]",
                json.dumps([
                    {"speaker": "interviewer", "text": "Opener"},
                    {"speaker": "candidate", "text": "My answer", "phase": "interview"},
                    {"speaker": "interviewer", "text": "Thanks, we are wrapping up soon."},
                ]),
                json.dumps({"role": "SWE", "company": "Acme", "persona": "Neutral", "max_rounds": 1}),
                "closing",
                1000,
            ),
        )
    conn.commit()
    conn.close()

    # Case 1: Ordinary AI reply reaching questions_for_me (explicit interview_id)
    monkeypatch.setattr(
        "routers.interview.generate_interviewer_response",
        lambda **kwargs: "Before we wrap up, do you have any questions for me?",
    )
    c_ai = TestClient(app)
    c_ai.cookies.set("session", make_cookie({"user_email": "retryuser@example.com", "interview_id": "retry-ai-qfm"}))

    r1 = c_ai.post("/interview/chat-json", json={
        "interview_id": "retry-ai-qfm",
        "message": "Here is my closing thought.",
        "client_turn_id": "turn-to-qfm-ai",
        "conversation_history": [],
    })
    assert r1.status_code == 200
    assert r1.json().get("phase") == "questions_for_me"

    conn = sqlite3.connect(str(db_file))
    before_history = conn.execute("SELECT chat_history_json FROM interview_sessions WHERE session_id=?", ("retry-ai-qfm",)).fetchone()[0]
    conn.close()

    # Retry same client_turn_id (both explicit interview_id and cookie-only interview_id)
    for payload in (
        {"interview_id": "retry-ai-qfm", "message": "Here is my closing thought.", "client_turn_id": "turn-to-qfm-ai", "conversation_history": []},
        {"message": "Here is my closing thought.", "client_turn_id": "turn-to-qfm-ai", "conversation_history": []},
    ):
        r_dup = c_ai.post("/interview/chat-json", json=payload)
        assert r_dup.status_code == 200
        assert r_dup.json().get("deduplicated") is True
        assert r_dup.json().get("phase") == "questions_for_me"
        assert r_dup.json().get("reply") == "Before we wrap up, do you have any questions for me?"

    conn = sqlite3.connect(str(db_file))
    row_ai = conn.execute("SELECT chat_phase, chat_history_json FROM interview_sessions WHERE session_id=?", ("retry-ai-qfm",)).fetchone()
    conn.close()
    assert row_ai[0] == "questions_for_me"
    assert row_ai[1] == before_history

    # Case 2: questions_for_me fallback phrasing containing "you'll hear back from us within a few days"
    monkeypatch.setattr(
        "routers.interview.generate_interviewer_response",
        lambda **kwargs: "Thank you for your time today — you'll hear back from us within a few days. Do you have any questions for me?",
    )
    c_fb = TestClient(app)
    c_fb.cookies.set("session", make_cookie({"user_email": "retryuser@example.com", "interview_id": "retry-fb-qfm"}))

    r_fb1 = c_fb.post("/interview/chat-json", json={
        "interview_id": "retry-fb-qfm",
        "message": "That covers my experience.",
        "client_turn_id": "turn-to-qfm-fb",
        "conversation_history": [],
    })
    assert r_fb1.status_code == 200
    assert r_fb1.json().get("phase") == "questions_for_me"

    r_fb_dup = c_fb.post("/interview/chat-json", json={
        "interview_id": "retry-fb-qfm",
        "message": "That covers my experience.",
        "client_turn_id": "turn-to-qfm-fb",
        "conversation_history": [],
    })
    assert r_fb_dup.status_code == 200
    assert r_fb_dup.json().get("deduplicated") is True
    assert r_fb_dup.json().get("phase") == "questions_for_me"

    # Send actual final reply from questions_for_me -> done, then retry it
    r_final = c_ai.post("/interview/chat-json", json={
        "interview_id": "retry-ai-qfm",
        "message": "What does success look like in the first 90 days?",
        "client_turn_id": "turn-final-qfm",
        "conversation_history": [],
    })
    assert r_final.status_code == 200
    assert r_final.json().get("phase") == "done"

    r_final_dup = c_ai.post("/interview/chat-json", json={
        "interview_id": "retry-ai-qfm",
        "message": "What does success look like in the first 90 days?",
        "client_turn_id": "turn-final-qfm",
        "conversation_history": [],
    })
    assert r_final_dup.status_code == 200
    assert r_final_dup.json().get("deduplicated") is True
    assert r_final_dup.json().get("phase") == "done"

    conn = sqlite3.connect(str(db_file))
    saved_final = json.loads(
        conn.execute("SELECT chat_history_json FROM interview_sessions WHERE session_id=?", ("retry-ai-qfm",)).fetchone()[0]
    )
    conn.close()
    assert sum(1 for t in saved_final if t.get("client_turn_id") == "turn-final-qfm") == 1

    # Score the interview and confirm replay still returns done after scoring
    monkeypatch.setattr("routers.interview.generate_ideal_answer", lambda *a, **kw: "Ideal answer")
    monkeypatch.setattr(
        "routers.interview.analyze_answer",
        lambda **kwargs: {"overall": 8.0, "rubric": {"clarity": 8}, "strengths": ["Clear"], "improvements": []},
    )
    monkeypatch.setattr("routers.interview.score_candidate_questions", lambda *a, **kw: {"score": 8, "notes": "Thoughtful"})
    r_fin = c_ai.post("/interview/finish", json={"interview_id": "retry-ai-qfm", "conversation_history": saved_final})
    assert r_fin.status_code == 200

    r_after_finish_dup = c_ai.post("/interview/chat-json", json={
        "interview_id": "retry-ai-qfm",
        "message": "What does success look like in the first 90 days?",
        "client_turn_id": "turn-final-qfm",
        "conversation_history": [],
    })
    assert r_after_finish_dup.status_code == 200
    assert r_after_finish_dup.json().get("deduplicated") is True
    assert r_after_finish_dup.json().get("phase") == "done"


def test_generate_prg_redirect_and_reload_restores_verdict(tmp_path, monkeypatch):
    """POST /generate must PRG-redirect to /interview?session_id=... so browser reload restores the verdict."""
    import sqlite3
    from fastapi.testclient import TestClient
    import core.database as db
    from core.app import app, init_all_tables

    db_file = tmp_path / "prg_reload.db"
    monkeypatch.setenv("DATABASE_URL", "")
    monkeypatch.setenv("SQLITE_PATH", str(db_file))
    db.DATABASE_URL = ""
    db.SQLITE_PATH = str(db_file)
    db._USE_SQLITE_FALLBACK = True
    init_all_tables()

    client = TestClient(app)
    client.post(
        "/signup",
        data={
            "full_name": "PRG User",
            "email": "prguser@example.com",
            "password": "Password123!",
            "confirm_password": "Password123!",
        },
        follow_redirects=False,
    )

    gen_resp = client.post(
        "/generate",
        data={"topic": "Python", "difficulty": "intermediate", "role": "Backend", "max_rounds": 3},
        follow_redirects=False,
    )
    assert gen_resp.status_code == 303
    location = gen_resp.headers["location"]
    assert location.startswith("/interview?session_id=")
    sid = location.split("session_id=", 1)[1]

    page_resp = client.get(location)
    assert page_resp.status_code == 200
    assert f'data-interview-id="{sid}"' in page_resp.text

    start_resp = client.post("/interview/start", json={"interview_id": sid})
    assert start_resp.status_code == 200
    opener = start_resp.json()["reply"]

    monkeypatch.setattr("routers.interview.generate_interviewer_response", lambda **kwargs: "Tell me more about that.")
    chat_resp = client.post(
        "/interview/chat-json",
        json={"interview_id": sid, "message": "I built async APIs.", "client_turn_id": "prg-turn-1", "conversation_history": []},
    )
    assert chat_resp.status_code == 200

    monkeypatch.setattr("routers.interview.generate_ideal_answer", lambda *a, **kw: "Ideal")
    monkeypatch.setattr(
        "routers.interview.analyze_answer",
        lambda **kwargs: {"overall": 8.5, "rubric": {"clarity": 8.5}, "strengths": ["Clear"], "improvements": []},
    )
    monkeypatch.setattr("routers.interview.score_candidate_questions", lambda *a, **kw: {"score": 8, "notes": "Good"})

    fin_resp = client.post(
        "/interview/finish",
        json={
            "interview_id": sid,
            "conversation_history": [],
        },
    )
    assert fin_resp.status_code == 200

    # Reloading the redirected GET URL must NOT create a new session and must restore the saved verdict
    reload_page = client.get(location)
    assert reload_page.status_code == 200
    assert f'data-interview-id="{sid}"' in reload_page.text

    reload_start = client.post("/interview/start", json={"interview_id": sid})
    assert reload_start.status_code == 200
    assert reload_start.json().get("finished") is True
    assert reload_start.json().get("final_score") == 8.5

    conn = sqlite3.connect(str(db_file))
    cnt = conn.execute("SELECT COUNT(*) FROM interview_sessions WHERE user_email=?", ("prguser@example.com",)).fetchone()[0]
    conn.close()
    assert cnt == 1

    # Verify questions_for_me prompt forbids asking new technical questions
    import services.interview.interview_engine as eng
    captured = {}

    def fake_chat(messages, **kwargs):
        captured["system"] = messages[0]["content"]
        return "Do you have any questions for me about the team?"

    monkeypatch.setattr(eng, "_chat_completion", fake_chat)
    eng.generate_interviewer_response(
        [{"speaker": "interviewer", "text": "Opener"}, {"speaker": "candidate", "text": "Answer"}],
        {"role": "SWE", "company": "Acme", "topic": "Python", "round_type": "technical", "difficulty": "intermediate", "max_rounds": 3},
        persona="Neutral",
        phase="questions_for_me",
    )
    assert "do not ask any more technical or interview questions" in captured["system"].lower()
