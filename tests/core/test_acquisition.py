from fastapi.testclient import TestClient

from core.config import PUBLIC_BASE_URL
from main import app
from routers import auth, resume
from services.analytics.acquisition import campaign_funnel
from services.rag import ingest


def test_campaign_funnel_counts_first_touch_and_first_review(monkeypatch):
    monkeypatch.setattr(ingest, "index_user_document", lambda **kwargs: None)
    outcomes = iter(({"error": "Provider unavailable"}, {"scores": {"Overall": 8, "ATS": 8}}))
    monkeypatch.setattr(resume, "score_resume", lambda **kwargs: next(outcomes))
    monkeypatch.setattr(resume, "resume_quota_state", lambda request: {"remaining": 10})

    def counts(channel):
        row = next(row for row in campaign_funnel(PUBLIC_BASE_URL) if row["label"] == channel)
        return tuple(row[key] for key in ("visits", "signups", "completed"))

    linkedin_before = counts("LinkedIn")
    whatsapp_before = counts("WhatsApp")
    link = "/resume/demo?utm_source=linkedin&utm_medium=social&utm_campaign=resume_readiness"
    client = TestClient(app, follow_redirects=False)
    assert client.get("/admin/acquisition").headers["location"] == "/admin-login"
    assert client.get(link, headers={"Sec-Purpose": "prefetch"}).status_code == 200
    assert counts("LinkedIn") == linkedin_before
    assert client.get(link).status_code == 200
    assert client.get(link).status_code == 200
    assert client.get(link.replace("linkedin", "whatsapp")).status_code == 200
    assert counts("LinkedIn") == (linkedin_before[0] + 1, *linkedin_before[1:])
    assert counts("WhatsApp") == whatsapp_before

    assert client.post("/signup", data={
        "full_name": "Campaign Test",
        "email": "acquisition-first-touch@example.com",
        "password": "CampaignPass123!",
        "confirm_password": "CampaignPass123!",
    }).status_code == 303
    form = {
        "source_type": "latex",
        "latex_code": r"\begin{document}I develop Python applications and maintain production data pipelines.\end{document}",
    }
    assert client.post("/upload", data=form).status_code == 200
    assert counts("LinkedIn") == (linkedin_before[0] + 1, linkedin_before[1] + 1, linkedin_before[2])
    assert client.post("/upload", data=form).status_code == 200
    assert counts("LinkedIn") == tuple(value + 1 for value in linkedin_before)

    monkeypatch.setenv("ADMIN_USERNAME", "acquisition-admin")
    monkeypatch.setenv("ADMIN_PASSWORD", "CampaignAdmin123!")
    assert client.post("/admin-login", data={"username": "acquisition-admin", "password": "CampaignAdmin123!"}).status_code == 303
    report = client.get("/admin/acquisition")
    assert report.status_code == 200
    assert "First completed reviews" in report.text
    assert "utm_source=linkedin" in report.text


def test_google_registration_distinguishes_new_accounts():
    email = "acquisition-google-test@example.com"
    new_account = auth._sync_google_user(email, "Campaign Google User")
    returning_account = auth._sync_google_user(email, "Campaign Google User")
    assert new_account[0] == returning_account[0]
    assert new_account[-1] is True
    assert returning_account[-1] is False
