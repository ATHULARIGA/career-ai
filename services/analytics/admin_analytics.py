import csv
import io
import json
import os
import threading
import time
from datetime import datetime, timedelta, timezone
from typing import Any

import db.backend as db

DB_PATH = "bookings.db"
_last_dashboard_cache: dict[str, Any] = {"ts": 0, "payload": None}
_ADMIN_SCHEMA_KEYS: set[str] = set()
_ADMIN_SCHEMA_LOCK = threading.Lock()


def _is_serverless() -> bool:
    return bool(os.getenv("VERCEL") or os.getenv("AWS_LAMBDA_FUNCTION_NAME"))


def _conn():
    key = db.get_database_url() or db.get_sqlite_path()
    if key not in _ADMIN_SCHEMA_KEYS:
        with _ADMIN_SCHEMA_LOCK:
            if key not in _ADMIN_SCHEMA_KEYS:
                _ADMIN_SCHEMA_KEYS.add(key)
                try:
                    init_admin_tables()
                except Exception:
                    _ADMIN_SCHEMA_KEYS.discard(key)
    return db.get_conn()


def _repair_identity_sequence(conn, table: str) -> None:
    if not db.is_postgres():
        return
    cur = conn.cursor()
    cur.execute(
        """
        SELECT pg_get_serial_sequence(%s, 'id')
        """,
        (table,),
    )
    seq_row = cur.fetchone()
    if not seq_row or not seq_row[0]:
        return
    allowed_tables = {
        "admin_events", "admin_model_health", "admin_feedback", "admin_audits",
        "admin_experiments", "admin_ab_tests", "admin_safety_events", "admin_mentor_metrics",
        "user_events", "model_health", "feedback_queue", "audit_logs",
        "experiments", "ab_tests", "safety_events", "mentor_ops", "visitor_traffic"
    }
    if table not in allowed_tables:
        return
    seq_name = seq_row[0]
    cur.execute(f'SELECT COALESCE(MAX(id), 0) + 1 FROM "{table}"')
    next_id = int(cur.fetchone()[0])
    cur.execute("SELECT setval(%s, %s, false)", (seq_name, next_id))


def init_admin_tables() -> None:
    conn = db.get_conn()
    try:
        _init_admin_tables_with_conn(conn)
    finally:
        conn.close()


def _init_admin_tables_with_conn(conn) -> None:
    cur = conn.cursor()
    id_col = db.id_pk_col()

    db.execute(
        cur,
        f"""
        CREATE TABLE IF NOT EXISTS user_events(
            id {id_col},
            ts INTEGER,
            event_type TEXT,
            feature TEXT,
            user_id TEXT,
            cohort TEXT,
            region TEXT,
            role TEXT,
            metadata TEXT
        )
        """,
    )
    db.execute(cur, "CREATE INDEX IF NOT EXISTS idx_user_events_user_ts ON user_events(user_id, ts)")
    db.execute(cur, "CREATE INDEX IF NOT EXISTS idx_user_events_type_ts ON user_events(event_type, ts)")
    db.execute(
        cur,
        f"""
        CREATE TABLE IF NOT EXISTS model_health(
            id {id_col},
            ts INTEGER,
            feature TEXT,
            model_name TEXT,
            success INTEGER,
            latency_ms REAL,
            fallback_used INTEGER,
            error_message TEXT
        )
        """,
    )
    db.execute(
        cur,
        f"""
        CREATE TABLE IF NOT EXISTS feedback_queue(
            id {id_col},
            ts INTEGER,
            source TEXT,
            severity TEXT,
            message TEXT,
            status TEXT
        )
        """,
    )
    db.execute(
        cur,
        f"""
        CREATE TABLE IF NOT EXISTS audit_logs(
            id {id_col},
            ts INTEGER,
            actor TEXT,
            action TEXT,
            details TEXT
        )
        """,
    )
    db.execute(
        cur,
        f"""
        CREATE TABLE IF NOT EXISTS experiments(
            id {id_col},
            feature TEXT UNIQUE,
            prompt_version TEXT,
            model_name TEXT,
            enabled INTEGER,
            updated_ts INTEGER
        )
        """,
    )
    db.execute(
        cur,
        f"""
        CREATE TABLE IF NOT EXISTS ab_tests(
            id {id_col},
            experiment_name TEXT UNIQUE,
            variant_a TEXT,
            variant_b TEXT,
            winner TEXT,
            updated_ts INTEGER
        )
        """,
    )
    db.execute(
        cur,
        f"""
        CREATE TABLE IF NOT EXISTS safety_events(
            id {id_col},
            ts INTEGER,
            level TEXT,
            event_type TEXT,
            payload TEXT
        )
        """,
    )
    db.execute(
        cur,
        f"""
        CREATE TABLE IF NOT EXISTS mentor_ops(
            id {id_col},
            ts INTEGER,
            metric_name TEXT,
            metric_value REAL,
            note TEXT
        )
        """,
    )
    db.execute(cur, 
        """
        CREATE TABLE IF NOT EXISTS admin_settings(
            key TEXT PRIMARY KEY,
            value TEXT,
            updated_ts INTEGER
        )
        """
    )
    db.execute(
        cur,
        f"""
        CREATE TABLE IF NOT EXISTS visitor_traffic(
            id {id_col},
            ts INTEGER,
            ip TEXT,
            country TEXT,
            region TEXT,
            city TEXT,
            path TEXT,
            method TEXT,
            status_code INTEGER,
            user_agent TEXT,
            user_id TEXT
        )
        """,
    )
    db.execute(cur, "CREATE INDEX IF NOT EXISTS idx_visitor_traffic_ts ON visitor_traffic(ts)")
    db.execute(cur, "CREATE INDEX IF NOT EXISTS idx_visitor_traffic_ip ON visitor_traffic(ip)")
    db.execute(cur, "CREATE INDEX IF NOT EXISTS idx_visitor_traffic_country ON visitor_traffic(country)")
    for t in (
        "user_events",
        "model_health",
        "feedback_queue",
        "audit_logs",
        "experiments",
        "ab_tests",
        "safety_events",
        "mentor_ops",
        "visitor_traffic",
    ):
        _repair_identity_sequence(conn, t)
    conn.commit()


def _now() -> int:
    return int(time.time())


def _async_log_event(
    event_type: str,
    feature: str,
    user_id: str,
    cohort: str,
    region: str,
    role: str,
    metadata_json: str,
) -> None:
    try:
        conn = _conn()
        try:
            cur = conn.cursor()
            db.execute(
                cur,
                """
                INSERT INTO user_events(ts,event_type,feature,user_id,cohort,region,role,metadata)
                VALUES (?,?,?,?,?,?,?,?)
                """,
                (
                    _now(),
                    event_type,
                    feature,
                    user_id,
                    cohort,
                    region,
                    role,
                    metadata_json,
                ),
            )
            conn.commit()
        finally:
            conn.close()
    except Exception:
        pass


def log_event(
    event_type: str,
    feature: str,
    user_id: str = "anonymous",
    cohort: str = "general",
    region: str = "US",
    role: str = "",
    metadata: dict[str, Any] = None,
) -> None:
    meta_str = json.dumps(metadata or {})
    # Execute synchronously in tests or serverless environments where daemon threads may be frozen.
    if db.is_testing() or _is_serverless():
        _async_log_event(event_type, feature, user_id, cohort, region, role, meta_str)
        return

    # In production/runtime, execute asynchronously in a background daemon thread so the HTTP response is instantaneous
    threading.Thread(
        target=_async_log_event,
        args=(event_type, feature, user_id, cohort, region, role, meta_str),
        daemon=True,
    ).start()


