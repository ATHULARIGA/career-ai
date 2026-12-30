"""Guard the boundary between the animated opening and the static homepage sections."""
import re
import shutil
import subprocess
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


def test_scroll_loader_is_only_on_homepage_and_vendor_is_conditional():
    client = TestClient(app, base_url=PUBLIC_BASE_URL)
    page = BeautifulSoup(client.get("/").text, "html.parser")
    loaders = page.select('script[src^="/static/js/home-scroll.js"]')
    assert len(loaders) == 1 and loaders[0].has_attr("defer")
    assert not page.select('script[src*="lenis"], link[href*="lenis"]')
    loader = client.get(loaders[0]["src"])
    assert loader.status_code == 200
    vendor = re.search(r"library.src = '([^']+)'", loader.text).group(1)
    assert vendor.startswith("/static/vendor/lenis-")
    assert client.get(vendor).status_code == 200
    for path in ("/resume", "/interview", "/coding/problems", "/roadmap"):
        response = client.get(path)
        assert response.status_code == 200
        assert "home-scroll.js" not in response.text and "lenis.min.js" not in response.text


def test_lenis_only_smooths_vertical_wheel_input_below_the_opening():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node is required for the scroll behavior check")
    script = """
const assert = require('node:assert/strict');
let top = 500, options, sync, instance, reset = false;
let downloads = 0, active = 0, library;
const listeners = {};
const media = { matches: false, addEventListener: (_, fn) => { sync = fn; } };
global.document = {
    getElementById: id => id === 'career-tools' && {getBoundingClientRect: () => ({ top })},
    createElement: tag => { assert.equal(tag, 'script'); return {}; },
    head: {appendChild(el) { downloads++; library = el; }}
};
global.getComputedStyle = () => ({ scrollMarginTop: '82px' });
global.window = {
    scrollY: 1000,
    addEventListener: (name, fn) => { listeners[name] = fn; },
    removeEventListener: (name, fn) => {
        if (listeners[name] === fn) delete listeners[name];
    },
    matchMedia(query) {
        for (const rule of ['min-width: 901px', 'hover: hover', 'pointer: fine',
                            'prefers-reduced-motion: no-preference']) assert.ok(query.includes(rule));
        return media;
    }
};
require(process.argv[1]);
assert.equal(downloads, 0);
assert.deepEqual(listeners, {});
media.matches = true;
sync();
assert.equal(downloads, 1);
// The viewport can change while the local script is still in flight.
media.matches = false;
sync();
window.Lenis = class {
    constructor(config) { options = config; instance = this; active++; }
    reset() { reset = true; }
    destroy() { active--; }
};
library.onload();
assert.deepEqual(listeners, {});
media.matches = true;
sync();
assert.equal(active, 0);
top = 82.25;
listeners.scroll();
listeners.scroll();
assert.equal(active, 1);
const wheel = {event: {type: 'wheel'}, deltaX: 0, deltaY: 70};
assert.equal(options.virtualScroll(wheel), true);
assert.equal(options.virtualScroll({...wheel, deltaX: 100}), false);
assert.equal(options.virtualScroll({...wheel, event: {type: 'wheel', ctrlKey: true}}), false);
assert.equal(options.virtualScroll({...wheel, event: {type: 'touchmove'}}), false);
assert.equal(options.smoothKeyboard, false);
assert.equal(options.syncTouch, false);
assert.equal(options.virtualScroll({...wheel, deltaY: -100}), false);
top = -50;
assert.equal(options.virtualScroll({...wheel, deltaY: -100}), true);
instance.isScrolling = 'smooth';
instance.targetScroll = 940;
assert.equal(options.virtualScroll({...wheel, deltaY: -100}), false);
assert.ok(reset);
for (const action of ['keydown', 'pointerdown']) {
    reset = false;
    listeners[action]();
    assert.ok(reset);
}
top = 500;
listeners.scroll();
assert.equal(active, 0);
assert.equal(listeners.keydown, undefined);
top = -100;
listeners.resize();
assert.equal(active, 1);
media.matches = false;
sync();
assert.equal(active, 0);
assert.deepEqual(listeners, {});
assert.equal(downloads, 1);
"""
    subprocess.run([node, "-e", script, STATIC / "js/home-scroll.js"], check=True)
