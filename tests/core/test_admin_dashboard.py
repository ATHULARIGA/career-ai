import time

from bs4 import BeautifulSoup
from fastapi.testclient import TestClient

import db.backend as db
from core.app import init_all_tables
from main import app
from services.analytics.admin_analytics import export_all_csv, get_periodic_report
from services.booking.booking_db import get_bookings
from services.coding.coding_platform import add_custom_problem, plagiarism_alerts


def _login_admin(monkeypatch, tmp_path) -> TestClient:
    monkeypatch.setenv("SQLITE_PATH", str(tmp_path / "admin_dash.db"))
    monkeypatch.setenv("ADMIN_USERNAME", "admin")
    monkeypatch.setenv("ADMIN_PASSWORD", "test-secret-pw")
    init_all_tables()
    client = TestClient(app, follow_redirects=False)
    res = client.post("/admin-login", data={"username": "admin", "password": "test-secret-pw"})
    assert res.status_code == 303
    # Ensure lazy tables exist
    assert client.get("/admin/feedback").status_code == 200
    assert client.get("/admin/premium").status_code == 200
    return client


def test_admin_overview_feedback_interviews_and_mentor_ops(monkeypatch, tmp_path):
    client = _login_admin(monkeypatch, tmp_path)
    now = int(time.time())
    conn = db.get_conn()
    try:
        cur = conn.cursor()
        # 2 new product_feedback items (feedback_queue remains empty)
        for i in range(2):
            db.execute(
                cur,
                "INSERT INTO product_feedback(user_email,category,rating,message,page_url,follow_up,status,admin_note,created_ts,updated_ts) VALUES (?,?,?,?,?,?,?,?,?,?)",
                (f"u{i}@example.com", "bug", 0, "Issue", "/resume", 0, "new", "", now, now),
            )
        # 1 resolved product_feedback item should not count as new
        db.execute(
            cur,
            "INSERT INTO product_feedback(user_email,category,rating,message,page_url,follow_up,status,admin_note,created_ts,updated_ts) VALUES (?,?,?,?,?,?,?,?,?,?)",
            ("done@example.com", "idea", 5, "Done", "/resume", 0, "completed", "", now, now),
        )
        # 2 interview_sessions, 1 finished (no interview_completed event in user_events)
        db.execute(
            cur,
            "INSERT INTO interview_sessions(session_id,user_email,topic,difficulty,overall_score,qa_history_json,config_json,chat_phase,finished,created_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
            ("s1", "a@example.com", "Python", "mid", 8.0, "[]", "{}", "done", 1, now),
        )
        db.execute(
            cur,
            "INSERT INTO interview_sessions(session_id,user_email,topic,difficulty,overall_score,qa_history_json,config_json,chat_phase,finished,created_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
            ("s2", "a@example.com", "Python", "mid", 0.0, "[]", "{}", "warmup", 0, now),
        )
        # 25 rows of calendar_load_pct newer than mentor_quality_score must not hide mentor_quality_score
        db.execute(cur, "INSERT INTO mentor_ops(ts,metric_name,metric_value,note) VALUES (?,?,?,?)", (now - 1000, "mentor_quality_score", 9.2, "old"))
        for i in range(25):
            db.execute(cur, "INSERT INTO mentor_ops(ts,metric_name,metric_value,note) VALUES (?,?,?,?)", (now + i, "calendar_load_pct", 50 + i, "new"))
        conn.commit()
    finally:
        conn.close()

    res = client.get("/admin")
    assert res.status_code == 200
    soup = BeautifulSoup(res.text, "html.parser")
    fb_card = soup.select_one(".adm-alert-card-warning").get_text(" ", strip=True)
    assert "2 new items to review" in fb_card
    assert "9.2/10" in res.text
    assert "74.0%" in res.text
    assert "Top Resume Experience Cohorts" in res.text

    # Mock interviews KPI counts finished session (1)
    kpis = {card.select_one(".adm-kpi-label").get_text(strip=True): card.select_one(".adm-kpi-val").get_text(strip=True) for card in soup.select(".adm-kpi-card")}
    assert kpis["MOCK INTERVIEWS"] == "1"


def test_admin_users_shows_real_zero_counts(monkeypatch, tmp_path):
    client = _login_admin(monkeypatch, tmp_path)
    res = client.get("/admin/users")
    assert res.status_code == 200
    soup = BeautifulSoup(res.text, "html.parser")
    kpis = [el.get_text(strip=True) for el in soup.select(".adm-kpi-val")]
    assert kpis == ["0", "0", "0", "0"]


