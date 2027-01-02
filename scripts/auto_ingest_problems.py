"""Free, verification-gated automated problem ingestion pipeline (Phase 1).

Discovers classic interview problem concepts missing from the current bank,
generates ORIGINAL problem statements + 4-language starters + a Python
reference solution via free-tier Gemini or Groq APIs, verifies 100% pass rate
locally via `_runner_script_python_batch()` (zero remote sandbox cost), and
saves passing drafts to `coding_problems` as `pending_review` (or `published`
with `--auto-publish`).

Usage:
    python scripts/auto_ingest_problems.py --dry-run --limit 3
    python scripts/auto_ingest_problems.py --limit 3
    python scripts/auto_ingest_problems.py --limit 3 --auto-publish
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Optional

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from services.coding import coding_platform  # noqa: E402

SUPPORTED_IO_SHAPES = {
    "int_arr_to_int",
    "int_arr_to_bool",
    "int_arr_to_int_arr",
    "int_arr_int_to_int",
    "int_arr_int_to_int_arr",
    "two_int_arr_to_int_arr",
    "two_int_arr_to_float1",
    "int_to_int",
    "int_to_int_arr",
    "int_to_str_lines",
    "str_to_int",
    "str_to_bool",
    "str_to_str",
    "str_int_to_int",
    "str_arr_to_int",
    "str_arr_to_str",
    "two_str_to_bool",
    "two_str_to_int",
    "two_str_to_str",
}

# Curated seed list of famous classic interview concepts (titles/topics only —
# original problem statements and tests are generated fresh).
CURATED_CANDIDATES: list[dict[str, Any]] = [
    {"title": "Rotate Image", "difficulty": "Medium", "tags": ["Array", "Matrix"]},
    {"title": "Set Matrix Zeroes", "difficulty": "Medium", "tags": ["Array", "Matrix"]},
    {"title": "Word Search II", "difficulty": "Hard", "tags": ["Trie", "Backtracking"]},
    {"title": "Alien Dictionary", "difficulty": "Hard", "tags": ["Graph", "Topological Sort"]},
    {"title": "Cheapest Flights Within K Stops", "difficulty": "Medium", "tags": ["Graph", "BFS"]},
    {"title": "Clone Graph", "difficulty": "Medium", "tags": ["Graph", "DFS"]},
    {"title": "Redundant Connection", "difficulty": "Medium", "tags": ["Union Find", "Graph"]},
    {"title": "Burst Balloons", "difficulty": "Hard", "tags": ["Dynamic Programming"]},
    {"title": "Regular Expression Matching", "difficulty": "Hard", "tags": ["Dynamic Programming", "String"]},
    {"title": "Wildcard Matching", "difficulty": "Hard", "tags": ["Dynamic Programming", "String"]},
    {"title": "Maximal Square", "difficulty": "Medium", "tags": ["Dynamic Programming", "Matrix"]},
    {"title": "Word Ladder II", "difficulty": "Hard", "tags": ["BFS", "Backtracking"]},
    {"title": "Minimum Height Trees", "difficulty": "Medium", "tags": ["Graph", "Topological Sort"]},
    {"title": "Serialize and Deserialize Binary Tree", "difficulty": "Hard", "tags": ["Tree", "BFS"]},
    {"title": "Flatten Binary Tree to Linked List", "difficulty": "Medium", "tags": ["Tree", "DFS"]},
    {"title": "Course Schedule IV", "difficulty": "Medium", "tags": ["Graph", "Topological Sort"]},
    {"title": "Accounts Merge", "difficulty": "Medium", "tags": ["Union Find", "Hash Map"]},
    {"title": "Maximum Profit in Job Scheduling", "difficulty": "Hard", "tags": ["Dynamic Programming", "Binary Search"]},
    {"title": "Split Array Largest Sum", "difficulty": "Hard", "tags": ["Binary Search", "Dynamic Programming"]},
    {"title": "Sum of Two Integers", "difficulty": "Medium", "tags": ["Bit Manipulation"]},
    {"title": "Missing Ranges", "difficulty": "Easy", "tags": ["Array"]},
    {"title": "Bulls and Cows", "difficulty": "Medium", "tags": ["Hash Map", "String"]},
    {"title": "Ransom Note", "difficulty": "Easy", "tags": ["Hash Map", "String"]},
    {"title": "Isomorphic Strings", "difficulty": "Easy", "tags": ["Hash Map", "String"]},
    {"title": "Word Pattern", "difficulty": "Easy", "tags": ["Hash Map", "String"]},
    {"title": "Happy Number", "difficulty": "Easy", "tags": ["Hash Map", "Math"]},
    {"title": "Pascal's Triangle", "difficulty": "Easy", "tags": ["Array", "Dynamic Programming"]},
    {"title": "Roman to Integer", "difficulty": "Easy", "tags": ["Hash Map", "String"]},
    {"title": "Integer to Roman", "difficulty": "Medium", "tags": ["Hash Map", "String"]},
    {"title": "Pow(x, n)", "difficulty": "Medium", "tags": ["Math", "Recursion"]},
    {"title": "Sudoku Solver", "difficulty": "Hard", "tags": ["Backtracking"]},
    {"title": "Restore IP Addresses", "difficulty": "Medium", "tags": ["Backtracking", "String"]},
    {"title": "Zigzag Conversion", "difficulty": "Medium", "tags": ["String"]},
    {"title": "Min Stack", "difficulty": "Medium", "tags": ["Stack", "Design"]},
    {"title": "Basic Calculator", "difficulty": "Hard", "tags": ["Stack", "Math"]},
    {"title": "Simplify Path", "difficulty": "Medium", "tags": ["Stack", "String"]},
    {"title": "Next Greater Element", "difficulty": "Easy", "tags": ["Monotonic Stack"]},
    {"title": "Candy", "difficulty": "Hard", "tags": ["Greedy"]},
    {"title": "Partition Labels", "difficulty": "Medium", "tags": ["Greedy", "Two Pointers"]},
    {"title": "Boats to Save People", "difficulty": "Medium", "tags": ["Greedy", "Two Pointers"]},
    {"title": "Sort Colors", "difficulty": "Medium", "tags": ["Two Pointers", "Sorting"]},
    {"title": "Reverse Integer", "difficulty": "Medium", "tags": ["Math"]},
]

_STOP_WORDS = {"the", "a", "an", "of", "in", "to", "and", "or", "with", "for"}


def normalize_slug(title: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", (title or "").strip().lower()).strip("-")
    return s


def _title_tokens(title: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9]+", (title or "").lower()) if t not in _STOP_WORDS}


def is_duplicate_title(candidate_title: str, existing_titles: list[str], jaccard_threshold: float = 0.8) -> bool:
    cand_slug = normalize_slug(candidate_title)
    cand_toks = _title_tokens(candidate_title)
    for ex in existing_titles:
        ex_slug = normalize_slug(ex)
        if cand_slug == ex_slug:
            return True
        ex_toks = _title_tokens(ex)
        if cand_toks and ex_toks:
            overlap = len(cand_toks & ex_toks) / len(cand_toks | ex_toks)
            if overlap >= jaccard_threshold:
                return True
    return False


def pick_missing_candidates(
    candidates: list[dict[str, Any]],
    existing_titles: list[str],
    limit: int = 3,
) -> list[dict[str, Any]]:
    picked: list[dict[str, Any]] = []
    seen = list(existing_titles)
    for c in candidates:
        title = str(c.get("title") or "").strip()
        if not title or is_duplicate_title(title, seen):
            continue
        picked.append(c)
        seen.append(title)
        if len(picked) >= max(1, limit):
            break
    return picked


def discover_candidates_via_llm(
    existing_titles: list[str],
    count: int = 5,
) -> list[dict[str, Any]]:
    """Ask free-tier Gemini/Groq for popular missing interview problem concepts.

    Used automatically as Phase 2 overflow once demand + curated seeds are exhausted.
    """
    if count <= 0 or not (os.getenv("GEMINI_API_KEY") or os.getenv("GROQ_API_KEY")):
        return []
    sample_existing = sorted({t.strip() for t in existing_titles if t and t.strip()})[:120]
    prompt = (
        f"List {max(3, count + 2)} widely asked software engineering coding interview problem concepts "
        f"(short canonical titles, difficulty Easy/Medium/Hard, 1-2 tags) that are NOT in this existing list: "
        f"{json.dumps(sample_existing)}.\n"
        'Return ONLY valid JSON: {"candidates": [{"title": "...", "difficulty": "Easy"|"Medium"|"Hard", "tags": ["..."]}]}'
    )
    try:
        raw = _call_free_llm(prompt)
        obj = _extract_json_obj(raw or "")
        items = obj.get("candidates") if isinstance(obj, dict) else None
        if not isinstance(items, list):
            return []
        cleaned: list[dict[str, Any]] = []
        for it in items:
            if not isinstance(it, dict):
                continue
            title = _normalize_prose(it.get("title") or "")
            diff = str(it.get("difficulty") or "Medium").strip()
            if diff not in ("Easy", "Medium", "Hard"):
                diff = "Medium"
            tags = [str(t).strip() for t in (it.get("tags") or []) if str(t).strip()][:3]
            if title and not is_duplicate_title(title, existing_titles):
                cleaned.append({"title": title, "difficulty": diff, "tags": tags or ["Algorithms"]})
        return pick_missing_candidates(cleaned, existing_titles, limit=count)
    except Exception:
        return []


def _normalize_prose(text: str) -> str:
    """Normalize LLM Unicode typography quirks into clean ASCII punctuation."""
    s = str(text or "")
    for src, dst in (
        ("\u2011", "-"),
        ("\u2010", "-"),
        ("\u2012", "-"),
        ("\u2013", "-"),
        ("\u202f", " "),
        ("\u00a0", " "),
        ("\u2264", "<="),
        ("\u2265", ">="),
        ("\u00d7", "x"),
    ):
        s = s.replace(src, dst)
    return s.strip()


def _build_prompt(candidate: dict[str, Any], existing_fn_names: set[str]) -> str:
    shape_guide = """EXACT io_shape -> Python signature & stdin mapping (MUST match exactly):
