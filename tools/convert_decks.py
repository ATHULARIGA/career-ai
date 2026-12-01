#!/usr/bin/env python3
"""
One-shot migration: legacy positional decks -> named-field decks + blueprints.

Reads   : CURATED_DECKS (cheatsheet_generator.py) and EXTRA_CURATED_DECKS (cheatsheet_decks.py)
Writes  : services/interview/data/decks/<tech>.json
          services/interview/data/blueprints/<tech>.json

Blueprint source per technology:
  * authored (tools/authored_blueprints.py)  -> independent syllabus, cards are mapped onto it
  * seed (fallback)                          -> derived from the cards themselves; proves nothing about
                                                coverage and is flagged status="seed_from_deck"

Usage: python tools/convert_decks.py --src /path/to/services/interview --out services/interview/data
"""
from __future__ import annotations

import argparse
import ast
import importlib.util
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "services" / "interview"))
sys.path.insert(0, str(HERE))

from authored_blueprints import AUTHORED, TOPIC_MAP  # noqa: E402
from blueprints import (  # noqa: E402
    DEFAULT_LANG_BY_TECH,
    compute_topic_id,
    infer_tier_level_weight,
)

TECH_NAMES = {
    "fastapi": "FastAPI", "python": "Python", "postgresql": "PostgreSQL", "docker": "Docker",
    "react": "React", "redis": "Redis", "sql": "SQL", "kubernetes": "Kubernetes", "aws": "AWS",
    "kafka": "Apache Kafka", "git": "Git", "system_design": "System Design", "nodejs": "Node.js",
    "typescript": "TypeScript", "django": "Django", "mongodb": "MongoDB", "graphql": "GraphQL",
}

# ---------------------------------------------------------------------------
# Content fixes found while auditing the decks. Applied by (tech, title substring).
# Keep this list explicit so every edit to curated content is reviewable.
# ---------------------------------------------------------------------------
FIXES: list[dict] = [
    # Unsourced numbers in generic use cases: a candidate could repeat these as if they were measured results.
    {"tech": "graphql", "match": "The N+1 Problem", "typical_use":
        "Avoiding one database query per parent item in nested GraphQL resolvers.",
     "why": "removed unsourced '50x' claim"},
    {"tech": "python", "match": "Memory Management & Garbage", "typical_use":
        "Reducing memory footprint in data-intensive services that hold millions of small objects.",
     "why": "removed unsourced '40-60%' claim"},
    {"tech": "redis", "match": "Caching Patterns", "typical_use":
        "Cutting database read load in read-heavy APIs.",
     "why": "removed unsourced '80-95%' claim"},
    {"tech": "sql", "match": "N+1 query problem", "typical_use":
        "Avoiding one query per row in list endpoints, which multiplies latency.",
     "why": "removed unsourced '100x' claim"},
    {"tech": "redis", "match": "Pipelining & Rate Limiting", "typical_use":
        "Fetching hundreds of cached items in one network round trip instead of one round trip each.",
     "why": "removed unsourced '1ms vs 50ms' claim"},
    {"tech": "system_design", "match": "Multi-Tier Caching", "typical_use":
        "Scaling read-heavy systems well beyond what the primary database can serve directly.",
     "why": "removed unsourced '1k to 100k+ QPS' claim"},
]
# Entry shape: {"tech", "match", optional "code" | "pitfalls" | "typical_use" | "answer_replace": (old, new), "why"}
# (The four factual errors found in the first audit were already fixed in the uploaded decks.)

DECK_NOTES = {"sql": "Examples target PostgreSQL syntax unless a card says otherwise."}