def test_admin_coding_difficulty_runs_and_plagiarism(monkeypatch, tmp_path):
    client = _login_admin(monkeypatch, tmp_path)
    now = int(time.time())
    conn = db.get_conn()
    try:
        cur = conn.cursor()
        db.execute(
            cur,
            "INSERT INTO coding_submissions(problem_id,language,mode,status,passed,total,runtime_ms,created_ts,user_email,explanation,session_idem) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            ("two-sum-indices", "python", "run", "Accepted", 1, 1, 10.0, now, "u1@example.com", "", ""),
        )
        db.execute(
            cur,
            "INSERT INTO coding_submissions(problem_id,language,mode,status,passed,total,runtime_ms,created_ts,user_email,explanation,session_idem) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            ("two-sum-indices", "python", "submit", "Accepted", 2, 2, 12.0, now, "u1@example.com", "", ""),
        )
        # Same user submitting identical code twice should NOT alert
        for _ in range(2):
            db.execute(
                cur,
                "INSERT INTO coding_attempt_timeline(problem_id,language,mode,status,code_hash,code_preview,runtime_ms,passed,total,user_email,created_ts) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                ("two-sum-indices", "python", "submit", "Accepted", "hash-self", "return 1", 5.0, 1, 1, "solo@example.com", now),
            )
        # Two distinct users submitting identical code SHOULD alert
        for email in ("a@example.com", "b@example.com"):
            db.execute(
                cur,
                "INSERT INTO coding_attempt_timeline(problem_id,language,mode,status,code_hash,code_preview,runtime_ms,passed,total,user_email,created_ts) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                ("two-sum-indices", "python", "submit", "Accepted", "hash-dup", "return 2", 5.0, 1, 1, email, now),
            )
        conn.commit()
    finally:
        conn.close()

    alerts = plagiarism_alerts()
    assert len(alerts) == 1
    assert alerts[0]["code_hash"] == "hash-dup"
    assert alerts[0]["user_count"] == 2

    res = client.get("/admin/coding")
    assert res.status_code == 200
    assert "1 submits · 1 test runs" in res.text
    assert "Easy" in res.text
    assert "Unknown" not in res.text


def test_admin_traffic_filters_bots_errors_and_renders_cities(monkeypatch, tmp_path):
    client = _login_admin(monkeypatch, tmp_path)
    now = int(time.time())
    conn = db.get_conn()
    try:
        cur = conn.cursor()
        rows = [
            (now, "1.1.1.1", "IN", "KA", "Bengaluru", "/pricing", "GET", 200, "Mozilla/5.0 Chrome/120", "anonymous"),
            (now, "2.2.2.2", "US", "CA", "SF", "/wp-admin/install.php", "GET", 404, "Mozilla/5.0 Chrome/120", "anonymous"),
            (now, "3.3.3.3", "US", "NY", "NYC", "/resume", "GET", 200, "Googlebot/2.1", "anonymous"),
            (now, "4.4.4.4", "IN", "MH", "Mumbai", "/api/interview/cheatsheet", "GET", 200, "Mozilla/5.0 Chrome/120", "anonymous"),
            (now, "5.5.5.5", "IN", "DL", "Delhi", "/admin/traffic", "GET", 200, "Mozilla/5.0 Chrome/120", "admin"),
        ]
        for row in rows:
            db.execute(
                cur,
                "INSERT INTO visitor_traffic(ts,ip,country,region,city,path,method,status_code,user_agent,user_id) VALUES (?,?,?,?,?,?,?,?,?,?)",
                row,
            )
        conn.commit()
    finally:
        conn.close()

    res = client.get("/admin/traffic")
    assert res.status_code == 200
    assert "Top Visitor Cities" in res.text
    assert "Bengaluru" in res.text
    soup = BeautifulSoup(res.text, "html.parser")
    top_routes_card = [s for s in soup.select("section.adm-card") if "Top Visited Routes" in s.get_text()][0]
    assert "/pricing" in top_routes_card.get_text()
    assert "/wp-admin/install.php" not in top_routes_card.get_text()
    assert "/api/interview/cheatsheet" not in top_routes_card.get_text()
    assert "/admin/traffic" not in top_routes_card.get_text()


def test_periodic_report_does_not_double_count_interviews(monkeypatch, tmp_path):
    _login_admin(monkeypatch, tmp_path)
    now = int(time.time())
    conn = db.get_conn()
    try:
        cur = conn.cursor()
        db.execute(cur, "INSERT INTO user_events(ts,event_type,feature,user_id,cohort,region,role,metadata) VALUES (?,?,?,?,?,?,?,?)", (now, "interview_started", "mock_interview", "u1", "general", "US", "SDE", "{}"))
        db.execute(cur, "INSERT INTO user_events(ts,event_type,feature,user_id,cohort,region,role,metadata) VALUES (?,?,?,?,?,?,?,?)", (now, "interview_completed", "mock_interview", "u1", "general", "US", "SDE", "{}"))
        conn.commit()
    finally:
        conn.close()

    report = get_periodic_report("daily")
    assert report["totals"]["interviews"] == 1
    assert report["totals"]["events"] == 2


