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
