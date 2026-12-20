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