def test_admin_batch2_timestamps_forms_and_csv_export(monkeypatch, tmp_path):
    client = _login_admin(monkeypatch, tmp_path)
    now = int(time.time())
    conn = db.get_conn()
    try:
        cur = conn.cursor()
        db.execute(
            cur,
            "INSERT INTO product_feedback(user_email,category,rating,message,page_url,follow_up,status,admin_note,created_ts,updated_ts) VALUES (?,?,?,?,?,?,?,?,?,?)",
            ("u@example.com", "bug", 0, "Test bug", "/resume", 0, "new", "", now, now),
        )
        db.execute(
            cur,
            "INSERT INTO payment_orders(order_id,user_email,amount_paise,status,payment_id,created_ts,paid_ts,refund_id,refunded_ts) VALUES (?,?,?,?,?,?,?,?,?)",
            ("order_1", "u@example.com", 49900, "paid", "pay_1", now, now, "", 0),
        )
        db.execute(
            cur,
            "INSERT INTO model_health(ts,feature,model_name,success,latency_ms,fallback_used,error_message) VALUES (?,?,?,?,?,?,?)",
            (now, "resume_review", "gpt-4o-mini", 1, 120.0, 0, ""),
        )
        db.execute(
            cur,
            "INSERT INTO bookings(name,email,topic,datetime,link) VALUES (?,?,?,?,?)",
            ("Alice", "alice@example.com", "Python", "2026-12-21 10:00", "https://meet.example.com/abc"),
        )
        conn.commit()
    finally:
        conn.close()

    add_custom_problem(
        title="Multi Test Problem",
        difficulty="Easy",
        description="desc",
        tags=["arr"],
        constraints=["c1"],
        examples=[{"input": "1", "output": "1"}],
        sample_tests=[{"input": "1", "expected": "1"}, {"input": "2", "expected": "2"}],
        hidden_tests=[{"input": "3", "expected": "3"}],
        starter_py="def f(): pass",
        starter_js="function f(){}",
        starter_java="class JavaStarter {}",
        starter_cpp="class CppStarter {};",
    )

    fb = client.get("/admin/feedback")
    assert fb.status_code == 200
    assert str(now) not in fb.text
    assert "UTC" in fb.text
    assert "—/5" not in fb.text

    prem = client.get("/admin/premium")
    assert prem.status_code == 200
    assert str(now) not in prem.text
    assert "UTC" in prem.text

    exp = client.get("/admin/experiments")
    assert exp.status_code == 200
    assert "Time (UTC)" in exp.text
    assert "UTC" in exp.text

    safety = client.get("/admin/safety")
    assert safety.status_code == 200
    assert "Time (UTC)" in safety.text
    assert "UTC" in safety.text

    coding = client.get("/admin/coding")
    assert coding.status_code == 200
    soup = BeautifulSoup(coding.text, "html.parser")
    edit_sample = soup.find("form", action=lambda a: a and a.endswith("/edit")).find("textarea", {"name": "sample_tests"})
    assert edit_sample is not None
    assert "1|||1\n2|||2" in edit_sample.text
    assert "1|||1\\n2|||2" not in edit_sample.text
    assert len(soup.find_all("textarea", {"name": "starter_java"})) == 2
    assert len(soup.find_all("textarea", {"name": "starter_cpp"})) == 2
    assert "class JavaStarter {}" in coding.text
    assert "class CppStarter {};" in coding.text

    bookings_res = client.get("/admin/bookings")
    assert bookings_res.status_code == 200
    assert "copyLink(this," in bookings_res.text

    csv_lines = export_all_csv(get_bookings()).splitlines()
    assert len(csv_lines[0].split(",")) == 12
    assert len(csv_lines[1].split(",")) == 12


def test_admin_batch3_layout_cache_bust_and_labels(monkeypatch, tmp_path):
    client = _login_admin(monkeypatch, tmp_path)
    add_custom_problem(
        title="Layout Check Problem",
        difficulty="Medium",
        description="desc",
        tags=["dp"],
        constraints=["c1"],
        examples=[{"input": "1", "output": "1"}],
        sample_tests=[{"input": "1", "expected": "1"}],
        hidden_tests=[{"input": "2", "expected": "2"}],
        starter_py="def f(): pass",
        starter_js="function f(){}",
        starter_java="class J {}",
        starter_cpp="class C {};",
    )

    rep = client.get("/admin/reports?period=daily")
    assert rep.status_code == 200
    assert "/static/styles.css?v=107" in rep.text
    assert "/static/admin-navigation.css?v=24" in rep.text
    assert "adm-report-scroll" in rep.text

    for path in ("/admin/coding", "/admin/experiments", "/admin/safety"):
        res = client.get(path)
        assert res.status_code == 200
        soup = BeautifulSoup(res.text, "html.parser")
        for lbl in soup.select("label.adm-form-label"):
            target_id = lbl.get("for")
            assert target_id, f"{path}: label missing for=: {lbl}"
            assert soup.find(id=target_id) is not None, f"{path}: missing element #{target_id}"
        if path == "/admin/coding":
            edit_details = soup.select(".adm-coding-edit-list details")
            assert len(edit_details) == 1
            assert edit_details[0].find_parent("table") is None


