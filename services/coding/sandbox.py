"""Sandboxed code execution for untrusted user submissions.

Supports:
1. Hardened local subprocess sandbox (stripped env, Python AST import/builtin guard,
   and POSIX resource limits).
2. Optional remote container sandbox providers (`piston` or `judge0`) configured via
   environment variables (`CODING_SANDBOX_PROVIDER`).
"""

from __future__ import annotations

import ast
import logging
import os
import resource
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from typing import Any

import requests

_ORIG_REQUESTS_POST = requests.post
_THREAD_LOCAL = threading.local()


def _http_post(*args: Any, **kwargs: Any) -> requests.Response:
    """Use thread-local keep-alive Session in prod; respect monkeypatched requests.post in tests."""
    if requests.post is not _ORIG_REQUESTS_POST:
        return requests.post(*args, **kwargs)
    sess = getattr(_THREAD_LOCAL, "session", None)
    if sess is None:
        sess = requests.Session()
        _THREAD_LOCAL.session = sess
    return sess.post(*args, **kwargs)

logger = logging.getLogger(__name__)
_RETRYABLE_HTTP_STATUS = {429, 500, 502, 503, 504}
_SANDBOX_PROVIDER_PREFIX = "Sandbox Provider Error:"

_BLOCKED_PY_MODULES = {
    "os",
    "posix",
    "nt",
    "subprocess",
    "socket",
    "shutil",
    "pathlib",
    "io",
    "codecs",
    "sys",
    "builtins",
    "gc",
    "inspect",
    "traceback",
    "types",
    "code",
    "codeop",
    "urllib",
    "requests",
    "http",
    "httpx",
    "aiohttp",
    "ctypes",
    "importlib",
    "pty",
    "tty",
    "termios",
    "fcntl",
    "signal",
    "resource",
    "mmap",
    "tempfile",
    "glob",
    "linecache",
    "tokenize",
    "runpy",
    "zipimport",
    "pkgutil",
    "weakref",
    "multiprocessing",
    "threading",
    "webbrowser",
    "ftplib",
    "smtplib",
    "ssl",
    "pickle",
    "marshal",
}

_BLOCKED_PY_CALLS = {
    "__import__",
    "eval",
    "exec",
    "compile",
    "open",
    "breakpoint",
    "getattr",
    "setattr",
    "delattr",
    "vars",
    "globals",
    "locals",
    "input",
}

_BLOCKED_PY_DUNDERS = {
    "__subclasses__",
    "__bases__",
    "__base__",
    "__mro__",
    "__globals__",
    "__builtins__",
    "__import__",
    "__loader__",
    "__spec__",
    "__code__",
    "__closure__",
}


def validate_python_sandbox(code: str) -> str | None:
    """Returns an error string if untrusted Python code uses blocked modules/builtins."""
    try:
        tree = ast.parse(code or "")
    except SyntaxError:
        # Let Python's own syntax error reporting handle syntax errors
        return None

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                root = (alias.name or "").split(".")[0]
                if root in _BLOCKED_PY_MODULES:
                    return f"Sandbox Policy: module '{root}' is not allowed."
        elif isinstance(node, ast.ImportFrom):
            root = (node.module or "").split(".")[0]
            if root in _BLOCKED_PY_MODULES:
                return f"Sandbox Policy: module '{root}' is not allowed."
        elif isinstance(node, ast.Attribute):
            if node.attr in _BLOCKED_PY_DUNDERS:
                return f"Sandbox Policy: attribute '{node.attr}' is not allowed."
        elif isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name) and node.func.id in _BLOCKED_PY_CALLS:
                return f"Sandbox Policy: builtin '{node.func.id}()' is not allowed."
    return None