- int_arr_to_int: def fn(self, nums: list[int]) -> int | stdin: "1 2 3"
- int_arr_to_bool: def fn(self, nums: list[int]) -> bool | stdin: "1 2 3" (stdout: "true"/"false")
- int_arr_to_int_arr: def fn(self, nums: list[int]) -> list[int] | stdin: "1 2 3" (stdout: "1 2 3")
- int_arr_int_to_int: def fn(self, nums: list[int], k: int) -> int | stdin: "1 2 3\\n4"
- int_arr_int_to_int_arr: def fn(self, nums: list[int], k: int) -> list[int] | stdin: "1 2 3\\n4"
- two_int_arr_to_int_arr: def fn(self, a: list[int], b: list[int]) -> list[int] | stdin: "1 2\\n3 4"
- int_to_int: def fn(self, n: int) -> int | stdin: "5"
- int_to_int_arr: def fn(self, n: int) -> list[int] | stdin: "5"
- str_to_int: def fn(self, data: str) -> int | stdin: full raw string
- str_to_bool: def fn(self, data: str) -> bool | stdin: full raw string (stdout: "true"/"false")
- str_to_str: def fn(self, data: str) -> str | stdin: full raw string (use this for matrices / multi-line inputs!)
- two_str_to_bool: def fn(self, s: str, t: str) -> bool | stdin: "abc\\ndef"
- two_str_to_int: def fn(self, s: str, t: str) -> int | stdin: "abc\\ndef"
- two_str_to_str: def fn(self, s: str, t: str) -> str | stdin: "abc\\ndef"
- str_int_to_int: def fn(self, s: str, k: int) -> int | stdin: "abc\\n2"
- str_arr_to_int: def fn(self, words: list[str]) -> int | stdin: "a b c"
- str_arr_to_str: def fn(self, words: list[str]) -> str | stdin: "a b c" """
    return f"""Create an ORIGINAL coding interview problem inspired by the concept "{candidate['title']}" ({candidate.get('difficulty', 'Medium')}, tags: {candidate.get('tags', [])}).
