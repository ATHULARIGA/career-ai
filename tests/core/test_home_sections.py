"""Guard the boundary between the animated opening and the static homepage sections."""
import re
from pathlib import Path

import pytest
from bs4 import BeautifulSoup
from fastapi import Request
from fastapi.testclient import TestClient

from core.config import PUBLIC_BASE_URL, templates
from main import app

STATIC = Path(__file__).resolve().parents[2] / "static"


def test_homepage_keeps_fold_above_tools_and_questions_before_cta():
    page = BeautifulSoup(TestClient(app).get("/").text, "html.parser")
    assert page.select_one(".hero-clean #resumeScrollStage")
    assert len(page.select(".skill-pills-wrap > .skill-pill")) == 5
    sections = page.select_one(".skill-pills-wrap + .home-sections")
    assert not sections.select(".reveal-on-scroll, [data-motion-section]")
    script = (STATIC / "js/home-motion.js").read_text()
    # Scroll effects must never reposition the sign-up link over a question.
    selectors = re.findall(r"""querySelectorAll\(['"]([^'"]+)['"]\)""", script)
    assert ".skill-pills-wrap" in selectors
    for selector in selectors:
        assert not sections.select(selector), selector
    assert len(sections.select(".tool-grid > a[href]")) == 5
    assert len(sections.select("ol.prep-steps > li")) == 3
    assert len(sections.select("details.faq-item > summary")) == 7
    assert sections.select_one("section:has(.faq-list) + .home-invitation a")
    for section in sections.select("section[aria-labelledby]"):
        assert section.find("h2", id=section["aria-labelledby"])


def test_homepage_public_guides_are_crawlable_without_scripts():
    page = BeautifulSoup(TestClient(app).get("/").text, "html.parser")
    assert page.select_one('link[rel="canonical"]')["href"] == PUBLIC_BASE_URL + "/"
    assert [h.get_text(" ", strip=True) for h in page.select("h1")] == [
        "Land your next role with AI precision."
    ]
    assert {a["href"] for a in page.select(".seo-content-hub a[href]")} == {
        "/resume", "/interview", "/resume/for-freshers", "/interview/for-freshers",
        "/resume/demo", "/coding/problems/two-sum-indices", "/roadmap/python-developer",
    }


@pytest.mark.parametrize("session,expected", [
    ({}, ("/resume/demo", "/interview#cheatsheet", "/signup")),
    ({"admin": True}, ("/resume/demo", "/interview#cheatsheet", "/resume/demo")),
    ({"user_id": 42, "user_email": "candidate@example.com"}, ("/resume", "/interview/new", "/resume")),
])
def test_homepage_offers_an_appropriate_next_step(session, expected):
    request = Request({
        "type": "http", "method": "GET", "scheme": "http", "path": "/",
        "headers": [], "query_string": b"", "session": session,
    })
    html = templates.get_template("index.html").render(request=request, auth_notice=False)
    page = BeautifulSoup(html, "html.parser")
    resume, interview = page.select(".tool-grid > a")[:2]
    action = page.select_one(".home-invitation a")
    assert (resume["href"], interview["href"], action["href"]) == expected
    assert ("Create your account" in action.text) == (not session)
