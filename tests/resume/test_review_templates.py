import pytest
from bs4 import BeautifulSoup
from starlette.requests import Request

from core.config import templates


def render_review(template, **context):
    request = Request({
        "type": "http", "method": "GET", "path": "/resume", "headers": [],
        "session": {"user_email": "reader@example.com"},
    })
    html = templates.get_template(template).render(request=request, user_plan="free", **context)
    return BeautifulSoup(html, "html.parser")


@pytest.mark.parametrize("template, context, current", [
    ("upload.html", {"saved_resumes": []}, 1),
    ("dashboard.html", {"report": {"scores": {}}, "analysis_inputs": {}}, 2),
    ("resume_fix.html", {"report_id": 1, "latex_code": "draft", "editor_data": {}, "is_demo": False}, 3),
])
def test_resume_review_progress(template, context, current):
    page = render_review(template, **context)
    steps = page.select('ol[aria-label="Resume review steps"] > li')
    assert [item.strong.get_text(strip=True) for item in steps] == [
        "Add resume", "Analysis", "Review changes", "Edit & compare", "Download",
    ]
    for number, item in enumerate(steps, 1):
        assert (item.get("aria-current") == "step") == (number == current)
        assert ("is-complete" in item.get("class", [])) == (number < current)
        assert item.span.get_text(strip=True) == ("✓" if number < current else str(number))


@pytest.mark.parametrize("saved, expected", [
    ([], "file"),
    ([{"id": 1, "title": "Example", "is_sample": True}], "file"),
    ([{"id": 2, "title": "My resume"}], "saved"),
])
def test_review_only_submits_the_active_resume_source(saved, expected):
    page = render_review("upload.html", saved_resumes=saved)
    form = page.select_one('form[action="/upload"]')
    assert form.select_one('[name="source_type"]')["value"] == expected
    for source in ("file", "latex", "saved"):
        button = form.select_one(f'[data-source="{source}"]')
        panel = form.find("fieldset", id=button["aria-controls"])
        active = source == expected
        assert button["aria-pressed"] == str(active).lower()
        assert panel.has_attr("disabled") != active
        assert panel.has_attr("hidden") != active
    assert form.select_one('[name="saved_resume_id"]').find_parent("fieldset")["id"] == "panelSaved"


def test_resume_report_distinguishes_percentages_from_scores():
    page = render_review(
        "dashboard.html",
        report={"scores": {"Overall": 7.2, "ATS": 8, "Readiness": "72%", "Impact": 6},
                "keyword_coverage": 83, "job_match_percent": 71},
        analysis_inputs={"target_role": "Engineer"},
    )
    assert [node.get_text(strip=True) for node in page.select(".review-summary strong")] == [
        "7.2/10", "8/10", "83%", "71%",
    ]
    assert [node.get_text(strip=True) for node in page.select(".rd-score-breakdown strong")] == [
        "72%", "6/10",
    ]
