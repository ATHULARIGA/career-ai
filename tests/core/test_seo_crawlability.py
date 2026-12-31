"""SEO crawlability tests for 404 handling, HEAD support, robots.txt, sitemap.xml, and noindex."""

import json
import re
import struct
import xml.etree.ElementTree as ET
from html import unescape
from pathlib import Path
from urllib.robotparser import RobotFileParser

from bs4 import BeautifulSoup
from starlette.testclient import TestClient

from core.config import PUBLIC_BASE_URL
from main import app
from services.coding.coding_platform import DEFAULT_PROBLEMS
from services.coding.practice_guides import HINTS, PRACTICE_PATHS, WALKTHROUGHS
from services.roadmap.roadmap_tracks import get_all_tracks


def _schemas(html):
    return [
        json.loads(block) for block in
        re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S)
    ]


def test_every_sitemap_page_is_public_and_has_consistent_metadata():
    client = TestClient(app, follow_redirects=False)
    sitemap = ET.fromstring(client.get("/sitemap.xml").content)
    directory = client.get("/sitemap").text
    guide_links = {}
    titles, descriptions = set(), set()
    assert 'href="/sitemap"' in client.get("/").text
    for loc in sitemap.findall(".//{*}loc"):
        assert loc.text.startswith(PUBLIC_BASE_URL + "/")
        path = loc.text[len(PUBLIC_BASE_URL):]
        if path != "/sitemap":
            assert f'href="{path}"' in directory, path
        page = client.get(path)
        assert page.status_code == 200, path
        assert "noindex" not in page.headers.get("x-robots-tag", "").lower(), path
        assert f'<link rel="canonical" href="{loc.text}">' in page.text, path
        assert f'<meta property="og:url" content="{loc.text}">' in page.text, path
        schemas = _schemas(page.text)
        entities = [entry for schema in schemas for entry in schema.get("@graph", [])]
        assert any(e.get("@type") == "WebPage" and e["url"] == loc.text for e in entities), path
        html = BeautifulSoup(page.text, "html.parser")
        title = html.title.get_text(strip=True)
        description = html.select_one('meta[name="description"]')["content"].strip()
        assert len(html.select("h1")) == 1, path
        assert title and title not in titles, path
        assert description and description not in descriptions, path
        titles.add(title)
        descriptions.add(description)
        assert html.select_one('meta[property="og:title"]')["content"] == title, path
        assert html.select_one('meta[property="og:description"]')["content"] == description, path
        assert all("noindex" not in tag["content"].lower()
                   for tag in html.select('meta[name="robots"], meta[name="googlebot"]')), path
        articles = [e for e in schemas + entities if e.get("@type") in ("Article", "TechArticle")]
        if articles:
            assert len(articles) == 1, path
            article = articles[0]
            webpage = next(e for e in entities if e["@type"] == "WebPage")
            assert webpage["mainEntity"]["@id"] == article["@id"] == loc.text + "#article", path
            assert article["publisher"]["@id"] == PUBLIC_BASE_URL + "/#organization"
            assert article["mainEntityOfPage"] == loc.text
            profile = PUBLIC_BASE_URL + "/editorial"
            assert article["author"] == {
                "@type": "Organization", "@id": PUBLIC_BASE_URL + "/#organization",
                "name": "ResuMate", "url": profile,
            }, path
            assert f'<link rel="author" href="{profile}">' in page.text, path
            assert '<meta name="author" content="ResuMate">' in page.text, path
            credit = html.select_one('footer .app-footer-copy a[rel="author"]')
            assert credit and credit["href"] == "/editorial" and credit.text == "ResuMate", path
            assert credit.parent.get_text(strip=True, separator=" ") == "© 2026 ResuMate"
            assert 'property="og:type" content="article"' in page.text
        if path.startswith("/coding/problems/"):
            assert "Show a hint" in page.text, path
            assert 'href="/interview"' in page.text, path
            assert "hidden_tests" not in page.text, path
            guide_id = path.rsplit("/", 1)[-1]
            assert not description.endswith(("…", "...")), path
            article = next(schema for schema in schemas if schema.get("@type") == "TechArticle")
            assert article["mainEntityOfPage"] == loc.text, path
            assert article["description"] == description, path
            related = html.select('section[aria-labelledby="related-problems"] li a')
            links = [link["href"] for link in related]
            assert 1 <= len(links) <= 3, path
            assert len(links) == len(set(links)), path
            assert path not in links
            guide_links[path] = set(links)
            if guide_id in WALKTHROUGHS:
                decoded = unescape(page.text)
                for field in ("method", "example", "check", "cost"):
                    assert WALKTHROUGHS[guide_id][field] in decoded, (path, field)

    # Check the links actually rendered for guests, including guides with no featured placement.
    assert set().union(*guide_links.values()) == set(guide_links)
    for path, links in guide_links.items():
        assert any(path in guide_links[peer] for peer in links), path


