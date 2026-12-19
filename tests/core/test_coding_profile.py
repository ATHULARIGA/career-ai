from fastapi.testclient import TestClient

import db.backend as db
from core.app import init_all_tables
from main import app
from services.coding.coding_profile import reset_coding_profile_schema_cache


def _signup_user(client: TestClient, email: str, name: str = "DSA Candidate") -> None:
    res = client.post(
        "/signup",
        data={
            "full_name": name,
            "email": email,
            "password": "Password123!",
            "confirm_password": "Password123!",
        },
        follow_redirects=False,
    )
    assert res.status_code in (302, 303)


def test_demo_coding_profile_renders_publicly_without_auth(monkeypatch, tmp_path):
    monkeypatch.setenv("SQLITE_PATH", str(tmp_path / "coding_prof_demo.db"))
    reset_coding_profile_schema_cache()
    init_all_tables()

    client = TestClient(app, follow_redirects=False)
    res = client.get("/coding/u/demo")
    assert res.status_code == 200
    assert "Alex Rivera" in res.text
    assert "ResuMate Sample Verified Profile" in res.text
    assert "LRU Cache Operations" in res.text
    assert "/coding/problems/lru-cache-ops" in res.text
    assert "C++" in res.text
    assert "JavaScript" in res.text
    assert "demo.candidate@resumate.io" not in res.text


