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