def log_model_health(
    feature: str,
    model_name: str,
    success: bool,
    latency_ms: float,
    fallback_used: bool = False,
    error_message: str = "",
) -> None:
    conn = _conn()
    try:
        cur = conn.cursor()
        db.execute(
            cur,
            """
            INSERT INTO model_health(ts,feature,model_name,success,latency_ms,fallback_used,error_message)
            VALUES (?,?,?,?,?,?,?)
            """,
            (
                _now(),
                feature,
                model_name,
                1 if success else 0,
                float(latency_ms),
                1 if fallback_used else 0,
                error_message[:300],
            ),
        )
        conn.commit()
    finally:
        conn.close()


def add_feedback(source: str, severity: str, message: str, status: str = "open") -> None:
    conn = _conn()
    try:
        cur = conn.cursor()
        db.execute(
            cur,
            """
            INSERT INTO feedback_queue(ts,source,severity,message,status)
            VALUES (?,?,?,?,?)
            """,
            (_now(), source, severity, message[:1000], status),
        )
        conn.commit()
    finally:
        conn.close()


def update_feedback_status(feedback_id: int, status: str) -> None:
    conn = _conn()
    try:
        cur = conn.cursor()
        db.execute(cur, "UPDATE feedback_queue SET status=? WHERE id=?", (status, feedback_id))
        conn.commit()
    finally:
        conn.close()


def log_audit(actor: str, action: str, details: str = "") -> None:
    conn = _conn()
    try:
        cur = conn.cursor()
        db.execute(
            cur,
            """
            INSERT INTO audit_logs(ts,actor,action,details)
            VALUES (?,?,?,?)
            """,
            (_now(), actor, action, details[:1000]),
        )
        conn.commit()
    finally:
        conn.close()


def upsert_experiment(feature: str, prompt_version: str, model_name: str, enabled: bool) -> None:
    conn = _conn()
    try:
        cur = conn.cursor()
        db.execute(
            cur,
            """
            INSERT INTO experiments(feature,prompt_version,model_name,enabled,updated_ts)
            VALUES (?,?,?,?,?)
            ON CONFLICT(feature) DO UPDATE SET
                prompt_version=excluded.prompt_version,
                model_name=excluded.model_name,
                enabled=excluded.enabled,
                updated_ts=excluded.updated_ts
            """,
            (feature, prompt_version, model_name, 1 if enabled else 0, _now()),
        )
        conn.commit()
    finally:
        conn.close()


def delete_experiment(feature: str) -> None:
    conn = _conn()
    try:
        cur = conn.cursor()
        db.execute(cur, "DELETE FROM experiments WHERE feature = ?", (feature,))
        conn.commit()
    finally:
        conn.close()


def delete_ab_test(experiment_name: str) -> None:
    conn = _conn()
    try:
        cur = conn.cursor()
        db.execute(cur, "DELETE FROM ab_tests WHERE experiment_name = ?", (experiment_name,))
        conn.commit()
    finally:
        conn.close()


def upsert_ab_test(experiment_name: str, variant_a: str, variant_b: str, winner: str) -> None:
    conn = _conn()
    try:
        cur = conn.cursor()
        db.execute(
            cur,
            """
            INSERT INTO ab_tests(experiment_name,variant_a,variant_b,winner,updated_ts)
            VALUES (?,?,?,?,?)
            ON CONFLICT(experiment_name) DO UPDATE SET
                variant_a=excluded.variant_a,
                variant_b=excluded.variant_b,
                winner=excluded.winner,
                updated_ts=excluded.updated_ts
            """,
            (experiment_name, variant_a, variant_b, winner, _now()),
        )
        conn.commit()
    finally:
        conn.close()


def add_safety_event(level: str, event_type: str, payload: str = "") -> None:
    conn = _conn()
    try:
        cur = conn.cursor()
        db.execute(
            cur,
            """
            INSERT INTO safety_events(ts,level,event_type,payload)
            VALUES (?,?,?,?)
            """,
            (_now(), level, event_type, payload[:1000]),
        )
        conn.commit()
    finally:
        conn.close()


def log_mentor_metric(metric_name: str, metric_value: float, note: str = "") -> None:
    conn = _conn()
    try:
        cur = conn.cursor()
        db.execute(
            cur,
            """
            INSERT INTO mentor_ops(ts,metric_name,metric_value,note)
            VALUES (?,?,?,?)
            """,
            (_now(), metric_name, float(metric_value), note[:300]),
        )
        conn.commit()
    finally:
        conn.close()


def _fetchall(query: str, params: tuple = ()) -> list[tuple]:
    conn = _conn()
    try:
        cur = conn.cursor()
        db.execute(cur, query, params)
        return cur.fetchall()
    finally:
        conn.close()


def _scalar(query: str, params: tuple = ()) -> int:
    rows = _fetchall(query, params)
    if not rows:
        return 0
    val = rows[0][0]
    return int(val or 0)


def _pct_width_classes(shares: dict[str, float]) -> dict[str, str]:
    return {k: f"w-pct-{min(100, max(0, round(v / 5) * 5))}" for k, v in shares.items()}


def _build_7d_activity_trend(cur, seven_days_ago: int) -> list[dict[str, Any]]:
    day_series: list[str] = []
    day_map: dict[str, dict[str, Any]] = {}
    now_utc = datetime.now(timezone.utc)
    for i in range(6, -1, -1):
        dt = now_utc - timedelta(days=i)
        d_str = dt.strftime("%Y-%m-%d")
        day_series.append(d_str)
        day_map[d_str] = {
            "date": d_str,
            "label": dt.strftime("%b %d"),
            "events": 0,
            "resumes": 0,
            "interviews": 0,
            "signups": 0,
            "bar_pct": 0,
            "bar_class": "h-pct-10",
        }

    try:
        db.execute(cur, "SELECT ts, event_type FROM user_events WHERE ts >= ?", (seven_days_ago,))
        for ev_ts, ev_type in cur.fetchall():
            d_key = datetime.fromtimestamp(int(ev_ts or 0), tz=timezone.utc).strftime("%Y-%m-%d")
            if d_key not in day_map:
                continue
            day_map[d_key]["events"] += 1
            if ev_type == "resume_review_completed":
                day_map[d_key]["resumes"] += 1
            elif ev_type in ("interview_started", "interview_completed"):
                day_map[d_key]["interviews"] += 1

        db.execute(cur, "SELECT created_ts FROM users WHERE created_ts >= ?", (seven_days_ago,))
        for (u_ts,) in cur.fetchall():
            d_key = datetime.fromtimestamp(int(u_ts or 0), tz=timezone.utc).strftime("%Y-%m-%d")
            if d_key in day_map:
                day_map[d_key]["signups"] += 1

        trend = [day_map[d] for d in day_series]
        max_events = max(1, max(d["events"] for d in trend))
        for d in trend:
            pct = round(100 * d["events"] / max_events, 2)
            d["bar_pct"] = pct
            d["bar_class"] = f"h-pct-{min(100, max(10, round(pct / 5) * 5))}"
        return trend
    except Exception:
        if db.is_postgres():
            try:
                cur.connection.rollback()
            except Exception:
                pass
        return [day_map[d] for d in day_series]


