"""Offline only. Evaluate vacancy order on Vanetik & Kogan (2023), doi:10.3390/info14080468.
The public dataset is a separate input. No résumés, labels or embeddings leave this process.
"""

import argparse
import ast
import csv
import itertools
import json
from collections import Counter
from math import sqrt

from services.resume.knowledge import terms
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZipFile

from services.resume.rubric import evaluate


def read_rankings(root):
    annotations = (root / "annotations-for-the-first-30-vacancies.txt").read_text()
    arrays = []
    for part in annotations.split("ANNOTATOR_")[1:]:
        arrays.append(ast.literal_eval(part.split("=", 1)[1].split("]]", 1)[0].strip() + "]]"))
    if len(arrays) != 2 or any(len(rows) != 30 for rows in arrays):
        raise ValueError("Expected two sets of 30 human rankings")
    return arrays


def words(path):
    with ZipFile(path) as doc:
        tree = ElementTree.fromstring(doc.read("word/document.xml"))
    namespace = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    parts = []
    for elem in tree.iter():
        if elem.tag in (namespace + "p", namespace + "br", namespace + "cr"):
            parts.append("\n")
        elif elem.tag == namespace + "tab":
            parts.append(" ")
        elif elem.tag == namespace + "t":
            parts.append(elem.text or "")
    return "".join(parts).strip()


def compare(scores, labels):
    # Each label is an ordered list of vacancy indices, one-based. A tie earns half credit.
    agreements = top = comparisons = valid = invalid = ties = 0
    for ranked in labels:
        if len(ranked) != len(scores):
            raise ValueError("Each example needs a ranking")
        for values, order in zip(scores, ranked):
            if sorted(order) != list(range(1, len(values) + 1)):
                invalid += 1
                continue
            valid += 1
            tied = [i + 1 for i, s in enumerate(values) if s == max(values)]
            top += int(order[0] in tied) / len(tied)
            for a, b in itertools.combinations(order, 2):
                left, right = values[a - 1], values[b - 1]
                comparisons += 1
                ties += left == right
                agreements += 0.5 if left == right else int(left > right)
    if not comparisons:
        raise ValueError("No valid ranking pairs")
    return dict(
        valid_rankings=valid,
        invalid_rankings=invalid,
        pairs=comparisons,
        ties=ties,
        pairwise_agreement=round(agreements / comparisons, 4),
        top1=round(top / valid, 4),
    )


def topical_similarity(a, b):
    """Reference only. Shared words can indicate relevance, never verified experience."""
    denominator = sqrt(sum(v * v for v in a.values()) * sum(v * v for v in b.values()))
    return sum(a[t] * n for t, n in b.items()) / denominator if denominator else 0.0


def human_agreement(labels):
    left, right = labels
    eligible = [(a, b) for a, b in zip(left, right) if sorted(b) == [1, 2, 3, 4, 5]]
    return compare([[-b.index(i) for i in range(1, 6)] for a, b in eligible], [[a for a, b in eligible]])


def run(root):
    labels = read_rankings(root)
    with (root / "5_vacancies.csv").open(encoding="utf-8-sig") as file:
        jobs = list(csv.DictReader(file))
    if len(jobs) != 5:
        raise ValueError("Expected five vacancies")
    scores = []
    topical = []
    job_tokens = [Counter(terms(j["job_description"])) for j in jobs]
    for i in range(1, 31):
        cv = words(root / "CV" / f"{i}.docx")
        if not cv.strip():
            raise ValueError(f"No selectable text in sample {i}")
        counts = Counter(terms(cv))
        topical.append([topical_similarity(counts, j) for j in job_tokens])
        scores.append(
            [
                evaluate(cv, j["job_description"], j["job_title"], "", "General")["job_match_percent"]
                for j in jobs
            ]
        )
    return dict(
        requirement_match=compare(scores, labels),
        topic_baseline=compare(topical, labels),
        human=human_agreement(labels),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    print(json.dumps(run(parser.parse_args().dataset), sort_keys=True))
