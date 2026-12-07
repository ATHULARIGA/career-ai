import datetime as dt
import re

from fastapi.testclient import TestClient

from main import app
from services.booking import booking_db


import db.backend as db


def test_book_call_flow_calendar_reschedule_and_cancel(tmp_path, monkeypatch):
    from db.schema import init_all_schemas

    monkeypatch.setenv("DATABASE_URL", "")
    monkeypatch.setenv("SQLITE_PATH", str(tmp_path / "book_call.db"))
    init_all_schemas(run_seed=False)
    monkeypatch.setattr("routers.interview.send_mail", lambda *a, **kw: True)

    client = TestClient(app)

    resp = client.get("/book-call")
    assert resp.status_code == 200
    assert "Schedule a Session" in resp.text

    # Past date rejected
    past = (dt.datetime.now() - dt.timedelta(days=2)).strftime("%Y-%m-%dT%H:%M")
    past_resp = client.post(
        "/schedule",
        data={
            "name": "Alex",
            "email": "alex@example.com",
            "topic": "Python Developer",
            "datetime": past,
            "outcome": "Pass backend interview",
        },
    )
    assert past_resp.status_code == 400
    assert "future date" in past_resp.text.lower()

    # Valid future booking
    future = (dt.datetime.now() + dt.timedelta(days=3)).replace(second=0, microsecond=0).strftime("%Y-%m-%dT%H:%M")
    ok_resp = client.post(
        "/schedule",
        data={
            "name": "Alex",
            "email": "alex@example.com",
            "topic": "Python Developer",
            "datetime": future,
            "outcome": "Pass backend interview",
            "timezone": "Asia/Kolkata",
        },
    )
    assert ok_resp.status_code == 200
    assert "Booking Confirmed" in ok_resp.text
    assert "Join Meeting" in ok_resp.text
    assert "+ Google Calendar" in ok_resp.text
    assert "Download .ics" in ok_resp.text

    # Double-booking same slot or overlapping within 45 min rejected
    dup_resp = client.post(
        "/schedule",
        data={
            "name": "Bob",
            "email": "bob@example.com",
            "topic": "Python Developer",
            "datetime": future,
            "outcome": "Practice",
            "timezone": "Asia/Kolkata",
        },
    )
    assert dup_resp.status_code == 409
    assert "already booked" in dup_resp.text.lower()

    overlap_dt = (dt.datetime.fromisoformat(future) + dt.timedelta(minutes=20)).strftime("%Y-%m-%dT%H:%M")
    overlap_resp = client.post(
        "/schedule",
        data={
            "name": "Bob",
            "email": "bob@example.com",
            "topic": "Python Developer",
            "datetime": overlap_dt,
            "outcome": "Practice",
            "timezone": "Asia/Kolkata",
        },
    )
    assert overlap_resp.status_code == 409

    # Extract booking id from /book-call/{id}/ics
    m = re.search(r"/book-call/(\d+)/ics", ok_resp.text)
    assert m is not None
    bid = m.group(1)

    ics_resp = client.get(f"/book-call/{bid}/ics")
    assert ics_resp.status_code == 200
    assert "BEGIN:VCALENDAR" in ics_resp.text
    assert "text/calendar" in ics_resp.headers["content-type"]

    # Reschedule
    new_future = (dt.datetime.now() + dt.timedelta(days=5)).replace(second=0, microsecond=0).strftime("%Y-%m-%dT%H:%M")
    res_resp = client.post(f"/book-call/{bid}/reschedule", data={"new_datetime": new_future}, follow_redirects=True)
    assert res_resp.status_code == 200
    assert new_future in res_resp.text

    # Cancel
    can_resp = client.post(f"/book-call/{bid}/cancel", follow_redirects=True)
    assert can_resp.status_code == 200
    assert "cancelled" in can_resp.text.lower()