def validate_language_sandbox(language: str, code: str) -> str | None:
    """Static guardrails for supported languages to block process/file/network APIs."""
    lang = (language or "python").lower()
    if lang == "python":
        return validate_python_sandbox(code)
    src = code or ""
    if lang == "javascript":
        for pat in ("child_process", "require(\"fs\"", "require('fs'", "require(\"net\"", "require('net'", "require(\"http", "require('http", "process.env", "process.exit", "Deno.", "Bun."):
            if pat in src:
                return f"Sandbox Policy: '{pat}' is not allowed in JavaScript."
    elif lang == "java":
        for pat in ("Runtime.getRuntime", "ProcessBuilder", "java.io.File", "java.nio.file", "java.net.", "System.getenv", "System.exit"):
            if pat in src:
                return f"Sandbox Policy: '{pat}' is not allowed in Java."
    elif lang == "cpp":
        for pat in ("<cstdlib>", "stdlib.h", "system(", "popen(", "execv", "execl", "fork(", "getenv("):
            if pat in src:
                return f"Sandbox Policy: '{pat}' is not allowed in C++."
    return None


def _minimal_env() -> dict[str, str]:
    """Stripped environment so secrets (DB, API keys) are never exposed to user code."""
    return {
        "PATH": os.getenv("SANDBOX_PATH") or "/usr/local/bin:/usr/bin:/bin",
        "LANG": "C.UTF-8",
        "LC_ALL": "C.UTF-8",
        "PYTHONDONTWRITEBYTECODE": "1",
    }


def _apply_posix_limits(timeout_sec: float, max_mem_mb: int = 256) -> None:
    cpu_sec = max(2, int(timeout_sec) + 1)
    mem_bytes = max_mem_mb * 1024 * 1024
    for limit_name, soft, hard in (
        ("RLIMIT_CPU", cpu_sec, cpu_sec),
        ("RLIMIT_FSIZE", 4 * 1024 * 1024, 4 * 1024 * 1024),
        ("RLIMIT_NOFILE", 64, 64),
        ("RLIMIT_AS", mem_bytes, mem_bytes),
    ):
        lim = getattr(resource, limit_name, None)
        if lim is not None:
            try:
                resource.setrlimit(lim, (soft, hard))
            except Exception:
                pass


def _execute_wandbox(wrapped_code: str, input_data: str, language: str, timeout_sec: float) -> tuple[bool, str, str, float]:
    start = time.time()
    url = (os.getenv("CODING_WANDBOX_URL") or "https://wandbox.org/api/compile.json").strip()
    compiler_map = {
        "python": "cpython-3.14.10",
        "javascript": "nodejs-20.17.0",
        "java": "openjdk-jdk-21+35",
        "cpp": "gcc-13.2.0",
    }
    payload: dict[str, Any] = {
        "compiler": compiler_map.get(language, "cpython-3.14.10"),
        "code": wrapped_code,
        "stdin": input_data or "",
    }
    if language == "cpp":
        payload["options"] = "warning,gnu++17"
    try:
        resp = _http_post(url, json=payload, timeout=max(6.0, timeout_sec + 5.0))
        resp.raise_for_status()
        data = resp.json()
        elapsed = (time.time() - start) * 1000.0
        comp_err = str(data.get("compiler_error") or "")
        if comp_err.strip():
            return False, "", comp_err.strip(), elapsed
        stdout = str(data.get("program_output") or "")
        stderr = str(data.get("program_error") or "")
        status = str(data.get("status") or "0")
        signal_name = str(data.get("signal") or "")
        if signal_name and not stderr:
            return False, stdout, f"Terminated by signal {signal_name}", elapsed
        return status == "0", stdout, stderr, elapsed
    except Exception as exc:
        return False, "", f"Sandbox Provider Error: {exc}", (time.time() - start) * 1000.0