def test_traffic_write_filtering_sql_kpis_and_prune(monkeypatch, tmp_path):
    client = _login_admin(monkeypatch, tmp_path)
    now = int(time.time())
    old_ts = now - (45 * 86400)

    # Bot and scanner probe requests should NOT be written to visitor_traffic
    client.get("/wp-admin/install.php", headers={"user-agent": "Mozilla/5.0 Chrome/120"})
    client.get("/pricing", headers={"user-agent": "Googlebot/2.1"})
    # Normal human request SHOULD be written
    client.get("/pricing", headers={"user-agent": "Mozilla/5.0 Chrome/120"})

    conn = db.get_conn()
    try:
        cur = conn.cursor()
        db.execute(cur, "SELECT COUNT(*) FROM visitor_traffic WHERE path='/wp-admin/install.php'")
        assert int(cur.fetchone()[0]) == 0
        db.execute(cur, "SELECT COUNT(*) FROM visitor_traffic WHERE user_agent LIKE '%Googlebot%'")
        assert int(cur.fetchone()[0]) == 0
        db.execute(cur, "SELECT COUNT(*) FROM visitor_traffic WHERE path='/pricing'")
        assert int(cur.fetchone()[0]) >= 1

        # Seed one old record (45d ago) and one recent record (10d ago)
        db.execute(
            cur,
            "INSERT INTO visitor_traffic(ts,ip,country,region,city,path,method,status_code,user_agent,user_id) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (old_ts, "9.9.9.9", "US", "CA", "SF", "/resume", "GET", 200, "Mozilla/5.0 Chrome/120", "anonymous"),
        )
        db.execute(
            cur,
            "INSERT INTO visitor_traffic(ts,ip,country,region,city,path,method,status_code,user_agent,user_id) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (now - 10 * 86400, "8.8.8.8", "IN", "KA", "Bengaluru", "/roadmap", "GET", 200, "Mozilla/5.0 Chrome/120", "anonymous"),
        )
        conn.commit()
    finally:
        conn.close()

    # Unauthenticated prune must redirect to login
    guest = TestClient(app, follow_redirects=False)
    assert guest.post("/admin/traffic/prune", data={"retention_days": "30"}).status_code == 303

    # Admin prune deletes the 45-day-old row and keeps recent rows
    res = client.post("/admin/traffic/prune", data={"retention_days": "30"})
    assert res.status_code == 303
    assert res.headers["location"] == "/admin/traffic?pruned=1"

    page = client.get("/admin/traffic?pruned=1")
    assert page.status_code == 200
    assert "Pruned 1 raw traffic record older than 30 days." in page.text
    assert "Bengaluru" in page.text

    # Ensure zero unescaped % literals exist in traffic SQL clauses (psycopg safety)
    from services.analytics.admin_analytics import _bot_sql_clause, _display_route_sql_clause
    bot_sql, bot_params = _bot_sql_clause("user_agent")
    route_sql, route_params = _display_route_sql_clause("path")
    assert "%" not in bot_sql
    assert "%" not in route_sql
    assert bot_sql.count("?") == len(bot_params)
    assert route_sql.count("?") == len(route_params)


def test_custom_report_dates_and_event_totals(monkeypatch, tmp_path):
    client = _login_admin(monkeypatch, tmp_path)
    query = "?start=2026-01-01&end=2026-01-02"
    assert client.get("/admin/reports?start=2026-02-01&end=2026-01-01").status_code == 400
    assert client.get("/admin/reports/export?start=2025-01-01&end=2026-01-01").status_code == 400
    page = BeautifulSoup(client.get("/admin/reports" + query).text, "html.parser")
    data = client.get("/admin/reports/export" + query + "&format=json").json()
    assert [r["key"] for r in data["intervals"]] == ["2026-01-01", "2026-01-02"]
    assert [int(v.text) for v in page.select(".adm-trend-val")] == [r["events"] for r in data["intervals"]]
    assert "2026-01-02" in client.get("/admin/reports/export" + query).text
    assert len(page.select('a[href="/admin-logout"]')) == 1


def test_conversion_matches_unique_reviewers_in_order(monkeypatch, tmp_path):
    from services.analytics.admin_analytics import dashboard_payload
    _login_admin(monkeypatch, tmp_path)
    conn = db.get_conn()
    try:
        cur = conn.cursor()
        for uid in (51, 52):
            db.execute(cur, "INSERT INTO users(id,full_name,email,password_hash,role,plan,created_ts) VALUES (?,?,?,?,?,?,?)",
                       (uid, "Example", f"{uid}@example.org", "unused", "user", "free", 1))
        for uid in ("51", "51", "52", "anonymous"):
            db.execute(cur, "INSERT INTO user_events(ts,event_type,feature,user_id,cohort,region,role,metadata) VALUES (?,?,?,?,?,?,?,?)",
                       (100, "resume_review_completed", "resume_review", uid, "general", "IN", "SDE", "{}"))
        for sid, uid, ts in (("a", 51, 101), ("b", 51, 110), ("c", 52, 90), ("d", 53, 120)):
            db.execute(cur, "INSERT INTO interview_sessions(session_id,user_email,finished,created_at) VALUES (?,?,?,?)",
                       (sid, f"{uid}@EXAMPLE.org", 1, ts))
        conn.commit()
    finally:
        conn.close()
    data = dashboard_payload([])
    assert data["linked_reviews"] == 3
    assert data["conversion"] == {"resume_reviews": 2, "interview_started": 1, "interview_completed": 1}
    assert data["conv_rates"] == {"resume_to_interview": 50, "interview_complete_rate": 100}


