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
    assert gen_resp.status_code == 200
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
        if "SELECT chat_history_json FROM interview_sessions" in q:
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

    # /interview/finish must score the stored DB transcript even if client sends stale 1-turn history
    fin_resp = client.post(
        "/interview/finish",
        json={"conversation_history": [{"speaker": "candidate", "text": "Only stale turn"}]},
    )
    assert fin_resp.status_code == 200
    qa = fin_resp.json().get("qa_history") or []
    assert len(qa) == sum(1 for t in dedup_hist if t.get("speaker") == "candidate")

    # Temporary DB read error on /interview/finish must return 503 + error (not 200 0/10 verdict)
    def failing_finish_select(c, q, p=None):
        if "SELECT user_email, chat_history_json FROM interview_sessions" in q:
            raise RuntimeError("transient finish read error")
        return orig_exec(c, q, p)

    monkeypatch.setattr(db, "execute", failing_finish_select)
    fin_err = client.post("/interview/finish", json={"conversation_history": []})
    assert fin_err.status_code == 503
    assert fin_err.json().get("error")
    monkeypatch.setattr(db, "execute", orig_exec)

    # 3. Starting a resume drill must create a fresh session_id, not reuse old_sid
    drill_resp = client.post("/interview/from-resume", data={"questions_json": json.dumps(["Explain your indexing pipeline."])})
    assert drill_resp.status_code == 200
    drill_start = client.post("/interview/start")
    assert drill_start.status_code == 200
    assert drill_start.json().get("resumed") is not True

    conn = db.get_conn()
    cur = conn.cursor()
    db.execute(cur, "SELECT COUNT(*) FROM interview_sessions WHERE user_email=?", ("drill@example.com",))
    assert cur.fetchone()[0] == 2
    conn.close()
