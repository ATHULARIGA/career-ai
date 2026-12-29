"""Regression checks for public learning content and the guest interview path."""

import json
import sqlite3
from urllib.parse import urlsplit
from xml.etree import ElementTree

from bs4 import BeautifulSoup
from fastapi.testclient import TestClient
from starlette.requests import Request

from core import helpers
from core.config import PUBLIC_BASE_URL
from main import app
from services.coding.coding_platform import DEFAULT_PROBLEMS
from services.coding.practice_guides import SEARCH_SNIPPETS, SEARCH_TITLES, WALKTHROUGHS
from services.interview import cheatsheet_generator
from services.roadmap.roadmap_tracks import get_all_tracks
from services.roadmap.role_guides import ROLE_GUIDES


def test_every_public_problem_has_a_distinct_explanation():
    assert WALKTHROUGHS.keys() == {problem["id"] for problem in DEFAULT_PROBLEMS}
    for field in ("method", "example", "check", "cost"):
        values = [entry[field].strip() for entry in WALKTHROUGHS.values()]
        assert all(values)
        assert len(set(values)) == len(values), field


def test_search_titles_leave_problem_headings_and_sharing_consistent():
    client = TestClient(app)
    names = {p["id"]: p["title"] for p in DEFAULT_PROBLEMS}
    for key, title in SEARCH_TITLES.items():
        page = BeautifulSoup(client.get("/coding/problems/" + key).text, "html.parser")
        assert page.title.get_text(strip=True) == title + " | ResuMate"
        assert page.select_one('meta[property="og:title"]')["content"] == page.title.text
        assert page.h1.get_text(strip=True) == names[key]


def test_search_snippets_match_canonical_guides_and_editor_variants():
    client = TestClient(app, follow_redirects=False)
    for key, (title, description) in SEARCH_SNIPPETS.items():
        canonical = "/coding/problems/" + key
        for path in (canonical, f"/coding?problem={key}&language=python"):
            response = client.get(path)
            assert response.status_code == 200, path
            head = BeautifulSoup(response.text, "html.parser").head
            assert head.select_one('link[rel="canonical"]')["href"] == PUBLIC_BASE_URL + canonical
            assert head.title.text == title + " | ResuMate"
            assert head.select_one('meta[name="description"]')["content"] == description
            assert head.select_one('meta[property="og:description"]')["content"] == description
            assert head.select_one('meta[name="twitter:title"]')["content"] == head.title.text


def test_public_landing_snippets_are_distinct_and_match_sharing_metadata():
    client = TestClient(app, follow_redirects=False)
    titles, descriptions = set(), set()
    paths = ["/", "/resume", "/resume/demo", "/interview", "/terms", "/privacy",
             "/coding", "/coding/problems", "/book-call"]
    paths.extend("/roadmap/" + track["slug"] for track in get_all_tracks())
    for path in paths:
        response = client.get(path)
        assert response.status_code == 200, path
        head = BeautifulSoup(response.text, "html.parser").head
        title = head.title.text
        description = head.select_one('meta[name="description"]')["content"]
        assert title and title not in titles, path
        assert description and description not in descriptions, path
        assert head.select_one('meta[property="og:title"]')["content"] == title, path
        assert head.select_one('meta[property="og:description"]')["content"] == description, path
        titles.add(title)
        descriptions.add(description)