def test_traffic_filters_refresh_and_filtered_export(monkeypatch, tmp_path):
    from services.analytics.admin_analytics import _build_traffic_where, _normalize_traffic_filters

    client = _login_admin(monkeypatch, tmp_path)
    now = int(time.time())
    conn = db.get_conn()
    try:
        cur = conn.cursor()
        rows = [
            (now - 3600, "10.0.0.1", "IN", "KA", "Bengaluru", "/pricing", "GET", 200, "Mozilla/5.0 Chrome/120", "user1@example.com"),
            (now - 3600, "10.0.0.2", "IN", "MH", "Mumbai", "/resume", "POST", 200, "Mozilla/5.0 Chrome/120", "anonymous"),
            (now - 3 * 86400, "10.0.0.3", "US", "CA", "SF", "/roadmap", "GET", 404, "Mozilla/5.0 Chrome/120", "anonymous"),
            (now - 10 * 86400, "10.0.0.4", "IN", "DL", "Delhi", "/admin/traffic", "GET", 200, "Mozilla/5.0 Chrome/120", "admin"),
            (now - 3600, "10.0.0.5", "IN", "TN", "Chennai", "/coding", "GET", 200, "Googlebot/2.1", "anonymous"),
        ]
        for row in rows:
            db.execute(
                cur,
                "INSERT INTO visitor_traffic(ts,ip,country,region,city,path,method,status_code,user_agent,user_id) VALUES (?,?,?,?,?,?,?,?,?,?)",
                row,
            )
        conn.commit()
    finally:
        conn.close()

    # Check psycopg safety: zero unescaped % literals in dynamic WHERE builder
    sample_f = _normalize_traffic_filters(search_ip="10.0", range_key="7d", country="IN", status_group="2xx", traffic_type="human", method="GET", limit=100)
    where_sql, where_params = _build_traffic_where(sample_f, now, include_log_facets=True)
    assert "%" not in where_sql
    assert where_sql.count("?") == len(where_params)

    # Refresh bypasses cache and returns no-store header + refresh UI elements
    refreshed = client.get("/admin/traffic?refresh=1&range=24h&country=IN&type=signed_in&status=2xx&method=GET")
    assert refreshed.status_code == 200
    assert "no-store" in refreshed.headers.get("cache-control", "")
    assert 'id="trafficRefreshBtn"' in refreshed.text
    assert 'id="trafficAutoRefresh"' in refreshed.text
    assert 'id="trafficLiveRegion"' in refreshed.text
    assert "/static/admin-navigation.css?v=24" in refreshed.text
    soup = BeautifulSoup(refreshed.text, "html.parser")
    log_rows = soup.select("#trafficLiveRegion table.adm-log tbody tr")
    assert len(log_rows) == 1
    assert "10.0.0.1" in log_rows[0].get_text()
    assert "adm-tr-chips" not in refreshed.text

    # Bot filter isolates Googlebot row
    bots = client.get("/admin/traffic?type=bot")
    assert bots.status_code == 200
    bot_rows = BeautifulSoup(bots.text, "html.parser").select("table.adm-log tbody tr")
    assert len(bot_rows) == 1
    assert "10.0.0.5" in bot_rows[0].get_text()

    # 4xx filter isolates US 404 row
    errs = client.get("/admin/traffic?status=4xx&country=US")
    assert errs.status_code == 200
    err_rows = BeautifulSoup(errs.text, "html.parser").select("table.adm-log tbody tr")
    assert len(err_rows) == 1
    assert "10.0.0.3" in err_rows[0].get_text()

    # Filtered JSON & CSV exports respect active filters
    exp_json = client.get("/admin/traffic/export?format=json&range=24h&country=IN&type=signed_in&method=GET")
    assert exp_json.status_code == 200
    payload = exp_json.json()
    assert len(payload) == 1
    assert payload[0]["ip"] == "10.0.0.1"

    exp_json_all = client.get("/admin/traffic/export?format=json&country=IN&type=signed_in&method=GET")
    assert exp_json_all.status_code == 200
    assert {r["ip"] for r in exp_json_all.json()} == {"10.0.0.1", "10.0.0.4"}

    exp_csv = client.get("/admin/traffic/export?format=csv&status=4xx&country=US")
    assert exp_csv.status_code == 200
    csv_lines = exp_csv.text.strip().splitlines()
    assert len(csv_lines) == 2
    assert "10.0.0.3" in csv_lines[1]


def test_traffic_unique_ips_today_uses_utc_midnight(monkeypatch, tmp_path):
    from datetime import datetime, timezone

    from services.analytics.admin_analytics import get_visitor_traffic_analytics

    _login_admin(monkeypatch, tmp_path)
    now = int(time.time())
    midnight = int(
        datetime.fromtimestamp(now, tz=timezone.utc)
        .replace(hour=0, minute=0, second=0, microsecond=0)
        .timestamp()
    )
    conn = db.get_conn()
    try:
        cur = conn.cursor()
        db.execute(
            cur,
            "INSERT INTO visitor_traffic(ts,ip,country,region,city,path,method,status_code,user_agent,user_id) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (now, "10.1.0.1", "IN", "KA", "Bengaluru", "/pricing", "GET", 200, "Mozilla/5.0 Chrome/120", "anonymous"),
        )
        # One second before today's UTC midnight: inside the last 24h, but not "today".
        db.execute(
            cur,
            "INSERT INTO visitor_traffic(ts,ip,country,region,city,path,method,status_code,user_agent,user_id) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (midnight - 1, "10.1.0.2", "IN", "KA", "Bengaluru", "/resume", "GET", 200, "Mozilla/5.0 Chrome/120", "anonymous"),
        )
        conn.commit()
    finally:
        conn.close()

    kpis = get_visitor_traffic_analytics()["kpis"]
    assert kpis["unique_ips_today"] == 1
    assert kpis["unique_ips_week"] == 2
    assert kpis["unique_ips_total"] == 2