def test_coding_editor_and_public_guide_share_canonical_breadcrumbs():
    client = TestClient(app)
    path = "/coding/problems/longest-consecutive-sequence"
    for url in (path, "/coding?problem=longest-consecutive-sequence"):
        schemas = _schemas(client.get(url).text)
        crumbs = next(s["itemListElement"] for s in schemas if s.get("@type") == "BreadcrumbList")
        assert [item["item"] for item in crumbs] == [
            PUBLIC_BASE_URL + suffix for suffix in ("/", "/coding/problems", path)
        ]
        page = next(e for s in schemas for e in s.get("@graph", []) if e["@type"] == "WebPage")
        assert page["url"] == PUBLIC_BASE_URL + path
        assert page["@id"] == page["url"] + "#webpage"


def test_practice_content_and_portfolio_projects_link_both_ways():
    assert set(HINTS) == {p["id"] for p in DEFAULT_PROBLEMS}
    assert len(set(HINTS.values())) == len(HINTS)
    assert {"house-robber", "task-scheduler", "longest-palindromic-substring"} <= WALKTHROUGHS.keys()
    client = TestClient(app)
    index = client.get("/roadmap").text
    for track in get_all_tracks():
        path = "/roadmap/" + track["slug"]
        roadmap = client.get(path).text
        assert f'href="{path}#portfolio-project"' in index
        assert 'id="portfolio-project"' in roadmap
        assert track["project"]["checks"]
        for check in track["project"]["checks"]:
            assert check in roadmap
        assert track["project"]["title"] in roadmap
        for key in track["project"]["problems"]:
            problem_path = "/coding/problems/" + key
            assert f'href="{problem_path}"' in roadmap
            guide = client.get(problem_path).text
            assert f'href="{path}"' in guide
            assert f'href="{path}/resume-examples"' in guide
            assert f'href="{path}/interview-questions"' in guide
            assert "Worked example and complexity" in guide


def test_worked_examples_have_a_catalog_link_a_peer_and_an_edge_case():
    client = TestClient(app, follow_redirects=False)
    catalog = client.get("/coding/problems").text
    for topic, keys in PRACTICE_PATHS.items():
        assert topic in catalog
        for key in keys:
            path = "/coding/problems/" + key
            assert f'href="{path}"' in catalog
            page = client.get(path)
            assert page.status_code == 200
            for field in ("method", "example", "check", "cost"):
                assert WALKTHROUGHS[key][field] in page.text, (key, field)
            assert any(f'href="/coding/problems/{peer}"' in page.text for peer in keys if peer != key)


def test_coin_change_editor_points_readers_and_crawlers_to_the_same_guide():
    client = TestClient(app, follow_redirects=False)
    path = "/coding/problems/coin-change-min"
    editor = client.get("/coding?problem=coin-change-min")
    assert editor.status_code == 200
    assert f'<link rel="canonical" href="{PUBLIC_BASE_URL}{path}">' in editor.text
    assert f'href="{path}"' in editor.text
    assert '<meta name="description" content="Solve Coin Change' in editor.text
    assert "/coding?problem=" not in client.get("/sitemap.xml").text


