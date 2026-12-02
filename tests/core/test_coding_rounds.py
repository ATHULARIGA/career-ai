from fastapi.testclient import TestClient

from main import app
from services.coding import coding_platform, coding_rounds


def test_shareable_coding_round_end_to_end(monkeypatch):
    coding_platform.init_coding_tables()
    coding_rounds.reset_coding_rounds_schema_cache()
    coding_rounds.ensure_coding_rounds_tables()

    sent_emails = []

    def fake_send_mail(to, link=None, subject=None, body=None):
        sent_emails.append({"to": to, "link": link, "subject": subject, "body": body})
        return True

    monkeypatch.setattr(coding_rounds, "send_mail", fake_send_mail)

    client = TestClient(app)

    # 1. Scheduler page loads publicly
    new_resp = client.get("/coding/rounds/new")
    assert new_resp.status_code == 200
    assert "Schedule a Coding Round" in new_resp.text

    # 2. Create a round with 1 bank question + 1 custom question
    bank_prob = coding_platform.get_all_problems()[0]
    create_resp = client.post(
        "/coding/rounds",
        data={
            "title": "Backend Screening Round",
            "organizer_name": "Acme Hiring",
            "organizer_email": "org@acme.test",
            "duration_min": "30",
            "problem_ids": [bank_prob["id"]],
            "custom_title": "Double Number",
            "custom_difficulty": "Easy",
            "custom_description": "Return integer * 2.",
            "custom_sample_tests": "5 ||| 10\n3 ||| 6",
            "custom_hidden_tests": "0 ||| 0",
        },
        follow_redirects=False,
    )
    assert create_resp.status_code == 303
    results_loc = create_resp.headers["location"]
    assert "/coding/rounds/" in results_loc and "token=" in results_loc

    # Organizer can view dashboard
    org_resp = client.get(results_loc)
    assert org_resp.status_code == 200
    assert "Backend Screening Round" in org_resp.text

    # Extract round_id and verify bad token is rejected on a fresh client
    round_id = results_loc.split("/coding/rounds/")[1].split("/")[0]
    anon_client = TestClient(app)
    bad_org = anon_client.get(f"/coding/rounds/{round_id}/results?token=wrong-token")
    assert bad_org.status_code == 403

    # 3. Candidate opens shared test link & starts test
    gate_resp = anon_client.get(f"/coding/round/{round_id}")
    assert gate_resp.status_code == 200
    assert "Start Coding Round" in gate_resp.text

    start_resp = anon_client.post(
        f"/coding/round/{round_id}/start",
        data={"candidate_name": "Jane Candidate", "candidate_email": "jane@example.com"},
        follow_redirects=True,
    )
    assert start_resp.status_code == 200
    assert "Double Number" in start_resp.text

    # 4. Candidate submits a passing solution for the custom question
    round_obj = coding_rounds.get_coding_round(round_id)
    assert round_obj is not None
    custom_q = next(q for q in round_obj["questions"] if q["title"] == "Double Number")

    sub_resp = anon_client.post(
        f"/coding/round/{round_id}/submit",
        data={
            "problem_id": custom_q["id"],
            "language": "python",
            "mode": "submit",
            "code": "def solve(input_data: str) -> str:\n    return str(int(input_data.strip()) * 2)\n",
        },
    )
    assert sub_resp.status_code == 200
    assert "Accepted" in sub_resp.text

    # 5. Candidate finishes test -> organizer gets email + website result updates
    fin_resp = anon_client.post(f"/coding/round/{round_id}/finish")
    assert fin_resp.status_code == 200
    assert "Submission Complete" in fin_resp.text
    assert "1/2" in fin_resp.text

    assert len(sent_emails) == 1
    assert sent_emails[0]["to"] == "org@acme.test"
    assert "Jane Candidate" in sent_emails[0]["body"]
    assert "1/2 solved" in sent_emails[0]["body"]

    # Organizer sees candidate score and code on website
    org_after = client.get(results_loc)
    assert org_after.status_code == 200
    assert "Jane Candidate" in org_after.text
    assert "1/2" in org_after.text
    assert "int(input_data.strip()) * 2" in org_after.text
