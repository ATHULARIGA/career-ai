from unittest.mock import Mock

from fastapi.testclient import TestClient

from main import app
from services.ai import provider
from services.interview import assessments, cheatsheet_generator, interview_engine
from services.resume import scoring


def test_guest_libraries_and_ai_gates(monkeypatch):
    provider_call = Mock(side_effect=AssertionError("Guest request reached an AI provider"))
    for module in (provider, assessments, cheatsheet_generator, interview_engine, scoring):
        monkeypatch.setattr(module, "get_ai_providers", provider_call)

    client = TestClient(app, follow_redirects=False)
    for path in ("/coding/problems", "/coding", "/roadmap", "/resume/demo", "/interview"):
        assert client.get(path).status_code == 200, path

    landing = client.get("/").text
    for link in ("/coding/problems", "/roadmap", "/resume/demo", "/interview#cheatsheet"):
        assert f'href="{link}"' in landing
    assert "for free" not in landing.lower()

    resume = client.get("/resume").text
    for control in ("btnTabSaved", "btnTabLatex", "btnTabFile", "target_role", "job_description"):
        assert f'id="{control}"' in resume
    assert "View sample report" in resume and "Sign in to run review" in resume
    assert 'action="/upload"' not in resume

    sample = client.get("/resume/demo").text
    assert "Sign In to Review Your Resume" in sample
    assert "Sign In to Start a Mock Interview" in sample
    assert 'action="/interview/from-resume"' not in sample
    assert "/test_fit" not in sample
    assert "/resume/export" not in sample
    for path in ("/resume/demo/fix", "/resume/demo/cover-letter", "/resume/compare/demo"):
        assert f'href="{path}"' in sample
        assert client.get(path).status_code == 200, path

    roadmap_generator = client.get("/career-map", params={"role": "Python Developer"}).text
    assert "Sign In to Generate a Roadmap" in roadmap_generator
    assert 'href="/roadmap"' in roadmap_generator
    assert 'id="role-query"' not in roadmap_generator
    assert "startGeneration" not in roadmap_generator

    for api in ("/api/interview", "/api/v1/interview"):
        catalog = client.get(api + "/technologies").json()["resume_technologies"]
        assert {"Python", "SQL", "FastAPI", "Docker", "React"} <= set(catalog)
        for tech in catalog:
            deck = client.get(api + "/cheatsheet", params={"tech": tech})
            assert deck.status_code == 200, (api, tech, deck.text)
            assert deck.json()["source"] == "curated"
        assert client.get(api + "/cheatsheet", params={"tech": "CustomStackXYZ"}).status_code == 401
        assert client.post(api + "/cheatsheet/add", json={"tech": "CustomStackXYZ"}).status_code == 401
        assert client.post(api + "/select-resume", json={"resume_id": "latest"}).status_code == 401

    assert client.get("/api/interview/cheatsheet?tech=Python&force_ai=true").status_code == 401
    assert client.get("/interview/cheatsheet/export?tech=Python").status_code == 200
    assert client.get("/interview/cheatsheet/export?tech=CustomStackXYZ").headers["location"] == "/login"
    assert client.post("/api/interview/cheatsheet/jd", json={"tech": "SQL", "jd_text": "Joins"}).status_code == 200
    assert client.post("/api/interview/cheatsheet/jd", json={"tech": "CustomStackXYZ"}).status_code == 401
    assert client.post("/api/interview/upload-resume", files={"file": ("resume.txt", b"Skills: Python")}).status_code == 401
    assert client.post("/upload", data={"source_type": "latex", "latex_code": "Test"}).headers["location"] == "/login"
    for path, form in (
        ("/coding/api/ai-review", {"problem_id": "two-sum-indices", "code": "print(1)"}),
        ("/mindmap", {"role": "Python Developer"}),
        ("/skill-info", {"skill": "Python"}),
        ("/interview/lifeline", {"question": "Explain Python iterators."}),
        ("/interview/assessments", {"title": "Sample", "topics": "Python"}),
    ):
        assert client.post(path, data=form).status_code == 401, path
    for path in ("/interview/start", "/interview/chat-json", "/interview/finish"):
        assert client.post(path, json={}).status_code == 401, path
    provider_call.assert_not_called()
