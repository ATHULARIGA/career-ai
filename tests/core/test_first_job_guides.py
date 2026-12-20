"""Check the public paths from search results to first-job practice."""

import json
from xml.etree import ElementTree

import pytest
from bs4 import BeautifulSoup
from fastapi.testclient import TestClient

from core.config import PUBLIC_BASE_URL
from main import app
from services.roadmap.role_guides import ROLE_GUIDES


@pytest.mark.parametrize("tool,section,other", [
    ("/resume", "resume-examples", "/interview"),
    ("/interview", "interview-questions", "/resume"),
])
def test_first_job_guide_discovery_and_content(tool, section, other):
    client = TestClient(app, follow_redirects=False)
    path = tool + "/for-freshers"
    url = PUBLIC_BASE_URL + path
    sitemap = ElementTree.fromstring(client.get("/sitemap.xml").content)
    assert [loc.text for loc in sitemap.findall(".//{*}loc")].count(url) == 1
    assert url in client.get("/llms-full.txt").text
    for source in ["/", tool, "/sitemap"] + [f"/roadmap/{slug}/{section}" for slug in ROLE_GUIDES]:
        assert f'href="{path}"' in client.get(source).text, source
    assert client.head(path).status_code == 200
    response = client.get(path + "?utm_source=example")
    assert response.status_code == 200
    assert "noindex" not in response.headers.get("x-robots-tag", "").lower()
    page = BeautifulSoup(response.text, "html.parser")
    assert page.select_one('link[rel="canonical"]')["href"] == url
    assert len(page.select("h1")) == 1
    assert page.select_one(f'article a[href="{tool}"].primary')
    assert page.select_one(f'article a[href="{other}/for-freshers"]')
    for link in page.select('article a[href]'):
        assert client.get(link["href"]).status_code == 200
    schemas = [json.loads(block.string) for block in page.select('script[type="application/ld+json"]')]
    article = next(s for s in schemas if s.get("@type") == "Article")
    assert article["headline"] == page.h1.get_text(strip=True)
    assert article["description"] == page.select_one('meta[name="description"]')["content"]
    assert article["mainEntityOfPage"] == url
    crumbs = next(s["itemListElement"] for s in schemas if s.get("@type") == "BreadcrumbList")
    assert [c["item"] for c in crumbs] == [PUBLIC_BASE_URL + "/", PUBLIC_BASE_URL + tool, url]
    if tool == "/interview":
        assert len(page.select("article .rm-phase-card")) == 5
        assert page.article.get_text().count("Follow-up") == 5
    else:
        assert page.article.get_text().count("Before") == 2
        assert page.article.get_text().count("After") == 2


def test_home_faq_matches_visible_answers():
    page = BeautifulSoup(TestClient(app).get("/").text, "html.parser")
    schemas = [json.loads(block.string) for block in page.select('script[type="application/ld+json"]')]
    faq = next(s for s in schemas if s.get("@type") == "FAQPage")
    assert [(q["name"], q["acceptedAnswer"]["text"]) for q in faq["mainEntity"]] == [
        (item.summary.get_text(strip=True), item.select_one(".faq-answer").get_text(strip=True))
        for item in page.select(".faq-item")
    ]