def test_traffic_filters_apply_to_kpis_and_top_tables(monkeypatch, tmp_path):
    from services.analytics.admin_analytics import get_visitor_traffic_analytics

    client = _login_admin(monkeypatch, tmp_path)
    now = int(time.time())
    conn = db.get_conn()
    try:
        cur = conn.cursor()
        db.execute(cur, "DELETE FROM visitor_traffic")
        rows = [
            (now, "10.2.0.1", "IN", "KA", "Bengaluru", "/pricing", "GET", 200, "Mozilla/5.0 Chrome/120", "anonymous"),
            (now, "10.2.0.2", "IN", "MH", "Mumbai", "/resume", "POST", 200, "Mozilla/5.0 Chrome/120", "anonymous"),
            (now, "10.2.0.3", "US", "CA", "SF", "/roadmap", "GET", 404, "Mozilla/5.0 Chrome/120", "anonymous"),
            (now, "10.2.0.4", "IN", "TN", "Chennai", "/coding", "GET", 200, "Googlebot/2.1", "anonymous"),
        ]
        for row in rows:
            db.execute(
                cur,
                "INSERT INTO visitor_traffic(ts,ip,country,region,city,path,method,status_code,user_agent,user_id) VALUES (?,?,?,?,?,?,?,?,?,?)",
                row,
            )
        conn.commit()
    finally:
        conn.close()

    base = get_visitor_traffic_analytics()
    assert base["kpis"]["human_hits"] == 2
    assert base["kpis"]["unique_ips_total"] == 2

    # Method filter also narrows the KPI cards and the top tables.
    post = get_visitor_traffic_analytics(method="POST")
    assert post["kpis"]["total_hits"] == 1
    assert post["kpis"]["human_hits"] == 1
    assert post["kpis"]["unique_ips_total"] == 1
    assert [p["path"] for p in post["top_paths"]] == ["/resume"]

    # Status filter narrows the same metrics. Human metrics stay human-only.
    errors = get_visitor_traffic_analytics(status_group="4xx")
    assert errors["kpis"]["total_hits"] == 1
    assert errors["kpis"]["error_hits"] == 1
    assert errors["kpis"]["human_hits"] == 0
    assert errors["top_paths"] == []
    assert errors["top_countries"] == []

    # Traffic type filter narrows totals and the log.
    bots = get_visitor_traffic_analytics(traffic_type="bot")
    assert bots["kpis"]["total_hits"] == 1
    assert bots["kpis"]["bot_hits"] == 1
    assert bots["kpis"]["human_hits"] == 0
    assert [v["ip"] for v in bots["recent_visitors"]] == ["10.2.0.4"]

    # Search filter narrows KPIs and the top countries/cities tables.
    search = get_visitor_traffic_analytics(search_ip="mumbai")
    assert search["kpis"]["human_hits"] == 1
    assert [c["city"] for c in search["top_cities"]] == ["Mumbai"]
    assert search["top_countries"] == [{"country": "IN", "unique_ips": 1, "hits": 1}]

    # The page renders the filtered values in the KPI cards and top routes card.
    res = client.get("/admin/traffic?method=POST")
    assert res.status_code == 200
    soup = BeautifulSoup(res.text, "html.parser")
    kpis = {
        card.select_one(".adm-kpi-label").get_text(strip=True): card.select_one(".adm-kpi-val").get_text(strip=True)
        for card in soup.select(".adm-kpi-card")
    }
    assert kpis["HUMAN PAGE HITS"] == "1"
    assert kpis["UNIQUE IPS TODAY"] == "1"
    assert kpis["UNIQUE VISITORS (ALL TIME)"] == "1"

    # KPI labels follow the active range filter.
    ranged = client.get("/admin/traffic?range=24h")
    assert ranged.status_code == 200
    ranged_kpis = {
        card.select_one(".adm-kpi-label").get_text(strip=True): card.select_one(".adm-kpi-val").get_text(strip=True)
        for card in BeautifulSoup(ranged.text, "html.parser").select(".adm-kpi-card")
    }
    assert ranged_kpis["UNIQUE IPS (24H)"] == "2"
    assert ranged_kpis["UNIQUE VISITORS (24H)"] == "2"
    assert "UNIQUE IPS (7 DAYS)" not in ranged_kpis
    assert "UNIQUE IPS (30 DAYS)" not in ranged_kpis
    log_rows = soup.select("#trafficLiveRegion table.adm-log tbody tr")
    assert len(log_rows) == 1
    assert "10.2.0.2" in log_rows[0].get_text()
    routes_card = next(card for card in soup.select(".adm-card") if card.find("h2") and card.find("h2").get_text(strip=True) == "Top Visited Routes")
    assert "/resume" in routes_card.get_text(" ", strip=True)
    assert "/pricing" not in routes_card.get_text(" ", strip=True)


def test_traffic_log_shows_user_and_has_top_filters(monkeypatch, tmp_path):
    client = _login_admin(monkeypatch, tmp_path)
    now = int(time.time())
    conn = db.get_conn()
    try:
        cur = conn.cursor()
        db.execute(cur, "DELETE FROM visitor_traffic")
        db.execute(
            cur,
            "INSERT INTO users(full_name,email,password_hash,role,plan,created_ts) VALUES (?,?,?,?,?,?)",
            ("Asha Verma", "asha@example.com", "x", "user", "free", now),
        )
        db.execute(cur, "SELECT id FROM users WHERE email=?", ("asha@example.com",))
        user_id = str(cur.fetchone()[0])
        rows = [
            (now, "10.9.0.1", "IN", "KA", "Bengaluru", "/resume", "GET", 200, "Mozilla/5.0 Chrome/120", user_id),
            (now - 10, "10.9.0.2", "IN", "MH", "Mumbai", "/pricing", "GET", 200, "Mozilla/5.0 Chrome/120", "anonymous"),
        ]
        for row in rows:
            db.execute(
                cur,
                "INSERT INTO visitor_traffic(ts,ip,country,region,city,path,method,status_code,user_agent,user_id) VALUES (?,?,?,?,?,?,?,?,?,?)",
                row,
            )
        conn.commit()
    finally:
        conn.close()

    res = client.get("/admin/traffic")
    assert res.status_code == 200
    assert 'class="adm-log-filters"' in res.text
    assert 'id="trafficFilterPanel"' in res.text
    assert 'id="trafficLogFilterForm"' in res.text
    soup = BeautifulSoup(res.text, "html.parser")
    log = soup.select_one("#trafficLiveRegion table.adm-log")
    headers = [th.get_text(strip=True) for th in log.select("thead th")]
    assert headers[:3] == ["Time (UTC)", "User", "Client IP"]
    rows = log.select("tbody tr")
    assert len(rows) == 2
    signed_cell = rows[0].select("td")[1].get_text(" ", strip=True)
    assert "Asha Verma" in signed_cell
    assert "asha@example.com" in signed_cell
    guest_cell = rows[1].select("td")[1].get_text(" ", strip=True)
    assert "Guest" in guest_cell

    # Searching by the resolved user name filters the log to that user.
    by_user = client.get("/admin/traffic?q=asha")
    assert by_user.status_code == 200
    user_rows = BeautifulSoup(by_user.text, "html.parser").select("#trafficLiveRegion table.adm-log tbody tr")
    assert len(user_rows) == 1
    assert "10.9.0.1" in user_rows[0].get_text()


