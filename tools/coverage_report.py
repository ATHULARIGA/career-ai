#!/usr/bin/env python3
"""
Coverage report: for each technology, how much of its blueprint has a card?

Seed blueprints (derived from the cards) are reported as "n/a": they cover themselves by construction,
so a percentage would be meaningless. Only authored blueprints give a real number.

Usage: python tools/coverage_report.py [--write COVERAGE_REPORT.md]
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "services" / "interview"))
import blueprints as bp  # noqa: E402

TIERS = ("must", "common", "advanced")


def compute(tech: str) -> dict:
    blueprint, deck = bp.load_blueprint(tech), bp.load_deck(tech)
    covered_ids: set[str] = set()
    partial_ids: set[str] = set()
    cards_per_topic: dict[str, int] = {}
    for c in deck["cards"]:
        refs = ([c["topic_id"]] if c.get("topic_id") else []) + list(c.get("covers") or [])
        for tid in refs:
            covered_ids.add(tid)
            cards_per_topic[tid] = cards_per_topic.get(tid, 0) + 1
        for pid in c.get("partially_covers") or []:
            if pid:
                partial_ids.add(pid)
    partial_only_ids = partial_ids - covered_ids

    topics = [(a["name"], t) for a in blueprint["areas"] for t in a["topics"]]
    by_tier = {t: [0, 0] for t in TIERS}  # [covered, total]
    weight_total = weight_covered = 0
    gaps = []
    for area, t in topics:
        by_tier[t["tier"]][1] += 1
        weight_total += t["weight"]
        if t["id"] in covered_ids:
            by_tier[t["tier"]][0] += 1
            weight_covered += t["weight"]
        else:
            gaps.append((area, t))
    gaps.sort(key=lambda g: (-TIERS[::-1].index(g[1]["tier"]), -g[1]["weight"]))
    return {
        "tech": blueprint["tech"], "key": tech, "status": blueprint["status"],
        "n_topics": len(topics), "n_cards": len(deck["cards"]),
        "by_tier": by_tier,
        "weighted": round(100 * weight_covered / weight_total) if weight_total else 0,
        "gaps": gaps,
        "partial_only_ids": partial_only_ids,
        "real": blueprint["status"] != "seed_from_deck",
    }


def render() -> str:
    rows = [compute(t) for t in bp.list_available_blueprints()]
    authored = [r for r in rows if r["real"]]
    seed = [r for r in rows if not r["real"]]
    out = ["# Cheatsheet coverage report", "",
           "Coverage is measured against **authored** blueprints only. Seed blueprints are built from the cards "
           "themselves and cannot reveal gaps.", ""]
    out += ["> **Caveat:** a topic counts as covered when at least one card maps to it. This measures breadth, "
            "not depth: for example `pg-sql-core` is covered by a single UNION/CTE card although window functions "
            "and joins have no card of their own. Treat the percentages as an upper bound.", ""]
    out += ["## Authored blueprints", "",
            "| Tech | Topics | Cards | Must covered | Common covered | Advanced covered | Weighted coverage |",
            "|---|---|---|---|---|---|---|"]
    for r in authored:
        b = r["by_tier"]
        out.append(f"| {r['tech']} | {r['n_topics']} | {r['n_cards']} | {b['must'][0]}/{b['must'][1]} | "
                   f"{b['common'][0]}/{b['common'][1]} | {b['advanced'][0]}/{b['advanced'][1]} | {r['weighted']}% |")
    for r in authored:
        out += ["", f"### {r['tech']}: {len(r['gaps'])} topics without a card", ""]
        partial_only = r.get("partial_only_ids") or set()
        for area, t in r["gaps"]:
            note = " *(partial card exists)*" if t["id"] in partial_only else ""
            out.append(f"- **[{t['tier']}]** {t['title']} ({area}, {t['level']}, weight {t['weight']}){note}")
    out += ["", "## Not yet measurable (no authored blueprint)", "",
            "These decks pass validation, but nothing independent says what they should cover. "
            "Authoring a blueprint for each is the next content task, most-used technologies first.", ""]
    for r in seed:
        out.append(f"- {r['tech']}: {r['n_cards']} cards")
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    text = render()
    if "--write" in sys.argv:
        Path(sys.argv[sys.argv.index("--write") + 1]).write_text(text, encoding="utf-8")
    print(text)