Do NOT copy any copyrighted problem text verbatim — write an original, crystal-clear description and original examples.

{shape_guide}

Return ONLY valid JSON with these exact keys:
{{
  "title": "string",
  "difficulty": "Easy" | "Medium" | "Hard",
  "tags": ["string", ...],
  "description": "original markdown description using backticks for parameter names and **bold** for key phrases",
  "constraints": ["string", ...],
  "entry_fn": "unique camelCase method name (not in {sorted(list(existing_fn_names))[:15]})",
  "io_shape": "one of the exact io_shape names above",
  "examples": [
    {{"input": "raw stdin", "output": "exact expected stdout", "display_input": "arg = ...", "display_output": "...", "explanation": "short explanation"}}
  ],
  "sample_tests": [{{"input": "raw stdin", "expected": "exact expected stdout"}}],
  "hidden_tests": [{{"input": "raw stdin", "expected": "exact expected stdout"}}],
  "starter_codes": {{
    "python": "class Solution:\\n    def <entry_fn>(self, ...) -> ...:\\n        \\n",
    "javascript": "var <entry_fn> = function(...) {{\\n    \\n}};\\n",
    "java": "class Solution {{\\n    public ... <entry_fn>(...) {{\\n        \\n    }}\\n}}\\n",
    "cpp": "class Solution {{\\npublic:\\n    ... <entry_fn>(...) {{\\n        \\n    }}\\n}};\\n"
  }},
  "hints": [
    "Level 1 concept hint",
    "Level 2 edge-case hint",
    "Level 3 approach hint"
  ],
  "editorial": {{
    "approach": "concise 1-2 sentence explanation of the optimal approach",
    "optimal_complexity": "e.g. O(n) time, O(1) extra space",
    "pitfalls": ["common mistake 1", "common mistake 2"]
  }},
  "reference_python": "complete working Python Solution class matching entry_fn and exact io_shape signature above",
  "reference_javascript": "complete working JavaScript function matching entry_fn and exact io_shape signature above",
  "reference_java": "optional complete Java Solution class matching entry_fn and exact io_shape signature above",
  "reference_cpp": "optional complete C++ Solution class matching entry_fn and exact io_shape signature above"
}}
VERIFICATION & FORMAT RULES:
- Write `description` in crisp LeetCode style: 1-2 short paragraphs using backticks for parameter names (e.g. `data`, `nums`) and **bold** only for key goals. Do NOT include `**Parameters**` or `**Return**` headings, and avoid contradictory phrasing (e.g. do not say "must be in-place, or allocate a new one").
- Use standard ASCII punctuation (`-`, `<=`, `>=`, `x`, regular spaces) — no non-breaking hyphens or narrow spaces.
- Include at least 2 sample_tests and 3 hidden_tests (including edge cases like 1x1 or empty/minimal inputs).
- Include one `examples` entry for EVERY `sample_test` (matching `input` and `output` verbatim, with LeetCode-style `display_input`, `display_output`, and a concise `explanation`).
- Keep all 4 `starter_codes` clean and minimal (no verbose docstrings or comments — just `pass` in Python, empty body in JS, `return "";` / default return in Java/C++).
- Before outputting JSON, mentally execute your reference_python line-by-line on EVERY sample_test and hidden_test (especially 2D matrices, index rotations, and in-place mutations) so every `expected` string matches actual stdout byte-for-byte.
- For 2D matrix or multi-line input problems, prefer `io_shape: "str_to_str"` with space-separated rows joined by `\\n`.
- Ensure starter_codes.python, starter_codes.javascript, starter_codes.java, and starter_codes.cpp ALL define the exact same `entry_fn` name.
- Ensure reference_python AND reference_javascript pass ALL tests."""


def _extract_json_obj(text: str) -> Optional[dict[str, Any]]:
    raw = (text or "").strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.S).strip()
    try:
        obj = json.loads(raw)
        return obj if isinstance(obj, dict) else None
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", raw, flags=re.S)
        if not m:
            return None
        try:
            obj = json.loads(m.group(0))
            return obj if isinstance(obj, dict) else None
        except json.JSONDecodeError:
            return None


def _call_free_llm(prompt: str) -> Optional[str]:
    errors: list[str] = []
    gemini_key = (os.getenv("GEMINI_API_KEY") or "").strip()
    if gemini_key:
        gem_models = []
        env_gem = (os.getenv("GEMINI_MODEL") or "").strip()
        if env_gem:
            gem_models.append(env_gem)
        for m in ("gemini-flash-latest", "gemini-2.5-flash-lite", "gemini-2.5-flash"):
            if m not in gem_models:
                gem_models.append(m)
        for model in gem_models:
            try:
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={gemini_key}"
                payload = json.dumps({
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {"temperature": 0.2, "maxOutputTokens": 4096, "responseMimeType": "application/json"},
                }).encode("utf-8")
                req = urllib.request.Request(
                    url,
                    data=payload,
                    headers={"Content-Type": "application/json", "User-Agent": "ResuMateAutoIngest/1.0"},
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=45) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                return data["candidates"][0]["content"]["parts"][0]["text"]
            except (urllib.error.URLError, TimeoutError, KeyError, ValueError) as exc:
                errors.append(f"gemini({model}): {exc}")

    groq_key = (os.getenv("GROQ_API_KEY") or "").strip()
    if groq_key:
        groq_models = []
        env_groq = (os.getenv("GROQ_MODEL") or "").strip()
        if env_groq:
            groq_models.append(env_groq)
        for m in ("openai/gpt-oss-120b", "qwen/qwen3.8-27b", "openai/gpt-oss-20b"):
            if m not in groq_models:
                groq_models.append(m)
        for model in groq_models:
            try:
                url = "https://api.groq.com/openai/v1/chat/completions"
                payload = json.dumps({
                    "model": model,
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0.2,
                    "max_tokens": 4096,
                    "response_format": {"type": "json_object"},
                }).encode("utf-8")
                req = urllib.request.Request(
                    url,
                    data=payload,
                    headers={
                        "Content-Type": "application/json",
                        "Authorization": f"Bearer {groq_key}",
                        "User-Agent": "ResuMateAutoIngest/1.0",
                    },
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=45) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                return data["choices"][0]["message"]["content"]
            except (urllib.error.URLError, TimeoutError, KeyError, ValueError) as exc:
                errors.append(f"groq({model}): {exc}")

    if errors:
        raise ValueError("; ".join(errors))
    return None


def verify_generated_problem(
    problem: dict[str, Any],
    existing_fn_names: Optional[set[str]] = None,
    timeout_sec: float = 8.0,
) -> tuple[bool, str]:
    """Strict automated verification gate. Returns (ok, reason)."""
    required = ("title", "difficulty", "description", "entry_fn", "io_shape", "sample_tests", "hidden_tests", "starter_codes", "reference_python")
    for k in required:
        if not problem.get(k):
            return False, f"Missing required field: {k}"
    if problem["difficulty"] not in ("Easy", "Medium", "Hard"):
        return False, f"Invalid difficulty: {problem['difficulty']}"
    io_shape = str(problem["io_shape"]).strip()
    if io_shape not in SUPPORTED_IO_SHAPES:
        return False, f"Unsupported io_shape: {io_shape}"
    entry_fn = str(problem["entry_fn"]).strip()
    if not re.match(r"^[a-zA-Z_][a-zA-Z0-9_]*$", entry_fn):
        return False, f"Invalid entry_fn: {entry_fn}"
    if existing_fn_names and entry_fn in existing_fn_names:
        return False, f"Duplicate entry_fn: {entry_fn}"
    starters = problem.get("starter_codes") or {}
    for lang in ("python", "javascript", "java", "cpp"):
        if not str(starters.get(lang) or "").strip():
            return False, f"Missing starter for {lang}"
    all_tests = list(problem.get("sample_tests") or []) + list(problem.get("hidden_tests") or [])
    if len(all_tests) < 2:
        return False, "Need at least 2 total tests"

    # Build temporary script using the candidate's (entry_fn, io_shape)
    specs_literal = repr([(entry_fn, io_shape)])
    inputs_literal = json.dumps([str(t.get("input", "")) for t in all_tests])
    ref_code = str(problem["reference_python"])
    script = f"""import __future__, io, json, sys, time, traceback