def dashboard_payload(bookings: list[tuple]) -> dict[str, Any]:
    now = time.time()
    if not db.is_testing() and _last_dashboard_cache["payload"] and (now - _last_dashboard_cache["ts"]) < 15:
        cached = dict(_last_dashboard_cache["payload"])
        cached["bookings"] = bookings
        return cached

    today_key = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    total_bookings = len(bookings)
    unique_users = len({(b[2] or "").lower() for b in bookings})
    today_bookings = sum(1 for b in bookings if today_key in str(b[4]))

    conn = _conn()
    cur = conn.cursor()
    try:
        db.execute(cur, "SELECT event_type, COUNT(*) FROM user_events GROUP BY event_type")
        ev_counts = dict(cur.fetchall())
        resume_reviews = int(ev_counts.get("resume_review_completed", 0) or 0)
        roadmap_generated = int(ev_counts.get("roadmap_generated", 0) or 0)
        db.execute(cur, "SELECT COUNT(*) FROM interview_sessions WHERE finished = 1")
        interview_completed = cur.fetchone()[0]

        product_feedback_new = 0
        product_feedback_total = 0
        try:
            db.execute(
                cur,
                "SELECT COUNT(*), COALESCE(SUM(CASE WHEN status = 'new' THEN 1 ELSE 0 END), 0) FROM product_feedback",
            )
            pf_row = cur.fetchone()
            if pf_row:
                product_feedback_total = int(pf_row[0] or 0)
                product_feedback_new = int(pf_row[1] or 0)
        except Exception:
            if db.is_postgres():
                try:
                    conn.rollback()
                except Exception:
                    pass

        db.execute(cur, "SELECT role, plan, COUNT(*) FROM users GROUP BY role, plan")
        user_rows = cur.fetchall()
        total_registered_users = sum(r[2] for r in user_rows)
        admin_users_count = sum(r[2] for r in user_rows if r[0] == "admin")
        mentor_users_count = sum(r[2] for r in user_rows if r[0] == "mentor")
        regular_users_count = sum(r[2] for r in user_rows if r[0] in ("user", None, ""))
        premium_users_count = sum(r[2] for r in user_rows if r[1] in ("pro", "premium", "enterprise"))
        free_users_count = max(0, total_registered_users - premium_users_count)

        db.execute(cur, "SELECT COUNT(*) FROM coding_submissions")
        c_row = cur.fetchone()
        coding_submissions_count = int(c_row[0] or 0) if c_row else 0

        # Attribute sessions only to identifiable reviewers, in chronological order.
        db.execute(cur, """
            WITH reviews AS (
                SELECT u.id, lower(u.email) AS email, MIN(e.ts) AS first_review, COUNT(*) AS review_count
                FROM users u JOIN user_events e ON e.user_id = CAST(u.id AS TEXT)
                WHERE e.event_type='resume_review_completed'
                GROUP BY u.id, lower(u.email)
            )
            SELECT COUNT(DISTINCT r.id), COUNT(DISTINCT CASE WHEN i.session_id IS NOT NULL THEN r.id END),
                   COUNT(DISTINCT CASE WHEN i.finished=1 THEN r.id END),
                   (SELECT COALESCE(SUM(review_count), 0) FROM reviews)
            FROM reviews r LEFT JOIN interview_sessions i
              ON lower(i.user_email)=r.email AND i.created_at >= r.first_review
        """)
        reviewed, started, finished, linked_reviews = cur.fetchone()
        conversion = dict(resume_reviews=reviewed, interview_started=started, interview_completed=finished)
        conv_rates = {
            "resume_to_interview": round(100 * started / reviewed, 1) if reviewed else 0,
            "interview_complete_rate": round(100 * finished / started, 1) if started else 0,
        }

        midnight = int(datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0).timestamp())
        week = 7 * 86400
        db.execute(cur, """SELECT COUNT(*), COUNT(CASE WHEN ts >= ? THEN 1 END)
                           FROM user_events WHERE ts >= ? AND ts < ?""",
                   (midnight - week, midnight - 2 * week, midnight))
        combined, recent = cur.fetchone()
        prior = combined - recent
        comparison = {"recent": recent, "prior": prior,
                      "change": round(100 * (recent - prior) / prior, 1) if prior else None}

        total_actions = max(1, resume_reviews + interview_completed + roadmap_generated + coding_submissions_count + total_bookings)
        tool_share = {
            "resume": round((resume_reviews / total_actions) * 100, 1),
            "interview": round((interview_completed / total_actions) * 100, 1),
            "roadmap": round((roadmap_generated / total_actions) * 100, 1),
            "coding": round((coding_submissions_count / total_actions) * 100, 1),
            "mentorship": round((total_bookings / total_actions) * 100, 1),
        }

        user_tier_share = {
            "free": round((free_users_count / max(1, total_registered_users)) * 100, 1) if total_registered_users else 0.0,
            "pro": round((premium_users_count / max(1, total_registered_users)) * 100, 1) if total_registered_users else 0.0,
            "admin": round((admin_users_count / max(1, total_registered_users)) * 100, 1) if total_registered_users else 0.0,
        }

        activity_trend = _build_7d_activity_trend(cur, int(now) - (7 * 86400))

        db.execute(
            cur,
            "SELECT feature, model_name, success, latency_ms, fallback_used, error_message, ts FROM model_health ORDER BY ts DESC LIMIT 50",
        )
        model_rows = cur.fetchall()
        model_checked = len(model_rows)
        if model_checked:
            success_rate = round((sum(1 for r in model_rows if r[2] == 1) / model_checked) * 100, 1)
            avg_latency = round(sum(float(r[3] or 0) for r in model_rows) / model_checked, 1)
            fallback_rate = round((sum(1 for r in model_rows if r[4] == 1) / model_checked) * 100, 1)
        else:
            success_rate = 0.0
            avg_latency = 0.0
            fallback_rate = 0.0

        db.execute(cur, "SELECT id, ts, source, severity, message, status FROM feedback_queue ORDER BY ts DESC LIMIT 50")
        feedback = cur.fetchall()
        db.execute(cur, "SELECT id, ts, level, event_type, payload FROM safety_events ORDER BY ts DESC LIMIT 30")
        safety = cur.fetchall()
        db.execute(cur, "SELECT feature, prompt_version, model_name, enabled, updated_ts FROM experiments ORDER BY feature")
        experiments = cur.fetchall()
        db.execute(cur, "SELECT experiment_name, variant_a, variant_b, winner, updated_ts FROM ab_tests ORDER BY experiment_name")
        ab_tests = cur.fetchall()
        db.execute(cur, "SELECT ts, actor, action, details FROM audit_logs ORDER BY ts DESC LIMIT 60")
        audit = cur.fetchall()
        db.execute(cur, "SELECT COUNT(*), COALESCE(SUM(CASE WHEN status='open' THEN 1 ELSE 0 END), 0) FROM feedback_queue")
        fb_totals = cur.fetchone() or (0, 0)
        feedback_total = int(fb_totals[0] or 0)
        feedback_open = int(fb_totals[1] or 0)
        db.execute(cur, "SELECT COUNT(*) FROM safety_events")
        safety_total = int((cur.fetchone() or (0,))[0] or 0)
        db.execute(cur, "SELECT COUNT(*) FROM audit_logs")
        audit_total = int((cur.fetchone() or (0,))[0] or 0)
        db.execute(
            cur,
            "SELECT cohort, COUNT(*) FROM user_events WHERE event_type='resume_review_completed' GROUP BY cohort ORDER BY COUNT(*) DESC",
        )
        cohorts = cur.fetchall()
        db.execute(
            cur,
            """
            SELECT m.metric_name, m.metric_value, m.note, m.ts
            FROM mentor_ops m
            INNER JOIN (
                SELECT metric_name, MAX(ts) AS max_ts
                FROM mentor_ops
                GROUP BY metric_name
            ) latest ON latest.metric_name = m.metric_name AND latest.max_ts = m.ts
            ORDER BY m.id DESC
            """,
        )

        mentor_default = {
            name: {"value": 0, "note": "No data", "ts": 0}
            for name in ("calendar_load_pct", "no_show_rate_pct", "mentor_quality_score", "reschedule_rate_pct")
        }
        seen_metrics: set[str] = set()
        for name, val, note, ts in cur.fetchall():
            if name in seen_metrics:
                continue
            seen_metrics.add(name)
            mentor_default[name] = {"value": val, "note": note, "ts": ts}
    finally:
        conn.close()

    result = {
        "kpis": {
            "total_bookings": total_bookings,
            "unique_users": unique_users,
            "today_bookings": today_bookings,
            "resume_reviews": resume_reviews,
            "interview_completed": interview_completed,
            "roadmap_generated": roadmap_generated,
            "total_users": total_registered_users,
            "admin_users": admin_users_count,
            "pro_users": premium_users_count,
            "coding_submissions": coding_submissions_count,
            "product_feedback_new": product_feedback_new,
            "product_feedback_total": product_feedback_total,
        },
        "user_stats": {
            "total": total_registered_users,
            "admins": admin_users_count,
            "mentors": mentor_users_count,
            "regular": regular_users_count,
            "premium": premium_users_count,
            "free": free_users_count,
        },
        "conversion": conversion,
        "linked_reviews": int(linked_reviews),
        "comparison": comparison,
        "conv_rates": conv_rates,
        "conv_classes": _pct_width_classes(conv_rates),
        "tool_share": tool_share,
        "tool_classes": _pct_width_classes(tool_share),
        "user_tier_share": user_tier_share,
        "user_tier_classes": _pct_width_classes(user_tier_share),
        "activity_trend": activity_trend,
        "model_health": {
            "success_rate": success_rate,
            "avg_latency_ms": avg_latency,
            "fallback_rate": fallback_rate,
            "total_checked": model_checked,
            "recent": model_rows,
        },
        "feedback_queue": feedback,
        "feedback_total": feedback_total,
        "feedback_open": feedback_open,
        "safety_events": safety,
        "safety_total": safety_total,
        "audit_total": audit_total,
        "experiments": experiments,
        "ab_tests": ab_tests,
        "audit_logs": audit,
        "cohorts": cohorts,
        "mentor_ops": mentor_default,
        "bookings": bookings,
    }
    _last_dashboard_cache["ts"] = now
    _last_dashboard_cache["payload"] = result
    return result


