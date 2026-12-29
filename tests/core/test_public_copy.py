"""Check the public reading-size rule against the actual anonymous HTML."""
import re
from pathlib import Path

import pytest
from bs4 import BeautifulSoup
from fastapi.testclient import TestClient

from main import app

STATIC = Path(__file__).resolve().parents[2] / "static"


@pytest.mark.parametrize("path, examples", [
    ("/", [".original-text", ".suggestion-text", ".sample-role div", ".hero-subnote"]),
    ("/book-call", [".bc-agenda-desc", ".bc-agenda-title"]),
    ("/coding/problems", [".cp-progress-meta", ".cp-library-problem-desc", ".cp-std-sidebar p"]),
    ("/interview", [".iv-practice strong", ".iv-practice p", ".iv-lock"]),
    ("/resume", [".review-footer p", ".review-guide p", ".review-guide blockquote", ".review-browse"]),
    ("/roadmap", [".rm-heading p", ".rm-card p", ".rm-card dd"]),
])
def test_public_reading_size(path, examples):
    page = BeautifulSoup(TestClient(app).get(path).text, "html.parser")
    assert page.select_one('link[rel="stylesheet"][href^="/static/public-copy.css"]')
    css = re.sub(r"/\*.*?\*/", "", (STATIC / "public-copy.css").read_text(), flags=re.S)
    covered = set()
    for selector, body in re.findall(r"([^{}]+)\{([^{}]+)\}", css):
        if "font-size: max(16px, 1rem)" in body:
            covered.update(id(node) for node in page.select(selector))
    for example in examples:
        nodes = page.select(example)
        assert nodes and all(id(node) in covered for node in nodes), example


def test_file_picker_label_has_no_link_decoration():
    page = BeautifulSoup(TestClient(app).get("/resume").text, "html.parser")
    label = page.select_one('label[for="file"]')
    assert label.select_one('input#file[type="file"]')
    assert label.select_one(".review-browse").get_text(strip=True) == "Browse files"
    css = (STATIC / "resume-review.css").read_text()
    rules = re.findall(r"\.review-browse\s*\{([^}]+)\}", css)
    assert any("text-decoration: none" in rule for rule in rules)
    assert all("underline" not in rule for rule in rules)
