from scripts import auto_ingest_problems as ingest
from services.coding import coding_platform


def test_auto_ingest_dedupe_and_candidate_selection():
    existing = [p["title"] for p in coding_platform.DEFAULT_PROBLEMS]
    assert ingest.is_duplicate_title("Two Sum Indices", existing) is True
    assert ingest.is_duplicate_title("Number of Islands", existing) is True
    assert ingest.is_duplicate_title("Rotate Image", existing) is False

    picked = ingest.pick_missing_candidates(
        [
            {"title": "Number of Islands", "difficulty": "Medium", "tags": ["Graph"]},
            {"title": "Rotate Image", "difficulty": "Medium", "tags": ["Matrix"]},
            {"title": "Set Matrix Zeroes", "difficulty": "Medium", "tags": ["Matrix"]},
        ],
        existing,
        limit=2,
    )
    assert [c["title"] for c in picked] == ["Rotate Image", "Set Matrix Zeroes"]


def test_auto_ingest_verification_gate():
    base = {
        "title": "Demo Double Sum",
        "difficulty": "Easy",
        "tags": ["Array"],
        "description": "Given `nums`, return twice the sum.",
        "constraints": ["1 <= nums.length <= 100"],
        "entry_fn": "demoDoubleSumUnique",
        "io_shape": "int_arr_to_int",
        "examples": [{"input": "1 2 3", "output": "12", "display_input": "nums = [1,2,3]", "display_output": "12"}],
        "sample_tests": [{"input": "1 2 3", "expected": "12"}],
        "hidden_tests": [{"input": "0", "expected": "0"}],
        "starter_codes": {
            "python": "class Solution:\n    def demoDoubleSumUnique(self, nums: list[int]) -> int:\n        \n",
            "javascript": "var demoDoubleSumUnique = function(nums) {};",
            "java": "class Solution { public int demoDoubleSumUnique(int[] nums) { return 0; } }",
            "cpp": "class Solution { public: int demoDoubleSumUnique(vector<int>& nums) { return 0; } };",
        },
        "reference_python": "class Solution:\n    def demoDoubleSumUnique(self, nums):\n        return sum(nums) * 2\n",
    }
    ok, msg = ingest.verify_generated_problem(base)
    assert ok is True, msg

    bad_ans = dict(base, reference_python="class Solution:\n    def demoDoubleSumUnique(self, nums):\n        return sum(nums)\n")
    ok_bad, msg_bad = ingest.verify_generated_problem(bad_ans)
    assert ok_bad is False and "mismatch" in msg_bad

    bad_shape = dict(base, io_shape="not_a_real_shape")
    ok_shape, msg_shape = ingest.verify_generated_problem(bad_shape)
    assert ok_shape is False and "io_shape" in msg_shape


def test_get_effective_signature_specs_merges_custom(monkeypatch):
    monkeypatch.setattr(
        coding_platform,
        "_load_custom_problem_rows",
        lambda: [{"entry_fn": "customAutoFn", "io_shape": "int_to_int"}, {"entry_fn": "twoSum", "io_shape": "int_to_int"}],
    )
    specs = coding_platform.get_effective_signature_specs()
    assert ("customAutoFn", "int_to_int") in specs
    assert sum(1 for fn, _ in specs if fn == "twoSum") == 1
    # Server runners must also include dynamic custom specs
    assert "customAutoFn" in coding_platform._runner_script_python("pass")
    assert "customAutoFn" in coding_platform._runner_script_python_batch("pass", ["1"])
    assert "customAutoFn" in coding_platform._runner_script_js("/* js */")
    assert "customAutoFn" in coding_platform._runner_script_js_batch("/* js */", ["1"])
    assert coding_platform._match_signature_spec("class Solution { int customAutoFn(int n) { return n; } }") == ("customAutoFn", "int_to_int")