def get_admin_users_list(search: str = "", role_filter: str = "", limit: int = 100, offset: int = 0) -> list[dict[str, Any]]:
    """Retrieves registered users for the admin user management interface."""
    query = "SELECT id, full_name, email, role, plan, created_ts, premium_since, premium_expires_ts FROM users WHERE 1=1"
    params = []
    if search:
        s = f"%{search.strip().lower()}%"
        query += " AND (LOWER(email) LIKE ? OR LOWER(full_name) LIKE ?)"
        params.extend([s, s])
    if role_filter and role_filter in ("admin", "user", "mentor"):
        query += " AND role = ?"
        params.append(role_filter)
    query += " ORDER BY id DESC LIMIT ? OFFSET ?"
    params.extend([limit, offset])

    rows = _fetchall(query, tuple(params))
    users = []
    for r in rows:
        created_dt = datetime.fromtimestamp(int(r[5] or 0), tz=timezone.utc).strftime("%Y-%m-%d %H:%M UTC") if r[5] else "N/A"
        users.append({
            "id": r[0],
            "full_name": r[1] or "Unknown",
            "email": r[2] or "",
            "role": r[3] or "user",
            "plan": r[4] or "free",
            "created_ts": r[5] or 0,
            "created_date": created_dt,
            "premium_since": r[6] or 0,
            "premium_expires_ts": r[7] or 0,
        })
    return users


def get_admin_users_count(search: str = "", role_filter: str = "") -> int:
    """Counts registered users for the admin user management interface."""
    query = "SELECT COUNT(*) FROM users WHERE 1=1"
    params = []
    if search:
        s = f"%{search.strip().lower()}%"
        query += " AND (LOWER(email) LIKE ? OR LOWER(full_name) LIKE ?)"
        params.extend([s, s])
    if role_filter and role_filter in ("admin", "user", "mentor"):
        query += " AND role = ?"
        params.append(role_filter)
    rows = _fetchall(query, tuple(params))
    return int(rows[0][0]) if rows else 0


def update_user_role(user_id: int, new_role: str, actor: str) -> tuple[bool, str]:
    """Promotes or demotes a user's role and logs an audit trail event."""
    if new_role not in ("admin", "user", "mentor"):
        return False, "Invalid role specified."

    conn = _conn()
    try:
        cur = conn.cursor()
        db.execute(cur, "SELECT id, email, role FROM users WHERE id = ?", (user_id,))
        target = cur.fetchone()
        if not target:
            return False, "User not found."

        old_role = target[2] or "user"
        target_email = target[1]

        if old_role == "admin" and new_role != "admin":
            db.execute(cur, "SELECT COUNT(*) FROM users WHERE role = 'admin'")
            admin_count = (cur.fetchone() or [0])[0]
            if admin_count <= 1:
                return False, "Cannot demote the last administrator."

        db.execute(cur, "UPDATE users SET role = ? WHERE id = ?", (new_role, user_id))
        conn.commit()
    finally:
        conn.close()

    log_audit(actor, "user_role_change", f"user_id={user_id},email={target_email},old_role={old_role},new_role={new_role}")
    return True, f"Successfully updated role of {target_email} from {old_role} to {new_role}."


def export_all_json(bookings: list[tuple]) -> str:
    payload = dashboard_payload(bookings)
    return json.dumps(payload, indent=2)


def export_all_csv(bookings: list[tuple]) -> str:
    out = io.StringIO()
    writer = csv.writer(out)
    headers = [
        "booking_id",
        "name",
        "email",
        "topic",
        "datetime",
        "link",
        "outcome",
        "context_notes",
        "brief",
        "mentor_email",
        "status",
        "timezone",
    ]
    writer.writerow(headers)
    for b in bookings:
        row = list(b[: len(headers)])
        if len(row) < len(headers):
            row.extend([""] * (len(headers) - len(row)))
        writer.writerow(row)
    writer.writerow([])
    writer.writerow(["event_type", "count"])
    rows = _fetchall("SELECT event_type, COUNT(*) FROM user_events GROUP BY event_type ORDER BY COUNT(*) DESC")
    for r in rows:
        writer.writerow([r[0], r[1]])
    return out.getvalue()


def set_setting(key: str, value: str) -> None:
    conn = _conn()
    try:
        cur = conn.cursor()
        db.execute(
            cur,
            """
            INSERT INTO admin_settings(key,value,updated_ts)
            VALUES (?,?,?)
            ON CONFLICT(key) DO UPDATE SET
                value=excluded.value,
                updated_ts=excluded.updated_ts
            """,
            (key, value, _now()),
        )
        conn.commit()
    finally:
        conn.close()


