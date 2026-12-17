"""Offline regression and independent reviewer comparison. Run from the repository root."""

from __future__ import annotations

import argparse
import csv
import json
from itertools import combinations
from pathlib import Path
from statistics import mean

from services.resume.scoring import score_resume_heuristically

CASES = Path(__file__).resolve().parents[1] / "tests/resume/fixtures/review_benchmark.json"


def benchmark(cases):
    results = {}
    errors = []
    for case in cases:
        key = case["id"]
        if key in results:
            raise ValueError(f"Duplicate case {key}")
        report = score_resume_heuristically(case["resume"], case["job"], case["role"], case["level"])
        row = results[key] = dict(
            overall=report["scores"]["Overall"],
            match=report["job_match_percent"],
            coverage=report["keyword_coverage"],
        )
        expected = case["expect"]
        for field in ("match", "coverage"):
            if row[field] != expected[field]:
                errors.append(f"{key} {field} {row[field]} outside expected value {expected[field]}")
        lo, hi = expected["overall"]
        if not lo <= row["overall"] <= hi:
            errors.append(f"{key} overall {row['overall']} outside {lo} to {hi}")
        for quote in report["evidence"] + report["targeted_rewrites"]:
            if (quote.get("snippet") or quote["before"]) not in case["resume"]:
                errors.append(f"{key} ungrounded excerpt")
    for case in cases:
        key = case["id"]
        for other in case["expect"]["above"]:
            if results[key]["overall"] <= results[other]["overall"]:
                errors.append(f"{key} should rank above {other}")
    return results, errors


def compare_ratings(results, rows):
    """Give each case equal weight, regardless of how many people scored it."""
    ratings = {key: {} for key in results}
    for row in rows:
        key, reviewer = row["id"].strip(), row["reviewer"].strip()
        if key not in results or not reviewer or reviewer in ratings[key]:
            raise ValueError(f"Unknown case, missing reviewer or duplicate review for {key}")
        values = dict(overall=float(row["overall"]), match=float(row["match"]))
        if not (0 <= values["overall"] <= 10 and 0 <= values["match"] <= 100):
            raise ValueError(f"Rating out of range for {key}")
        ratings[key][reviewer] = values
    missing = [key for key in ratings if not ratings[key]]
    if missing:
        raise ValueError("Missing independent ratings for " + ", ".join(missing))
    references = {
        key: {field: mean(row[field] for row in entries.values()) for field in ("overall", "match")}
        for key, entries in ratings.items()
    }
    metrics = {}
    for field in ("overall", "match"):
        errors = [abs(row[field] - references[key][field]) for key, row in results.items()]
        metrics[field + "_mae"] = round(mean(errors), 3)
    pairs = [
        (a, b) for a, b in combinations(results, 2) if references[a]["overall"] != references[b]["overall"]
    ]
    agree = sum(
        (results[a]["overall"] - results[b]["overall"]) * (references[a]["overall"] - references[b]["overall"])
        > 0
        for a, b in pairs
    )
    metrics["ranked_pairs"] = len(pairs)
    metrics["ranking_agreement"] = round(agree / len(pairs), 3) if pairs else None
    metrics["minimum_reviewers_per_case"] = min(map(len, ratings.values()))
    return metrics


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    inputs = parser.add_mutually_exclusive_group()
    inputs.add_argument("--worksheet", type=Path, help="Write a blank CSV without scores or expected answers.")
    inputs.add_argument("--ratings", type=Path, help="Compare scores against completed independent ratings.")
    args = parser.parse_args()
    cases = json.loads(CASES.read_text(encoding="utf-8"))
    if args.worksheet:
        with args.worksheet.open("x", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(
                file,
                ["id", "role", "level", "job", "resume", "reviewer", "overall", "match"],
                extrasaction="ignore",
            )
            writer.writeheader()
            writer.writerows(cases)
        return 0

    results, errors = benchmark(cases)
    for key, row in results.items():
        print(key, row)
    print(f"{len(cases)} fictional cases, {len(errors)} failed checks")
    for error in errors:
        print(error)
    if args.ratings:
        with args.ratings.open(newline="", encoding="utf-8-sig") as file:
            print(compare_ratings(results, csv.DictReader(file)))
    else:
        print("Independent ratings were not supplied. These are regression checks only.")
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
