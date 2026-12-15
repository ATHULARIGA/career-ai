"""SEO crawlability tests for 404 handling, HEAD support, robots.txt, sitemap.xml, and noindex."""

import json
import re
import xml.etree.ElementTree as ET

from starlette.testclient import TestClient

from core.config import PUBLIC_BASE_URL
from main import app
from services.coding.coding_platform import DEFAULT_PROBLEMS


def test_unknown_route_returns_real_404():
    client = TestClient(app)
    res = client.get("/nonexistent-seo-check", follow_redirects=False)
    assert res.status_code == 404


def test_head_requests_on_public_pages_return_200():
    client = TestClient(app)
    for path in ("/", "/resume", "/resume/demo", "/coding/problems", "/roadmap"):
        res = client.head(path, follow_redirects=False)
        assert res.status_code == 200, f"HEAD {path} returned {res.status_code}"


def test_robots_txt_allows_ai_crawlers_and_blocks_private_paths():
    client = TestClient(app)
    res = client.get("/robots.txt")
    assert res.status_code == 200
    body = res.text
    for bot in ("GPTBot", "OAI-SearchBot", "ChatGPT-User", "ClaudeBot", "PerplexityBot", "Google-Extended"):
        assert bot in body
    assert "Disallow: /admin-login" in body
    assert "Disallow: /login" in body
    assert "Disallow: /account" in body
    assert "Allow: /admin-login" not in body
    assert "Sitemap: http" in body


def test_sitemap_lists_the_public_acquisition_pages():
    client = TestClient(app)
    res = client.get("/sitemap.xml")
    assert res.status_code == 200
    for path in ("/resume/demo", "/coding/problems", "/roadmap", "/roadmap/python-developer", "/interview", "/feedback"):
        assert f"{path}</loc>" in res.text
    assert "/pricing</loc>" not in res.text
    assert "/interview/new</loc>" not in res.text
    assert "<lastmod>" not in res.text
    assert 'href="/resume/demo"' in client.get("/sitemap").text


def test_campaign_parameters_do_not_change_the_sample_canonical():
    client = TestClient(app)
    res = client.get("/resume/demo?utm_source=linkedin&utm_campaign=resume_readiness")
    assert res.status_code == 200
    assert f'<link rel="canonical" href="{PUBLIC_BASE_URL}/resume/demo">' in res.text
    assert f'<meta property="og:url" content="{PUBLIC_BASE_URL}/resume/demo">' in res.text
    assert "<h1>Sample ATS Resume Report</h1>" in res.text
    assert "ATS resume checklist" in res.text
    assert 'id="interviewProgressChart"' not in res.text


def test_public_metadata_normalizes_trailing_slashes_and_links_sitemap():
    client = TestClient(app)
    res = client.get("/roadmap/python-developer/")
    assert res.status_code == 200
    assert f'<link rel="canonical" href="{PUBLIC_BASE_URL}/roadmap/python-developer">' in res.text
    assert f'<link rel="sitemap" type="application/xml" href="{PUBLIC_BASE_URL}/sitemap.xml">' in res.text
    assert 'property="og:image:alt"' in res.text
    assert 'name="twitter:image:alt"' in res.text


def test_curated_problem_urls_are_in_sitemap_and_guest_accessible():
    client = TestClient(app)
    sitemap = ET.fromstring(client.get("/sitemap.xml").text)
    sitemap_urls = {url.text for url in sitemap.findall(".//{*}loc")}
    problem_urls = {url for url in sitemap_urls if url.startswith(f"{PUBLIC_BASE_URL}/coding/problems/")}
    assert problem_urls == {f"{PUBLIC_BASE_URL}/coding/problems/{p['id']}" for p in DEFAULT_PROBLEMS}

    path = "/coding/problems/two-sum-indices"
    catalog = client.get("/coding/problems").text
    assert f'href="{path}">Two Sum Indices</a>' in catalog
    page = client.get(f"{path}?utm_source=linkedin")
    assert page.status_code == 200
    assert "x-robots-tag" not in page.headers
    assert "<h1>Two Sum Indices</h1>" in page.text
    assert "<pre>2 7 11 15\n9</pre>" in page.text
    assert 'href="/coding?problem=two-sum-indices"' in page.text
    assert f'<meta property="og:url" content="{PUBLIC_BASE_URL}{path}">' in page.text
    assert client.head(path).status_code == 200

    editor = client.get("/coding?problem=two-sum-indices")
    assert editor.status_code == 200
    assert f'<link rel="canonical" href="{PUBLIC_BASE_URL}{path}">' in editor.text


def test_unknown_details_return_404_and_roadmap_schema_is_valid():
    client = TestClient(app)
    for path in ("/coding/problems/custom-123", "/roadmap/missing-track"):
        assert client.get(path, follow_redirects=False).status_code == 404

    path = "/roadmap/python-developer"
    assert client.head(path).status_code == 200
    page = client.get(path)
    for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', page.text, re.S):
        data = json.loads(block)
        for entity in data.get("@graph", []):
            if entity["@type"] == "TechArticle":
                assert entity["mainEntityOfPage"] == f"{PUBLIC_BASE_URL}{path}"
                return
    raise AssertionError("Missing roadmap TechArticle structured data")


def test_coding_problem_has_tech_article_schema():
    client = TestClient(app)
    page = client.get("/coding/problems/two-sum-indices")
    blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', page.text, re.S)
    assert any(json.loads(block).get("@type") == "TechArticle" for block in blocks)


def test_auth_pages_have_noindex_header():
    client = TestClient(app)
    for path in ("/login", "/signup", "/admin-login"):
        res = client.get(path, follow_redirects=False)
        assert "noindex" in res.headers.get("x-robots-tag", "").lower()


def test_schema_and_llms_full_txt():
    client = TestClient(app)
    home = client.get("/")
    assert home.status_code == 200
    assert '"@type": "FAQPage"' in home.text
    assert '"@type": "WebSite"' in home.text
    assert 'name="application-name" content="ResuMate"' in home.text
    assert '"@type": "WebPage"' in home.text
    assert '"@type": "SearchAction"' not in home.text
    assert 'property="og:image:type" content="image/png"' in home.text
    assert 'resumateTrackOnce' in home.text
    assert 'href="/resume/demo"' in home.text
    assert 'href="/roadmap/python-developer"' in home.text
    assert 'href="/coding/problems/two-sum-indices"' in home.text

    roadmap = client.get("/roadmap")
    assert roadmap.status_code == 200
    assert 'href="/roadmap/react-frontend-engineer"' in roadmap.text
    assert 'href="/coding/problems"' in roadmap.text
    assert '"@type": "BreadcrumbList"' in roadmap.text

    llms_full = client.get("/llms-full.txt")
    assert llms_full.status_code == 200
    assert "/roadmap/python-developer" in llms_full.text
