"""Regression coverage for owner-scoped review, approval and export."""
import io

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pypdf import PdfReader

from core.database import get_resume_report_by_id_for_user, save_resume_report_for_user
from routers.resume import _demo_editor, router
from services.resume.editor import analyze, editor_context, original_source, save_draft
from services.resume.latex_compile import LatexCompileError

OWNER = "editor-fixture@example.invalid"


@pytest.fixture
def workspace():
    from core import init_resume_tables
    init_resume_tables()
    app = FastAPI()

    @app.middleware("http")
    async def sample_login(request, call_next):
        request.scope["session"] = {"user_email": request.headers.get("account", OWNER)}
        return await call_next(request)

    app.include_router(router)
    report = _demo_editor()
    number = save_resume_report_for_user(OWNER, report, report["target_role"])
    with TestClient(app) as client:
        yield client, f"/resume/{number}", lambda: get_resume_report_by_id_for_user(number, OWNER)


def test_open_save_reload_and_restore(workspace):
    client, path, read = workspace
    first = editor_context(read())
    assert first["draft"] == first["original"]
    proposal, skipped = first["changes"]
    edited = first["draft"].replace(proposal["original"], proposal["tailored"])
    assert skipped["original"] in edited and proposal["tailored"] in edited
    payload = {"revision": "0", "latex_code": edited, "decisions": '{"0":"accepted","1":"skipped"}'}
    assert client.post(path + "/save-latex", data=payload).json()["revision"] == 1
    assert client.get(path + "/fix").status_code == 200
    current = editor_context(read())
    assert current["revision"] == 1 and current["draft"] == edited
    assert current["decisions"] == {"0": "accepted", "1": "skipped"}
    assert current["versions"][0]["source"] == first["original"]
    assert client.post(path + "/save-latex", data=payload).status_code == 409
    assert client.get(path + "/compiled.pdf?revision=0").status_code == 409
    restored = {"revision": 1, "latex_code": first["original"]}
    assert client.post(path + "/save-latex", data=restored).status_code == 200
    assert editor_context(read())["draft"] == first["original"]
    assert read()["editor_versions"][0]["source"] == edited


def test_editor_owner_access(workspace):
    client, path, _ = workspace
    for account, expected in [("other@example.invalid", 404), ("", 401)]:
        headers = {"account": account}
        assert client.post(path + "/save-latex", headers=headers, data={"latex_code": "test"}).status_code == expected
        assert client.get(path + "/compiled.pdf", headers=headers).status_code == expected
        assert client.post(path + "/editor/analyze", headers=headers, json={}).status_code == expected
        assert client.post(path + "/assistant", headers=headers, json={"command": "format"}).status_code == expected


def test_chat_returns_a_proposal_without_overwriting_the_saved_draft(workspace):
    client, path, read = workspace
    saved = editor_context(read())
    current = saved["draft"].replace("Alex Morgan", "Current Name")
    request = {"command": "fit in one page", "latex_code": current}
    proposal = client.post(path + "/assistant", json=request)
    assert proposal.status_code == 200
    updated = proposal.json()["latex_code"]
    assert r"\geometry{margin=0.55in}" in updated
    assert updated.partition(r"\begin{document}")[2] == current.partition(r"\begin{document}")[2]
    assert editor_context(read()) == saved
    assert client.post(path + "/save-latex", data={"revision": 0, "latex_code": updated}).status_code == 200
    assert editor_context(read())["versions"][0]["source"] == saved["draft"]


def test_demo_chat_local_commands_only(workspace, monkeypatch):
    client, _, _ = workspace
    monkeypatch.setattr("services.ai.provider.get_ai_providers", lambda **kw: pytest.fail("Public AI call"))
    path = "/resume/demo/assistant"
    source = "\\documentclass{article}\n\\usepackage[a4paper]{geometry}\n\\begin{document}A\\end{document}"

    def send(command, draft):
        return client.post(path, headers={"account": ""}, json={"command": command, "latex_code": draft})

    for command, setting in (("fit in one page", r"\geometry{margin=0.55in}"),
                             ("format the resume correctly", r"\setlength{\parindent}{0pt}"),
                             ("tighten spacing", r"\linespread{0.96}")):
        result = send(command, source)
        assert result.status_code == 200
        draft = result.json()["latex_code"]
        assert setting in draft and draft.count(r"{geometry}") == 1
        assert send(command, draft).json()["latex_code"] == draft
    for command, draft in (("rewrite my summary", source), ("", source), ("format", ""),
                           ("format", "x" * 512001), ("format", "incomplete")):
        assert send(command, draft).status_code == 422