def _execute_piston(wrapped_code: str, input_data: str, language: str, timeout_sec: float) -> tuple[bool, str, str, float]:
    start = time.time()
    url = (os.getenv("CODING_PISTON_URL") or "https://emkc.org/api/v2/piston/execute").strip()
    lang_map = {
        "python": ("python", "3.10.0", "main.py"),
        "javascript": ("javascript", "18.15.0", "main.js"),
        "java": ("java", "15.0.2", "Main.java"),
        "cpp": ("c++", "10.2.0", "main.cpp"),
    }
    p_lang, p_ver, fname = lang_map.get(language, lang_map["python"])
    payload: dict[str, Any] = {
        "language": p_lang,
        "version": p_ver,
        "files": [{"name": fname, "content": wrapped_code}],
        "stdin": input_data or "",
        "run_timeout": int(max(1000, timeout_sec * 1000)),
    }
    try:
        resp = _http_post(url, json=payload, timeout=max(5.0, timeout_sec + 4.0))
        resp.raise_for_status()
        data = resp.json()
        run_obj = data.get("run") or {}
        compile_obj = data.get("compile") or {}
        elapsed = (time.time() - start) * 1000.0
        if compile_obj and compile_obj.get("code", 0) != 0:
            return False, "", str(compile_obj.get("stderr") or compile_obj.get("output") or "Compilation Error"), elapsed
        stdout = str(run_obj.get("stdout") or "")
        stderr = str(run_obj.get("stderr") or "")
        code_exit = run_obj.get("code")
        if run_obj.get("signal") == "SIGKILL" and not stderr:
            return False, stdout, "Time Limit Exceeded", elapsed
        return code_exit == 0, stdout, stderr, elapsed
    except Exception as exc:
        return False, "", f"Sandbox Provider Error: {exc}", (time.time() - start) * 1000.0


def _is_retryable_exc(exc: Exception) -> bool:
    if isinstance(exc, (requests.exceptions.Timeout, requests.exceptions.ConnectionError)):
        return True
    if isinstance(exc, requests.exceptions.HTTPError):
        resp = getattr(exc, "response", None)
        status_code = getattr(resp, "status_code", None)
        return status_code in _RETRYABLE_HTTP_STATUS
    return False


def _execute_judge0(wrapped_code: str, input_data: str, language: str, timeout_sec: float) -> tuple[bool, str, str, float]:
    start = time.time()
    base_url = (os.getenv("CODING_JUDGE0_URL") or "").strip().rstrip("/")
    if not base_url:
        return False, "", f"{_SANDBOX_PROVIDER_PREFIX} CODING_JUDGE0_URL is not configured.", 0.0
    lang_ids = {"python": 71, "javascript": 63, "java": 62, "cpp": 54}
    headers = {"Content-Type": "application/json"}
    api_key = (os.getenv("CODING_JUDGE0_KEY") or "").strip()
    if api_key:
        headers["X-RapidAPI-Key"] = api_key
    payload = {
        "source_code": wrapped_code,
        "language_id": lang_ids.get(language, 71),
        "stdin": input_data or "",
        "cpu_time_limit": max(1.0, timeout_sec),
    }
    try:
        max_retries = max(0, min(3, int(os.getenv("CODING_JUDGE0_RETRIES", "1") or 1)))
    except ValueError:
        max_retries = 1

    last_exc: Exception | None = None
    for attempt in range(max_retries + 1):
        try:
            resp = _http_post(
                f"{base_url}/submissions?base64_encoded=false&wait=true",
                json=payload,
                headers=headers,
                timeout=max(5.0, timeout_sec + 4.0),
            )
            resp.raise_for_status()
            data = resp.json()
            elapsed = (time.time() - start) * 1000.0
            status_id = int(((data.get("status") or {}).get("id")) or 0)
            stdout = str(data.get("stdout") or "")
            err = str(data.get("compile_output") or data.get("stderr") or data.get("message") or "")
            if status_id == 5:
                return False, stdout, "Time Limit Exceeded", elapsed
            return status_id == 3, stdout, err, elapsed
        except Exception as exc:
            last_exc = exc
            if attempt < max_retries and _is_retryable_exc(exc):
                logger.warning("judge0 attempt %d failed (%s); retrying", attempt + 1, exc)
                if not os.getenv("PYTEST_CURRENT_TEST"):
                    time.sleep(0.2 * (attempt + 1))
                continue
            break

    return False, "", f"{_SANDBOX_PROVIDER_PREFIX} {last_exc}", (time.time() - start) * 1000.0