def test_sample_report_explains_the_same_edits_as_the_editor():
    from routers.resume import DEMO_DIFF_CHANGES, DEMO_JOB_DESCRIPTION

    page = TestClient(app).get("/resume/demo").text
    assert DEMO_JOB_DESCRIPTION in page
    assert 'id="sample-evidence"' in page
    for change in DEMO_DIFF_CHANGES:
        assert change["original"] in page
        assert change["tailored"] in page
    assert 'href="/roadmap/devops-engineer#portfolio-project"' in page


def test_public_resume_and_interview_guides_link_to_each_other():
    client = TestClient(app)
    resume = client.get("/resume").text
    interview = client.get("/interview").text
    assert "<h1>Free ATS resume checker</h1>" in resume
    assert "free daily limit" in resume and 'href="/interview"' in resume
    assert "<h1>AI mock interview practice</h1>" in interview
    assert 'id="practice-question"' in interview and 'href="/resume"' in interview
    assert 'href="/coding/problems/reorganize-string"' in interview
    assert 'href="/coding/problems/task-scheduler"' in interview


def test_guests_reach_public_roadmaps_and_interviews_without_session_actions():
    client = TestClient(app, follow_redirects=False)
    library = client.get("/roadmap").text
    assert 'href="/career-map"' in library
    assert 'href="/roadmap/python-developer#portfolio-project"' in client.get("/career-map").text
    for track in get_all_tracks():
        html = client.get("/roadmap/" + track["slug"]).text
        assert 'href="/interview"' in html
        assert 'href="/interview/new' not in html
    for path in ("/llms.txt", "/llms-full.txt"):
        content = client.get(path).text
        assert f"({PUBLIC_BASE_URL}/interview)" in content
        assert "/interview/new" not in content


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
        assert f"User-agent: {bot}" in body
    rules = RobotFileParser()
    rules.parse(body.splitlines())
    assert rules.site_maps() == [PUBLIC_BASE_URL + "/sitemap.xml"]
    sitemap = ET.fromstring(client.get("/sitemap.xml").content)
    paths = [loc.text for loc in sitemap.findall(".//{*}loc")]
    assert PUBLIC_BASE_URL + "/editorial" in paths
    for bot in ("GPTBot", "OAI-SearchBot", "ChatGPT-User", "ClaudeBot", "PerplexityBot",
                "Google-Extended", "Googlebot", "Bingbot", "UnknownCrawler"):
        for url in paths:
            assert rules.can_fetch(bot, url), (bot, url)
        for path in ("/admin", "/admin/users", "/admin-login", "/api/private", "/login",
                     "/signup", "/account", "/forgot-password", "/reset-password",
                     "/coding/submit", "/coding/api/run", "/coding/judge-status/123"):
            assert not rules.can_fetch(bot, PUBLIC_BASE_URL + path), (bot, path)


def test_public_author_profile_describes_the_publisher_and_accepts_corrections():
    client = TestClient(app, follow_redirects=False)
    assert client.head("/editorial").status_code == 200
    page = client.get("/editorial")
    assert page.status_code == 200
    html = BeautifulSoup(page.text, "html.parser")
    assert "ResuMate" in html.select_one("main h1").text
    assert html.select_one('main a[href="/feedback"]')
    entities = _schemas(page.text)[0]["@graph"]
    webpage = next(e for e in entities if e["@type"] == "WebPage")
    assert webpage["about"]["@id"] == PUBLIC_BASE_URL + "/#organization"
    assert not html.select('link[rel="author"], a[rel="author"]')


