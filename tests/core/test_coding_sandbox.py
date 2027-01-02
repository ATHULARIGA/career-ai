from services.coding import coding_platform, sandbox


def test_sandbox_blocks_dangerous_imports_and_builtins():
    for bad_code in [
        "import os\ndef solve(x):\n    return str(os.environ)",
        "import subprocess\ndef solve(x):\n    return ''",
        "def solve(x):\n    return open('/etc/passwd').read()",
        "def solve(x):\n    return str(__import__('os').listdir('.'))",
    ]:
        ok, out, err, _ = coding_platform.run_code_once(bad_code, "5", language="python")
        assert not ok
        assert "Sandbox Policy" in err


def test_sandbox_allows_safe_dsa_and_strips_env(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-secret-test")
    monkeypatch.setenv("DATABASE_URL", "postgres://secret")
    env = sandbox._minimal_env()
    assert "OPENAI_API_KEY" not in env
    assert "DATABASE_URL" not in env

    safe_code = (
        "from collections import Counter\n"
        "import math\n"
        "def solve(x):\n"
        "    c = Counter(x.strip())\n"
        "    return f'{c[\"a\"]}-{math.gcd(12, 8)}'\n"
    )
    ok, out, err, _ = coding_platform.run_code_once(safe_code, "banana", language="python")
    assert ok, err
    assert out.strip() == "3-4"


def test_sandbox_piston_provider(monkeypatch):
    monkeypatch.setenv("CODING_SANDBOX_PROVIDER", "piston")

    class FakeResp:
        def raise_for_status(self):
            pass

        def json(self):
            return {"run": {"code": 0, "stdout": "42\n", "stderr": ""}}

    monkeypatch.setattr(sandbox.requests, "post", lambda *a, **kw: FakeResp())
    ok, out, err, _ = coding_platform.run_code_once("def solve(x):\n    return '42'", "1", language="python")
    assert ok
    assert out.strip() == "42"


def test_sandbox_auto_falls_back_to_wandbox_when_runtime_missing(monkeypatch):
    monkeypatch.setenv("CODING_SANDBOX_PROVIDER", "local")
    monkeypatch.setenv("CODING_SANDBOX_NO_REMOTE", "0")
    monkeypatch.setattr(sandbox.shutil, "which", lambda _: None)

    class FakeResp:
        def raise_for_status(self):
            pass

        def json(self):
            return {"status": "0", "program_output": "0 1\n", "program_error": ""}

    monkeypatch.setattr(sandbox.requests, "post", lambda *a, **kw: FakeResp())
    ok, out, err, _ = coding_platform.run_code_once("public class Solution { public static String solve(String x){ return \"0 1\"; } }", "2 7\n9", language="java")
    assert ok
    assert out.strip() == "0 1"


def test_ai_review_and_api_run_sync():
    from fastapi.testclient import TestClient
    from main import app

    client = TestClient(app)
    from uuid import uuid4

    payload = {"problem_id": "two-sum-indices", "language": "python", "code": "def solve(x):\n    return '0 1'"}
    assert client.post("/coding/api/ai-review", data=payload).status_code == 401
    signup = client.post("/signup", data={
        "full_name": "Coding Test", "email": f"coding-{uuid4().hex}@example.test",
        "password": "TestPass123!", "confirm_password": "TestPass123!",
    }, follow_redirects=False)
    assert signup.status_code == 303
    rev = client.post("/coding/api/ai-review", data=payload)
    assert rev.status_code == 200
    assert rev.json()["ok"] is True
    assert "time_complexity" in rev.json()["review"]

    run_resp = client.post("/coding/api/run", data={"problem_id": "two-sum-indices", "language": "python", "code": "def solve(x):\n    return '0 1'"})
    assert run_resp.status_code == 200
    payload = run_resp.json()
    assert "solved_count" in payload
    assert isinstance(payload.get("timeline"), list)


def test_judge0_retries_transient_502_then_succeeds(monkeypatch):
    monkeypatch.setenv("CODING_SANDBOX_PROVIDER", "judge0")
    monkeypatch.setenv("CODING_JUDGE0_URL", "https://ce.judge0.example")
    monkeypatch.setenv("CODING_JUDGE0_RETRIES", "2")
    monkeypatch.setenv("CODING_SANDBOX_FALLBACK", "0")

    calls = []

    class FakeResp:
        def __init__(self, status_code, body):
            self.status_code = status_code
            self._body = body

        def raise_for_status(self):
            if self.status_code >= 400:
                err = sandbox.requests.exceptions.HTTPError(f"{self.status_code} Server Error")
                err.response = self
                raise err

        def json(self):
            return self._body

    def fake_post(url, *args, **kwargs):
        calls.append(url)
        if len(calls) == 1:
            return FakeResp(502, {})
        return FakeResp(200, {"status": {"id": 3}, "stdout": "0 1\n", "stderr": ""})

    monkeypatch.setattr(sandbox.requests, "post", fake_post)
    ok, out, err, _ = coding_platform.run_code_once("def solve(x):\n    return '0 1'", "2 7\n9", language="python")
    assert ok, err
    assert out.strip() == "0 1"
    assert len(calls) == 2


def test_judge0_falls_back_to_wandbox_on_502(monkeypatch):
    monkeypatch.setenv("CODING_SANDBOX_PROVIDER", "judge0")
    monkeypatch.setenv("CODING_JUDGE0_URL", "https://ce.judge0.example")
    monkeypatch.setenv("CODING_JUDGE0_RETRIES", "1")
    monkeypatch.setenv("CODING_SANDBOX_FALLBACK", "1")
    monkeypatch.setenv("VERCEL", "1")  # Verify fallback still works on Vercel despite default no_remote=1

    seen = []

    class FakeResp:
        def __init__(self, status_code, body):
            self.status_code = status_code
            self._body = body

        def raise_for_status(self):
            if self.status_code >= 400:
                err = sandbox.requests.exceptions.HTTPError(f"{self.status_code} Server Error")
                err.response = self
                raise err

        def json(self):
            return self._body

    def fake_post(url, *args, **kwargs):
        seen.append(url)
        if "judge0" in url:
            return FakeResp(502, {})
        return FakeResp(200, {"status": "0", "program_output": "ok-from-wandbox\n", "program_error": ""})

    monkeypatch.setattr(sandbox.requests, "post", fake_post)
    ok, out, err, _ = coding_platform.run_code_once("def solve(x):\n    return 'ok-from-wandbox'", "1", language="python")
    assert ok, err
    assert out.strip() == "ok-from-wandbox"
    assert sum("judge0" in u for u in seen) == 2
    assert sum("wandbox" in u for u in seen) == 1


def test_evaluate_submission_reports_service_unavailable_and_fails_fast(monkeypatch):
    monkeypatch.setenv("CODING_SANDBOX_PROVIDER", "judge0")
    monkeypatch.setenv("CODING_JUDGE0_URL", "https://ce.judge0.example")
    monkeypatch.setenv("CODING_JUDGE0_RETRIES", "0")
    monkeypatch.setenv("CODING_SANDBOX_FALLBACK", "1")

    seen = []

    class FakeResp:
        status_code = 502

        def raise_for_status(self):
            err = sandbox.requests.exceptions.HTTPError("502 Server Error: Bad Gateway")
            err.response = self
            raise err

        def json(self):
            return {}

    def fake_post(url, *args, **kwargs):
        seen.append(url)
        return FakeResp()

    monkeypatch.setattr(sandbox.requests, "post", fake_post)
    problem = {
        "sample_tests": [
            {"input": "1", "expected": "1"},
            {"input": "2", "expected": "2"},
        ],
        "hidden_tests": [{"input": "3", "expected": "3"}],
        "constraints": [],
    }
    res = coding_platform.evaluate_submission(problem, "def solve(x):\n    return x", language="python", mode="submit")
    assert res["status"] == "Service Unavailable"
    assert res["failure_reason"] == "service_unavailable"
    assert res["passed"] == 0
    assert res["total"] == 3
    assert len(res["cases"]) == 1  # failed fast after case 1
    assert "judge0.example" not in res["cases"][0]["actual"]
    assert res["cases"][0]["actual"] == coding_platform.SANDBOX_UNAVAILABLE_MSG
    assert len(seen) == 2  # 1 judge0 + 1 wandbox, did not repeat for cases 2 & 3


def test_submit_browser_fallback_verify_ticket_flow(monkeypatch):
    from fastapi.testclient import TestClient
    from main import app
    import json
    import routers.coding as coding_router

    monkeypatch.setattr(coding_router, "CODING_ASYNC_JUDGE", False)
    monkeypatch.setenv("CODING_SANDBOX_PROVIDER", "judge0")
    monkeypatch.setenv("CODING_JUDGE0_URL", "https://ce.judge0.example")
    monkeypatch.setenv("CODING_JUDGE0_RETRIES", "0")
    monkeypatch.setenv("CODING_SANDBOX_FALLBACK", "1")
    monkeypatch.setenv("CODING_ASYNC_JUDGE", "0")

    class FakeResp:
        status_code = 502

        def raise_for_status(self):
            err = sandbox.requests.exceptions.HTTPError("502 Server Error: Bad Gateway")
            err.response = self
            raise err

        def json(self):
            return {}

    monkeypatch.setattr(sandbox.requests, "post", lambda *a, **kw: FakeResp())

    from uuid import uuid4

    client = TestClient(app)
    # Guest requests must be blocked before ticket/verification processing.
    unauth = client.post(
        "/coding/api/submit-browser-verify",
        data={
            "problem_id": "two-sum-indices",
            "language": "python",
            "code": "def solve(x):\n    return '0 1'",
            "outputs_json": '["0 1", "1 2", "0 1"]',
            "errors_json": '["", "", ""]',
            "runtimes_json": '[1.0, 1.0, 1.0]',
        },
    )
    assert unauth.status_code == 401
    assert unauth.json()["login_required"] is True

    guest_sub = client.post(
        "/coding/api/submit",
        data={"problem_id": "two-sum-indices", "language": "python", "code": "def solve(x):\n    return '0 1'"},
    )
    assert guest_sub.status_code == 401
    assert guest_sub.json()["login_required"] is True

    guest_form = client.post(
        "/coding/submit",
        data={"problem_id": "two-sum-indices", "language": "python", "code": "def solve(x):\n    return '0 1'"},
        follow_redirects=False,
    )
    assert guest_form.status_code == 303
    assert guest_form.headers["location"].startswith("/login?next=")

    guest_html = client.get("/coding?problem=two-sum-indices").text
    assert "You need to log in / sign up to Run" in guest_html
    assert "You need to log in / sign up to Submit" in guest_html
    assert "Join ResuMate to Code!" in guest_html
    assert 'id="lcAuthModal"' in guest_html
    assert "/auth/google?next=" in guest_html
    assert "or you can sign in with" in guest_html

    # Sign in to test ticketed browser-verify submit flow.
    email = f"verify-{uuid4().hex}@example.test"
    signup = client.post(
        "/signup",
        data={"full_name": "Verify User", "email": email, "password": "TestPass123!", "confirm_password": "TestPass123!"},
        follow_redirects=False,
    )
    assert signup.status_code == 303

    # Without ticket -> rejected
    no_ticket = client.post(
        "/coding/api/submit-browser-verify",
        data={
            "problem_id": "two-sum-indices",
            "language": "python",
            "code": "def solve(x):\n    return '0 1'",
            "outputs_json": '["0 1", "1 2", "0 1"]',
            "errors_json": '["", "", ""]',
            "runtimes_json": '[1.0, 1.0, 1.0]',
        },
    )
    assert no_ticket.status_code == 400

    # Trigger submit outage -> issues single-use ticket with inputs only (no expected values)
    sub = client.post(
        "/coding/api/submit",
        data={
            "problem_id": "two-sum-indices",
            "language": "python",
            "code": "def solve(x):\n    return '0 1'",
        },
    )
    assert sub.status_code == 200
    body = sub.json()
    assert body["ok"] is True
    assert "browser_fallback" in body
    fb = body["browser_fallback"]
    assert "expected" not in json.dumps(fb)
    assert len(fb["inputs"]) == 3
    assert fb.get("ticket")

    # Tampered ticket must fail
    tampered = client.post(
        "/coding/api/submit-browser-verify",
        data={
            "problem_id": "two-sum-indices",
            "language": "python",
            "code": "def solve(x):\n    return '0 1'",
            "ticket": fb["ticket"] + "bad",
            "outputs_json": '["0 1", "1 2", "0 1"]',
            "errors_json": '["", "", ""]',
            "runtimes_json": '[1.0, 1.0, 1.0]',
        },
    )
    assert tampered.status_code == 400

    # Verify outputs server-side (use real expected outputs from problem bank inside test)
    problem = coding_platform.get_problem("two-sum-indices")
    expected_outs = [tc["expected"] for tc in (list(problem["sample_tests"]) + list(problem["hidden_tests"]))]
    verify = client.post(
        "/coding/api/submit-browser-verify",
        data={
            "problem_id": "two-sum-indices",
            "language": "python",
            "code": "def solve(x):\n    return '0 1'",
            "ticket": fb["ticket"],
            "outputs_json": json.dumps(expected_outs),
            "errors_json": json.dumps(["", "", ""]),
            "runtimes_json": json.dumps([1.2, 1.1, 1.4]),
        },
    )
    assert verify.status_code == 200
    vb = verify.json()
    assert vb["ok"] is True
    assert vb["result"]["status"] == "Accepted"
    assert vb["result"]["passed"] == 3
    assert vb["result"]["total"] == 3
    assert vb["result"]["sandbox_source"] == "browser"
    assert vb["result"]["cases"][2]["hidden"] is True
    assert vb["result"]["cases"][2]["input"] == "Hidden test case"
    assert vb["result"]["cases"][2]["expected"] == "Hidden expected output"
    assert vb["result"]["cases"][2]["actual"] == "Hidden output"
    assert vb["result"]["cases"][2]["diff_index"] == -1
    assert vb["streak_days"] >= 1
    assert len(vb["timeline"]) == 1
    assert vb["timeline"][0]["mode"] == "submit"

    # Replaying the consumed ticket must fail
    replay = client.post(
        "/coding/api/submit-browser-verify",
        data={
            "problem_id": "two-sum-indices",
            "language": "python",
            "code": "def solve(x):\n    return '0 1'",
            "ticket": fb["ticket"],
            "outputs_json": json.dumps(expected_outs),
            "errors_json": json.dumps(["", "", ""]),
            "runtimes_json": json.dumps([1.2, 1.1, 1.4]),
        },
    )
    assert replay.status_code == 400


def test_guest_submit_run_timeline_streak_and_hidden_masking(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient
    from core.app import init_all_tables
    import main
    import routers.coding as coding_router

    monkeypatch.setenv("SQLITE_PATH", str(tmp_path / "guest_qa.db"))
    init_all_tables()
    monkeypatch.setenv("CODING_SANDBOX_PROVIDER", "local")
    monkeypatch.setattr(coding_router, "CODING_ASYNC_JUDGE", False)

    problem = coding_platform.get_problem("two-sum-indices")
    expected_outs = [tc["expected"] for tc in (list(problem["sample_tests"]) + list(problem["hidden_tests"]))]
    call_idx = {"n": 0}

    def fake_run_once(code, inp, language="python"):
        idx = call_idx["n"] % len(expected_outs)
        call_idx["n"] += 1
        return True, expected_outs[idx], "", 12.0

    monkeypatch.setattr(coding_platform, "run_code_once", fake_run_once)

    client = TestClient(main.app)
    # Guest submit is blocked; guest UI shows Log in to Submit.
    blocked = client.post(
        "/coding/api/submit",
        data={"problem_id": "two-sum-indices", "language": "python", "code": "def solve(x):\n    return '0 1'"},
    )
    assert blocked.status_code == 401
    assert blocked.json()["login_required"] is True
    guest_html = client.get("/coding?problem=two-sum-indices").text
    assert "Join ResuMate to Code!" in guest_html
    assert "to run or submit" in guest_html

    # Guest /coding/api/run must also be blocked (LeetCode parity).
    blocked_run = client.post(
        "/coding/api/run",
        data={"problem_id": "two-sum-indices", "language": "python", "code": "def solve(x):\n    return '0 1'"},
    )
    assert blocked_run.status_code == 401
    assert blocked_run.json()["login_required"] is True

    # Sign in for submit + run timeline persistence checks.
    signup = client.post(
        "/signup",
        data={"full_name": "Coder QA", "email": "coder-qa@example.test", "password": "TestPass123!", "confirm_password": "TestPass123!"},
        follow_redirects=False,
    )
    assert signup.status_code == 303

    sub = client.post(
        "/coding/api/submit",
        data={"problem_id": "two-sum-indices", "language": "python", "code": "def solve(x):\n    return '0 1'"},
    )
    assert sub.status_code == 200
    sd = sub.json()
    assert sd["ok"] is True
    assert sd["result"]["status"] == "Accepted"
    hidden_case = sd["result"]["cases"][2]
    assert hidden_case["hidden"] is True
    assert hidden_case["input"] == "Hidden test case"
    assert hidden_case["expected"] == "Hidden expected output"
    assert hidden_case["actual"] == "Hidden output"
    assert hidden_case["diff_index"] == -1
    assert sd["solved_count"] == 1
    assert sd["streak_days"] == 1
    assert len(sd["timeline"]) == 1
    assert sd["timeline"][0]["mode"] == "submit"

    # Repeated runs must show up in timeline without evicting the accepted submit.
    for _ in range(6):
        call_idx["n"] = 0
        rr = client.post(
            "/coding/api/run",
            data={"problem_id": "two-sum-indices", "language": "python", "code": "def solve(x):\n    return '0 1'"},
        )
        assert rr.status_code == 200
        rd = rr.json()
        assert rd["solved_count"] == 1
        assert rd["streak_days"] == 1
    run_count = sum(1 for t in rd["timeline"] if t.get("mode") == "run")
    assert run_count == 6
    assert any(t.get("mode") == "submit" and t.get("status") == "Accepted" for t in rd["timeline"])

    html = client.get("/coding?problem=two-sum-indices").text
    assert "/static/coding-workspace.css?v=20" in html
    assert 'id="lcStreakDays">1<' in html
    assert 'id="lcSubsTable"' in html
    assert 'data-mode="run"' in html
    assert 'lc-subs-detail-inner' in html
    assert "Load into Editor" in html
    from pathlib import Path
    workspace_js = Path("static/js/coding-workspace.js").read_text(encoding="utf-8")
    assert "editorCodeInput" in workspace_js
    assert "/static/js/coding-workspace.js?v=5" in html

    # Hidden test runtime error should still show diagnostic error text (not masked).
    monkeypatch.setattr(coding_platform, "run_code_once", lambda code, inp, language="python": (False, "", "ZeroDivisionError: division by zero", 5.0))
    err_res = coding_platform.evaluate_submission(problem, "def solve(x):\n    return 1/0", language="python", mode="submit")
    assert err_res["cases"][2]["hidden"] is True
    assert "ZeroDivisionError" in err_res["cases"][2]["actual"]
    assert err_res["cases"][2]["diff_index"] == -1


def test_senior_qa_bug_fixes_cookie_budget_and_edge_cases(monkeypatch, tmp_path):
    import re
    from fastapi.testclient import TestClient
    from core.app import init_all_tables
    import main
    import routers.coding as coding_router

    monkeypatch.setenv("SQLITE_PATH", str(tmp_path / "senior_qa.db"))
    init_all_tables()
    monkeypatch.setenv("CODING_SANDBOX_PROVIDER", "local")
    monkeypatch.setattr(coding_router, "CODING_ASYNC_JUDGE", False)

    # BUG-A: Guest Run is gated behind login (401); signed-in Run-only must NOT mark problem solved.
    p = coding_platform.get_problem("two-sum-indices")
    sample_outs = [tc["expected"] for tc in p["sample_tests"]]
    idx = {"n": 0}
    monkeypatch.setattr(
        coding_platform,
        "run_code_once",
        lambda code, inp, language="python": (True, sample_outs[(idx.__setitem__("n", idx["n"] + 1) or idx["n"] - 1) % len(sample_outs)], "", 5.0),
    )
    client = TestClient(main.app)
    guest_run = client.post("/coding/api/run", data={"problem_id": "two-sum-indices", "language": "python", "code": "def solve(x): return '0 1'"})
    assert guest_run.status_code == 401
    assert guest_run.json()["login_required"] is True
    guest_run_form = client.post("/coding/run", data={"problem_id": "two-sum-indices", "language": "python", "code": "def solve(x): return '0 1'"}, follow_redirects=False)
    assert guest_run_form.status_code == 303
    assert guest_run_form.headers["location"].startswith("/login?next=")

    # Sign in and verify Run-only still does NOT mark problem solved, and open-redirect next is rejected.
    qa_email = "senior-qa@example.test"
    client.post(
        "/signup",
        data={"full_name": "Senior QA", "email": qa_email, "password": "TestPass123!", "confirm_password": "TestPass123!"},
        follow_redirects=False,
    )
    run_resp = client.post("/coding/api/run", data={"problem_id": "two-sum-indices", "language": "python", "code": "def solve(x): return '0 1'"})
    assert run_resp.status_code == 200
    assert run_resp.json()["solved_count"] == 0
    html = client.get("/coding?problem=two-sum-indices").text
    assert int(re.search(r'id="lcSolvedCount">(\d+)<', html).group(1)) == 0

    # Verify login next redirect accepts /coding?problem=... and rejects external URLs.
    login_client = TestClient(main.app)
    ok_redir = login_client.post("/login", data={"email": qa_email, "password": "TestPass123!", "next": "/coding?problem=two-sum-indices"}, follow_redirects=False)
    assert ok_redir.status_code == 303
    assert ok_redir.headers["location"] == "/coding?problem=two-sum-indices"
    bad_redir = login_client.post("/login", data={"email": qa_email, "password": "TestPass123!", "next": "https://evil.example/phish"}, follow_redirects=False)
    assert bad_redir.status_code == 303
    assert bad_redir.headers["location"] == "/"

    # Verify GET /login?next=... and GET /signup?next=... persist validated coding destination.
    get_login_c = TestClient(main.app)
    assert get_login_c.get("/login?next=/coding?problem=two-sum-indices").status_code == 200
    after_get_login = get_login_c.post("/login", data={"email": qa_email, "password": "TestPass123!"}, follow_redirects=False)
    assert after_get_login.status_code == 303
    assert after_get_login.headers["location"] == "/coding?problem=two-sum-indices"

    get_signup_c = TestClient(main.app)
    assert get_signup_c.get("/signup?next=/coding?problem=two-sum-indices").status_code == 200
    after_get_signup = get_signup_c.post(
        "/signup",
        data={"full_name": "Next Signup", "email": "next-signup@example.test", "password": "TestPass123!", "confirm_password": "TestPass123!"},
        follow_redirects=False,
    )
    assert after_get_signup.status_code == 303
    assert after_get_signup.headers["location"] == "/coding?problem=two-sum-indices"

    # BUG-A (DB path): signed-in mode='run' Accepted must NOT mark problem solved.
    coding_platform.save_submission(
        problem_id="two-sum-indices", language="python", mode="run", status="Accepted",
        passed=2, total=2, runtime_ms=5.0, user_email="runonly@example.test",
    )
    statuses = coding_platform.get_user_problem_statuses(user_email="runonly@example.test")
    assert statuses.get("two-sum-indices") == "attempted"

    # BUG-B: 10 submits + 5 runs + 1200-char code draft + 300-char custom input stays <= 4096 bytes.
    big_code = "def solve(x):\n    # " + ("a" * 1160) + "\n    return '0 1'"
    big_in = "1 " * 145
    all_probs = coding_platform.get_all_problems()[:10]
    for i, prob in enumerate(all_probs):
        r = client.post("/coding/api/submit", data={"problem_id": prob["id"], "language": "python", "code": big_code if i == 9 else "def solve(x): return '0 1'"})
        assert r.status_code == 200
        ck = r.headers.get("set-cookie", "").split(";", 1)[0]
        assert len(ck) <= 4096, f"submit#{i+1} cookie overflow: {len(ck)}"
    for j in range(5):
        r = client.post("/coding/api/run", data={"problem_id": all_probs[-1]["id"], "language": "python", "code": big_code, "custom_input": big_in})
        assert r.status_code == 200
        ck = r.headers.get("set-cookie", "").split(";", 1)[0]
        assert len(ck) <= 4096, f"run#{j+1} cookie overflow: {len(ck)}"

    # BUG-C: NaN / Infinity runtimes sanitize to 0.0 (not 30000.0).
    for bad_rt in ('["NaN", 1.0, 2.0]', '["Infinity", 1.0, 2.0]', '["-Infinity", 1.0, 2.0]'):
        ticket = coding_router._make_browser_submit_ticket(
            type("R", (), {"session": {"user_email": qa_email}})(), "two-sum-indices", "python"
        )
        vr = client.post(
            "/coding/api/submit-browser-verify",
            data={
                "problem_id": "two-sum-indices", "language": "python", "code": "def solve(x): return ''",
                "ticket": ticket, "outputs_json": '["0 1","1 2","0 1"]', "errors_json": '["","",""]', "runtimes_json": bad_rt,
            },
        )
        assert vr.status_code == 200
        assert vr.json()["result"]["cases"][0]["time_ms"] == 0.0

    # BUG-D: Hidden Wrong Answer failure_debug must NOT diff placeholder strings.
    wrong_outs = [p["sample_tests"][0]["expected"], p["sample_tests"][1]["expected"], "WRONG_SECRET"]
    idx["n"] = 0
    monkeypatch.setattr(
        coding_platform,
        "run_code_once",
        lambda code, inp, language="python": (True, wrong_outs[(idx.__setitem__("n", idx["n"] + 1) or idx["n"] - 1) % 3], "", 5.0),
    )
    wa_res = coding_platform.evaluate_submission(p, "def solve(x): return 'wrong'", language="python", mode="submit")
    assert wa_res["cases"][2]["actual"] == "Hidden output"
    assert wa_res["failure_debug"]["hidden"] is True
    assert wa_res["failure_debug"]["mismatch_index"] == -1
    assert wa_res["failure_debug"]["expected_ctx"] == {}
    assert wa_res["failure_debug"]["actual_ctx"] == {}

    # BUG-E: Corrupt session coding_attempts must never throw AttributeError.
    fake_req = type("R", (), {"session": {"coding_attempts": [None, "corrupt", 42, {"mode": "run", "problem_id": "x"}]}})()
    kept = coding_router._append_session_attempt(fake_req, {"mode": "submit", "problem_id": "y", "status": "Accepted"})
    assert len(kept) == 2 and all(isinstance(a, dict) for a in kept)

    # BUG-F: Idempotent submit retry returns consistent keys.
    r1 = client.post("/coding/api/submit", data={"problem_id": "two-sum-indices", "language": "python", "code": "def solve(x): return '0 1'", "idem_key": "idem-qa-fix-1"})
    r2 = client.post("/coding/api/submit", data={"problem_id": "two-sum-indices", "language": "python", "code": "def solve(x): return '0 1'", "idem_key": "idem-qa-fix-1"})
    assert r1.status_code == 200 and r2.status_code == 200
    assert set(r1.json().keys()) == set(r2.json().keys())

    # BUG-2A: null entries in errors_json / outputs_json must NOT coerce to literal "None".
    ticket_null = coding_router._make_browser_submit_ticket(
        type("R", (), {"session": {"user_email": qa_email}})(), "two-sum-indices", "python"
    )
    vr_null = client.post(
        "/coding/api/submit-browser-verify",
        data={
            "problem_id": "two-sum-indices", "language": "python", "code": "def solve(x): return ''",
            "ticket": ticket_null, "outputs_json": '["0 1","1 2","0 1"]', "errors_json": '[null, null, null]', "runtimes_json": '[1, 2, 3]',
        },
    )
    assert vr_null.status_code == 200
    assert vr_null.json()["result"]["status"] == "Accepted"

    ticket_null_out = coding_router._make_browser_submit_ticket(
        type("R", (), {"session": {"user_email": qa_email}})(), "two-sum-indices", "python"
    )
    vr_null_out = client.post(
        "/coding/api/submit-browser-verify",
        data={
            "problem_id": "two-sum-indices", "language": "python", "code": "def solve(x): return ''",
            "ticket": ticket_null_out, "outputs_json": '[null, "", "0 1"]', "errors_json": '["", "", ""]', "runtimes_json": '[1, 2, 3]',
        },
    )
    assert vr_null_out.status_code == 200
    assert vr_null_out.json()["result"]["cases"][0]["actual"] == ""

    # BUG-2B: Idempotency keys must be scoped by user + problem + language.
    coding_platform.store_idempotent_response(
        "shared-r2-key", "alice@example.test", "two-sum-indices", "python", "submit", {"status": "Accepted", "marker": "alice"}
    )
    assert coding_platform.fetch_idempotent_response("shared-r2-key", "alice@example.test", "two-sum-indices", "python").get("marker") == "alice"
    assert coding_platform.fetch_idempotent_response("shared-r2-key", "bob@example.test", "two-sum-indices", "python") == {}
    assert coding_platform.fetch_idempotent_response("shared-r2-key", "alice@example.test", "valid-parentheses", "python") == {}

    # BUG-2C: Active draft must survive cookie budget trimming ahead of older drafts.
    fake_sess = {
        "code_two-sum-indices_python": "A" * 1000,
        "code_old-1_python": "B" * 1000,
        "code_old-2_python": "C" * 1000,
        "coding_attempts": [],
    }
    req_draft = type("R", (), {"session": fake_sess})()
    coding_router._append_session_attempt(
        req_draft,
        {"problem_id": "two-sum-indices", "language": "python", "mode": "submit", "status": "Accepted", "score": "3/3", "runtime_ms": 10.0, "timestamp": 1798710000},
    )
    assert "code_two-sum-indices_python" in fake_sess

    # Final bugfix checks: Run clears idem_key, Pyodide Run fallback refreshes timeline,
    # and /?auth=signup uses declarative tracking (no inline CSP-violating script).
    from pathlib import Path
    workspace_js = Path("static/js/coding-workspace.js").read_text(encoding="utf-8")
    assert 'fd.delete("idem_key")' in workspace_js
    fallback_idx = workspace_js.find("if (localResult)")
    assert fallback_idx != -1
    fallback_block = workspace_js[fallback_idx:fallback_idx + 750]
    assert "renderAjaxTimeline(data.timeline)" in fallback_block
    signup_home = client.get("/?auth=signup").text
    assert 'data-resumate-track-once="signup-password"' in signup_home
    assert "window.resumateTrackOnce('signup-" not in signup_home


def test_problem_timeline_fields_xss_and_deep_insights_off(monkeypatch, tmp_path):
    import re
    from fastapi.testclient import TestClient
    import db.backend as db
    from core.app import init_all_tables
    import core.helpers as helpers
    import main

    monkeypatch.setenv("SQLITE_PATH", str(tmp_path / "timeline_qa.db"))
    init_all_tables()

    assert coding_platform.get_problem_timeline("", "two-sum-indices") == []
    assert coding_platform.get_problem_timeline("   ", "two-sum-indices") == []

    conn = db.get_conn()
    cur = conn.cursor()
    xss = '"><script>alert(1)</script><img src=x onerror=alert(2)>'
    for i in range(1, 26):
        lang = None if i == 2 else ("" if i == 3 else ("CPP" if i == 4 else ("JavaScript" if i % 2 == 0 else "python")))
        ts = 0 if i == 5 else (None if i == 6 else 1798700000 + i)
        note = xss if i == 25 else f"note-{i}"
        code = xss if i == 24 else f"def solve(x): return {i}"
        status = "Accepted" if i % 3 == 0 else ("Ran" if i == 22 else ("Service Unavailable" if i == 23 else "Wrong Answer"))
        db.execute(
            cur,
            """INSERT INTO coding_attempt_timeline(
                user_email,problem_id,language,mode,status,passed,total,runtime_ms,
                code_hash,code_size,code_preview,explanation,failure_reason,result_json,created_ts
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            ("qa-timeline@example.test", "two-sum-indices", lang, "submit", status, 3 if status == "Accepted" else 1, 3, float(i * 10), f"h{i}", len(code), code, note, "", "{}", ts),
        )
    conn.commit()
    conn.close()

    rows = coding_platform.get_problem_timeline("qa-timeline@example.test", "two-sum-indices")
    assert len(rows) == 20
    assert rows[0]["explanation"] == xss
    assert rows[1]["code_preview"] == xss
    assert rows[0]["language"] == "python"
    assert rows[0]["date_label"]

    all_rows = coding_platform.get_problem_timeline("qa-timeline@example.test", "two-sum-indices", limit=30)
    assert len(all_rows) == 25
    assert all(r["language"] for r in all_rows)
    assert "cpp" in [r["language"] for r in all_rows]
    assert all(r["date_label"] == "" for r in all_rows if r["ts"] == 0)
    assert len(coding_platform.get_problem_timeline("qa-timeline@example.test", "two-sum-indices", limit=0)) == 1

    monkeypatch.setattr(helpers, "CODING_DEEP_INSIGHTS", False)
    client = TestClient(main.app)
    client.post(
        "/signup",
        data={
            "full_name": "QA Timeline",
            "email": "qa-timeline@example.test",
            "password": "TestPass123!",
            "confirm_password": "TestPass123!",
        },
        follow_redirects=False,
    )
    html = client.get("/coding?problem=two-sum-indices").text
    tbody = re.search(r'<table[^>]*id="lcSubsTable"[^>]*>.*?<tbody>(.*?)</tbody>', html, re.S).group(1)
    assert tbody.count('class="lc-subs-row"') == 20
    assert tbody.count('class="lc-subs-detail-row"') == 20
    assert 'id="lcSubsNoMatch"' in tbody
    assert 'tabindex="0"' in tbody
    assert 'aria-expanded="false"' in tbody
    assert 'value="Ran"' in html
    assert "<script>alert(1)</script>" not in tbody
    assert "onerror=alert(2)>" not in tbody
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in tbody
    assert ">20</td>" in tbody and ">1</td>" in tbody


def test_top20_signature_specs_parity():
    from pathlib import Path

    sandbox_js = Path("static/js/browser-sandbox.js").read_text(encoding="utf-8")
    for fn_name, _kind in coding_platform._SIGNATURE_SPECS:
        assert f'"{fn_name}"' in sandbox_js, f"Missing {fn_name} in browser-sandbox.js"

    for p in coding_platform.DEFAULT_PROBLEMS:
        java_st = (p.get("starter_codes") or {}).get("java", "")
        if "solve(" in java_st:
            continue
        for c in p.get("constraints") or []:
            if any(ch in c for ch in "<>=^["):
                assert "`" not in c, f"Raw backtick in code-chip constraint for {p['id']}: {c!r}"
        _, java_runner = coding_platform._runner_script_java(java_st)
        assert "Solution.solve(" not in java_runner, f"Java runner missing adapter for {p['id']}"
        cpp_st = (p.get("starter_codes") or {}).get("cpp", "")
        cpp_runner = coding_platform._runner_script_cpp(cpp_st)
        assert "std::string out = solve(" not in cpp_runner, f"C++ runner missing adapter for {p['id']}"


def test_python_batch_runner_edge_cases_and_fallback(monkeypatch):
    import json
    import subprocess
    import sys

    def _run_local(code, inputs):
        script = coding_platform._runner_script_python_batch(code, inputs)
        proc = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, timeout=5)
        assert proc.returncode == 0, proc.stderr
        raw = proc.stdout.rsplit("__RM_BATCH__:", 1)[1].strip()
        return json.loads(raw), proc.stdout

    # 1. Partial runtime error: case 1 fails, case 2 still passes
    items, _ = _run_local(
        "class Solution:\n    def maxProfit(self, prices):\n        return 1 / 0 if len(prices) == 1 else max(prices) - min(prices)\n",
        ["5", "7 1 5 3 6 4"],
    )
    assert items[0]["ok"] is False and "ZeroDivisionError" in items[0]["err"]
    assert items[1]["ok"] is True and items[1]["out"] == "6"

    # 2. SyntaxError propagates cleanly to all cases
    items, _ = _run_local("class Solution:\n    def maxProfit(self, prices):\n        return (\n", ["1 2", "3 4"])
    assert all((not it["ok"]) and "SyntaxError" in it["err"] for it in items)

    # 3. User print() containing __RM_BATCH__: cannot corrupt batch framing
    items, raw_out = _run_local(
        "class Solution:\n    def maxProfit(self, prices):\n        print('__RM_BATCH__:[]')\n        return 42\n",
        ["1 2", "3 4"],
    )
    assert raw_out.count("__RM_BATCH__:") == 1
    assert all(it["ok"] and it["out"] == "42" for it in items)

    # 4. evaluate_submission falls back to _run_cases_parallel when run_python_batch returns None
    problem = next(p for p in coding_platform.DEFAULT_PROBLEMS if p["id"] == "best-time-buy-sell-stock")
    monkeypatch.setattr(coding_platform, "run_python_batch", lambda *a, **kw: None)
    called = []

    def _fake_parallel(code, tests, language):
        called.append(len(tests))
        return [(True, c["expected"], "", 1.0) for c in tests]

    monkeypatch.setattr(coding_platform, "_run_cases_parallel", _fake_parallel)
    res = coding_platform.evaluate_submission(
        problem,
        "class Solution:\n    def maxProfit(self, prices): return 0\n",
        "python",
    )
    assert called == [len(problem["sample_tests"])]
    assert res["status"] == "Accepted"


def test_get_all_problems_ttl_cache_and_invalidation(monkeypatch):
    calls = {"count": 0}

    class _FakeCur:
        def fetchall(self):
            return []

    class _FakeConn:
        def cursor(self):
            return _FakeCur()

        def close(self):
            pass

    monkeypatch.setattr(coding_platform, "_conn", lambda: (calls.__setitem__("count", calls["count"] + 1) or _FakeConn()))
    monkeypatch.setattr(coding_platform.db, "execute", lambda cur, sql, params=(): None)

    coding_platform.invalidate_custom_problems_cache()
    first = coding_platform.get_all_problems()
    second = coding_platform.get_all_problems()
    assert len(first) == len(second) == len(coding_platform.DEFAULT_PROBLEMS)
    assert calls["count"] == 1

    coding_platform.invalidate_custom_problems_cache()
    coding_platform.get_all_problems()
    assert calls["count"] == 2


def test_coding_api_csrf_origin_rate_limit_and_ticket_replay(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient
    from core.app import init_all_tables
    import main
    import routers.coding as coding_router

    monkeypatch.setenv("SQLITE_PATH", str(tmp_path / "sec_qa.db"))
    init_all_tables()
    client = TestClient(main.app)

    # 1. Cross-origin POSTs must be rejected with 403
    for path in ("/coding/api/run", "/coding/api/submit", "/coding/api/submit-browser-verify"):
        r = client.post(
            path,
            data={"problem_id": "two-sum-indices", "language": "python", "code": "pass"},
            headers={"Origin": "https://evil.example"},
        )
        assert r.status_code == 403, f"{path} allowed cross-origin POST: {r.status_code}"

    # 2. Same-origin POST proceeds to auth check (401 when guest)
    r_same = client.post(
        "/coding/api/run",
        data={"problem_id": "two-sum-indices", "language": "python", "code": "pass"},
        headers={"Origin": "http://testserver"},
    )
    assert r_same.status_code == 401

    # 3. Rate limit returns 429 with Retry-After
    monkeypatch.setattr(coding_router, "is_rate_limited", lambda *a, **kw: (True, 42))
    req_fake = type("R", (), {"session": {"user_email": "rl@example.test"}, "headers": {}, "url": type("U", (), {"netloc": "testserver"})()})()
    limited = coding_router._check_coding_rate_limit(req_fake, "coding_api_run", max_attempts=30)
    assert limited is not None and limited.status_code == 429
    assert limited.headers.get("Retry-After") == "42"

    # 4. Browser verification ticket cannot be replayed
    ticket = coding_router._make_browser_submit_ticket(req_fake, "two-sum-indices", "python")
    assert coding_router._verify_browser_submit_ticket(req_fake, ticket, "two-sum-indices", "python") is True
    assert coding_router._verify_browser_submit_ticket(req_fake, ticket, "two-sum-indices", "python") is False


def test_p1_batch_parse_and_user_insights_cache(monkeypatch):
    import json
    from core import helpers

    # 1. _parse_batch_results keeps empty error strings empty (not "Runtime Error")
    raw = 'noise\n__RM_BATCH__:' + json.dumps([
        {"ok": True, "out": "0 1", "err": "", "ms": 1.2},
        {"ok": False, "out": "", "err": "ZeroDivisionError: boom", "ms": 0.5},
    ])
    parsed = coding_platform._parse_batch_results(raw, 2)
    assert parsed == [(True, "0 1", "", 1.2), (False, "", "ZeroDivisionError: boom", 0.5)]
    assert coding_platform._parse_batch_results(raw, 3) is None

    # 2. _encode_length_prefixed_inputs preserves multi-line payloads
    encoded = coding_platform._encode_length_prefixed_inputs(["a\nb", "c"])
    assert encoded == "2\n3\na\nb1\nc"

    # 3. invalidate_user_insights_cache clears only the targeted user
    helpers._user_insights_cache.clear()
    helpers._user_insights_cache[("a@example.test", "two-sum-indices")] = (9e9, {"weak": []})
    helpers._user_insights_cache[("b@example.test", "two-sum-indices")] = (9e9, {"weak": []})
    helpers.invalidate_user_insights_cache("a@example.test")
    assert ("a@example.test", "two-sum-indices") not in helpers._user_insights_cache
    assert ("b@example.test", "two-sum-indices") in helpers._user_insights_cache
    helpers._user_insights_cache.clear()


def test_p2_spa_problem_api_endpoint(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient
    from core.app import init_all_tables
    import main

    monkeypatch.setenv("SQLITE_PATH", str(tmp_path / "p2_spa.db"))
    init_all_tables()
    client = TestClient(main.app)

    r = client.get("/coding/api/problem/asteroid-collision?language=javascript")
    assert r.status_code == 200
    data = r.json()
    assert data["ok"] is True
    assert data["id"] == "asteroid-collision"
    assert data["language"] == "javascript"
    assert "hidden_tests" not in data
    assert "asteroidCollision" in data["starters"]["javascript"]
    assert "Asteroid Collision" in data["desc_html"]
    assert "asteroids = [5,10,-5]" in data["testcase_html"]
    assert data["prev_id"] and data["next_id"]
    assert data["timed_enabled"] is False
    assert isinstance(data["timeline"], list)
