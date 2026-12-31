from pathlib import Path

from fastapi.testclient import TestClient

import db.backend as db
from main import app
from routers import coding
from services.coding import coding_platform


def _set_temp_sqlite(tmp_path: Path) -> Path:
    db_path = tmp_path / "coding_features.db"
    db.DATABASE_URL = ""
    db.SQLITE_PATH = str(db_path)
    db._USE_SQLITE_FALLBACK = True
    coding_platform.reset_submission_ts_cache()
    coding_platform.init_coding_tables()
    return db_path


def test_guest_progress_survives_refresh_and_repeated_polling(tmp_path, monkeypatch):
    from uuid import uuid4

    _set_temp_sqlite(tmp_path)
    monkeypatch.setattr(coding, "CODING_ASYNC_JUDGE", True)
    guest = TestClient(app)
    guest_submit = guest.post("/coding/api/submit", data={
        "problem_id": "reverse-string",
        "language": "python",
        "code": "def solve(input_data):\n    return input_data.strip()[::-1]\n",
    })
    assert guest_submit.status_code == 401
    assert guest_submit.json()["login_required"] is True

    user = TestClient(app)
    signup = user.post("/signup", data={
        "full_name": "Async Coder",
        "email": f"async-{uuid4().hex}@example.test",
        "password": "TestPass123!",
        "confirm_password": "TestPass123!",
    }, follow_redirects=False)
    assert signup.status_code == 303

    response = user.post("/coding/api/submit", data={
        "problem_id": "reverse-string",
        "language": "python",
        "code": "def solve(input_data):\n    return input_data.strip()[::-1]\n",
    })
    job_id = response.json()["judge_job"]["job_id"]
    for _ in range(2):
        progress = user.get(f"/coding/judge-status/{job_id}").json()
        assert progress["solved_count"] == 1
        assert len(progress["timeline"]) == 1
        assert progress["timeline"][0]["status"] == "Accepted"
    editor = user.get("/coding?problem=reverse-string").text
    assert 'id="lcSolvedCount">1</strong>' in editor
    assert 'id="lcSubsTable"' in editor
    assert 'data-status="Accepted"' in editor
    assert 'data-lang="python"' in editor
    assert "<span>SUBMIT" in editor
    assert TestClient(app).get(f"/coding/judge-status/{job_id}").status_code == 404


def test_judge_queue_and_timeline(tmp_path):
    _set_temp_sqlite(tmp_path)
    code = (
        "def solve(input_data: str) -> str:\n"
        "    s = input_data.strip()\n"
        "    return s[::-1]\n"
    )
    job_id = coding_platform.enqueue_judge_job(
        user_email="u@example.com",
        problem_id="reverse-string",
        language="python",
        mode="submit",
        code_text=code,
    )
    out = coding_platform.process_judge_job(job_id)
    assert out["ok"] is True

    job = coding_platform.get_judge_job(job_id, "u@example.com")
    assert job["status"] == "completed"
    assert (job.get("result") or {}).get("status") == "Accepted"

    timeline = coding_platform.get_problem_timeline("u@example.com", "reverse-string", limit=5)
    assert timeline
    assert timeline[0]["mode"] == "submit"
    assert timeline[0]["status"] == "Accepted"