def test_traffic_log_pagination_reaches_older_rows(monkeypatch, tmp_path):
    from services.analytics.admin_analytics import get_visitor_traffic_analytics

    client = _login_admin(monkeypatch, tmp_path)
    now = int(time.time())
    conn = db.get_conn()
    try:
        cur = conn.cursor()
        db.execute(cur, "DELETE FROM visitor_traffic")
        for i in range(23):
            method = "POST" if i < 4 else "GET"
            db.execute(
                cur,
                "INSERT INTO visitor_traffic(ts,ip,country,region,city,path,method,status_code,user_agent,user_id) VALUES (?,?,?,?,?,?,?,?,?,?)",
                (now - i * 60, f"10.5.0.{i + 1}", "IN", "KA", "Bengaluru", f"/page-{i + 1}", method, 200, "Mozilla/5.0 Chrome/120", "anonymous"),
            )
        conn.commit()
    finally:
        conn.close()

    first = get_visitor_traffic_analytics(limit=10, page=1)
    assert first["pagination"] == {
        "page": 1, "pages": 3, "total": 23, "limit": 10, "start": 1, "end": 10,
        "has_prev": False, "has_next": True,
    }
    assert [v["path"] for v in first["recent_visitors"]] == [f"/page-{i}" for i in range(1, 11)]

    # The last page reaches the oldest rows.
    last = get_visitor_traffic_analytics(limit=10, page=3)
    assert [v["path"] for v in last["recent_visitors"]] == ["/page-21", "/page-22", "/page-23"]
    assert last["pagination"]["has_prev"] is True
    assert last["pagination"]["has_next"] is False

    # A page number above the last page falls back to the last page.
    beyond = get_visitor_traffic_analytics(limit=10, page=99)
    assert beyond["pagination"]["page"] == 3
    assert [v["path"] for v in beyond["recent_visitors"]] == ["/page-21", "/page-22", "/page-23"]

    # Page 2 in the browser shows rows 11-20 and pager links keep the row limit.
    res = client.get("/admin/traffic?q=/page-&limit=10&page=2")
    assert res.status_code == 200
    assert "Showing 11–20 of 23" in res.text
    soup = BeautifulSoup(res.text, "html.parser")
    rows = soup.select("#trafficLiveRegion table.adm-log tbody tr")
    assert len(rows) == 10
    assert "/page-11" in rows[0].get_text()
    assert "/page-20" in rows[9].get_text()
    pager = soup.select_one("nav.adm-pager")
    assert "Page 2 of 3" in pager.get_text(" ", strip=True)
    hrefs = [a.get("href") for a in pager.select("a.adm-pager-btn")]
    assert any("limit=10" in h and "page=" not in h for h in hrefs)
    assert any("page=3" in h and "limit=10" in h for h in hrefs)

    # The final page shows the oldest rows and disables Next.
    res_last = client.get("/admin/traffic?q=/page-&limit=10&page=3")
    assert res_last.status_code == 200
    soup_last = BeautifulSoup(res_last.text, "html.parser")
    assert len(soup_last.select("#trafficLiveRegion table.adm-log tbody tr")) == 3
    pager_last = soup_last.select_one("nav.adm-pager")
    assert "Page 3 of 3" in pager_last.get_text(" ", strip=True)
    assert len(pager_last.select("a.adm-pager-btn")) == 1
    assert "Page 3 of 3" in soup_last.select_one("#trafficLiveRegion table.adm-log").find_parent("section").get_text(" ", strip=True)

    # Totals follow active filters; a single filtered page hides the pager.
    filtered = get_visitor_traffic_analytics(method="POST", limit=10, page=1)
    assert filtered["pagination"]["total"] == 4
    assert filtered["pagination"]["pages"] == 1
    assert filtered["pagination"]["start"] == 1
    assert filtered["pagination"]["end"] == 4
    res_post = client.get("/admin/traffic?method=POST&limit=10")
    assert res_post.status_code == 200
    assert "Showing 1–4 of 4" in res_post.text
    soup_post = BeautifulSoup(res_post.text, "html.parser")
    assert soup_post.select_one("nav.adm-pager") is None


