from __future__ import annotations

import time

import db.backend as db

_bookings_cache = {"ts": 0.0, "data": []}


_BOOKING_SCHEMA_READY = False


def init_booking_tables() -> None:
    global _BOOKING_SCHEMA_READY
    conn = db.get_conn()
    try:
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
        _BOOKING_SCHEMA_READY = True
    finally:
        conn.close()


def _ensure_booking_cols(conn) -> None:
    global _BOOKING_SCHEMA_READY
    if not _BOOKING_SCHEMA_READY:
        db.ensure_column(conn, "bookings", "status", "TEXT")
        db.ensure_column(conn, "bookings", "timezone", "TEXT")
        _BOOKING_SCHEMA_READY = True


def _booking_conn():
    if not _BOOKING_SCHEMA_READY:
        try:
            init_booking_tables()
        except Exception:
            pass
    return db.get_conn()


def save_booking(name, email, topic, datetime, link, outcome="", context_notes="", brief="", timezone=""):
    conn = _booking_conn()
    try:
        _ensure_booking_cols(conn)
        cur = conn.cursor()
        insert_sql = """
            INSERT INTO bookings (name,email,topic,datetime,link,outcome,context_notes,brief,status,timezone)
            VALUES (?,?,?,?,?,?,?,?,?,?)
        """
        params = (name, email, topic, datetime, link, outcome, context_notes, brief, "confirmed", timezone)
        if db.is_postgres():
            try:
                db.execute(cur, insert_sql + " RETURNING id", params)
                row = cur.fetchone()
                conn.commit()
                _bookings_cache["ts"] = 0.0
                return int(row[0]) if row else 0
            except Exception as exc:
                if "bookings_pkey" in str(exc):
                    conn.rollback()
                    cur = conn.cursor()
                    db.execute(
                        cur,
                        "SELECT setval(pg_get_serial_sequence('bookings', 'id'), COALESCE((SELECT MAX(id) FROM bookings), 0) + 1, false)",
                    )
                    db.execute(cur, insert_sql + " RETURNING id", params)
                    row = cur.fetchone()
                    conn.commit()
                    _bookings_cache["ts"] = 0.0
                    return int(row[0]) if row else 0
                raise
        db.execute(cur, insert_sql, params)
        new_id = int(getattr(cur, "lastrowid", 0) or 0)
        conn.commit()
        _bookings_cache["ts"] = 0.0
        if new_id:
            return new_id
        db.execute(cur, "SELECT id FROM bookings WHERE email=? AND datetime=? ORDER BY id DESC LIMIT 1", (email, datetime))
        row = cur.fetchone()
        return int(row[0]) if row else 0
    finally:
        conn.close()


def to_utc_datetime(dt_str: str, timezone_name: str = ""):
    import datetime as dt_mod

    dt = dt_mod.datetime.fromisoformat((dt_str or "").strip())
    if dt.tzinfo is None:
        tz_clean = (timezone_name or "").strip()
        tz_obj = dt_mod.timezone.utc
        if tz_clean:
            try:
                from zoneinfo import ZoneInfo

                tz_obj = ZoneInfo(tz_clean)
            except Exception:
                tz_obj = dt_mod.timezone.utc
        dt = dt.replace(tzinfo=tz_obj)
    return dt.astimezone(dt_mod.timezone.utc)


def is_slot_booked(
    datetime_str: str,
    window_minutes: int = 45,
    exclude_booking_id: int | None = None,
    timezone_name: str = "",
) -> bool:
    import datetime as dt_mod

    clean_dt = (datetime_str or "").strip()
    if not clean_dt:
        return False
    try:
        target_dt = to_utc_datetime(clean_dt, timezone_name)
    except ValueError:
        target_dt = None

    conn = _booking_conn()
    try:
        _ensure_booking_cols(conn)
        cur = conn.cursor()
        db.execute(cur, "SELECT id, datetime, status, timezone FROM bookings")
        rows = cur.fetchall()
    finally:
        conn.close()

    window_sec = max(1, int(window_minutes)) * 60
    for r in rows:
        bid = r.get("id") if isinstance(r, dict) else r[0]
        raw_dt = str((r.get("datetime") if isinstance(r, dict) else r[1]) or "").strip()
        st = (r.get("status") if isinstance(r, dict) else (r[2] if len(r) > 2 else "")) or "confirmed"
        row_tz = str((r.get("timezone") if isinstance(r, dict) else (r[3] if len(r) > 3 else "")) or "").strip()
        if str(st).lower() == "cancelled":
            continue
        if exclude_booking_id is not None and int(bid or 0) == int(exclude_booking_id):
            continue
        if target_dt is not None and raw_dt:
            try:
                existing_dt = to_utc_datetime(raw_dt, row_tz)
                if abs((target_dt - existing_dt).total_seconds()) < window_sec:
                    return True
            except ValueError:
                pass
        elif raw_dt == clean_dt:
            return True
    return False


