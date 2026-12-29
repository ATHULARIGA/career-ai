"""Search-intent coverage across the public catalog, editor and career guides."""
from xml.etree import ElementTree

import pytest
from bs4 import BeautifulSoup
from fastapi.testclient import TestClient

from core.config import PUBLIC_BASE_URL
from main import app
from services.coding.coding_platform import DEFAULT_PROBLEMS

ADD = "minimum-add-to-make-parentheses-valid"
REMOVE = "minimum-remove-to-make-valid-parentheses"
BASE = "/coding/problems/"


def page(client, path):
    response = client.get(path)
    assert response.status_code == 200
    return BeautifulSoup(response.text, "html.parser")


def test_parentheses_variants_are_linked_and_playable():
    client = TestClient(app, follow_redirects=False)
    urls = [e.text for e in ElementTree.fromstring(client.get("/sitemap.xml").content).findall(".//{*}loc")]
    catalog = page(client, "/coding/problems")
    original = page(client, BASE + "valid-parentheses")
    for key in (ADD, REMOVE):
        path = BASE + key
        assert urls.count(PUBLIC_BASE_URL + path) == 1
        assert original.find("a", href=path) and catalog.find("a", href=path)
        guide = page(client, path)
        assert guide.find("a", href=BASE + "valid-parentheses")
        assert guide.find("a", href=BASE + (REMOVE if key == ADD else ADD))
        editor = page(client, guide.select_one("a.practice-btn.primary")["href"])
        problem, = (item for item in DEFAULT_PROBLEMS if item["id"] == key)
        assert editor.h1.text == guide.h1.text == problem["title"]
        assert len(guide.select(".guide-example")) == 2
        assert guide.select_one("#approach") and "Time and space complexity" in guide.text
        assert "noindex" not in str(guide.select('meta[name="robots"]'))


def test_parentheses_expected_outputs_and_minimum_edits():
    for problem in DEFAULT_PROBLEMS:
        if problem["id"] not in (ADD, REMOVE):
            continue
        for case in problem["sample_tests"] + problem["hidden_tests"]:
            text = case["input"]
            unmatched = set()
            stack = []
            for i, char in enumerate(text):
                if char == "(":
                    stack.append(i)
                elif char == ")":
                    if stack:
                        stack.pop()
                    else:
                        unmatched.add(i)
            unmatched.update(stack)
            result = "".join(c for i, c in enumerate(text) if i not in unmatched)
            assert case["expected"] == (str(len(unmatched)) if problem["id"] == ADD else result)


@pytest.mark.parametrize("path,phrases", [
    (BASE + "course-schedule", ["Course Schedule I", "Course Schedule II", "cycle"]),
    (BASE + "partition-equal-subset-sum", ["half the total", "remaining numbers"]),
    (BASE + "subarray-sum-equals-k", ["earliest index", "two matches", "length 3"]),
    (BASE + "distinct-subsequences", ["Different index choices"]),
    ("/resume", ["free daily limit", "Paste the job description"]),
    ("/interview/for-freshers", ["three rounds", "online for free"]),
    ("/roadmap/data-engineer/resume-examples", ["ETL project", "double counting"]),
    ("/roadmap/python-developer/resume-examples", ["first Python role", "FastAPI"]),
    ("/roadmap/react-frontend-engineer/interview-questions", ["keyboard focus", "late responses"]),
])
def test_search_answers_are_visible_in_the_page_body(path, phrases):
    html = page(TestClient(app, follow_redirects=False), path)
    assert len(html.select("h1")) == 1
    assert all(phrase in html.body.get_text() for phrase in phrases)
    if path.endswith("course-schedule"):
        assert html.find("a", href=BASE + "course-schedule-ii")


@pytest.mark.parametrize("path,terms", [
    ("/resume", ("job description", "sample report")),
    ("/interview/for-freshers", ("college project", "data analyst")),
    ("/roadmap/devops-engineer", ("Kubernetes", "rollback")),
    (BASE + "asteroid-collision", ("-12", "stack")),
    (BASE + "reverse-linked-list", ("O(1)", "next")),
    (BASE + "house-robber", ("O(1)", "two")),
    (BASE + "search-2d-matrix", ("11", "binary search")),
])
def test_search_preview_promises_are_supported_by_visible_content(path, terms):
    html = page(TestClient(app, follow_redirects=False), path)
    description = html.select_one('meta[name="description"]')["content"]
    preview = f"{html.title.text} {description}".casefold()
    body = html.body.get_text(" ", strip=True).casefold().replace("−", "-")
    for term in terms:
        assert term.casefold() in preview
        assert term.casefold() in body
    assert html.select_one('link[rel="canonical"]')["href"] == PUBLIC_BASE_URL + path
    assert html.select_one('meta[property="og:description"]')["content"] == description
