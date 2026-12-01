#!/usr/bin/env python3
"""
Lint named-field decks. Prints findings grouped by severity.

  ERROR : syntax errors in snippets labelled python/json/sql, empty answers
  WARN  : answers too long to speak in ~30s, first-person or metric-style claims in typical_use,
          non-Q&A cards with no code, SQL that sqlglot cannot parse

Exit code is 1 when any ERROR exists. Used by tests/test_deck_coverage.py.
"""
from __future__ import annotations

import ast
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "services" / "interview"))
import blueprints as bp  # noqa: E402

MAX_ANSWER_WORDS = 90  # about 35 seconds at a relaxed speaking pace

# Claims that read like a real person's measured result. Generic use cases should not contain them.
METRIC_PATTERNS = [
    r"\b\d+(\.\d+)?\s?%",              # 40%, 80-95%
    r"\b\d+(\.\d+)?\s?ms\b",           # 320ms, 1ms instead of 50ms
    r"\b\d+x\b",                        # 10x
    r"\b\d+(k|m|b)\+?\s*(rows|req|qps|users)",
    r"\b(cut|reduced|slashed|eliminated|resolved|achieved|scaled|built|architected|migrated)\b",
]


def words(s: str) -> int:
    return len(re.findall(r"\S+", s or ""))


def check_snippet(card: dict, findings: list[tuple[str, str, str]]) -> None:
    cid, code = card["id"], card.get("code") or {}
    lang, body = code.get("lang", "text"), (code.get("body") or "").strip()
    if not body:
        return
    if lang == "python":
        try:
            ast.parse(body)
        except SyntaxError as exc:
            findings.append(("ERROR", cid, f"python snippet does not parse: {exc.msg} (line {exc.lineno})"))
    elif lang == "json":
        try:
            json.loads(body)
        except ValueError as exc:
            findings.append(("ERROR", cid, f"json snippet does not parse: {exc}"))
    elif lang == "sql" and "..." not in body:  # skip pseudo-SQL with ellipses
        try:
            import logging
            import sqlglot
            logging.getLogger("sqlglot").setLevel(logging.ERROR)
            sqlglot.parse(body, read="postgres")
        except ImportError:
            pass
        except Exception as exc:  # sqlglot ParseError / TokenError
            findings.append(("WARN", cid, f"sql snippet not parsed by sqlglot: {str(exc).splitlines()[0][:90]}"))
    elif lang == "javascript":
        with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as tf:
            tf.write(body)
        r = subprocess.run(["node", "--check", tf.name], capture_output=True, text=True)
        if r.returncode != 0 and "JSX" not in body and "<" not in body:
            findings.append(("WARN", cid, "javascript snippet fails node --check"))


def lint_deck(deck: dict) -> list[tuple[str, str, str]]:
    findings: list[tuple[str, str, str]] = []
    for card in deck["cards"]:
        cid = card["id"]
        if not (card.get("answer_30s") or "").strip():
            findings.append(("ERROR", cid, "empty answer_30s"))
        n = words(card.get("answer_30s", ""))
        if n > MAX_ANSWER_WORDS:
            findings.append(("WARN", cid, f"answer is {n} words (> {MAX_ANSWER_WORDS}); split into answer_30s + deep_dive"))
        use = card.get("typical_use", "")
        for pat in METRIC_PATTERNS:
            m = re.search(pat, use, re.I)
            if m:
                findings.append(("WARN", cid, f"typical_use reads like a personal/measured claim ('{m.group(0)}'): {use[:70]}"))
                break
        if not (card.get("code") or {}).get("body", "").strip() and card.get("category") != "Q&A":
            findings.append(("WARN", cid, "topic card has no code example"))
        check_snippet(card, findings)
    return findings


def main() -> int:
    total_err = 0
    summary = {}
    for tech in bp.list_available_blueprints():
        deck = bp.load_deck(tech)
        if not deck:
            continue
        findings = lint_deck(deck)
        titles = {c["id"]: c["title"] for c in deck["cards"]}
        errs = [f for f in findings if f[0] == "ERROR"]
        total_err += len(errs)
        kinds: dict[str, int] = {}
        for sev, cid, msg in findings:
            key = f"{sev}:{msg.split(':')[0].split('(')[0][:34]}"
            kinds[key] = kinds.get(key, 0) + 1
        summary[tech] = kinds
        if "-v" in sys.argv:
            for sev, cid, msg in findings:
                print(f"[{sev}] {tech} :: {titles[cid][:50]} :: {msg}")
    if "-v" not in sys.argv:
        for tech, kinds in summary.items():
            print(f"{tech:14s}", dict(sorted(kinds.items())))
    print(f"\nERRORS: {total_err}")
    return 1 if total_err else 0


if __name__ == "__main__":
    raise SystemExit(main())
