"""Public discovery, content and metadata checks for application guides."""

import json
from urllib.parse import urldefrag
from xml.etree import ElementTree

import pytest
from bs4 import BeautifulSoup
from fastapi.testclient import TestClient

from core import middleware
from core.config import PUBLIC_BASE_URL
from main import app


GUIDES = {
    "/resume/sql-project": ("dataset", "1031", "Excel pivot table", "114 paid orders"),
    "/resume/project-description-examples": ("worksheet", "42", "70%", "84 seconds"),
    "/resume/summary-for-freshers": ("rewrite", "Technical support", "database constraint"),
    "/interview/how-to-explain-a-project": ("one-minute", "B4", "10:30", "70%"),
    "/interview/hr-interview-questions-for-freshers": ("weakness", "salary expectations", "Follow-up"),
    "/resume/ats-resume-format": ("reading-order", "Expected text", "PDF"),
    "/resume/tailor-resume-to-job-description": ("worksheet", "48", "Airflow"),
    "/interview/tell-me-about-yourself": ("career-change", "React", "Follow-up"),
    "/interview/star-method": ("mistake", "6 signups", "Action"),
}


@pytest.mark.parametrize("path", GUIDES)
def test_guide_is_public_linked_and_matches_article(path):
    client = TestClient(app, follow_redirects=False)
    parent = path.rsplit("/", 1)[0]
    url = PUBLIC_BASE_URL + path
    sitemap = ElementTree.fromstring(client.get("/sitemap.xml").content)
    assert [x.text for x in sitemap.findall(".//{*}loc")].count(url) == 1
    assert url in client.get("/llms-full.txt").text
    for source in ("/sitemap", parent + "/for-freshers"):
        assert f'href="{path}"' in client.get(source).text
    assert client.head(path).status_code == 200
    response = client.get(path + "?utm_source=campus")
    assert response.status_code == 200
    page = BeautifulSoup(response.text, "html.parser")
    assert len(page.select("h1")) == 1
    assert page.select_one('link[rel="canonical"]')["href"] == url
    assert page.select_one('meta[property="og:type"]')["content"] == "article"
    assert page.select_one('meta[property="og:url"]')["content"] == url
    assert page.select_one(f'article a.primary[href="{parent}"]')
    anchor, *examples = GUIDES[path]
    assert page.article.find(id=anchor)
    assert all(example in page.article.get_text() for example in examples)
    schemas = [json.loads(s.string) for s in page.select('script[type="application/ld+json"]')]
    article = next(s for s in schemas if s.get("@type") == "Article")
    assert article["mainEntityOfPage"] == url
    assert article["headline"] == page.h1.get_text(strip=True)
    assert article["description"] == page.select_one('meta[name="description"]')["content"]
    for attr, prefix in (("property", "og"), ("name", "twitter")):
        assert page.select_one(f'meta[{attr}="{prefix}:title"]')["content"] == page.title.text
        assert page.select_one(f'meta[{attr}="{prefix}:description"]')["content"] == article["description"]
    crumbs = next(s["itemListElement"] for s in schemas if s.get("@type") == "BreadcrumbList")
    assert [x["item"] for x in crumbs] == [PUBLIC_BASE_URL + "/", PUBLIC_BASE_URL + parent, url]
    for link in page.select("article a[href]"):
        dest, fragment = urldefrag(link["href"])
        target = client.get(dest)
        assert target.status_code == 200, dest
        if fragment:
            assert BeautifulSoup(target.text, "html.parser").find(id=fragment), link


def test_rate_limit_includes_retry_delay_without_caching(monkeypatch):
    monkeypatch.setattr(middleware, "_is_rate_limited_ip", lambda ip, now: True)
    response = TestClient(app).get("/resume")
    assert response.status_code == 429
    assert response.headers["retry-after"] == "60"
    assert response.headers["cache-control"] == "no-store"


def test_critical_resources_and_tracking_order():
    client = TestClient(app)
    for path in ("/", "/resume", "/interview", "/roadmap", "/coding/problems", "/?auth=signup"):
        head = BeautifulSoup(client.get(path).text, "html.parser").head
        init = head.select_one('script[src^="/static/gtag-init.js"]')
        assert init.has_attr("defer") == ("auth=" not in path)
        preload = head.select_one('link[rel=preload][as=style]')
        assert head.find("link", rel="stylesheet", href=preload["href"])
