"""Keep the landing page useful before scripts load and consistent with its sample."""
from bs4 import BeautifulSoup
from fastapi.testclient import TestClient

from core.config import PUBLIC_BASE_URL
from main import app


def test_landing_search_content_and_destinations():
    client = TestClient(app, follow_redirects=False)
    response = client.get("/?utm_source=example")
    assert response.status_code == 200
    page = BeautifulSoup(response.text, "html.parser")
    assert page.title.get_text() == "ResuMate | Free Resume Review & AI Mock Interviews"
    assert page.select_one('link[rel="canonical"]')["href"] == PUBLIC_BASE_URL + "/"
    assert [h.get_text(" ", strip=True) for h in page.select("h1")] == [
        "Land your next role with AI precision."
    ]
    assert page.select_one(".intro-actions a")["href"] == "/resume/demo"
    assert page.select_one(".home-close a")["href"] == "/signup"
    assert {a["href"] for a in page.select("main a[href]")} >= {
        "/resume", "/resume/demo", "/resume/for-freshers", "/interview",
        "/interview#cheatsheet", "/interview/for-freshers", "/coding/problems",
        "/coding/problems/two-sum-indices", "/roadmap", "/roadmap/python-developer",
        "/book-call", "/signup",
    }
    assert not page.select('main .reveal-on-scroll, script[src*="home-motion.js"]')
    assert page.select_one("#mobileMenuToggle")["aria-controls"] == page.select_one(".nav-links")["id"]
    css = page.select_one('link[href*="/landing.css"]')["href"]
    assert client.get(css).status_code == 200
    assert css not in client.get("/resume").text


def test_landing_compares_real_sample_data_without_javascript():
    client = TestClient(app)
    sample = BeautifulSoup(client.get("/").text, "html.parser").select_one("#resumeScrollStage")
    report = BeautifulSoup(client.get("/resume/demo").text, "html.parser")
    assert sample.select_one(".sample-role strong").text == report.select_one(".review-overall p").text
    metrics = {
        row.dt.text: row.strong.text for row in report.select(".review-metrics > div")
    }
    ats = float(metrics["ATS readability"].split("/")[0])
    assert sample.select_one(".sample-ring strong").text == f"{ats * 10:.0f}%"
    for row in sample.select(".sample-role div"):
        assert row.get_text(strip=True) == row.span.text + metrics[row.span.text]
    choices = sample.select('input[type="radio"][name="bullet"]')
    assert [choice.has_attr("checked") for choice in choices] == [False, True]
    for choice in choices:
        assert sample.find("label", attrs={"for": choice["id"]})
    bullets = [p.get_text(strip=False).strip() for p in sample.select(".edit-text p")]
    assert len(set(bullets)) == 2
    assert all(bullet in report.get_text() for bullet in bullets)