def run_sandboxed(
    user_code: str,
    wrapped_code: str,
    input_data: str,
    language: str = "python",
    timeout_sec: float = 2.0,
    java_pair: tuple[str, str] | None = None,
) -> tuple[bool, str, str, float]:
    """Executes user code in the configured sandbox (piston, judge0, or hardened local)."""
    lang = (language or "python").lower()
    if os.getenv("CODING_SANDBOX_STRICT", "1") != "0":
        violation = validate_language_sandbox(lang, user_code)
        if violation:
            return False, "", violation, 0.0

    isolated_providers = {"piston", "judge0", "wandbox"}
    provider = (os.getenv("CODING_SANDBOX_PROVIDER") or "").strip().lower()
    if not provider:
        if os.getenv("CODING_JUDGE0_URL"):
            provider = "judge0"
        elif os.getenv("CODING_PISTON_URL"):
            provider = "piston"
        else:
            provider = "local"
    default_no_remote = "1" if os.getenv("VERCEL") else "0"
    no_remote = (os.getenv("CODING_SANDBOX_NO_REMOTE") or default_no_remote) == "1"
    if provider == "local" and not no_remote:
        missing_local = (
            (lang == "javascript" and shutil.which("node") is None)
            or (lang == "java" and (shutil.which("javac") is None or shutil.which("java") is None))
            or (lang == "cpp" and shutil.which("g++") is None)
        )
        if missing_local:
            provider = "wandbox"
    is_public_prod = bool(os.getenv("VERCEL")) or (os.getenv("APP_ENV") or "").strip().lower() == "production"
    require_isolated = (
        os.getenv("CODING_REQUIRE_ISOLATED_SANDBOX", "1" if is_public_prod else "0") == "1"
        and os.getenv("CODING_ALLOW_LOCAL_SANDBOX") != "1"
        and not os.getenv("PYTEST_CURRENT_TEST")
    )
    if provider not in (isolated_providers | {"local"}):
        return False, "", f"Sandbox Error: Unsupported sandbox provider '{provider}'.", 0.0
    if require_isolated and provider not in isolated_providers:
        return False, "", "Sandbox Error: Isolated execution provider (Judge0/Piston/Wandbox) is required.", 0.0

    if provider == "wandbox":
        remote_code = wrapped_code
        if lang == "java" and java_pair:
            remote_code = f"{java_pair[1]}\n\n{java_pair[0].replace('public class Solution', 'class Solution')}"
        return _execute_wandbox(remote_code, input_data, lang, timeout_sec)
    if provider == "piston":
        remote_code = wrapped_code
        if lang == "java" and java_pair:
            remote_code = f"{java_pair[1]}\n\n{java_pair[0].replace('public class Solution', 'class Solution')}"
        return _execute_piston(remote_code, input_data, lang, timeout_sec)
    if provider == "judge0":
        remote_code = wrapped_code
        if lang == "java" and java_pair:
            remote_code = f"{java_pair[1]}\n\n{java_pair[0].replace('public class Solution', 'class Solution')}"
        ok, stdout, err, elapsed = _execute_judge0(remote_code, input_data, lang, timeout_sec)
        fallback_enabled = os.getenv("CODING_SANDBOX_FALLBACK", "1") != "0"
        if not ok and fallback_enabled and err.startswith(_SANDBOX_PROVIDER_PREFIX):
            logger.warning("judge0 unavailable (%s); falling back to wandbox", err)
            wb_ok, wb_out, wb_err, wb_elapsed = _execute_wandbox(remote_code, input_data, lang, timeout_sec)
            if wb_ok or not wb_err.startswith(_SANDBOX_PROVIDER_PREFIX):
                return wb_ok, wb_out, wb_err, elapsed + wb_elapsed
            return False, "", f"{_SANDBOX_PROVIDER_PREFIX} Judge0 and Wandbox are temporarily unavailable.", elapsed + wb_elapsed
        return ok, stdout, err, elapsed

    # Hardened local subprocess sandbox
    start = time.time()
    temp_dir = None
    env = _minimal_env()
    preexec = (lambda: _apply_posix_limits(timeout_sec, max_mem_mb=1024 if lang == "java" else 256)) if os.name == "posix" else None
    compile_preexec = (lambda: _apply_posix_limits(max(3.0, timeout_sec), max_mem_mb=1024)) if os.name == "posix" else None

    try:
        temp_dir = tempfile.mkdtemp(prefix="coding-sbx-")

        if lang == "javascript":
            if shutil.which("node") is None:
                return False, "", "Node.js runtime not found on server.", (time.time() - start) * 1000.0
            script_path = os.path.join(temp_dir, "main.js")
            with open(script_path, "w", encoding="utf-8") as f:
                f.write(wrapped_code)
            cmd = ["node", script_path]

        elif lang == "java":
            if shutil.which("javac") is None or shutil.which("java") is None:
                return False, "", "Java runtime/compiler not found on server.", (time.time() - start) * 1000.0
            solution_src, main_src = java_pair or (user_code, "")
            with open(os.path.join(temp_dir, "Solution.java"), "w", encoding="utf-8") as f:
                f.write(solution_src)
            with open(os.path.join(temp_dir, "Main.java"), "w", encoding="utf-8") as f:
                f.write(main_src)
            comp = subprocess.run(
                ["javac", "Solution.java", "Main.java"],
                cwd=temp_dir,
                env=env,
                capture_output=True,
                text=True,
                timeout=max(2.5, timeout_sec),
                preexec_fn=compile_preexec,
            )
            if comp.returncode != 0:
                return False, "", comp.stderr.strip() or "Compilation Error", (time.time() - start) * 1000.0
            cmd = ["java", "-Xmx256m", "-cp", temp_dir, "Main"]

        elif lang == "cpp":
            if shutil.which("g++") is None:
                return False, "", "g++ compiler not found on server.", (time.time() - start) * 1000.0
            src_path = os.path.join(temp_dir, "main.cpp")
            bin_path = os.path.join(temp_dir, "main.out")
            with open(src_path, "w", encoding="utf-8") as f:
                f.write(wrapped_code)
            comp = subprocess.run(
                ["g++", src_path, "-std=c++17", "-O2", "-o", bin_path],
                cwd=temp_dir,
                env=env,
                capture_output=True,
                text=True,
                timeout=max(3.0, timeout_sec),
                preexec_fn=compile_preexec,
            )
            if comp.returncode != 0:
                return False, "", comp.stderr.strip() or "Compilation Error", (time.time() - start) * 1000.0
            cmd = [bin_path]

        else:
            script_path = os.path.join(temp_dir, "main.py")
            with open(script_path, "w", encoding="utf-8") as f:
                f.write(wrapped_code)
            cmd = [sys.executable, "-I", script_path]

        proc = subprocess.run(
            cmd,
            input=input_data,
            capture_output=True,
            text=True,
            timeout=timeout_sec,
            cwd=temp_dir,
            env=env,
            preexec_fn=preexec,
        )
        elapsed = (time.time() - start) * 1000.0
        return proc.returncode == 0, proc.stdout, proc.stderr, elapsed

    except subprocess.TimeoutExpired:
        return False, "", "Time Limit Exceeded", (time.time() - start) * 1000.0
    except Exception as exc:
        return False, "", f"Execution Error: {exc}", (time.time() - start) * 1000.0
    finally:
        if temp_dir and os.path.exists(temp_dir):
            try:
                shutil.rmtree(temp_dir, ignore_errors=True)
            except Exception:
                pass