def test_coding_profile_privacy_sharing_validation_and_deletion(monkeypatch, tmp_path):
    monkeypatch.setenv("SQLITE_PATH", str(tmp_path / "coding_prof.db"))
    reset_coding_profile_schema_cache()
    init_all_tables()

    owner = TestClient(app, follow_redirects=False)
    guest = TestClient(app, follow_redirects=False)
    other = TestClient(app, follow_redirects=False)

    owner_email = "dsa.owner@example.com"
    _signup_user(owner, owner_email, "Asha Nair")

    # Opening /coding/problems and /account both expose the interactive Public DSA Profile card
    catalog = owner.get("/coding/problems")
    assert catalog.status_code == 200
    assert "Public DSA Profile" in catalog.text
    assert 'id="cpProfileForm"' in catalog.text

    acc = owner.get("/account")
    assert acc.status_code == 200
    assert "Public DSA Profile" in acc.text
    assert 'id="cpProfileForm"' in acc.text
    assert "Make profile public for companies" in acc.text

    conn = db.get_conn()
    try:
        cur = conn.cursor()
        db.execute(cur, "SELECT handle, is_public FROM coding_profiles WHERE user_email=?", (owner_email,))
        row = cur.fetchone()
        assert row is not None
        starter_handle = str(row[0])
        assert int(row[1]) == 0

        # Seed a real Accepted submission for owner
        db.execute(
            cur,
            """
            INSERT INTO coding_submissions(problem_id, language, mode, status, passed, total, runtime_ms, user_email, created_ts)
            VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            ("two-sum-indices", "python", "submit", "Accepted", 5, 5, 22.4, owner_email, 1797300000),
        )
        conn.commit()
    finally:
        conn.close()

    # Private draft is hidden (404) from guests, but previewable by owner with no-store
    assert guest.get(f"/coding/u/{starter_handle}").status_code == 404
    owner_preview = owner.get(f"/coding/u/{starter_handle}")
    assert owner_preview.status_code == 200
    assert "Private Draft Preview" in owner_preview.text
    assert owner_preview.headers.get("cache-control") == "no-store"

    # Reject reserved handle and javascript: URLs
    bad_handle = owner.post(
        "/coding/profile",
        data={"handle": "demo", "display_name": "Asha Nair", "is_public": "1"},
        headers={"Accept": "application/json"},
    )
    assert bad_handle.status_code == 400

    bad_url = owner.post(
        "/coding/profile",
        data={"handle": "asha-dsa", "github_url": "javascript:alert(1)", "is_public": "1"},
        headers={"Accept": "application/json"},
    )
    assert bad_url.status_code == 400

    # Enable public sharing with custom handle & metadata
    saved = owner.post(
        "/coding/profile",
        data={
            "handle": "asha-dsa",
            "display_name": "Asha Nair",
            "headline": "Backend & Python Engineer",
            "github_url": "https://github.com/asha-nair",
            "linkedin_url": "https://linkedin.com/in/asha-nair",
            "is_public": "1",
        },
        headers={"Accept": "application/json"},
    )
    assert saved.status_code == 200
    payload = saved.json()
    assert payload["ok"] is True
    assert payload["profile"]["handle"] == "asha-dsa"
    assert payload["profile"]["is_public"] is True
    assert payload["share_url"].endswith("/coding/u/asha-dsa")

    # Guest can now view public profile and achievements, with ZERO email leaked
    pub = guest.get("/coding/u/asha-dsa")
    assert pub.status_code == 200
    assert "Asha Nair" in pub.text
    assert "Backend &amp; Python Engineer" in pub.text
    assert "Two Sum Indices" in pub.text
    assert "https://github.com/asha-nair" in pub.text
    assert owner_email not in pub.text

    # Second user cannot hijack claimed handle; with 0 submissions readiness is Not started (0.0)
    _signup_user(other, "other.user@example.com", "Other Dev")
    other_ok = other.post(
        "/coding/profile",
        data={"handle": "other-dev-zero", "is_public": "1"},
        headers={"Accept": "application/json"},
    )
    assert other_ok.status_code == 200
    other_pub = guest.get("/coding/u/other-dev-zero")
    assert other_pub.status_code == 200
    assert "Not started readiness band" in other_pub.text

    collision = other.post(
        "/coding/profile",
        data={"handle": "asha-dsa", "is_public": "1"},
        headers={"Accept": "application/json"},
    )
    assert collision.status_code == 400

    # Account deletion removes profile cleanly
    deleted = owner.post("/account/delete", follow_redirects=False)
    assert deleted.status_code == 303
    assert guest.get("/coding/u/asha-dsa").status_code == 404


def test_vanity_handle_redirect_and_clean_404(monkeypatch, tmp_path):
    monkeypatch.setenv("SQLITE_PATH", str(tmp_path / "coding_prof_vanity.db"))
    reset_coding_profile_schema_cache()
    init_all_tables()

    owner = TestClient(app, follow_redirects=False)
    guest = TestClient(app, follow_redirects=False)
    _signup_user(owner, "vanity@example.com", "Vanity Dev")

    # Initialize private handle first
    saved_priv = owner.post(
        "/coding/profile",
        data={"handle": "fekal0911", "display_name": "Vanity Dev", "is_public": "0"},
        headers={"Accept": "application/json"},
    )
    assert saved_priv.status_code == 200

    # Private handle stays hidden from anonymous visitors with clean 404 (not crash page)
    anon_priv = guest.get("/fekal0911")
    assert anon_priv.status_code == 404
    assert "Page not found" in anon_priv.text
    assert "Something went wrong" not in anon_priv.text
    assert 'name="robots" content="noindex, nofollow"' in anon_priv.text

    # Owner gets a no-store redirect for their private draft handle
    owner_priv = owner.get("/fekal0911")
    assert owner_priv.status_code == 302
    assert owner_priv.headers["location"] == "/coding/u/fekal0911"
    assert "no-store" in owner_priv.headers.get("cache-control", "")

    # Making the handle public enables case-insensitive /<handle> -> /coding/u/<handle> redirect
    saved_pub = owner.post(
        "/coding/profile",
        data={"handle": "fekal0911", "display_name": "Vanity Dev", "is_public": "1"},
        headers={"Accept": "application/json"},
    )
    assert saved_pub.status_code == 200

    anon_pub = guest.get("/Fekal0911")
    assert anon_pub.status_code == 302
    assert anon_pub.headers["location"] == "/coding/u/fekal0911"

    head_pub = guest.head("/fekal0911")
    assert head_pub.status_code == 302
    assert head_pub.headers["location"] == "/coding/u/fekal0911"

    # Reserved/invalid paths and unknown handles return clean 404 without hitting profiles
    for missing_path in ("/unknown-user-404", "/demo", "/non_valid_underscore", "/a"):
        missing = guest.get(missing_path)
        assert missing.status_code == 404
        assert "Page not found" in missing.text
        assert "Something went wrong" not in missing.text
        assert "Return to home" in missing.text

    # Existing top-level routes stay unaffected
    assert guest.get("/pricing").status_code == 200
    assert guest.get("/roadmap").status_code == 200
    # Protected single-segment routes still enforce auth gate
    assert guest.get("/admin").status_code == 303
    assert guest.get("/docs").status_code == 303
    assert guest.get("/redoc").status_code == 303
