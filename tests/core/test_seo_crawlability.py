"""SEO crawlability tests for 404 handling, HEAD support, robots.txt, sitemap.xml, and noindex."""

from starlette.testclient import TestClient

from main import app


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
    for path in ("/resume/demo", "/coding/problems", "/roadmap", "/roadmap/python-developer"):
        assert f"{path}</loc>" in res.text
    assert "/pricing</loc>" not in res.text
    assert "<lastmod>" not in res.text
    assert 'href="/resume/demo"' in client.get("/sitemap").text


def test_campaign_parameters_do_not_change_the_sample_canonical():
    client = TestClient(app)
    res = client.get("/resume/demo?utm_source=linkedin&utm_campaign=resume_readiness")
    assert res.status_code == 200
    from core.config import PUBLIC_BASE_URL
    assert f'<link rel="canonical" href="{PUBLIC_BASE_URL}/resume/demo">' in res.text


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

    roadmap = client.get("/roadmap")
    assert roadmap.status_code == 200
    assert '"@type": "BreadcrumbList"' in roadmap.text

    llms_full = client.get("/llms-full.txt")
    assert llms_full.status_code == 200
    assert "/roadmap/python-developer" in llms_full.text