def get_setting(key: str, default: str = "") -> str:
    rows = _fetchall("SELECT value FROM admin_settings WHERE key=?", (key,))
    if not rows:
        return default
    return str(rows[0][0] or default)


def get_periodic_report(period: str = "daily", start=None, end=None) -> dict[str, Any]:
    """Generates time-aggregated metrics partitioned by daily, monthly, or yearly intervals."""
    period = (period or "daily").lower().strip()
    if period not in ("daily", "monthly", "yearly"):
        period = "daily"

    now_dt = datetime.now(timezone.utc)
    intervals = []
    interval_map = {}

    if period == "daily":
        if start and end:
            now_dt = datetime.combine(end, datetime.min.time(), tzinfo=timezone.utc)
        days = (end - start).days + 1 if start and end else 14
        for i in range(days - 1, -1, -1):
            day_dt = now_dt - timedelta(days=i)
            key = day_dt.strftime("%Y-%m-%d")
            label = day_dt.strftime("%b %d")
            intervals.append(key)
            interval_map[key] = {
                "key": key,
                "label": label,
                "signups": 0,
                "resumes": 0,
                "interviews": 0,
                "bookings": 0,
                "coding": 0,
                "events": 0,
                "bar_pct": 5,
                "bar_class": "h-pct-5",
            }
        min_ts = int(datetime.strptime(intervals[0], "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp())
        fmt_key = "%Y-%m-%d"

    elif period == "monthly":
        # 12-month rolling window
        year = now_dt.year
        month = now_dt.month
        for i in range(11, -1, -1):
            m = month - i
            y = year
            while m <= 0:
                m += 12
                y -= 1
            key = f"{y:04d}-{m:02d}"
            label = datetime(y, m, 1).strftime("%b %Y")
            intervals.append(key)
            interval_map[key] = {
                "key": key,
                "label": label,
                "signups": 0,
                "resumes": 0,
                "interviews": 0,
                "bookings": 0,
                "coding": 0,
                "events": 0,
                "bar_pct": 5,
                "bar_class": "h-pct-5",
            }
        earliest_month = intervals[0]
        ey, em = map(int, earliest_month.split("-"))
        min_ts = int(datetime(ey, em, 1, tzinfo=timezone.utc).timestamp())
        fmt_key = "%Y-%m"

    else:
        # Yearly window (last 5 calendar years)
        current_year = now_dt.year
        for y in range(current_year - 4, current_year + 1):
            key = str(y)
            intervals.append(key)
            interval_map[key] = {
                "key": key,
                "label": str(y),
                "signups": 0,
                "resumes": 0,
                "interviews": 0,
                "bookings": 0,
                "coding": 0,
                "events": 0,
                "bar_pct": 5,
                "bar_class": "h-pct-5",
            }
        min_ts = int(datetime(current_year - 4, 1, 1, tzinfo=timezone.utc).timestamp())
        fmt_key = "%Y"

    conn = _conn()
    cur = conn.cursor()
    try:
        until = int(now_dt.timestamp()) + 86400 if end and start else int(time.time()) + 1
        # 1. user_events aggregation (count interview_started once to avoid double-counting start+complete)
        db.execute(cur, "SELECT ts, event_type FROM user_events WHERE ts >= ? AND ts < ?", (min_ts, until))
        for ts, ev_type in cur.fetchall():
            k = datetime.fromtimestamp(int(ts or 0), tz=timezone.utc).strftime(fmt_key)
            if k in interval_map:
                interval_map[k]["events"] += 1
                if ev_type == "resume_review_completed":
                    interval_map[k]["resumes"] += 1
                elif ev_type == "interview_started":
                    interval_map[k]["interviews"] += 1
                elif ev_type == "mentor_booking_created":
                    interval_map[k]["bookings"] += 1

        # 2. users (signups)
        db.execute(cur, "SELECT created_ts FROM users WHERE created_ts >= ? AND created_ts < ?", (min_ts, until))
        for (u_ts,) in cur.fetchall():
            k = datetime.fromtimestamp(int(u_ts or 0), tz=timezone.utc).strftime(fmt_key)
            if k in interval_map:
                interval_map[k]["signups"] += 1

        # 3. coding_submissions (use schema-aware timestamp column)
        try:
            from services.coding.coding_platform import submission_ts_column

            ts_col = submission_ts_column(conn)
            if ts_col in ("created_ts", "ts"):
                db.execute(cur, f"SELECT {ts_col} FROM coding_submissions WHERE {ts_col} >= ? AND {ts_col} < ?", (min_ts, until))
                for (c_ts,) in cur.fetchall():
                    k = datetime.fromtimestamp(int(c_ts or 0), tz=timezone.utc).strftime(fmt_key)
                    if k in interval_map:
                        interval_map[k]["coding"] += 1
        except Exception:
            if db.is_postgres():
                try:
                    conn.rollback()
                except Exception:
                    pass
    finally:
        conn.close()

    series = [interval_map[k] for k in intervals]
    max_events = max(1, max([s["events"] for s in series]))
    for s in series:
        activity_sum = s["events"]
        pct = round(100 * activity_sum / max_events, 2)
        s["bar_pct"] = pct
        pct_cls = min(100, max(5, round(pct / 5) * 5))
        s["bar_class"] = f"h-pct-{pct_cls}"

    totals = {
        "signups": sum(s["signups"] for s in series),
        "resumes": sum(s["resumes"] for s in series),
        "interviews": sum(s["interviews"] for s in series),
        "bookings": sum(s["bookings"] for s in series),
        "coding": sum(s["coding"] for s in series),
        "events": sum(s["events"] for s in series),
    }

    return {
        "period": period,
        "title": f"{period.capitalize()} Performance Report",
        "intervals": series,
        "totals": totals,
    }


def export_periodic_report_csv(period: str = "daily", start=None, end=None) -> str:
    """Exports structured periodic report as formatted CSV."""
    report = get_periodic_report(period, start, end)
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["Period Interval", "New Signups", "Resume Audits", "Interview Starts", "Booking Events", "Coding Practice", "Total Platform Events"])
    for row in report["intervals"]:
        writer.writerow([
            row["key"],
            row["signups"],
            row["resumes"],
            row["interviews"],
            row["bookings"],
            row["coding"],
            row["events"],
        ])
    writer.writerow([])
    writer.writerow([
        "TOTAL",
        report["totals"]["signups"],
        report["totals"]["resumes"],
        report["totals"]["interviews"],
        report["totals"]["bookings"],
        report["totals"]["coding"],
        report["totals"]["events"],
    ])
    return out.getvalue()


def export_periodic_report_json(period: str = "daily", start=None, end=None) -> str:
    """Exports structured periodic report as formatted JSON."""
    report = get_periodic_report(period, start, end)
    return json.dumps(report, indent=2)


def _async_record_traffic(
    ip: str,
    country: str,
    region: str,
    city: str,
    path: str,
    method: str,
    status_code: int,
    user_agent: str,
    user_id: str,
) -> None:
    try:
        conn = _conn()
        try:
            cur = conn.cursor()
            db.execute(
                cur,
                """
                INSERT INTO visitor_traffic(ts, ip, country, region, city, path, method, status_code, user_agent, user_id)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    _now(),
                    (ip or "unknown")[:64],
                    (country or "Unknown")[:64],
                    (region or "Unknown")[:64],
                    (city or "Unknown")[:128],
                    (path or "/")[:255],
                    (method or "GET")[:10],
                    int(status_code or 200),
                    (user_agent or "")[:255],
                    (user_id or "anonymous")[:64],
                ),
            )
            conn.commit()
        finally:
            conn.close()
    except Exception:
        pass


def record_visitor_traffic(
    ip: str,
    country: str = "Unknown",
    region: str = "Unknown",
    city: str = "Unknown",
    path: str = "/",
    method: str = "GET",
    status_code: int = 200,
    user_agent: str = "",
    user_id: str = "anonymous",
) -> None:
    """
    Log client request traffic asynchronously with real IP and geographic metadata.
    """
    if db.is_testing() or _is_serverless():
        _async_record_traffic(ip, country, region, city, path, method, status_code, user_agent, user_id)
        return

    t = threading.Thread(
        target=_async_record_traffic,
        args=(ip, country, region, city, path, method, status_code, user_agent, user_id),
        daemon=True,
    )
    t.start()


_visitor_analytics_cache: dict[str, Any] = {}


_BOT_UA_MARKERS = (
    "bot", "crawl", "spider", "slurp", "bingpreview", "googlebot",
    "yandex", "duckduck", "curl/", "python-", "wget/", "headless",
    "lighthouse", "uptimerobot", "monitor", "ahrefs", "semrush",
)
_SCANNER_PATH_PREFIXES = ("/wp-admin", "/wp-login", "/wp-content", "/xmlrpc", "/.git", "/.env", "/cgi-bin")
_SCANNER_PATH_SUFFIXES = (".php", ".env", ".asp", ".aspx", ".jsp", ".bak", ".sql")


def is_bot_ua(user_agent: str) -> bool:
    ua = (user_agent or "").lower()
    if not ua:
        return False
    return any(m in ua for m in _BOT_UA_MARKERS)


def is_scanner_probe_path(path: str) -> bool:
    p = (path or "").lower()
    return p.startswith(_SCANNER_PATH_PREFIXES) or p.endswith(_SCANNER_PATH_SUFFIXES)


def _bot_sql_clause(col: str = "user_agent") -> tuple[str, tuple]:
    conds = " OR ".join(f"LOWER(COALESCE({col}, '')) LIKE ?" for _ in _BOT_UA_MARKERS)
    return f"({conds})", tuple(f"%{m}%" for m in _BOT_UA_MARKERS)


_DISPLAY_EXCLUDED_PATTERNS = (
    "/api/%",
    "/admin%",
    "/static/%",
    "/coding/api/%",
    "%.pdf",
    "%.php",
    "%.env",
    "%.xml",
    "%.txt",
    "%.ico",
    "%.js",
    "%.css",
)


def _display_route_sql_clause(col: str = "path") -> tuple[str, tuple]:
    clause = " AND ".join(f"LOWER({col}) NOT LIKE ?" for _ in _DISPLAY_EXCLUDED_PATTERNS)
    return clause, _DISPLAY_EXCLUDED_PATTERNS


def prune_old_visitor_traffic(retention_days: int = 30) -> int:
    """Delete raw visitor_traffic rows older than retention_days (clamped 7..365)."""
    days = max(7, min(365, int(retention_days or 30)))
    cutoff = _now() - (days * 86400)
    conn = _conn()
    try:
        cur = conn.cursor()
        db.execute(cur, "DELETE FROM visitor_traffic WHERE ts < ?", (cutoff,))
        deleted = int(cur.rowcount or 0)
        conn.commit()
    finally:
        conn.close()
    _visitor_analytics_cache.clear()
    return deleted


_TRAFFIC_RANGE_SECONDS = {
    "24h": 86400,
    "7d": 7 * 86400,
    "30d": 30 * 86400,
}


def _normalize_traffic_filters(
    search_ip: str = "",
    range_key: str = "all",
    country: str = "",
    status_group: str = "",
    traffic_type: str = "all",
    method: str = "",
    limit: int = 50,
    page: int = 1,
) -> dict[str, Any]:
    rk = (range_key or "all").strip().lower()
    if rk not in ("24h", "7d", "30d", "all"):
        rk = "all"
    sg = (status_group or "").strip().lower()
    if sg not in ("", "2xx", "3xx", "4xx", "5xx"):
        sg = ""
    tt = (traffic_type or "all").strip().lower()
    if tt not in ("all", "human", "bot", "admin", "signed_in"):
        tt = "all"
    meth = (method or "").strip().upper()
    if meth not in ("", "GET", "POST", "PUT", "PATCH", "DELETE", "HEAD"):
        meth = ""
    ctry = (country or "").strip().upper()[:16]
    try:
        lim = int(limit or 50)
    except (TypeError, ValueError):
        lim = 50
    lim = max(10, min(250, lim))
    try:
        page_no = int(page or 1)
    except (TypeError, ValueError):
        page_no = 1
    page_no = max(1, page_no)
    return {
        "q": (search_ip or "").strip()[:120],
        "range": rk,
        "country": ctry,
        "status": sg,
        "type": tt,
        "method": meth,
        "limit": lim,
        "page": page_no,
    }


def _build_traffic_where(
    filters: dict[str, Any],
    now_ts: int,
    include_log_facets: bool = True,
) -> tuple[str, tuple]:
    """Build parameterized SQL WHERE clause with zero raw % literals (psycopg safe)."""
    clauses: list[str] = []
    params: list[Any] = []

    range_sec = _TRAFFIC_RANGE_SECONDS.get(filters["range"])
    if range_sec:
        clauses.append("ts >= ?")
        params.append(now_ts - range_sec)

    if filters["country"]:
        clauses.append("UPPER(COALESCE(country, '')) = ?")
        params.append(filters["country"])

    if include_log_facets:
        q = filters["q"]
        if q:
            like_p = f"%{q.lower()}%"
            clauses.append(
                "(LOWER(COALESCE(ip, '')) LIKE ? OR LOWER(COALESCE(country, '')) LIKE ? "
                "OR LOWER(COALESCE(city, '')) LIKE ? OR LOWER(COALESCE(path, '')) LIKE ? "
                "OR LOWER(COALESCE(user_id, '')) LIKE ? "
                "OR COALESCE(user_id, '') IN (SELECT CAST(u.id AS TEXT) FROM users u "
                "WHERE LOWER(COALESCE(u.full_name, '')) LIKE ? OR LOWER(u.email) LIKE ?) "
                "OR LOWER(COALESCE(user_id, '')) IN (SELECT LOWER(u.email) FROM users u "
                "WHERE LOWER(COALESCE(u.full_name, '')) LIKE ? OR LOWER(u.email) LIKE ?))"
            )
            params.extend([like_p] * 9)

        sg = filters["status"]
        if sg == "2xx":
            clauses.append("COALESCE(status_code, 200) BETWEEN 200 AND 299")
        elif sg == "3xx":
            clauses.append("COALESCE(status_code, 200) BETWEEN 300 AND 399")
        elif sg == "4xx":
            clauses.append("COALESCE(status_code, 200) BETWEEN 400 AND 499")
        elif sg == "5xx":
            clauses.append("COALESCE(status_code, 200) >= 500")

        if filters["method"]:
            clauses.append("UPPER(COALESCE(method, 'GET')) = ?")
            params.append(filters["method"])

        tt = filters["type"]
        if tt == "human":
            bot_sql, bot_params = _bot_sql_clause("user_agent")
            clauses.append(f"(NOT {bot_sql} AND COALESCE(status_code, 200) < 400 AND path NOT LIKE ?)")
            params.extend(bot_params)
            params.append("/admin%")
        elif tt == "bot":
            bot_sql, bot_params = _bot_sql_clause("user_agent")
            clauses.append(bot_sql)
            params.extend(bot_params)
        elif tt == "admin":
            clauses.append("path LIKE ?")
            params.append("/admin%")
        elif tt == "signed_in":
            clauses.append("COALESCE(user_id, 'anonymous') NOT IN ('', 'anonymous')")

    if not clauses:
        return "1=1", ()
    return " AND ".join(clauses), tuple(params)


def get_visitor_traffic_analytics(
    search_ip: str = "",
    limit: int = 50,
    range_key: str = "all",
    country: str = "",
    status_group: str = "",
    traffic_type: str = "all",
    method: str = "",
    page: int = 1,
    refresh: bool = False,
) -> dict[str, Any]:
    """
    Aggregates visitor traffic, unique visitor IPs, top countries/cities, and granular access log
    using SQL-side aggregations. Separates bot crawlers, /admin hits, and 4xx/5xx probes from human metrics.
    """
    now = _now()
    filters = _normalize_traffic_filters(
        search_ip=search_ip,
        range_key=range_key,
        country=country,
        status_group=status_group,
        traffic_type=traffic_type,
        method=method,
        limit=limit,
        page=page,
    )
    cache_key = (
        f"{filters['q']}:{filters['range']}:{filters['country']}:"
        f"{filters['status']}:{filters['type']}:{filters['method']}:{filters['limit']}:{filters['page']}"
    )
    if (
        not refresh
        and not db.is_testing()
        and cache_key in _visitor_analytics_cache
        and (now - _visitor_analytics_cache[cache_key]["ts"] < 10)
    ):
        return _visitor_analytics_cache[cache_key]["data"]

    conn = _conn()
    try:
        cur = conn.cursor()
        today_start = int(
            datetime.fromtimestamp(now, tz=timezone.utc)
            .replace(hour=0, minute=0, second=0, microsecond=0)
            .timestamp()
        )
        week_ago = now - 7 * 86400
        month_ago = now - 30 * 86400

        bot_sql, bot_params = _bot_sql_clause("user_agent")
        human_cond = f"(NOT {bot_sql} AND COALESCE(status_code, 200) < 400 AND path NOT LIKE ?)"
        human_params = bot_params + ("/admin%",)
        route_sql, route_params = _display_route_sql_clause("path")
        # Every metric on the page uses the same active filter as the access log.
        log_where, log_params = _build_traffic_where(filters, now, include_log_facets=True)

        # 0. Available countries for the filter dropdown (lightweight distinct query)
        db.execute(
            cur,
            """
            SELECT DISTINCT UPPER(country) AS c
            FROM visitor_traffic
            WHERE country IS NOT NULL AND country NOT IN ('Unknown', '')
            ORDER BY c ASC
            LIMIT 100
            """,
        )
        available_countries = [str(r[0]) for r in cur.fetchall() if r[0]]

        # 1. Consolidated KPI aggregation inside SQL (avoids loading all rows into Python)
        db.execute(
            cur,
            f"""
            SELECT
                COUNT(*),
                COALESCE(SUM(CASE WHEN {bot_sql} THEN 1 ELSE 0 END), 0),
                COALESCE(SUM(CASE WHEN COALESCE(status_code, 200) >= 400 THEN 1 ELSE 0 END), 0),
                COALESCE(SUM(CASE WHEN {human_cond} THEN 1 ELSE 0 END), 0),
                COUNT(DISTINCT CASE WHEN {human_cond} THEN ip ELSE NULL END),
                COUNT(DISTINCT CASE WHEN {human_cond} AND ts >= ? THEN ip ELSE NULL END),
                COUNT(DISTINCT CASE WHEN {human_cond} AND ts >= ? THEN ip ELSE NULL END),
                COUNT(DISTINCT CASE WHEN {human_cond} AND ts >= ? THEN ip ELSE NULL END),
                COUNT(DISTINCT CASE WHEN {human_cond} AND country NOT IN ('Unknown', '') THEN country ELSE NULL END)
            FROM visitor_traffic
            WHERE {log_where}
            """,
            bot_params
            + human_params
            + human_params
            + human_params + (today_start,)
            + human_params + (week_ago,)
            + human_params + (month_ago,)
            + human_params
            + log_params,
        )
        row = cur.fetchone() or (0, 0, 0, 0, 0, 0, 0, 0, 0)
        total_hits = int(row[0] or 0)
        bot_hits = int(row[1] or 0)
        error_hits = int(row[2] or 0)
        human_hits = int(row[3] or 0)
        unique_ips_total = int(row[4] or 0)
        unique_ips_today = int(row[5] or 0)
        unique_ips_week = int(row[6] or 0)
        unique_ips_month = int(row[7] or 0)
        unique_countries = int(row[8] or 0)

        # 2. Top Countries (human only)
        db.execute(
            cur,
            f"""
            SELECT country, COUNT(DISTINCT ip) AS unique_ips, COUNT(*) AS hits
            FROM visitor_traffic
            WHERE {log_where} AND {human_cond} AND country NOT IN ('Unknown', '')
            GROUP BY country
            ORDER BY unique_ips DESC, hits DESC
            LIMIT 10
            """,
            log_params + human_params,
        )
        top_countries = [
            {"country": r[0], "unique_ips": int(r[1]), "hits": int(r[2])}
            for r in cur.fetchall()
        ]

        # 3. Top Cities (human only)
        db.execute(
            cur,
            f"""
            SELECT city, country, COUNT(DISTINCT ip) AS unique_ips, COUNT(*) AS hits
            FROM visitor_traffic
            WHERE {log_where} AND {human_cond} AND city NOT IN ('Unknown', '') AND country NOT IN ('Unknown', '')
            GROUP BY city, country
            ORDER BY unique_ips DESC, hits DESC
            LIMIT 10
            """,
            log_params + human_params,
        )
        top_cities = [
            {"city": r[0], "country": r[1], "unique_ips": int(r[2]), "hits": int(r[3])}
            for r in cur.fetchall()
        ]

        # 4. Top Visited Pages (human 2xx/3xx display routes only)
        db.execute(
            cur,
            f"""
            SELECT path, COUNT(DISTINCT ip) AS unique_ips, COUNT(*) AS hits
            FROM visitor_traffic
            WHERE {log_where} AND {human_cond} AND {route_sql}
            GROUP BY path
            ORDER BY hits DESC, unique_ips DESC
            LIMIT 10
            """,
            log_params + human_params + route_params,
        )
        top_paths = [
            {"path": r[0], "unique_ips": int(r[1]), "hits": int(r[2])}
            for r in cur.fetchall()
        ]

        # 5. Recent Visitor Access Log (respects all active filters, newest first, paged)
        # Fetch page rows and the filtered total in one query via a window count.
        page = filters["page"]
        offset = (page - 1) * filters["limit"]
        log_sql = f"""
            SELECT ts, ip, country, region, city, path, method, status_code, user_agent, user_id,
                   COUNT(*) OVER() AS total_rows
            FROM visitor_traffic
            WHERE {log_where}
            ORDER BY ts DESC, id DESC
            LIMIT ? OFFSET ?
        """
        db.execute(cur, log_sql, log_params + (filters["limit"], offset))
        log_rows = cur.fetchall()
        if not log_rows and page > 1:
            # Requested page is past the end: count rows, then load the last page.
            db.execute(cur, f"SELECT COUNT(*) FROM visitor_traffic WHERE {log_where}", log_params)
            count_row = cur.fetchone()
            total_rows = int(count_row[0] or 0) if count_row else 0
            last_page = max(1, (total_rows + filters["limit"] - 1) // filters["limit"])
            page = min(page, last_page)
            offset = (page - 1) * filters["limit"]
            db.execute(cur, log_sql, log_params + (filters["limit"], offset))
            log_rows = cur.fetchall()
        total_rows = int(log_rows[0][10] or 0) if log_rows else 0
        log_rows = [r[:10] for r in log_rows]
        filters["page"] = page
        total_pages = max(1, (total_rows + filters["limit"] - 1) // filters["limit"]) if total_rows else 0
        raw_user_ids = {
            str(r[9] or "").strip()
            for r in log_rows
            if str(r[9] or "").strip() not in ("", "anonymous")
        }
        user_lookup: dict[str, dict[str, str]] = {}
        if raw_user_ids:
            try:
                num_ids = sorted(uid for uid in raw_user_ids if uid.lstrip("-").isdigit())
                emails = sorted({uid.lower() for uid in raw_user_ids if not uid.lstrip("-").isdigit()})
                ors: list[str] = []
                user_params: list[Any] = []
                if num_ids:
                    ors.append(f"CAST(id AS TEXT) IN ({','.join('?' for _ in num_ids)})")
                    user_params.extend(num_ids)
                if emails:
                    ors.append(f"LOWER(email) IN ({','.join('?' for _ in emails)})")
                    user_params.extend(emails)
                if ors:
                    db.execute(cur, f"SELECT id, full_name, email FROM users WHERE {' OR '.join(ors)}", tuple(user_params))
                    for uid_row in cur.fetchall():
                        info = {
                            "name": (uid_row[1] or "").strip(),
                            "email": (uid_row[2] or "").strip(),
                        }
                        user_lookup[str(uid_row[0])] = info
                        if info["email"]:
                            user_lookup[info["email"].lower()] = info
            except Exception:
                user_lookup = {}

        recent_visitors = []
        for r in log_rows:
            dt_str = datetime.fromtimestamp(int(r[0]), tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
            uid = str(r[9] or "").strip() or "anonymous"
            if uid == "anonymous":
                user_name, user_email, user_label = "", "", "Guest"
            else:
                info = user_lookup.get(uid) or user_lookup.get(uid.lower()) or {}
                user_name = info.get("name", "")
                user_email = info.get("email", "")
                user_label = user_name or user_email or uid
            recent_visitors.append({
                "ts": int(r[0]),
                "ts_str": dt_str,
                "ip": r[1],
                "country": r[2] or "Unknown",
                "region": r[3] or "Unknown",
                "city": r[4] or "Unknown",
                "path": r[5] or "/",
                "method": r[6] or "GET",
                "status_code": int(r[7] or 200),
                "user_agent": r[8] or "",
                "user_id": uid,
                "user_name": user_name,
                "user_email": user_email,
                "user_label": user_label,
                "user_initial": (user_name or user_email or uid)[:1].upper(),
                "is_signed_in": uid != "anonymous",
            })
    finally:
        conn.close()

    active_filter_count = sum(
        1
        for active in (
            bool(filters["q"]),
            filters["range"] != "all",
            bool(filters["country"]),
            bool(filters["status"]),
            filters["type"] != "all",
            bool(filters["method"]),
        )
        if active
    )
    refreshed_at_str = datetime.fromtimestamp(now, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    result = {
        "kpis": {
            "total_hits": total_hits,
            "human_hits": human_hits,
            "bot_hits": bot_hits,
            "error_hits": error_hits,
            "unique_ips_total": unique_ips_total,
            "unique_ips_today": unique_ips_today,
            "unique_ips_week": unique_ips_week,
            "unique_ips_month": unique_ips_month,
            "unique_countries": unique_countries,
        },
        "top_countries": top_countries,
        "top_cities": top_cities,
        "top_paths": top_paths,
        "recent_visitors": recent_visitors,
        "pagination": {
            "page": page,
            "pages": total_pages,
            "total": total_rows,
            "limit": filters["limit"],
            "start": (offset + 1) if log_rows else 0,
            "end": offset + len(log_rows),
            "has_prev": page > 1,
            "has_next": page < total_pages,
        },
        "available_countries": available_countries,
        "filters": filters,
        "active_filter_count": active_filter_count,
        "refreshed_at_str": refreshed_at_str,
        "search_query": filters["q"],
    }
    _visitor_analytics_cache[cache_key] = {"ts": now, "data": result}
    return result


def _fetch_visitor_traffic_export_rows(
    limit: int = 1000,
    search_ip: str = "",
    range_key: str = "all",
    country: str = "",
    status_group: str = "",
    traffic_type: str = "all",
    method: str = "",
) -> list[tuple]:
    now = _now()
    filters = _normalize_traffic_filters(
        search_ip=search_ip,
        range_key=range_key,
        country=country,
        status_group=status_group,
        traffic_type=traffic_type,
        method=method,
        limit=50,
    )
    log_where, log_params = _build_traffic_where(filters, now, include_log_facets=True)
    conn = _conn()
    try:
        cur = conn.cursor()
        db.execute(
            cur,
            f"""
            SELECT ts, ip, country, region, city, path, method, status_code, user_agent, user_id
            FROM visitor_traffic
            WHERE {log_where}
            ORDER BY ts DESC
            LIMIT ?
            """,
            log_params + (max(1, min(10000, int(limit or 1000))),),
        )
        return cur.fetchall()
    finally:
        conn.close()


def export_visitor_traffic_csv(
    limit: int = 1000,
    search_ip: str = "",
    range_key: str = "all",
    country: str = "",
    status_group: str = "",
    traffic_type: str = "all",
    method: str = "",
) -> str:
    """Exports visitor traffic access log to CSV format (respecting active filters)."""
    rows = _fetch_visitor_traffic_export_rows(
        limit=limit,
        search_ip=search_ip,
        range_key=range_key,
        country=country,
        status_group=status_group,
        traffic_type=traffic_type,
        method=method,
    )

    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["Timestamp_UTC", "IP", "Country", "Region", "City", "Path", "Method", "Status_Code", "User_Agent", "User_ID"])
    for r in rows:
        dt_str = datetime.fromtimestamp(int(r[0]), tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        writer.writerow([dt_str, r[1], r[2], r[3], r[4], r[5], r[6], r[7], r[8], r[9]])
    return out.getvalue()


def export_visitor_traffic_json(
    limit: int = 1000,
    search_ip: str = "",
    range_key: str = "all",
    country: str = "",
    status_group: str = "",
    traffic_type: str = "all",
    method: str = "",
) -> str:
    """Exports visitor traffic access log to JSON format (respecting active filters)."""
    rows = _fetch_visitor_traffic_export_rows(
        limit=limit,
        search_ip=search_ip,
        range_key=range_key,
        country=country,
        status_group=status_group,
        traffic_type=traffic_type,
        method=method,
    )

    records = []
    for r in rows:
        dt_str = datetime.fromtimestamp(int(r[0]), tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        records.append({
            "timestamp": dt_str,
            "ts": int(r[0]),
            "ip": r[1],
            "country": r[2],
            "region": r[3],
            "city": r[4],
            "path": r[5],
            "method": r[6],
            "status_code": int(r[7]),
            "user_agent": r[8],
            "user_id": r[9],
        })
    return json.dumps(records, indent=2)
