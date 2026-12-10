from fastapi.testclient import TestClient

import db.backend as db
from core.security import hash_password
from main import app


def test_admin_password_discovery_preserves_separate_admin_authentication(monkeypatch):
    monkeypatch.setenv("ADMIN_USERNAME", "console-admin")
    monkeypatch.setenv("ADMIN_EMAIL", "console-staff@example.com")
    monkeypatch.setenv("ADMIN_PASSWORD", "ConsolePass123!")
    client = TestClient(app, follow_redirects=False)

    assert "Admin Sign In" not in client.get("/").text
    assert "Admin Dashboard" not in client.get("/").text
    regular_login = client.post("/login", data={"email": "console-admin", "password": "ConsolePass123!"})
    assert regular_login.headers["location"] == "/"
    assert "Admin Sign In" in client.get("/").text
    assert client.get("/admin").headers["location"] == "/admin-login"

    admin_login = client.post("/admin-login", data={
        "username": "CONSOLE-STAFF@example.com",
        "password": "ConsolePass123!",
    })
    assert admin_login.headers["location"] == "/admin"
    assert client.get("/admin-login").headers["location"] == "/admin"
    console = client.get("/admin")
    assert console.status_code == 200
    assert "Platform Console" in console.text
    assert "Admin Dashboard" in console.text
    assert "Log in / Sign up" not in console.text
    assert client.get("/admin/acquisition").status_code == 200


def test_database_admin_logout_clears_dashboard_access():
    email = "logout-admin-test@example.com"
    conn = db.get_conn()
    try:
        cur = conn.cursor()
        db.execute(cur, """
            INSERT INTO users(full_name,email,password_hash,role,password_updated_ts,created_ts)
            VALUES(?,?,?,?,?,?)
        """, ("Logout Admin", email, hash_password("ConsolePass123!"), "admin", 1, 1))
        conn.commit()
    finally:
        conn.close()

    client = TestClient(app, follow_redirects=False)
    assert client.post("/login", data={"email": email, "password": "ConsolePass123!"}).status_code == 303
    assert "Admin Sign In" in client.get("/").text
    assert client.get("/admin").headers["location"] == "/admin-login"
    assert client.post("/admin-login", data={"username": email, "password": "ConsolePass123!"}).status_code == 303
    assert client.get("/admin").status_code == 200
    assert client.get("/admin-logout").headers["location"] == "/admin-login"
    assert client.get("/admin").headers["location"] == "/admin-login"
    assert "Admin Dashboard" not in client.get("/").text