# ---------------------------------------------------------------------------
def load_legacy_decks(src: Path) -> dict[str, list[list[str]]]:
    spec = importlib.util.spec_from_file_location("legacy_decks", src / "cheatsheet_decks.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    decks = {k: [list(c) for c in v] for k, v in mod.EXTRA_CURATED_DECKS.items()}

    # CURATED_DECKS lives in the generator, which imports app services; read it without importing.
    tree = ast.parse((src / "cheatsheet_generator.py").read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.AnnAssign) and getattr(node.target, "id", "") == "CURATED_DECKS":
            for k, v in ast.literal_eval(node.value).items():
                decks.setdefault(k, [list(c) for c in v])
    return decks


_SQL_START = re.compile(
    r"^(SELECT|CREATE|ALTER|BEGIN|EXPLAIN|SET|INSERT|UPDATE|DELETE|TRUNCATE|SHOW|DROP|--"
    r"|WITH\s+(RECURSIVE\s+)?\w+\s+AS)\b", re.I)
_BASH_START = ("kubectl", "docker ", "git ", "aws ", "redis-cli", "kafka-", "gunicorn", "UV_THREADPOOL",
               "node --", "python manage", "redis-benchmark", "nslookup", "uvicorn", "tini")
_YAML_START = ("apiVersion", "spec:", "resources:", "readinessProbe", "securityContext", "lifecycle:",
               "strategy:", "services:")


def detect_lang(tech: str, code: str) -> str:
    body = code.strip()
    if not body:
        return "text"
    first = next((ln.strip() for ln in body.splitlines() if ln.strip()), "")
    if first.startswith("[") and first.endswith("]"):
        return "ini"
    if re.match(r"^(FROM|RUN|COPY|ENTRYPOINT|STOPSIGNAL|USER|CMD)\b", first) or "\nRUN " in body:
        return "dockerfile"
    if first.startswith(_YAML_START):
        return "yaml"
    if first.startswith(_BASH_START):
        return "bash"
    if body.startswith("{"):
        try:
            json.loads(body)
            return "json"
        except ValueError:
            pass
    if all(re.match(r"^[\w.\-]+\s*=\s*\S", ln.strip()) for ln in body.splitlines() if ln.strip() and not ln.strip().startswith("#")) \
            and tech in ("kafka", "redis") and "(" not in body:
        return "properties"
    if _SQL_START.match(first) and tech not in ("mongodb",):
        return "sql"
    try:
        tree = ast.parse(body)
        if any(not isinstance(n, ast.Expr) for n in tree.body) or any(
            isinstance(n, ast.Expr) and isinstance(n.value, ast.Call) for n in tree.body
        ):
            if tech in ("python", "fastapi", "django", "redis", "aws", "kafka", "system_design", "postgresql", "sql") \
                    or re.search(r"\bdef |\bimport |\bclass ", body):
                return "python"
    except SyntaxError:
        pass
    if first.startswith(("#", "//")) and "\n" not in body:
        return "text"
    return DEFAULT_LANG_BY_TECH.get(tech, "text")


def slugify(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def convert_card(tech: str, row: list[str], idx: int) -> dict:
    category, title, say, code, use, tip = (str(x) for x in row)
    is_qa = title.startswith("Q:")
    question = title[2:].strip() if is_qa else f"Explain {title}"
    answer = say[2:].strip() if (is_qa and say.startswith("A:")) else say
    return {
        "id": compute_topic_id(tech, category, title),
        "topic_id": "",  # filled by mapping step
        "category": category,
        "title": title,
        "question": question,
        "answer_30s": answer,
        "deep_dive": "",
        "code": {"lang": detect_lang(tech, code), "body": code},
        "pitfalls": [tip] if tip.strip() else [],
        "follow_ups": [],
        "typical_use": use,
        "versions": "",
        "status": "unreviewed",
        "reviewed_on": None,
        "source": "curated_migration",
        "_idx": idx,
    }


def apply_fixes(tech: str, cards: list[dict], log: list[str]) -> None:
    for fx in (f for f in FIXES if f["tech"] == tech):
        hits = [c for c in cards if fx["match"] in c["title"]]
        assert len(hits) == 1, f"FIX {fx['match']!r} matched {len(hits)} cards in {tech}"
        c = hits[0]
        if "code" in fx:
            c["code"]["body"] = fx["code"]
            c["code"]["lang"] = detect_lang(tech, fx["code"])
        if "pitfalls" in fx:
            c["pitfalls"] = fx["pitfalls"]
        if "typical_use" in fx:
            c["typical_use"] = fx["typical_use"]
        if "answer_replace" in fx:
            old, new = fx["answer_replace"]
            assert old in c["answer_30s"], f"answer_replace text not found for {fx['match']}"
            c["answer_30s"] = c["answer_30s"].replace(old, new)
        log.append(f"{tech}: {c['title']}: {fx['why']}")


def build_blueprint(tech: str, cards: list[dict]) -> dict:
    name = TECH_NAMES.get(tech, tech)
    if tech in AUTHORED:
        spec = AUTHORED[tech]
        areas = [
            {"id": aid, "name": aname,
             "topics": [{"id": tid, "title": t, "tier": tier, "level": lvl, "weight": w}
                        for tid, t, tier, lvl, w in topics]}
            for aid, aname, topics in spec["areas"]
        ]
        return {"tech": name, "tech_key": tech, "version": spec["version"],
                "status": "authored_draft", "areas": areas}

    # Seed blueprint: one topic per card, grouped by category. Tier/level/weight are heuristic placeholders.
    by_cat: dict[str, list[dict]] = {}
    for c in cards:
        tier, level, weight = infer_tier_level_weight(c["category"], c["title"], c["_idx"])
        by_cat.setdefault(c["category"], []).append(
            {"id": c["topic_id"], "title": c["title"], "tier": tier, "level": level, "weight": weight})
    areas = [{"id": slugify(cat), "name": cat, "topics": topics} for cat, topics in by_cat.items()]
    return {"tech": name, "tech_key": tech, "version": "seed", "status": "seed_from_deck", "areas": areas}


def map_topics(tech: str, cards: list[dict]) -> None:
    if tech not in AUTHORED:
        for c in cards:
            c["topic_id"] = c["id"]
        return
    mapping = TOPIC_MAP[tech]
    unmatched_keys = set(mapping)
    for c in cards:
        keys = [k for k in mapping if k in c["title"]]
        assert len(keys) == 1, f"{tech}: card {c['title']!r} matched mapping keys {keys}"
        primary, extra = mapping[keys[0]]
        c["topic_id"] = primary
        if extra:
            c["covers"] = extra
        unmatched_keys.discard(keys[0])
    assert not unmatched_keys, f"{tech}: mapping keys with no card: {unmatched_keys}"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True, help="dir containing cheatsheet_decks.py and cheatsheet_generator.py")
    ap.add_argument("--out", default=str(HERE.parent / "services" / "interview" / "data"))
    args = ap.parse_args()

    out = Path(args.out)
    (out / "decks").mkdir(parents=True, exist_ok=True)
    (out / "blueprints").mkdir(parents=True, exist_ok=True)

    legacy = load_legacy_decks(Path(args.src))
    fix_log: list[str] = []
    for tech, rows in sorted(legacy.items()):
        cards = [convert_card(tech, r, i) for i, r in enumerate(rows)]
        map_topics(tech, cards)
        apply_fixes(tech, cards, fix_log)
        blueprint = build_blueprint(tech, cards)
        for c in cards:
            c.pop("_idx")
        deck = {"tech": TECH_NAMES.get(tech, tech), "tech_key": tech, "deck_version": 3,
                "notes": DECK_NOTES.get(tech, ""), "cards": cards}
        (out / "decks" / f"{tech}.json").write_text(json.dumps(deck, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        (out / "blueprints" / f"{tech}.json").write_text(json.dumps(blueprint, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"{tech:14s} {len(cards):3d} cards  blueprint={blueprint['status']}")

    print("\nContent fixes applied:")
    for line in fix_log:
        print(" -", line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
