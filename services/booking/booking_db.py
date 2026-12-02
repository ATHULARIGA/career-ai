from __future__ import annotations

import time

import db.backend as db

_bookings_cache = {"ts": 0.0, "data": []}


def init_booking_tables() -> None:
    conn = db.get_conn()
    cur = conn.cursor()
    id_col = db.id_pk_col()
    db.execute(
        cur,
        f"""
        CREATE TABLE IF NOT EXISTS bookings(
            id {id_col},
            name TEXT,
            email TEXT,
            topic TEXT,
            datetime TEXT,
            link TEXT,
            outcome TEXT,
            context_notes TEXT,
            brief TEXT,
            mentor_email TEXT
        )
        """,
    )
    conn.commit()
    db.ensure_column(conn, "bookings", "outcome", "TEXT")
    db.ensure_column(conn, "bookings", "context_notes", "TEXT")
    db.ensure_column(conn, "bookings", "brief", "TEXT")
    db.ensure_column(conn, "bookings", "mentor_email", "TEXT")
    db.ensure_column(conn, "bookings", "status", "TEXT")
    db.ensure_column(conn, "bookings", "timezone", "TEXT")
    conn.close()


def _ensure_booking_cols(conn) -> None:
    db.ensure_column(conn, "bookings", "status", "TEXT")
    db.ensure_column(conn, "bookings", "timezone", "TEXT")


def save_booking(name, email, topic, datetime, link, outcome="", context_notes="", brief="", timezone=""):
    conn = db.get_conn()
    _ensure_booking_cols(conn)
    cur = conn.cursor()
    insert_sql = """
        INSERT INTO bookings (name,email,topic,datetime,link,outcome,context_notes,brief,status,timezone)
        VALUES (?,?,?,?,?,?,?,?,?,?)
    """
    params = (name, email, topic, datetime, link, outcome, context_notes, brief, "confirmed", timezone)
    try:
        db.execute(cur, insert_sql, params)
    except Exception as exc:
        if db.is_postgres() and "bookings_pkey" in str(exc):
            conn.rollback()
            cur = conn.cursor()
            db.execute(
                cur,
                "SELECT setval(pg_get_serial_sequence('bookings', 'id'), COALESCE((SELECT MAX(id) FROM bookings), 0) + 1, false)",
            )
            db.execute(cur, insert_sql, params)
        else:
            conn.close()
            raise
    conn.commit()
    db.execute(cur, "SELECT id FROM bookings WHERE email=? AND datetime=? ORDER BY id DESC LIMIT 1", (email, datetime))
    row = cur.fetchone()
    conn.close()
    _bookings_cache["ts"] = 0.0
    if isinstance(row, dict):
        return int(row.get("id") or 0)
    return int(row[0]) if row else 0


def is_slot_booked(datetime_str: str, window_minutes: int = 45, exclude_booking_id: int | None = None) -> bool:
    import datetime as dt_mod

    clean_dt = (datetime_str or "").strip()
    if not clean_dt:
        return False
    try:
        target_dt = dt_mod.datetime.fromisoformat(clean_dt)
    except ValueError:
        target_dt = None

    conn = db.get_conn()
    _ensure_booking_cols(conn)
    cur = conn.cursor()
    db.execute(cur, "SELECT id, datetime, status FROM bookings")
    rows = cur.fetchall()
    conn.close()

    window_sec = max(1, int(window_minutes)) * 60
    for r in rows:
        bid = r.get("id") if isinstance(r, dict) else r[0]
        raw_dt = str((r.get("datetime") if isinstance(r, dict) else r[1]) or "").strip()
        st = (r.get("status") if isinstance(r, dict) else (r[2] if len(r) > 2 else "")) or "confirmed"
        if str(st).lower() == "cancelled":
            continue
        if exclude_booking_id is not None and int(bid or 0) == int(exclude_booking_id):
            continue
        if raw_dt == clean_dt:
            return True
        if target_dt is not None and raw_dt:
            try:
                existing_dt = dt_mod.datetime.fromisoformat(raw_dt)
                if abs((target_dt - existing_dt).total_seconds()) < window_sec:
                    return True
            except ValueError:
                pass
    return False


def get_bookings_for_user(email: str = "", booking_ids: list[int] | None = None):
    clean_email = (email or "").strip().lower()
    ids = [int(x) for x in (booking_ids or []) if str(x).isdigit()]
    if not clean_email and not ids:
        return []
    conn = db.get_conn()
    _ensure_booking_cols(conn)
    cur = conn.cursor()
    db.execute(cur, "SELECT * FROM bookings ORDER BY id DESC LIMIT 50")
    rows = cur.fetchall()
    cols = [d[0] for d in (cur.description or [])]
    conn.close()
    out = []
    for r in rows:
        d = dict(r) if isinstance(r, dict) else {cols[i]: r[i] for i in range(len(cols))}
        if (clean_email and str(d.get("email") or "").strip().lower() == clean_email) or (d.get("id") in ids):
            d["status"] = d.get("status") or "confirmed"
            out.append(d)
    return out


def reschedule_booking(booking_id: int, new_datetime: str) -> bool:
    conn = db.get_conn()
    _ensure_booking_cols(conn)
    cur = conn.cursor()
    db.execute(cur, "UPDATE bookings SET datetime=?, status='confirmed' WHERE id=?", (new_datetime.strip(), int(booking_id)))
    conn.commit()
    conn.close()
    _bookings_cache["ts"] = 0.0
    return True


def cancel_booking(booking_id: int) -> bool:
    conn = db.get_conn()
    _ensure_booking_cols(conn)
    cur = conn.cursor()
    db.execute(cur, "UPDATE bookings SET status='cancelled' WHERE id=?", (int(booking_id),))
    conn.commit()
    conn.close()
    _bookings_cache["ts"] = 0.0
    return True


def get_bookings():
    now = time.time()
    if not db.is_testing() and _bookings_cache["data"] and (now - _bookings_cache["ts"] < 30.0):
        return _bookings_cache["data"]
    conn = db.get_conn()
    cur = conn.cursor()
    db.execute(cur, "SELECT * FROM bookings")
    rows = cur.fetchall()
    conn.close()
    _bookings_cache["ts"] = now
    _bookings_cache["data"] = rows
    return rows


def get_booking(booking_id):
    conn = db.get_conn()
    cur = conn.cursor()
    db.execute(cur, "SELECT * FROM bookings WHERE id=?", (booking_id,))
    row = cur.fetchone()
    conn.close()
    return row


def assign_mentor_email(booking_id, mentor_email):
    conn = db.get_conn()
    cur = conn.cursor()
    db.execute(
        cur,
        "UPDATE bookings SET mentor_email=? WHERE id=?",
        (mentor_email, booking_id),
    )
    conn.commit()
    conn.close()
    _bookings_cache["ts"] = 0.0