def test_auto_ingest_dedupe_includes_pending_review(monkeypatch):
    class _FakeCur:
        def fetchall(self):
            return [("Rotate Matrix Clockwise", "rotateMatrixClockwise", "auto-ingest:Rotate Image")]

    class _FakeConn:
        def cursor(self):
            return _FakeCur()

        def close(self):
            pass

    monkeypatch.setattr(coding_platform, "_conn", lambda: _FakeConn())
    monkeypatch.setattr(coding_platform.db, "execute", lambda cur, sql, params=(): None)
    titles, fns = ingest._load_all_db_titles_and_fns()
    assert "Rotate Matrix Clockwise" in titles
    assert "Rotate Image" in titles
    assert "rotateMatrixClockwise" in fns
    assert ingest.is_duplicate_title("Rotate Image", titles) is True


def test_normalize_prose_cleans_unicode_quirks():
    raw = "1 \u2264 n \u2264 100, 3\u00d73, 32\u2011bit, row\u202f1"
    assert ingest._normalize_prose(raw) == "1 <= n <= 100, 3x3, 32-bit, row 1"


def test_plain_prose_strips_markdown_for_card_previews():
    from core.config import _plain_prose

    raw = "Given an `n x n` matrix `data`,\n\nrotate **90 degrees clockwise** and return *result*."
    assert _plain_prose(raw) == "Given an n x n matrix data, rotate 90 degrees clockwise and return result."
    assert _plain_prose("Given `a * b` and `n * m`, return result.") == "Given a * b and n * m, return result."
    assert _plain_prose("Compute a * b * c without overflow.") == "Compute a * b * c without overflow."
    assert "**" not in _plain_prose("Keep **unclosed bold clean")
    assert "`" not in _plain_prose("Keep `unclosed code clean")


def test_discover_candidates_via_llm_dedupes_and_expands(monkeypatch):
    existing = [p["title"] for p in coding_platform.DEFAULT_PROBLEMS]
    dups = [c["title"] for c in ingest.CURATED_CANDIDATES if ingest.is_duplicate_title(c["title"], existing)]
    assert len(ingest.CURATED_CANDIDATES) >= 40
    assert dups == [], f"Unexpected duplicate curated seeds: {dups}"
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(
        ingest,
        "_call_free_llm",
        lambda prompt: '{"candidates": [{"title": "Rotate Image", "difficulty": "Medium", "tags": ["Matrix"]}, {"title": "Wildcard Pattern DP", "difficulty": "Hard", "tags": ["DP"]}]}',
    )
    found = ingest.discover_candidates_via_llm(["Rotate Image"], count=2)
    assert [c["title"] for c in found] == ["Wildcard Pattern DP"]


def test_auto_ingest_verifies_js_reference_when_node_present():
    import shutil

    if not shutil.which("node"):
        return
    base = {
        "title": "Demo Triple Sum",
        "difficulty": "Easy",
        "tags": ["Array"],
        "description": "Given `nums`, return triple the sum.",
        "constraints": ["1 <= nums.length <= 100"],
        "entry_fn": "demoTripleSumUnique",
        "io_shape": "int_arr_to_int",
        "sample_tests": [{"input": "1 2 3", "expected": "18"}],
        "hidden_tests": [{"input": "0", "expected": "0"}],
        "starter_codes": {
            "python": "class Solution:\n    def demoTripleSumUnique(self, nums: list[int]) -> int:\n        \n",
            "javascript": "var demoTripleSumUnique = function(nums) {};",
            "java": "class Solution { public int demoTripleSumUnique(int[] nums) { return 0; } }",
            "cpp": "class Solution { public: int demoTripleSumUnique(vector<int>& nums) { return 0; } };",
        },
        "reference_python": "class Solution:\n    def demoTripleSumUnique(self, nums):\n        return sum(nums) * 3\n",
        "reference_javascript": "var demoTripleSumUnique = function(nums) { return nums.reduce((a, b) => a + b, 0) * 3; };",
    }
    ok, msg = ingest.verify_generated_problem(base)
    assert ok is True and "Python + JS" in msg

    bad_js = dict(base, reference_javascript="var demoTripleSumUnique = function(nums) { return 0; };")
    ok_bad, msg_bad = ingest.verify_generated_problem(bad_js)
    assert ok_bad is False and "JS test" in msg_bad


