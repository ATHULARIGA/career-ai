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
