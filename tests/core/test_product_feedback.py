from fastapi.testclient import TestClient

import db.backend as db
from core.app import init_all_tables
from main import app


def test_product_feedback_submission_is_stored(monkeypatch, tmp_path):
    monkeypatch.setenv("SQLITE_PATH", str(tmp_path / "feedback.db"))
    init_all_tables()
    client = TestClient(app, follow_redirects=False)

    assert client.get("/feedback").status_code == 200
    response = client.post(
        "/feedback",
        data={
            "category": "Coding",
            "rating": "4",
            "message": "The coding practice hints should explain the failing test.",
            "page_url": "/coding",
            "follow_up": "1",
        },
    )
    assert response.status_code == 303
    assert response.headers["location"] == "/feedback?status=submitted"

    conn = db.get_conn()
    try:
        cur = conn.cursor()
        db.execute(cur, "SELECT category,rating,message,page_url,follow_up,status FROM product_feedback")
        row = cur.fetchone()
    finally:
        conn.close()

    assert row[0] == "Coding"
    assert row[1] == 4
    assert row[2].startswith("The coding practice hints")
    assert row[3] == "/coding"
    assert row[4] == 1
    assert row[5] == "new"

    admin_response = client.get("/admin/feedback", follow_redirects=False)
    assert admin_response.status_code == 303
    assert admin_response.headers["location"] == "/admin-login"