def test_demo_compact_pdf_keeps_the_end_of_the_resume(workspace):
    client, _, _ = workspace
    rows = [["line", f"Resume entry {i}"] for i in range(56)]

    def render(layout):
        result = client.post("/resume/demo/editor/pdf", json={"rows": rows, "layout": layout})
        return PdfReader(io.BytesIO(result.content)).pages

    assert len(render("standard")) > 1
    compact = render("fit")
    assert len(compact) == 1 and "Resume entry 55" in compact[0].extract_text()


def test_no_stale_pdf_on_compile_failure(workspace, monkeypatch):
    client, path, read = workspace
    edited = original_source(read()).replace("TechNova Systems", "Updated company")
    assert client.post(path + "/save-latex", data={"latex_code": edited, "revision": 0}).status_code == 200
    seen = []

    def fail(source):
        seen.append(source)
        raise LatexCompileError("Compile failed")

    monkeypatch.setattr("routers.resume.compile_latex_pdf", fail)
    assert client.get(path + "/compiled.pdf?revision=1").status_code == 503
    assert seen == [edited]


def test_multipage_standard_pdf(workspace):
    client, path, _ = workspace
    rows = [["name", "Review sample"], ["contact", "review@test.invalid"]]
    rows.extend(["bullet", f"Item {i} & data processing at 25%"] for i in range(140))
    response = client.post(path + "/editor/pdf", json={"rows": rows})
    assert response.status_code == 200
    assert response.headers["x-resume-engine"] == "standard"
    assert "no-store" in response.headers["cache-control"]
    pages = PdfReader(io.BytesIO(response.content)).pages
    assert len(pages) > 1
    assert "Review sample" in pages[0].extract_text()
    assert rows[-1][1] in pages[-1].extract_text()
    assert client.post(path + "/editor/pdf", json={"rows": []}).status_code == 422


def test_keyword_and_integrity_checks():
    report = {"jd_text": "Python, FastAPI and Kafka", "target_role": "Developer"}
    before = "Person\nhello@sample.org\nWorked with Python."
    assert analyze(report, before, before)["issues"] == []
    result = analyze(report, before, "Person\nBuilt Python and Kafka services. Saved 45% with")
    assert "python" in result["keywords"]["matched"]
    assert "kafka" in result["keywords"]["confirm"]
    assert "fastapi" in result["keywords"]["missing"]
    issues = " ".join(result["issues"])
    assert "email" in issues and "45%" in issues and "mid-thought" in issues


def test_history_bound_and_text_upload():
    report = {"resume_text": "Jo Test\njo@test.invalid\nExperience\nReduced costs by 20% & improved uptime.\nEducation\nLast school"}
    original = original_source(report)
    assert "Last school" in original and r"20\% \&" in original
    for i in range(18):
        save_draft(report, original.replace("Jo Test", f"Test {i}"), {})
    assert len(report["editor_versions"]) == 12
    assert original_source(report) == original


def test_legacy_header_remains_recovered_across_saves():
    report = {"original_latex": "FAISS email@example.com", "latex_code": "FAISS email@example.com",
              "resume_text": "Jo Test\njo@test.invalid\nExperience\nHelped manage deployments."}
    initial = editor_context(report)
    assert "jo@test.invalid" in initial["draft"] and initial["from_pdf"]
    save_draft(report, initial["draft"].replace("deployments", "releases"), {"0": "accepted"})
    updated = editor_context(report)
    assert updated["original"] == initial["draft"] == updated["versions"][0]["source"]
    assert "releases" in updated["draft"]


def test_new_claim_without_a_metric_is_flagged():
    before = "Jo Test\njo@test.invalid\nManaged deployment logs."
    result = analyze({}, before, before + "\nLed expansion into new international sales territories.")
    assert any("new claim" in issue for issue in result["issues"])