def test_search_miss_logging_and_pending_review_status(monkeypatch):
    import sqlite3

    conn = sqlite3.connect(":memory:")

    class _NoCloseConn:
        def __init__(self, inner):
            self._inner = inner

        def cursor(self):
            return self._inner.cursor()

        def commit(self):
            self._inner.commit()

        def close(self):
            pass

    monkeypatch.setattr(coding_platform, "_conn", lambda: _NoCloseConn(conn))
    monkeypatch.setattr(coding_platform.db, "execute", lambda cur, sql, params=(): cur.execute(sql, params))
    monkeypatch.setattr(
        coding_platform.db,
        "list_columns",
        lambda c, tbl: [r[1] for r in c.execute(f"PRAGMA table_info({tbl})").fetchall()],
    )
    monkeypatch.setattr(
        coding_platform.db,
        "ensure_column",
        lambda c, tbl, col, col_type: None
        if col in [r[1] for r in c.execute(f"PRAGMA table_info({tbl})").fetchall()]
        else c.execute(f"ALTER TABLE {tbl} ADD COLUMN {col} {col_type}"),
    )

    coding_platform._init_coding_tables_with_conn(conn)

    assert coding_platform.record_search_miss("  ") is False
    assert coding_platform.record_search_miss("12345") is False
    assert coding_platform.record_search_miss("Alien   Dictionary") is True
    assert coding_platform.record_search_miss("alien dictionary") is True
    misses = coding_platform.get_top_search_misses(limit=5)
    assert len(misses) == 1
    assert misses[0]["query"].lower() == "alien dictionary"
    assert misses[0]["miss_count"] == 2

    # Insert a pending_review draft and verify approve/reject transitions
    conn.execute(
        """
        INSERT INTO coding_problems(
            id,title,difficulty,description,tags_json,constraints_json,examples_json,
            sample_tests_json,hidden_tests_json,starter_py,starter_js,starter_java,starter_cpp,
            entry_fn,io_shape,status,source_note,created_ts
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        """,
        (
            "custom-demo-pending",
            "Demo Pending",
            "Medium",
            "Desc",
            '["Graph"]',
            '["c1"]',
            "[]",
            '[{"input":"1","expected":"1"}]',
            '[{"input":"2","expected":"2"}]',
            "def f(): pass",
            "function f() {}",
            "class S {}",
            "class S {};",
            "demoPendingFn",
            "int_to_int",
            "pending_review",
            "auto-ingest:Demo Pending",
            1700000000,
        ),
    )
    conn.commit()
    pending = coding_platform.get_pending_review_problems()
    assert len(pending) == 1 and pending[0]["id"] == "custom-demo-pending"
    assert coding_platform.set_custom_problem_status("default-id", "published") is False
    assert coding_platform.set_custom_problem_status("custom-demo-pending", "bogus") is False
    assert coding_platform.set_custom_problem_status("custom-demo-pending", "published") is True
    assert coding_platform.get_pending_review_problems() == []
    conn.close()


def test_admin_review_routes_and_search_miss_trigger(monkeypatch):
    from fastapi.testclient import TestClient

    import main
    import routers.admin as admin_router
    import routers.pages as pages_router

    client = TestClient(main.app)

    # Unauthenticated POSTs must return 303 (not 307) to /admin-login
    r1 = client.post("/admin/coding-problem/custom-demo-1/approve", follow_redirects=False)
    r2 = client.post("/admin/coding-problem/custom-demo-1/reject", follow_redirects=False)
    assert r1.status_code == 303 and r1.headers["location"] == "/admin-login"
    assert r2.status_code == 303 and r2.headers["location"] == "/admin-login"

    # Authenticated admin approve / reject routes
    import core.middleware as mw

    calls = []
    monkeypatch.setattr(mw, "is_admin_session", lambda req: True)
    monkeypatch.setattr(admin_router, "is_admin_session", lambda req: True)
    monkeypatch.setattr(admin_router, "log_audit", lambda *a, **k: None)
    monkeypatch.setattr(
        admin_router,
        "set_custom_problem_status",
        lambda pid, status: calls.append((pid, status)) or True,
    )
    ra = client.post("/admin/coding-problem/custom-demo-1/approve", follow_redirects=False)
    rr = client.post("/admin/coding-problem/custom-demo-1/reject", follow_redirects=False)
    assert ra.status_code == 303 and ra.headers["location"] == "/admin/coding?review=approved"
    assert rr.status_code == 303 and rr.headers["location"] == "/admin/coding?review=rejected"
    assert calls == [("custom-demo-1", "published"), ("custom-demo-1", "rejected")]

    # Search miss logs only on unfiltered zero-result queries
    missed = []
    monkeypatch.setattr(pages_router, "record_search_miss", lambda q: missed.append(q) or True)
    r_miss = client.get("/coding/problems?q=xyznonexistentproblem")
    assert r_miss.status_code == 200
    assert missed == ["xyznonexistentproblem"]
    r_filtered = client.get("/coding/problems?q=xyznonexistentproblem&difficulty=Hard")
    assert r_filtered.status_code == 200
    assert missed == ["xyznonexistentproblem"]