_RM_SPECS = {specs_literal}
{coding_platform._PY_DISPATCH_HELPER}
_user_code = {ref_code!r}
_inputs = {inputs_literal}
_orig_stdout = sys.stdout
_out = []
try:
    _ns = {{"__name__": "__main__"}}
    sys.stdout = io.StringIO()
    exec(compile(_user_code, "<solution>", "exec", flags=__future__.annotations.compiler_flag), _ns)
    sys.stdout = _orig_stdout
    for _inp in _inputs:
        _buf = io.StringIO()
        try:
            sys.stdout = _buf
            _val = _rm_dispatch(_ns, _inp)
            _out.append({{"ok": True, "out": "" if _val is None else str(_val), "err": ""}})
        except Exception as _exc:
            _out.append({{"ok": False, "out": "", "err": f"{{type(_exc).__name__}}: {{_exc}}"}})
        finally:
            sys.stdout = _orig_stdout
except Exception as _exc:
    sys.stdout = _orig_stdout
    _out = [{{"ok": False, "out": "", "err": f"{{type(_exc).__name__}}: {{_exc}}"}} for _ in _inputs]
_orig_stdout.write("\\n__RM_BATCH__:" + json.dumps(_out))
"""
    try:
        proc = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, timeout=timeout_sec)
    except subprocess.TimeoutExpired:
        return False, "Reference solution timed out"
    if proc.returncode != 0:
        return False, f"Reference script crashed: {proc.stderr.strip()[:200]}"
    parsed = coding_platform._parse_batch_results(proc.stdout, len(all_tests))
    if parsed is None:
        return False, "Malformed batch output"
    for idx, (tc, (ok, out, err, _ms)) in enumerate(zip(all_tests, parsed), start=1):
        exp = str(tc.get("expected", "")).strip()
        if not ok:
            return False, f"Test #{idx} runtime error: {err}"
        if out.strip() != exp:
            return False, f"Test #{idx} mismatch: expected {exp!r}, got {out.strip()!r}"

    verified_langs = ["Python"]
    # Optional cross-check of reference_javascript when provided and node is available
    ref_js = str(problem.get("reference_javascript") or "").strip()
    node_bin = shutil.which("node")
    if ref_js and node_bin:
        js_inputs = [str(t.get("input", "")) for t in all_tests]
        js_script = coding_platform._runner_script_js_batch(
            ref_js,
            js_inputs,
            specs_override=[(entry_fn, io_shape)],
        )
        try:
            js_proc = subprocess.run([node_bin, "-e", js_script], capture_output=True, text=True, timeout=timeout_sec)
        except subprocess.TimeoutExpired:
            return False, "JS reference solution timed out"
        if js_proc.returncode != 0:
            return False, f"JS reference script crashed: {js_proc.stderr.strip()[:200]}"
        js_parsed = coding_platform._parse_batch_results(js_proc.stdout, len(all_tests))
        if js_parsed is None:
            return False, "JS malformed batch output"
        for idx, (tc, (ok, out, err, _ms)) in enumerate(zip(all_tests, js_parsed), start=1):
            exp = str(tc.get("expected", "")).strip()
            if not ok:
                return False, f"JS test #{idx} runtime error: {err}"
            if out.strip() != exp:
                return False, f"JS test #{idx} mismatch: expected {exp!r}, got {out.strip()!r}"
        verified_langs.append("JS")

    encoded_stdin = coding_platform._encode_length_prefixed_inputs([str(t.get("input", "")) for t in all_tests])

    # Optional compile+run cross-check of reference_java when javac + java are available
    ref_java = str(problem.get("reference_java") or "").strip()
    javac_bin = shutil.which("javac")
    java_bin = shutil.which("java")
    if ref_java and javac_bin and java_bin:
        sol_src, main_src = coding_platform._runner_script_java_batch(ref_java, spec_override=(entry_fn, io_shape))
        with tempfile.TemporaryDirectory() as tmpdir:
            sol_path = Path(tmpdir) / "Solution.java"
            main_path = Path(tmpdir) / "Main.java"
            sol_path.write_text(sol_src, encoding="utf-8")
            main_path.write_text(main_src, encoding="utf-8")
            try:
                comp = subprocess.run([javac_bin, str(sol_path), str(main_path)], capture_output=True, text=True, timeout=15)
                if comp.returncode != 0:
                    return False, f"Java compile failed: {comp.stderr.strip()[:200]}"
                jrun = subprocess.run(
                    [java_bin, "-cp", tmpdir, "Main"],
                    input=encoded_stdin,
                    capture_output=True,
                    text=True,
                    timeout=timeout_sec,
                )
            except subprocess.TimeoutExpired:
                return False, "Java reference solution timed out"
            if jrun.returncode != 0:
                return False, f"Java runtime crashed: {jrun.stderr.strip()[:200]}"
            j_parsed = coding_platform._parse_batch_results(jrun.stdout, len(all_tests))
            if j_parsed is None:
                return False, "Java malformed batch output"
            for idx, (tc, (ok, out, err, _ms)) in enumerate(zip(all_tests, j_parsed), start=1):
                exp = str(tc.get("expected", "")).strip()
                if not ok:
                    return False, f"Java test #{idx} runtime error: {err}"
                if out.strip() != exp:
                    return False, f"Java test #{idx} mismatch: expected {exp!r}, got {out.strip()!r}"
            verified_langs.append("Java")

    # Optional compile+run cross-check of reference_cpp when g++ is available
    ref_cpp = str(problem.get("reference_cpp") or "").strip()
    gpp_bin = shutil.which("g++")
    if ref_cpp and gpp_bin:
        cpp_src = coding_platform._runner_script_cpp_batch(ref_cpp, spec_override=(entry_fn, io_shape))
        with tempfile.TemporaryDirectory() as tmpdir:
            src_path = Path(tmpdir) / "sol.cpp"
            bin_path = Path(tmpdir) / "sol_bin"
            src_path.write_text(cpp_src, encoding="utf-8")
            try:
                comp = subprocess.run([gpp_bin, "-std=c++17", "-O1", str(src_path), "-o", str(bin_path)], capture_output=True, text=True, timeout=15)
                if comp.returncode != 0:
                    return False, f"C++ compile failed: {comp.stderr.strip()[:200]}"
                crun = subprocess.run(
                    [str(bin_path)],
                    input=encoded_stdin,
                    capture_output=True,
                    text=True,
                    timeout=timeout_sec,
                )
            except subprocess.TimeoutExpired:
                return False, "C++ reference solution timed out"
            if crun.returncode != 0:
                return False, f"C++ runtime crashed: {crun.stderr.strip()[:200]}"
            c_parsed = coding_platform._parse_batch_results(crun.stdout, len(all_tests))
            if c_parsed is None:
                return False, "C++ malformed batch output"
            for idx, (tc, (ok, out, err, _ms)) in enumerate(zip(all_tests, c_parsed), start=1):
                exp = str(tc.get("expected", "")).strip()
                if not ok:
                    return False, f"C++ test #{idx} runtime error: {err}"
                if out.strip() != exp:
                    return False, f"C++ test #{idx} mismatch: expected {exp!r}, got {out.strip()!r}"
            verified_langs.append("C++")

    lang_note = f" ({' + '.join(verified_langs)})" if len(verified_langs) > 1 else ""
    return True, f"All {len(all_tests)} tests passed{lang_note}"


def should_auto_publish(problem: dict[str, Any], verify_message: str) -> bool:
    """Strict confidence gate before publishing automatically without human review."""
    if not isinstance(problem, dict):
        return False
    msg = str(verify_message or "")
    # Must be cross-verified in Python + at least one additional language (JS / Java / C++)
    if "+" not in msg:
        return False
    sample_tests = problem.get("sample_tests") or []
    hidden_tests = problem.get("hidden_tests") or []
    examples = problem.get("examples") or []
    hints = [h for h in (problem.get("hints") or []) if str(h).strip()]
    editorial = problem.get("editorial") if isinstance(problem.get("editorial"), dict) else {}
    return (
        len(sample_tests) >= 2
        and len(hidden_tests) >= 3
        and len(examples) >= len(sample_tests)
        and len(hints) >= 2
        and bool(str(editorial.get("approach") or "").strip())
    )


def insert_verified_problem(problem: dict[str, Any], status: str = "pending_review", source_note: str = "auto-ingest") -> str:
    pid = "custom-" + normalize_slug(problem["title"])[:48]
    starters = problem["starter_codes"]
    conn = coding_platform._conn()
    try:
        cur = conn.cursor()
        coding_platform.db.execute(
            cur,
            """
            INSERT INTO coding_problems(
                id,title,difficulty,description,tags_json,constraints_json,examples_json,
                sample_tests_json,hidden_tests_json,starter_py,starter_js,starter_java,starter_cpp,
                entry_fn,io_shape,status,source_note,hints_json,editorial_json,created_ts
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            ON CONFLICT(id) DO NOTHING
            """,
            (
                pid,
                _normalize_prose(problem["title"]),
                problem["difficulty"],
                _normalize_prose(problem["description"]),
                json.dumps(list(problem.get("tags") or [])),
                json.dumps([_normalize_prose(c) for c in (problem.get("constraints") or [])]),
                json.dumps([
                    {
                        **e,
                        "explanation": _normalize_prose(e.get("explanation", "")),
                    }
                    if isinstance(e, dict) else e
                    for e in (problem.get("examples") or [])
                ]),
                json.dumps(list(problem.get("sample_tests") or [])),
                json.dumps(list(problem.get("hidden_tests") or [])),
                starters["python"],
                starters["javascript"],
                starters["java"],
                starters["cpp"],
                problem["entry_fn"].strip(),
                problem["io_shape"].strip(),
                status,
                source_note,
                json.dumps([_normalize_prose(h) for h in (problem.get("hints") or []) if str(h).strip()][:3]),
                json.dumps({
                    "approach": _normalize_prose((problem.get("editorial") or {}).get("approach", "")),
                    "optimal_complexity": _normalize_prose((problem.get("editorial") or {}).get("optimal_complexity", "")),
                    "pitfalls": [_normalize_prose(x) for x in ((problem.get("editorial") or {}).get("pitfalls") or []) if str(x).strip()][:4],
                }) if isinstance(problem.get("editorial"), dict) else "{}",
                int(time.time()),
            ),
        )
        conn.commit()
    finally:
        conn.close()
    coding_platform.invalidate_custom_problems_cache()
    return pid


def _load_all_db_titles_and_fns() -> tuple[list[str], set[str]]:
    """Load titles, auto-ingest candidate source notes, and entry_fn values across ALL statuses."""
    titles: list[str] = []
    fns: set[str] = set()
    conn = coding_platform._conn()
    try:
        cur = conn.cursor()
        coding_platform.db.execute(cur, "SELECT title, entry_fn, source_note FROM coding_problems")
        for row in cur.fetchall():
            if row and row[0]:
                titles.append(str(row[0]))
            if row and len(row) > 1 and row[1]:
                fns.add(str(row[1]).strip())
            if row and len(row) > 2 and row[2]:
                note = str(row[2]).strip()
                if note.startswith("auto-ingest:"):
                    cand_title = note[len("auto-ingest:"):].strip()
                    if cand_title:
                        titles.append(cand_title)
    finally:
        conn.close()
    return titles, fns


def main() -> int:
    parser = argparse.ArgumentParser(description="Free verification-gated coding problem ingester")
    parser.add_argument("--limit", type=int, default=3, help="Max problems to ingest per run")
    parser.add_argument("--dry-run", action="store_true", help="Do not write to DB")
    parser.add_argument("--auto-publish", action="store_true", help="Publish directly instead of pending_review")
    args = parser.parse_args()

    existing_titles = [p.get("title", "") for p in coding_platform.DEFAULT_PROBLEMS]
    existing_fns = {fn for fn, _ in coding_platform._SIGNATURE_SPECS}
    demand_candidates: list[dict[str, Any]] = []
    try:
        if not args.dry_run:
            coding_platform.init_coding_tables()
        db_titles, db_fns = _load_all_db_titles_and_fns()
        existing_titles.extend(db_titles)
        existing_fns.update(db_fns)
        for miss in coding_platform.get_top_search_misses(limit=5):
            q_text = str(miss.get("query") or "").strip()
            miss_count = int(miss.get("miss_count") or 0)
            if q_text and miss_count >= 2:
                demand_candidates.append(
                    {"title": q_text.title(), "difficulty": "Medium", "tags": ["User Demand"]}
                )
    except Exception as exc:
        print(f"WARN: could not load DB state for dedupe/demand: {exc}")
        if not args.dry_run:
            return 1

    combined_candidates = demand_candidates + list(CURATED_CANDIDATES)
    picked = pick_missing_candidates(combined_candidates, existing_titles, limit=args.limit)
    if len(picked) < args.limit:
        already = existing_titles + [c["title"] for c in picked]
        extra = discover_candidates_via_llm(already, count=args.limit - len(picked))
        if extra:
            print(f"Discovered {len(extra)} additional candidate(s) via free LLM: {[c['title'] for c in extra]}")
            picked.extend(extra)
    print(f"Selected {len(picked)} missing candidate(s): {[c['title'] for c in picked]}")
    if not picked:
        return 0

    if not (os.getenv("GEMINI_API_KEY") or os.getenv("GROQ_API_KEY")):
        print("No free LLM key set (GEMINI_API_KEY or GROQ_API_KEY). Exiting cleanly.")
        return 0

    ingested = 0
    for cand in picked:
        base_prompt = _build_prompt(cand, existing_fns)
        prompt = base_prompt
        obj = None
        reason = ""
        ok = False
        for attempt in range(1, 4):
            try:
                raw = _call_free_llm(prompt)
            except (urllib.error.URLError, TimeoutError, KeyError, ValueError) as exc:
                reason = f"LLM error: {exc}"
                print(f"SKIP {cand['title']} (attempt {attempt}): {reason}")
                break
            obj = _extract_json_obj(raw or "")
            if not obj:
                reason = "invalid JSON output (return the complete JSON object with all required keys)"
                print(f"RETRY {cand['title']} (attempt {attempt}): {reason}")
                prompt = base_prompt + f"\n\nPREVIOUS ATTEMPT FAILED: {reason}. Fix it and return complete valid JSON."
                continue
            ok, reason = verify_generated_problem(obj, existing_fn_names=existing_fns)
            if ok:
                break
            print(f"RETRY {cand['title']} (attempt {attempt}): {reason}")
            prompt = base_prompt + f"\n\nPREVIOUS ATTEMPT FAILED: {reason}. Trace every test case step-by-step, fix the bug or wrong expected value, and return the COMPLETE JSON including all 4 starter_codes, reference_python, and reference_javascript."
        if not ok or not obj:
            print(f"REJECT {cand['title']}: {reason}")
            continue
        print(f"VERIFIED {cand['title']} ({obj['entry_fn']} / {obj['io_shape']}): {reason}")
        if args.auto_publish:
            row_status = "published" if should_auto_publish(obj, reason) else "pending_review"
        else:
            row_status = "pending_review"
        if args.dry_run:
            print(f"DRY-RUN would save as status={row_status}")
            existing_fns.add(obj["entry_fn"])
            ingested += 1
            continue
        pid = insert_verified_problem(obj, status=row_status, source_note=f"auto-ingest:{cand['title']}")
        existing_fns.add(obj["entry_fn"])
        print(f"SAVED {pid} with status={row_status}")
        ingested += 1

    print(f"Done. Verified/ingested: {ingested}/{len(picked)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
