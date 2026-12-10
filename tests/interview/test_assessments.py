import io
from types import SimpleNamespace

import pytest
from pypdf import PdfReader
from starlette.testclient import TestClient

from core.app import init_all_tables
from main import app
from routers import assessments as routes
from services.interview import assessments as engine
from db.repositories.assessments import ensure_assessments

BASE = routes.BASE


@pytest.fixture
def setup(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "")
    monkeypatch.setenv("SQLITE_PATH", str(tmp_path / "assessment.db"))
    init_all_tables()
    ensure_assessments()
    clock = SimpleNamespace(now=1800000000)
    monkeypatch.setattr(routes, "time", SimpleNamespace(time=lambda: clock.now))
    monkeypatch.setattr(engine, "get_ai_providers", lambda **kw: [])
    monkeypatch.setattr(engine, "invoke_json_llm", lambda *args, **kwargs: {"items": [
        {"question": "Explain joins?", "reference": "Private guide"},
        {"question": "Explain indexes?", "reference": "Second guide"}]})
    monkeypatch.setattr(routes, "analyze_answer", lambda *args: dict(
        overall=8, rubric=dict(correctness=9, communication=7), strengths=["Clear"], improvements=["Explain tradeoffs"]))

    def user(name):
        client = TestClient(app, follow_redirects=False)
        res = client.post("/signup", data=dict(full_name=name, email=name+"@example.test",
                                               password="TestUser123!", confirm_password="TestUser123!"))
        assert res.status_code == 303
        return client

    owner, candidate, other = user("Organizer"), user("Candidate"), user("Other")
    res = owner.post(BASE, data=dict(title="SQL screening", topics="SQL", count=2, minutes=5, required="true"))
    assert res.status_code == 303, res.text
    return owner, candidate, other, res.headers["location"].rsplit("/", 1)[0], clock


def begin(client, url):
    return client.post(url + "/start", data={"name": "Test Candidate", "consent": "true", "email": "fake@example.test"},
                       files={"resume": ("cv.txt", b"Sample resume", "text/plain")})


def test_owner_candidate_privacy_and_submission(setup):
    owner, candidate, other, url, clock = setup
    assert "SQL screening" in owner.get(BASE).text
    assert "Candidate link" in owner.get(url + "/results").text
    assert candidate.get(url + "/results").status_code == 403
    assert "Sign in" in TestClient(app).get(url).text
    assert begin(TestClient(app), url).status_code == 401
    assert candidate.post(url+"/start", data={"name": "Name"}).status_code == 422
    assert candidate.post(url+"/start", data={"name": "Name", "consent": "true"}).status_code == 422
    path = begin(candidate, url).headers["location"]
    assert begin(candidate, url).headers["location"] == path
    assert "Explain joins?" in candidate.get(path).text
    assert "Private guide" not in candidate.get(path).text
    assert owner.get(path).status_code == 403
    assert other.get(path).status_code == 403
    assert other.post(path+"/answer", data=dict(position=0, answer="x")).status_code == 403
    assert candidate.get(path+"?pdf=true").status_code == 409
    assert candidate.post(path+"/submit").status_code == 409
    for i in range(2):
        payload = dict(position=i, answer=f"Answer {i} <script>alert(1)</script>", score=100)
        assert candidate.post(path+"/answer", data=payload).status_code == 303
        assert candidate.post(path+"/answer", data=payload).status_code == 409
    assert "Submit assessment" in candidate.get(path).text
    assert candidate.post(path+"/submit").status_code == 303
    assert candidate.post(path+"/submit").status_code == 303
    assert begin(candidate, url).status_code == 409
    assert "80.0%" in candidate.get(path).text
    report = owner.get(path)
    assert "Sample resume" in report.text and "candidate@example.test" in report.text
    assert "<script>alert(1)" not in report.text
    assert "80.0%" in owner.get(url+"/results").text
    assert other.get(path+"?pdf=true").status_code == 403
    assert "80.0%" in PdfReader(io.BytesIO(owner.get(path+"?pdf=true").content)).pages[0].extract_text()
    assert "Explain joins?" in other.get(begin(other,url).headers["location"]).text