def test_traffic_log_filter_form_is_outside_refreshed_areas(monkeypatch, tmp_path):
    client = _login_admin(monkeypatch, tmp_path)
    res = client.get("/admin/traffic")
    assert res.status_code == 200
    soup = BeautifulSoup(res.text, "html.parser")
    assert soup.select_one("#trafficLogFilterForm") is not None
    assert soup.select_one("#trafficLogResults #trafficLogFilterForm") is None
    assert soup.select_one("#trafficSummary #trafficLogFilterForm") is None
    assert soup.select_one("#trafficLogBadge") is not None


def test_admin_safety_kpis_use_real_totals(monkeypatch, tmp_path):
    client = _login_admin(monkeypatch, tmp_path)
    now = int(time.time())
    conn = db.get_conn()
    try:
        cur = conn.cursor()
        db.execute(cur, "DELETE FROM feedback_queue")
        db.execute(cur, "DELETE FROM safety_events")
        db.execute(cur, "DELETE FROM audit_logs")
        for i in range(55):
            db.execute(cur, "INSERT INTO feedback_queue(ts,source,severity,message,status) VALUES (?,?,?,?,?)", (now + i, "resume", "low", f"item {i}", "open" if i < 3 else "resolved"))
        for i in range(35):
            db.execute(cur, "INSERT INTO safety_events(ts,level,event_type,payload) VALUES (?,?,?,?)", (now + i, "high", "test_event", "payload"))
        for i in range(65):
            db.execute(cur, "INSERT INTO audit_logs(ts,actor,action,details) VALUES (?,?,?,?)", (now + i, "admin", "test_action", "details"))
        conn.commit()
    finally:
        conn.close()
    res = client.get("/admin/safety")
    assert res.status_code == 200
    soup = BeautifulSoup(res.text, "html.parser")
    kpis = {
        card.select_one(".adm-kpi-label").get_text(strip=True): card.select_one(".adm-kpi-val").get_text(strip=True)
        for card in soup.select(".adm-kpi-card")
    }
    conn = db.get_conn()
    try:
        cur = conn.cursor()
        db.execute(cur, "SELECT COUNT(*) FROM audit_logs")
        audit_count = int(cur.fetchone()[0])
    finally:
        conn.close()
    assert audit_count > 60
    assert kpis["OPEN FEEDBACK"] == "3"
    assert kpis["TOTAL FEEDBACK"] == "55"
    assert kpis["MODERATION EVENTS"] == "35"
    assert kpis["AUDIT LOGS"] == str(audit_count)


def test_premium_review_requires_pending_status(monkeypatch, tmp_path):
    client = _login_admin(monkeypatch, tmp_path)
    now = int(time.time())
    conn = db.get_conn()
    try:
        cur = conn.cursor()
        db.execute(cur, "INSERT INTO users(full_name,email,password_hash,role,plan,created_ts) VALUES (?,?,?,?,?,?)", ("Premium User", "prem@example.com", "x", "user", "free", now))
        db.execute(cur, "INSERT INTO premium_requests(user_id,user_email,upi_txn_ref,amount,status,created_ts) VALUES (?,?,?,?,?,?)", (1, "prem@example.com", "UPI1", "999", "pending", now))
        db.execute(cur, "INSERT INTO premium_requests(user_id,user_email,upi_txn_ref,amount,status,created_ts) VALUES (?,?,?,?,?,?)", (1, "prem@example.com", "UPI2", "999", "pending", now))
        db.execute(cur, "SELECT id FROM premium_requests WHERE upi_txn_ref=?", ("UPI1",))
        req1 = cur.fetchone()[0]
        db.execute(cur, "SELECT id FROM premium_requests WHERE upi_txn_ref=?", ("UPI2",))
        req2 = cur.fetchone()[0]
        conn.commit()
    finally:
        conn.close()

    first = client.post(f"/admin/premium/{req1}/approve")
    assert first.headers["location"] == "/admin/premium?status=approved"
    again = client.post(f"/admin/premium/{req1}/approve")
    assert again.headers["location"] == "/admin/premium?status=already-processed"
    reject_approved = client.post(f"/admin/premium/{req1}/reject", data={"rejection_reason": "no"})
    assert reject_approved.headers["location"] == "/admin/premium?status=already-processed"

    rejected = client.post(f"/admin/premium/{req2}/reject", data={"rejection_reason": "bad ref"})
    assert rejected.headers["location"] == "/admin/premium?status=rejected"
    approve_rejected = client.post(f"/admin/premium/{req2}/approve")
    assert approve_rejected.headers["location"] == "/admin/premium?status=already-processed"

    assert client.post("/admin/premium/99999/approve").headers["location"] == "/admin/premium?status=not-found"
    assert client.post("/admin/premium/99999/reject", data={"rejection_reason": "x"}).headers["location"] == "/admin/premium?status=not-found"

    conn = db.get_conn()
    try:
        cur = conn.cursor()
        db.execute(cur, "SELECT plan FROM users WHERE email=?", ("prem@example.com",))
        assert cur.fetchone()[0] == "premium"
        db.execute(cur, "SELECT status FROM premium_requests WHERE id=?", (req1,))
        assert cur.fetchone()[0] == "approved"
        db.execute(cur, "SELECT status FROM premium_requests WHERE id=?", (req2,))
        assert cur.fetchone()[0] == "rejected"
    finally:
        conn.close()

    page = client.get("/admin/premium?status=already-processed")
    assert "already processed" in page.text
