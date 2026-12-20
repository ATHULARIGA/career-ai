from pathlib import Path

import pytest
from bs4 import BeautifulSoup
from fastapi.testclient import TestClient

from main import app


@pytest.mark.parametrize("path", [
    "/", "/resume", "/interview", "/resume/for-freshers", "/interview/for-freshers",
    "/coding/problems", "/roadmap", "/book-call", "/pricing/demo", "/coding/u/demo",
])
def test_public_link_theme_is_loaded_after_base(path):
    page = BeautifulSoup(TestClient(app).get(path).text, "html.parser")
    sheets = [link["href"].split("?")[0] for link in page.select('link[rel="stylesheet"][href]')]
    assert sheets.index("/static/public-links.css") > sheets.index("/static/styles.css")


def test_homepage_card_and_inline_link_affordances():
    page = BeautifulSoup(TestClient(app).get("/").text, "html.parser")
    actions = page.select("a.clean-card[href] .card-action")
    assert len(actions) == 8
    assert all(action.get_text(strip=True).endswith("→") for action in actions)
    assert {a["href"] for a in page.select(".seo-content-hub p a")} == {
        "/resume", "/interview", "/resume/for-freshers", "/interview/for-freshers",
    }
    css = (Path(__file__).resolve().parents[2] / "static/public-links.css").read_text()
    card = css.split("main .clean-card .card-action {")[1].split("}")[0]
    assert "text-decoration: none" in card and "color: var(--link-red)" in card
    assert "text-decoration: underline" in css
    assert "text-decoration-thickness: 2px" in css
    assert ":focus-visible" in css and "outline: 2px solid" in css


def _luminance(hex_color):
    def linear(channel):
        value = channel / 255
        return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4

    r, g, b = map(linear, bytes.fromhex(hex_color))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


@pytest.mark.parametrize("selector, backgrounds", [
    ("main", ("ffffff", "f7f6f3", "eff6ff")),
    (".theme-dark main", ("252423", "2b2a29", "312f38")),
])
def test_link_contrast_aaa(selector, backgrounds):
    import re

    css = (Path(__file__).resolve().parents[2] / "static/public-links.css").read_text()
    block = re.search(r"^" + re.escape(selector) + r"\s*\{([^}]*)\}", css, re.M).group(1)
    for token in ("--link-red", "--link-active"):
        color = re.search(token + r":\s*#([\da-fA-F]{6});", block).group(1)
        for background in backgrounds:
            low, high = sorted((_luminance(color), _luminance(background)))
            assert (high + 0.05) / (low + 0.05) >= 7, (token, color, background)