def test_timeout_expiry_and_premium(setup):
    owner, candidate, other, url, clock = setup
    assert owner.post(BASE, data=dict(title="Bad", topics="SQL", count=10)).status_code == 403
    assert owner.post(BASE, data=dict(title="Bad", topics="SQL", persona="Pressure Test")).status_code == 403
    path = begin(candidate, url).headers["location"]
    assert candidate.post(path+"/answer", data=dict(position=0, answer="First")).status_code == 303
    clock.now += 300
    assert candidate.post(path+"/answer", data=dict(position=1, answer="Late")).status_code == 409
    assert "Timed out" in owner.get(url+"/results").text
    assert "40.0%" in candidate.get(path).text
    clock.now += 7*86400
    assert begin(other, url).status_code == 410


def test_scoring_latency_does_not_discard_on_time_answer(setup, monkeypatch):
    owner, candidate, other, url, clock = setup
    path = begin(candidate, url).headers["location"]
    original = routes.analyze_answer

    def slow_score(*args):
        clock.now += 8
        return original(*args)

    monkeypatch.setattr(routes, "analyze_answer", slow_score)
    clock.now += 299
    assert candidate.post(path+"/answer", data=dict(position=0, answer="On time")).status_code == 303
    assert "On time" in owner.get(path).text
    assert candidate.post(path+"/answer", data=dict(position=1, answer="Late")).status_code == 409


def test_invalid_deck_never_publishes_and_retries_are_bounded(setup, monkeypatch):
    owner, candidate, other, url, clock = setup
    params = dict(title="Retry test", topics="SQL", count=2, limit=2, minutes=1)
    res = owner.post(BASE, data=params)
    url = res.headers["location"].rsplit("/", 1)[0]
    first = begin(candidate, url).headers["location"]
    clock.now += 61
    second = begin(candidate, url).headers["location"]
    assert first != second
    clock.now += 61
    assert begin(candidate, url).status_code == 409
    monkeypatch.setattr(engine, "invoke_json_llm", lambda *args, **kw: {"items": []})
    assert owner.post(BASE, data=dict(params, title="Unpublished")).status_code == 503
    assert "Unpublished" not in owner.get(BASE).text


def test_serverless_first_visit_without_assessment_migration(tmp_path, monkeypatch):
    import db.backend as db
    from db.repositories import assessments as storage

    monkeypatch.setenv("DATABASE_URL", "")
    monkeypatch.setenv("SQLITE_PATH", str(tmp_path / "before-rollout.db"))
    with monkeypatch.context() as patch:
        patch.setattr(storage, "ensure_assessments", lambda: None)
        init_all_tables()
    client = TestClient(app, follow_redirects=False)
    assert client.post("/signup", data=dict(full_name="First Organizer", email="first@example.test",
                       password="TestUser123!", confirm_password="TestUser123!")).status_code == 303
    with db.get_conn() as conn:
        assert not db.list_columns(conn, "interview_assessments")
    assert client.get(BASE).status_code == 200
    with db.get_conn() as conn:
        for table in ("interview_assessments", "interview_assessment_questions", "interview_assessment_attempts"):
            assert db.list_columns(conn, table)
    assert client.get(BASE).status_code == 200


def test_optional_probe_is_persisted_and_scored_once_per_question(setup, monkeypatch):
    owner, candidate, _, url, clock = setup
    path = begin(candidate, url).headers["location"]
    probe = "Why did you choose a left join?"
    monkeypatch.setattr(routes, "optional_probe", lambda *args: probe)
    original = routes.analyze_answer
    calls = []

    def score(*args):
        calls.append(args)
        return original(*args)

    monkeypatch.setattr(routes, "analyze_answer", score)
    for pos in range(2):
        payload = dict(position=pos, answer="I used a left join here.")
        assert candidate.post(path+"/answer", data=payload).status_code == 303
        assert probe in candidate.get(path).text
        assert candidate.post(path+"/answer", data=payload).status_code == 409
        assert candidate.post(path+"/submit").status_code == 409
        detail = dict(position=pos, follow_up=True, answer="Keep unmatched rows.") if not pos else dict(position=pos, follow_up=True, skip=True)
        assert candidate.post(path+"/answer", data=detail).status_code == 303
        assert candidate.post(path+"/answer", data=detail).status_code == 409
    assert len(calls) == 3
    assert calls[1][0] == "Explain joins?" and calls[1][2] == "Private guide"
    assert "Keep unmatched rows." in calls[1][1] and "left join" in calls[1][1]
    assert candidate.post(path+"/submit").status_code == 303
    report = owner.get(path).text
    assert probe in report and "Keep unmatched rows." in report and "80.0%" in report
    assert "Keep unmatched rows." in PdfReader(io.BytesIO(owner.get(path+"?pdf=true").content)).pages[0].extract_text()