def test_webp_mime_type_with_missing_system_mapping(monkeypatch):
    import mimetypes

    # Reproduce the minimal production environment on developer machines.
    monkeypatch.setattr(mimetypes, "guess_type", lambda *args, **kwargs: (None, None))
    client = TestClient(app)
    path = "/static/hero-bg.webp"
    image = client.get(path)
    assert image.content[:4] == b"RIFF" and image.content[8:12] == b"WEBP"
    for response in (image, client.head(path)):
        assert response.status_code == 200
        assert response.headers["content-type"] == "image/webp"
        assert "immutable" in response.headers["cache-control"]
    assert client.get("/static/missing.webp").status_code == 404
    config = json.loads((Path(__file__).parents[2] / "vercel.json").read_text())
    assert any(rule["source"] == path and {"key": "Content-Type", "value": "image/webp"} in rule["headers"]
               for rule in config["headers"])


def test_googlebot_can_crawl_coding_guides_and_editor_but_skips_actions():
    client = TestClient(app, follow_redirects=False)
    rules = RobotFileParser()
    rules.parse(client.get("/robots.txt").text.splitlines())
    sitemap = ET.fromstring(client.get("/sitemap.xml").content)
    for loc in sitemap.findall(".//{*}loc"):
        assert rules.can_fetch("Googlebot", loc.text), loc.text

    for path in ("/coding/submit", "/coding/api/submit", "/coding/api/run", "/coding/api/ai-review"):
        assert not rules.can_fetch("Googlebot", PUBLIC_BASE_URL + path), path
        assert client.get(path).status_code == 405

    for path in ("/coding/judge-status/", "/coding/judge-status/example"):
        assert not rules.can_fetch("Googlebot", PUBLIC_BASE_URL + path)

    editor = "/coding?problem=fizzbuzz"
    assert rules.can_fetch("Googlebot", PUBLIC_BASE_URL + editor)
    assert f'<link rel="canonical" href="{PUBLIC_BASE_URL}/coding/problems/fizzbuzz">' in client.get(editor).text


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


def test_branded_share_card_and_organization_logo():
    client = TestClient(app)
    html = client.get("/").text
    card = f"{PUBLIC_BASE_URL}/static/resumate-share.png?v=rise"
    assert f'property="og:image" content="{card}"' in html
    assert f'name="twitter:image" content="{card}"' in html
    assert 'property="og:image:width" content="1200"' in html
    assert 'property="og:image:height" content="630"' in html
    assert f'"logo": "{PUBLIC_BASE_URL}/static/resumate-logo.png?v=rise"' in html
    for name, size in [("share", (1200, 630)), ("logo", (512, 512))]:
        image = client.get(f"/static/resumate-{name}.png?v=rise")
        assert image.status_code == 200
        assert image.headers["content-type"] == "image/png"
        assert struct.unpack(">II", image.content[16:24]) == size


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
    assert '/static/gtag-init.js' in home.text
    assert 'resumateTrackOnce' in client.get('/static/gtag-init.js').text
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


def test_site_logo_and_favicon_use_the_same_vector():
    client = TestClient(app)
    html = BeautifulSoup(client.get("/").text, "html.parser")
    src = "/static/resumate-logo.svg"
    assert html.select_one('link[rel="icon"]')["href"] == src
    assert html.select_one('link[rel="apple-touch-icon"]')["href"] == "/static/resumate-logo.png?v=rise"
    for selector in ("nav .logo", "footer .footer-logo"):
        link = html.select_one(selector)
        assert link["href"] == "/" and link.get_text(strip=True) == "ResuMate"
        mark = link.select_one("img.logo-box")
        assert mark["src"] == src and mark["alt"] == ""
    icon = client.get("/favicon.ico")
    assert icon.status_code == client.head("/favicon.ico").status_code == 200
    assert icon.headers["content-type"].startswith("image/svg+xml")
    assert icon.content == client.get(src).content
    assert ET.fromstring(icon.content).get("viewBox") == "0 0 64 64"


def test_homepage_statement_matches_shared_card():
    html = BeautifulSoup(TestClient(app).get("/").text, "html.parser")
    statement = html.select_one(".hero-subnote").get_text(strip=True)
    assert statement == "Outgrow the page."
    for selector in ('meta[property="og:image:alt"]', 'meta[name="twitter:image:alt"]'):
        assert html.select_one(selector)["content"] == f"ResuMate — {statement}"