def get_bookings_for_user(email: str = "", booking_ids: list[int] | None = None):
    clean_email = (email or "").strip().lower()
    ids = [int(x) for x in (booking_ids or []) if str(x).isdigit()]
    if not clean_email and not ids:
        return []
    conn = _booking_conn()
    try:
        _ensure_booking_cols(conn)
        cur = conn.cursor()
        clauses = []
        params: list[object] = []
        if clean_email:
            clauses.append("LOWER(email) = ?")
            params.append(clean_email)
        if ids:
            placeholders = ",".join("?" for _ in ids)
            clauses.append(f"id IN ({placeholders})")
            params.extend(ids)
        where_sql = " OR ".join(clauses)
        db.execute(cur, f"SELECT * FROM bookings WHERE {where_sql} ORDER BY id DESC LIMIT 50", tuple(params))
        rows = cur.fetchall()
        cols = [d[0] for d in (cur.description or [])]
    finally:
        conn.close()
    out = []
    for r in rows:
        d = dict(r) if isinstance(r, dict) else {cols[i]: r[i] for i in range(len(cols))}
        d["status"] = d.get("status") or "confirmed"
        out.append(d)
    return out


def reschedule_booking(booking_id: int, new_datetime: str) -> bool:
    conn = _booking_conn()
    try:
        _ensure_booking_cols(conn)
        cur = conn.cursor()
        db.execute(cur, "UPDATE bookings SET datetime=?, status='confirmed' WHERE id=?", (new_datetime.strip(), int(booking_id)))
        conn.commit()
    finally:
        conn.close()
    _bookings_cache["ts"] = 0.0
    return True


def cancel_booking(booking_id: int) -> bool:
    conn = _booking_conn()
    try:
        _ensure_booking_cols(conn)
        cur = conn.cursor()
        db.execute(cur, "UPDATE bookings SET status='cancelled' WHERE id=?", (int(booking_id),))
        conn.commit()
    finally:
        conn.close()
    _bookings_cache["ts"] = 0.0
    return True


def get_bookings():
    now = time.time()
    if not db.is_testing() and _bookings_cache["data"] and (now - _bookings_cache["ts"] < 30.0):
        return _bookings_cache["data"]
    conn = _booking_conn()
    try:
        cur = conn.cursor()
        db.execute(cur, "SELECT * FROM bookings ORDER BY id DESC LIMIT 500")
        rows = cur.fetchall()
    finally:
        conn.close()
    _bookings_cache["ts"] = now
    _bookings_cache["data"] = rows
    return rows


def get_booking(booking_id):
    conn = _booking_conn()
    try:
        cur = conn.cursor()
        db.execute(cur, "SELECT * FROM bookings WHERE id=?", (booking_id,))
        row = cur.fetchone()
    finally:
        conn.close()
    return row


def get_booking_timezone(booking_id: int) -> str:
    conn = _booking_conn()
    try:
        _ensure_booking_cols(conn)
        cur = conn.cursor()
        db.execute(cur, "SELECT timezone FROM bookings WHERE id=?", (int(booking_id),))
        row = cur.fetchone()
        if not row:
            return ""
        return str((row.get("timezone") if isinstance(row, dict) else row[0]) or "").strip()
    finally:
        conn.close()


def assign_mentor_email(booking_id, mentor_email):
    conn = _booking_conn()
    try:
        cur = conn.cursor()
        db.execute(
            cur,
            "UPDATE bookings SET mentor_email=? WHERE id=?",
            (mentor_email, booking_id),
        )
        conn.commit()
    finally:
        conn.close()
    _bookings_cache["ts"] = 0.0