def test_daily_goal_mastery_and_queue(tmp_path):
    _set_temp_sqlite(tmp_path)
    code = (
        "def solve(input_data: str) -> str:\n"
        "    n = int(input_data.strip())\n"
        "    out = []\n"
        "    for i in range(1, n+1):\n"
        "        if i % 15 == 0:\n"
        "            out.append('FizzBuzz')\n"
        "        elif i % 3 == 0:\n"
        "            out.append('Fizz')\n"
        "        elif i % 5 == 0:\n"
        "            out.append('Buzz')\n"
        "        else:\n"
        "            out.append(str(i))\n"
        "    return '\\n'.join(out)\n"
    )
    result = coding_platform.evaluate_submission(
        coding_platform.get_problem("fizzbuzz"),
        code,
        language="python",
        mode="submit",
    )
    coding_platform.save_submission(
        problem_id="fizzbuzz",
        language="python",
        mode="submit",
        status=result["status"],
        passed=result["passed"],
        total=result["total"],
        runtime_ms=result["runtime_ms"],
        user_email="u@example.com",
    )
    coding_platform.save_attempt_timeline(
        problem_id="fizzbuzz",
        language="python",
        mode="submit",
        status=result["status"],
        passed=result["passed"],
        total=result["total"],
        runtime_ms=result["runtime_ms"],
        code=code,
        user_email="u@example.com",
        result=result,
    )
    coding_platform.save_attempt_timeline(
        problem_id="fizzbuzz",
        language="python",
        mode="hint",
        status="Hint Viewed",
        passed=0,
        total=0,
        runtime_ms=0.0,
        code=code,
        user_email="u@example.com",
        result={},
    )

    daily = coding_platform.daily_goal_progress("u@example.com")
    assert daily["accepted_today"] >= 1
    assert daily["review_today"] >= 1

    mastery = coding_platform.topic_mastery_report("u@example.com")
    assert mastery

    queue = coding_platform.personalized_practice_queue("u@example.com", current_problem_id="fizzbuzz", limit=5)
    assert queue
    assert all(item["id"] != "fizzbuzz" for item in queue)


def test_contest_snapshot_available(tmp_path):
    _set_temp_sqlite(tmp_path)
    snap = coding_platform.contest_snapshot("u@example.com", limit=5)
    assert snap["contest"]["problem_ids"]
    assert "leaderboard" in snap


def test_problem_list_status_badges_and_progress(tmp_path):
    _set_temp_sqlite(tmp_path)
    coding_platform.save_submission(
        problem_id="fizzbuzz",
        language="python",
        mode="submit",
        status="Accepted",
        passed=3,
        total=3,
        runtime_ms=5.0,
        user_email="u@example.com",
    )
    coding_platform.save_submission(
        problem_id="two_sum",
        language="python",
        mode="submit",
        status="Wrong Answer",
        passed=1,
        total=3,
        runtime_ms=6.0,
        user_email="u@example.com",
    )
    statuses = coding_platform.get_user_problem_statuses(
        user_email="u@example.com",
        session_attempts=[{"problem_id": "two_sum", "status": "Wrong Answer"}],
    )
    assert statuses["fizzbuzz"] == "solved"
    assert statuses["two_sum"] == "attempted"

    from fastapi.testclient import TestClient
    import main

    client = TestClient(main.app)
    resp = client.get("/coding/problems?status=All")
    assert resp.status_code == 200
    assert "Progress:" in resp.text
    assert "Pick Random" in resp.text
    assert "All Topics (" in resp.text
    assert "% acceptance" in resp.text
    assert "applyProblemFilters" in resp.text
    assert "Daily Challenge" in resp.text
    assert "cp-sort" in resp.text
    assert "cp-freq" in resp.text
    assert "High Freq" in resp.text
    assert "toggleBookmark" in resp.text

    freq_resp = client.get("/coding/problems?frequency=High")
    assert freq_resp.status_code == 200
    assert "34 problems available" in freq_resp.text
    assert len(coding_platform.DEFAULT_PROBLEMS) >= 125


def test_timed_coding_challenge_flow_and_performance_report(tmp_path):
    _set_temp_sqlite(tmp_path)
    from fastapi.testclient import TestClient
    import main

    client = TestClient(main.app)
    start_resp = client.post("/coding/challenge/start", data={"preset": "sprint"}, follow_redirects=True)
    assert start_resp.status_code == 200
    assert "Quick Sprint (20 min)" in start_resp.text
    assert "Finish &amp; View Report" in start_resp.text

    finish_resp = client.post("/coding/challenge/finish")
    assert finish_resp.status_code == 200
    assert "Performance Report" in finish_resp.text
    assert "Problem-by-Problem Breakdown" in finish_resp.text

    topic_resp = client.get("/coding/problems?topic=Math")
    assert topic_resp.status_code == 200
    assert "FizzBuzz Stream" in topic_resp.text
