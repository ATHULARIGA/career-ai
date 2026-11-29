"""Tests for root-cause fixes: honest grading fallback and centralized PUBLIC_BASE_URL."""

from starlette.testclient import TestClient

from core.config import PUBLIC_BASE_URL, templates
from main import app


def test_public_base_url_configured():
    assert PUBLIC_BASE_URL.startswith("http")
    assert not PUBLIC_BASE_URL.endswith("/")
    assert templates.env.globals["PUBLIC_BASE_URL"] == PUBLIC_BASE_URL


def test_interview_finish_marks_grading_unavailable_on_failure(monkeypatch):
    import routers.interview as ri

    monkeypatch.setattr(ri, "generate_ideal_answer", lambda q: "Ideal answer")

    def boom(**kwargs):
        raise RuntimeError("grader down")

    monkeypatch.setattr(ri, "analyze_answer", boom)

    client = TestClient(app)
    # Seed authenticated session via demo/test login or session cookie isn't needed if we test the endpoint with session
    # Use a test route or monkeypatch session? Starlette TestClient allows hitting /admin/demo or /login?
    # Let's check with an authenticated session via /interview/finish directly after setting session via monkeypatch
    from starlette.middleware.sessions import SessionMiddleware

    orig_dispatch = None
    # Simplest: call the route helper or set session via a temporary test endpoint? No, use TestClient cookie or monkeypatch
    # Actually, let's test /interview/finish by monkeypatching request.session in a tiny FastAPI sub-app or direct call!
    import asyncio
    from types import SimpleNamespace

    class FakeReq:
        def __init__(self):
            self.session = {
                "user_email": "test@example.com",
                "interview_config": {"role": "Engineer", "company": "TestCo", "round_type": "technical"},
            }

        async def json(self):
            return {
                "conversation_history": [
                    {"speaker": "interviewer", "text": "Explain MVCC."},
                    {"speaker": "candidate", "text": "MVCC keeps row versions for snapshot isolation."},
                ],
                "candidate_questions_text": "",
            }

    class FakeDB:
        def cursor(self):
            return self

        def commit(self):
            pass

    res = asyncio.run(ri.interview_finish(FakeReq(), db_conn=FakeDB()))
    import json
    payload = json.loads(res.body)
    assert payload["qa_history"][0]["grading_unavailable"] is True
    assert payload["qa_history"][0]["score"] is None
    assert payload["final_score"] == 0.0
