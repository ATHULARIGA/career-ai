"""Benchmark machinery uses synthetic numbers only. These are not human ratings."""

import csv
import json
import sys

import pytest

from scripts.benchmark_resume_review import CASES, benchmark, compare_ratings, main


def test_reference_scenarios():
    cases = json.loads(CASES.read_text())
    results, failures = benchmark(cases)
    assert len(results) == 12
    assert not failures, failures


def test_rating_math_averages_reviewers_per_case():
    scores = {"a": {"overall": 9, "match": 95}, "b": {"overall": 3, "match": 20}}
    rows = [
        dict(id="a", reviewer="fake1", overall="7", match="80"),
        dict(id="a", reviewer="fake2", overall="9", match="90"),
        dict(id="b", reviewer="fake1", overall="3", match="20"),
    ]
    assert compare_ratings(scores, rows) == dict(
        overall_mae=0.5, match_mae=5, ranking_agreement=1, ranked_pairs=1, minimum_reviewers_per_case=1
    )
    for invalid in [
        rows[:2],
        rows + rows[:1],
        rows + [dict(rows[0], id="other")],
        [dict(rows[0], overall="NaN")] + rows[1:],
        [dict(rows[0], match="101")] + rows[1:],
    ]:
        with pytest.raises(ValueError):
            compare_ratings(scores, invalid)


def test_worksheet_does_not_disclose_scores_or_overwrite(tmp_path, monkeypatch):
    path = tmp_path / "blank.csv"
    monkeypatch.setattr(sys, "argv", ["benchmark", "--worksheet", str(path)])
    assert main() == 0
    with path.open() as fp:
        rows = list(csv.DictReader(fp))
    assert len(rows) == 12
    assert all(
        r["resume"] and r["job"] and not (r["overall"] or r["match"] or r["reviewer"]) and "expect" not in r
        for r in rows
    )
    with pytest.raises(FileExistsError):
        main()