def test_custom_hints_editorial_and_detail_page(monkeypatch):
    from fastapi.testclient import TestClient

    import main
    import routers.pages as pages_router

    custom = {
        "id": "custom-rotate-demo",
        "title": "Rotate Demo Matrix",
        "difficulty": "Medium",
        "tags": ["Array", "Matrix"],
        "description": "Rotate an `n x n` matrix `data` clockwise.",
        "constraints": ["1 <= n <= 100"],
        "examples": [{"input": "1 2\n3 4", "output": "3 1\n4 2", "display_input": "data = ...", "display_output": "..."}],
        "sample_tests": [{"input": "1 2\n3 4", "expected": "3 1\n4 2"}],
        "hidden_tests": [{"input": "5", "expected": "5"}],
        "starter_codes": {"python": "class Solution:\n    pass\n", "javascript": "", "java": "", "cpp": ""},
        "hints": ["Transpose first.", "Watch index bounds.", "Reverse each row."],
        "editorial": {
            "approach": "Transpose the matrix then reverse each row.",
            "optimal_complexity": "O(n^2) time, O(1) extra space",
            "pitfalls": ["Forgetting to reverse rows after transpose."],
        },
        "custom": True,
    }
    assert coding_platform.hint_ladder(custom, "", {}, level=1)["hint"] == "Transpose first."
    assert coding_platform.hint_ladder(custom, "", {}, level=3)["hint"] == "Reverse each row."
    ed = coding_platform.editorial_bundle(custom, {}, "", "python")
    assert ed["approach"] == "Transpose the matrix then reverse each row."
    assert ed["optimal_complexity"] == "O(n^2) time, O(1) extra space"
    assert ed["pitfalls"] == ["Forgetting to reverse rows after transpose."]

    monkeypatch.setattr(pages_router, "get_custom_problems", lambda: [custom])
    client = TestClient(main.app)
    r_ok = client.get("/coding/problems/custom-rotate-demo")
    assert r_ok.status_code == 200
    assert "Rotate Demo Matrix" in r_ok.text
    assert "Transpose the matrix then reverse each row." in r_ok.text
    r_404 = client.get("/coding/problems/custom-does-not-exist")
    assert r_404.status_code == 404


def test_should_auto_publish_confidence_gate():
    strong = {
        "sample_tests": [{"input": "1", "expected": "1"}, {"input": "2", "expected": "2"}],
        "hidden_tests": [{"input": "3", "expected": "3"}, {"input": "4", "expected": "4"}, {"input": "5", "expected": "5"}],
        "examples": [{"input": "1", "output": "1"}, {"input": "2", "output": "2"}],
        "hints": ["Hint 1", "Hint 2"],
        "editorial": {"approach": "Use a hash map for O(n) lookup."},
    }
    assert ingest.should_auto_publish(strong, "All 5 tests passed (Python + JS)") is True
    assert ingest.should_auto_publish(strong, "All 5 tests passed (Python + JS + Java + C++)") is True
    # Single-language verification stays in pending_review
    assert ingest.should_auto_publish(strong, "All 5 tests passed") is False
    # Missing editorial or hints stays in pending_review
    no_ed = dict(strong, editorial={})
    assert ingest.should_auto_publish(no_ed, "All 5 tests passed (Python + JS)") is False