def test_all_role_guides_have_real_examples_links_and_matching_schema():
    client = TestClient(app, follow_redirects=False)
    paths = [
        urlsplit(loc.text).path
        for loc in ElementTree.fromstring(client.get("/sitemap.xml").content).findall(".//{*}loc")
    ]
    assert len(paths) == len(set(paths))
    assert ROLE_GUIDES.keys() == {t["slug"] for t in get_all_tracks()}
    seen_titles, seen_descriptions = set(), set()
    seen_projects = set()
    reference = client.get("/llms-full.txt").text
    for slug, guide in ROLE_GUIDES.items():
        parent = "/roadmap/" + slug
        roadmap = client.get(parent).text
        resume, interview = parent + "/resume-examples", parent + "/interview-questions"
        for path, sibling, items in ((resume, interview, "examples"), (interview, resume, "questions")):
            assert path in paths
            assert f'href="{path}"' in roadmap
            assert PUBLIC_BASE_URL + path in reference
            assert client.head(path).status_code == 200
            response = client.get(path + "?utm_source=verification")
            assert response.status_code == 200
            page = BeautifulSoup(response.text, "html.parser")
            assert len(page.select("h1")) == 1
            is_resume = path == resume
            heading = guide["role"] + (" Resume Examples" if is_resume else " Interview Questions")
            assert page.h1.get_text(strip=True) == heading
            intro = guide["focus" if is_resume else "interview"]
            assert page.select_one(".rm-heading p").get_text(strip=True) == intro
            if is_resume:
                title = guide.get("resume_title", heading)
                description = guide["resume"]
            else:
                title = guide.get("interview_title", heading + " and Answers")
                description = guide.get("interview_description", intro)
            assert page.title.text == title + " | ResuMate"
            assert page.select_one('meta[name="description"]')["content"] == description
            for attribute, prefix in (("property", "og"), ("name", "twitter")):
                assert page.select_one(f'meta[{attribute}="{prefix}:title"]')["content"] == page.title.text
                assert page.select_one(f'meta[{attribute}="{prefix}:description"]')["content"] == description
            assert page.select_one('link[rel="canonical"]')["href"] == PUBLIC_BASE_URL + path
            assert page.select_one(f'article a[href="{sibling}"]')
            assert page.select_one(f'article a[href="{parent}#portfolio-project"]')
            project = page.select_one("article .rm-project").get_text(" ", strip=True)
            parts = guide["entry" if items == "examples" else "drill"]
            assert all(part in project for part in parts)
            assert parts[-1] not in seen_projects
            seen_projects.add(parts[-1])
            assert len(guide[items]) >= (2 if items == "examples" else 3)
            cards = page.select("article .rm-phase-card")
            assert len(cards) == len(guide[items])
            for card, parts in zip(cards, guide[items]):
                assert len(parts) == 3
                assert all(part and part in card.get_text() for part in parts)
            schemas = [json.loads(s.string) for s in page.select('script[type="application/ld+json"]')]
            article = next(s for s in schemas if s.get("@type") == "TechArticle")
            assert article["headline"] == page.h1.get_text(strip=True)
            assert article["description"] == page.select_one('meta[name="description"]')["content"]
            assert article["mainEntityOfPage"] == PUBLIC_BASE_URL + path
            assert article["isPartOf"] == PUBLIC_BASE_URL + parent
            crumbs = next(s["itemListElement"] for s in schemas if s.get("@type") == "BreadcrumbList")
            assert [c["item"] for c in crumbs] == [
                PUBLIC_BASE_URL + suffix for suffix in ("/", "/roadmap", parent, path)
            ]
            assert page.title.text not in seen_titles
            assert article["description"] not in seen_descriptions
            seen_titles.add(page.title.text)
            seen_descriptions.add(article["description"])


def test_data_analyst_example_calculates_weighted_rates():
    page = BeautifulSoup(TestClient(app).get("/roadmap/data-analyst").text, "html.parser")
    query = page.select_one("#portfolio-project pre code").get_text()
    connection = sqlite3.connect(":memory:")
    try:
        assert connection.execute(query).fetchall() == [(1, 100, 18.0), (2, 100, 12.0)]
    finally:
        connection.close()
    schemas = [json.loads(s.string) for s in page.select('script[type="application/ld+json"]')]
    article = next(e for s in schemas for e in s.get("@graph", []) if e["@type"] == "TechArticle")
    assert article["publisher"]["logo"]["url"] == PUBLIC_BASE_URL + "/static/resumate-logo.png?v=rise"


def test_unknown_role_and_section_do_not_create_duplicate_pages():
    client = TestClient(app, follow_redirects=False)
    for url in (
        "/roadmap/not-a-role/resume-examples",
        "/roadmap/python-developer/other",
        "/roadmap/DATA-ANALYST/interview-questions",
    ):
        assert client.get(url).status_code == 404


def test_guest_interview_skips_resume_lookups_and_keeps_progress_private(monkeypatch):
    def unexpected(*args, **kwargs):
        raise AssertionError("Guest page should not read, seed or parse a saved resume")

    monkeypatch.setattr(helpers, "get_selectable_resumes_for_user", unexpected)
    monkeypatch.setattr(helpers, "resolve_resume_context", unexpected)
    monkeypatch.setattr(cheatsheet_generator, "extract_technologies_from_resume", unexpected)
    first = Request({"type": "http", "session": {"revised_fastapi": [2]}})
    payload = helpers.interview_context_payload(first)
    assert payload["active_technology"] == "FastAPI"
    assert payload["initial_cheatsheet"]["revised_indices"] == [2]
    assert "Sample Candidate" in payload["selectable_resumes"][0]["title"]
    assert payload["default_setup"]["role"] == ""
    payload["resume_technologies"].clear()
    second = helpers.interview_context_payload(Request({"type": "http", "session": {}}))
    assert second["initial_cheatsheet"]["revised_indices"] == []
    assert "FastAPI" in second["resume_technologies"]
    assert "selected_resume_id" not in first.session


def test_uploaded_session_keeps_its_resume_selection():
    session = {
        "interview_uploaded_resume": {
            "id": "uploaded_demo",
            "title": "Custom CV",
            "text": "SQL analyst",
            "target_role": "Data Analyst",
        }
    }
    payload = helpers.interview_context_payload(Request({"type": "http", "session": session}))
    assert payload["selected_resume_id"] == "uploaded_demo"
    assert payload["target_role"] == "Data Analyst"
    assert payload["has_resume"]
    assert payload["active_technology"] == "FastAPI"
