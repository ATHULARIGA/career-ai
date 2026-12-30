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

    client = TestClient(app)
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
