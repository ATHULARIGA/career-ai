"""Exercise public examples and the downloadable project worksheet."""

import json
from io import BytesIO

import pytest
from bs4 import BeautifulSoup
from fastapi.testclient import TestClient
from pypdf import PdfReader

from core.config import PUBLIC_BASE_URL
from main import app
from services.coding.coding_platform import DEFAULT_PROBLEMS
from services.coding.python_solutions import PYTHON_SOLUTIONS
from services.coding.sandbox import validate_python_sandbox


PROBLEMS = {problem["id"]: problem for problem in DEFAULT_PROBLEMS}
WORKSHEET = "/static/resumate-project-worksheet.pdf"
PROJECT_GUIDES = ["/resume/project-description-examples", "/interview/how-to-explain-a-project"]


@pytest.mark.parametrize("slug", sorted(PYTHON_SOLUTIONS))
def test_python_examples_match_the_problem_and_stay_in_the_closed_walkthrough(slug):
    problem = PROBLEMS[slug]
    path = "/coding/problems/" + slug
    page = BeautifulSoup(TestClient(app).get(path).text, "html.parser")
    code = page.select_one('section[aria-labelledby=approach] details:not([open]) #python-solution ~ pre code.language-python')
    assert code and code.get_text() == PYTHON_SOLUTIONS[slug]
    assert len(page.select("section[aria-labelledby=approach] details")) == 2
    assert page.select_one("section[aria-labelledby=approach] details[open]") is None
    schemas = [json.loads(s.string) for s in page.select('script[type="application/ld+json"]')]
    article = next(s for s in schemas if s.get("@type") == "TechArticle")
    assert article["hasPart"]["url"] == PUBLIC_BASE_URL + path + "#python-solution"
    assert article["hasPart"]["programmingLanguage"] == "Python"

    # Only execute the version-controlled Python example, never fetched HTML.
    source = PYTHON_SOLUTIONS[slug]
    assert validate_python_sandbox(source) is None
    namespace = {}
    exec(compile(source, slug, "exec"), namespace)
    for case in problem["examples"] + problem["sample_tests"] + problem["hidden_tests"]:
        result = namespace["solve"](case["input"].replace("\\n", "\n"))
        assert result == case.get("output", case.get("expected")), slug


@pytest.mark.parametrize("slug,example,expected", [
    ("two-sum-indices", "3 3\n6", "0 1"),
    ("valid-parentheses", "([])", "true"),
    ("valid-parentheses", "([)]", "false"),
    ("subarray-sum-equals-k", "3 -1\n2", "1"),
    ("course-schedule-ii", "4\n1 0\n3 2", "0 1 2 3"),
])
def test_walkthrough_edge_cases(slug, example, expected):
    namespace = {}
    exec(compile(PYTHON_SOLUTIONS[slug], slug, "exec"), namespace)
    assert namespace["solve"](example) == expected


def test_no_solution_claim_without_a_visible_example():
    page = BeautifulSoup(TestClient(app).get("/coding/problems/fizzbuzz").text, "html.parser")
    assert page.select_one("#approach")
    assert not page.select_one("#python-solution")
    assert "SoftwareSourceCode" not in str(page.head)


def test_worksheet_is_fillable_and_links_back_to_both_lessons():
    client = TestClient(app, follow_redirects=False)
    for path in PROJECT_GUIDES:
        page = BeautifulSoup(client.get(path).text, "html.parser")
        assert page.select_one(f'article a[download][href="{WORKSHEET}"]')
    response = client.get(WORKSHEET)
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/pdf")
    pdf = PdfReader(BytesIO(response.content))
    assert len(pdf.pages) == 1
    fields = pdf.get_fields()
    assert {key for key, field in fields.items() if field["/FT"] == "/Tx"} == {
        "project", "evidence", "bullet", "followup"
    }
    assert {key for key, field in fields.items() if field["/FT"] == "/Btn"} == {
        "ownership", "verified", "boundary"
    }
    annotations = [ref.get_object() for ref in pdf.pages[0]["/Annots"]]
    assert {a["/T"] for a in annotations if a["/Subtype"] == "/Widget"} == set(fields)
    assert {a["/A"]["/URI"] for a in annotations if a["/Subtype"] == "/Link"} == {
        "https://resumate.quest" + path for path in ["/"] + PROJECT_GUIDES
    }
