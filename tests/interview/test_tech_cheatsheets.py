"""
Unit and integration tests for Technology Interview Cheat Sheets.
Verifies resume skill extraction, curated card decks, custom technology generation,
resume tailoring, API endpoints, revision tracking, standalone HTML export,
and WCAG contrast standards.
"""

import pytest
from starlette.testclient import TestClient

from core.database import (
    delete_user_cheatsheet,
    get_user_cheatsheets,
    save_user_cheatsheet,
    update_cheatsheet_revised,
)
from main import app
from services.interview.cheatsheet_generator import (
    build_standalone_cheatsheet_html,
    extract_technologies_from_resume,
    get_cheatsheet_for_technology,
    tailor_cheatsheet_for_resume,
)


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def signed_in_client(client):
    from uuid import uuid4

    response = client.post("/signup", data={
        "full_name": "Cheatsheet Test",
        "email": f"cheatsheet-{uuid4().hex}@example.test",
        "password": "TestPass123!", "confirm_password": "TestPass123!",
    }, follow_redirects=False)
    assert response.status_code == 303
    return client


def test_extract_technologies_from_resume_text():
    sample_resume = """
    Athul Ananthariga
    Senior Backend Engineer
    Skills: Python, FastAPI, Docker, PostgreSQL, Redis, React, AWS, Kubernetes, Git
    Experience: Built high-throughput microservices using FastAPI and asyncpg.
    """
    techs = extract_technologies_from_resume(sample_resume)
    assert isinstance(techs, list)
    assert len(techs) >= 4
    assert "FastAPI" in techs
    assert "Python" in techs
    assert "Docker" in techs
    assert "PostgreSQL" in techs


def test_extract_technologies_fallback_when_empty():
    techs = extract_technologies_from_resume("")
    assert isinstance(techs, list)
    assert len(techs) >= 3
    assert "FastAPI" in techs
    assert "Python" in techs


def test_get_cheatsheet_curated_fastapi():
    cs = get_cheatsheet_for_technology("FastAPI")
    assert cs["tech_name"] == "FastAPI"
    assert cs["total_cards"] >= 10
    assert "All" in cs["categories"]
    assert "Basics" in cs["categories"]
    # Verify card schema: [category, title, say_it_like_this, code, use_case, tip]
    first_card = cs["cards"][0]
    assert len(first_card) == 6
    assert "FastAPI" in first_card[2]


def test_get_cheatsheet_custom_technology_fallback():
    cs = get_cheatsheet_for_technology("Apache Kafka", target_role="Data Engineer")
    assert "Kafka" in cs["tech_name"] or cs["tech_name"] == "Apache Kafka"
    assert cs["total_cards"] >= 5
    assert len(cs["cards"][0]) == 6
    assert cs["target_role"] == "Data Engineer"


def test_tailor_cheatsheet_for_resume():
    base_cards = [
        ["Basics", "Overview", "Answer text", "code()", "Use case", "Tip text"],
        ["Q&A", "Scaling", "Scaling answer", "", "Production", "Scaling tip"],
    ]
    # Case 1: Tech IS used in resume experience
    tailored_used = tailor_cheatsheet_for_resume(
        base_cards,
        resume_context="### Core API\n- Architected 50k rpm microservice using FastAPI and asyncpg",
        target_role="Lead Architect",
        tech_name="FastAPI",
    )
    assert len(tailored_used) == len(base_cards)
    assert "Resume anchor" in tailored_used[0][5]
    assert "Project talking point" in tailored_used[1][5]

    # Case 2: Tech is NOT used in resume -> honest transferable framing, no fabricated ownership
    tailored_unused = tailor_cheatsheet_for_resume(
        base_cards,
        resume_context="### Core API\n- Architected 50k rpm microservice using FastAPI and asyncpg",
        target_role="Lead Architect",
        tech_name="Snowflake",
    )
    assert "Not listed on your selected resume yet" in tailored_unused[0][4]
    assert "Honest interview framing" in tailored_unused[0][5]
    assert "Transferable angle" in tailored_unused[1][5]


def test_build_standalone_cheatsheet_html():
    cards = [
        ["Basics", "FastAPI App", "FastAPI is fast.", "app = FastAPI()", "APIs", "Keep it simple."],
        ["Requests", "Path Params", "Path parameters are in URL.", "@app.get('/{id}')", "Lookup", "Validate types."],
    ]
    html = build_standalone_cheatsheet_html("FastAPI", cards, target_role="Backend Developer")
    assert "<!doctype html>" in html
    assert "FastAPI interview cheatsheet" in html
    assert "FastAPI App" in html
    assert "app = FastAPI()" in html
    assert "Revised 0 of" in html or "id=\"pb\"" in html
    assert "Tailored for Backend Developer interviews" in html


def test_user_cheatsheet_database_crud():
    user = "test_cheatsheet_user@example.com"
    tech = "Kubernetes"
    data = {"cards": [["Basics", "Pods", "Smallest unit", "", "K8s", "Tip"]]}

    # Create / Save
    save_user_cheatsheet(user, tech, data, is_custom=True, revised_indices=[0])
    records = get_user_cheatsheets(user)
    matching = [r for r in records if r["tech_name"] == tech]
    assert len(matching) == 1
    assert matching[0]["is_custom"] is True
    assert matching[0]["revised_indices"] == [0]

    # Update revision
    update_cheatsheet_revised(user, tech, [0, 1])
    records = get_user_cheatsheets(user)
    matching = [r for r in records if r["tech_name"] == tech]
    assert matching[0]["revised_indices"] == [0, 1]

    # Delete
    delete_user_cheatsheet(user, tech)
    records = get_user_cheatsheets(user)
    matching = [r for r in records if r["tech_name"] == tech]
    assert len(matching) == 0


def test_api_interview_technologies(client):
    res = client.get("/api/interview/technologies")
    assert res.status_code == 200
    data = res.json()
    assert "resume_technologies" in data
    assert "custom_technologies" in data
    assert "saved_revised" in data
    assert len(data["resume_technologies"]) >= 1


def test_api_interview_cheatsheet(client):
    res = client.get("/api/interview/cheatsheet?tech=FastAPI")
    assert res.status_code == 200
    data = res.json()
    assert data["tech_name"] == "FastAPI"
    assert "cards" in data
    assert len(data["cards"]) >= 5
    assert "revised_indices" in data


def test_api_interview_cheatsheet_missing_tech(client):
    res = client.get("/api/interview/cheatsheet?tech=")
    assert res.status_code == 400


def test_api_interview_cheatsheet_add_custom(signed_in_client):
    client = signed_in_client
    payload = {"tech": "Next.js"}
    res = client.post("/api/interview/cheatsheet/add", json=payload)
    assert res.status_code == 200
    data = res.json()
    assert "Next" in data["tech_name"] or data["tech_name"] == "Next.js"
    assert len(data["cards"]) >= 4


def test_api_interview_cheatsheet_delete(signed_in_client):
    client = signed_in_client
    del_res = client.delete("/api/interview/cheatsheet?tech=Docker")
    assert del_res.status_code == 200
    data = del_res.json()
    assert data["success"] is True
    assert data["deleted"] == "Docker"

    tech_res = client.get("/api/interview/technologies")
    assert tech_res.status_code == 200
    tech_data = tech_res.json()
    assert "Docker" not in tech_data["resume_technologies"]


def test_api_interview_cheatsheet_revise(client):
    payload = {"tech": "FastAPI", "card_index": 0, "revised": True}
    res = client.post("/api/interview/cheatsheet/revise", json=payload)
    assert res.status_code == 200
    data = res.json()
    assert data["success"] is True
    assert 0 in data["revised_indices"]

    # Toggle off
    payload_off = {"tech": "FastAPI", "card_index": 0, "revised": False}
    res_off = client.post("/api/interview/cheatsheet/revise", json=payload_off)
    assert res_off.status_code == 200
    assert 0 not in res_off.json()["revised_indices"]


@pytest.mark.parametrize("client_name", ["client", "signed_in_client"])
def test_cheatsheet_progress_survives_page_reload_and_resume_selection(request, client_name):
    client = request.getfixturevalue(client_name)
    initial = client.get("/interview").context
    sheet = initial["initial_cheatsheet"]
    tech = sheet["tech_name"]
    card_id = sheet["structured_cards"][0]["id"]
    rating = {"tech": tech, "card_id": card_id, "card_index": 0, "rating": "got_it"}
    assert client.post("/api/interview/cheatsheet/rate", json=rating).status_code == 200

    updated = client.get("/interview").context
    assert updated["initial_cheatsheet"]["card_states"][card_id] == "got_it"
    assert 0 in updated["initial_cheatsheet"]["revised_indices"]
    assert tech not in updated["custom_technologies"]
    if client_name == "signed_in_client":
        selection = client.post("/api/interview/select-resume", json={"resume_id": initial["selected_resume_id"]})
        assert selection.status_code == 200
        assert selection.json()["cheatsheet"]["card_states"][card_id] == "got_it"

    rating["rating"] = "shaky"
    assert client.post("/api/interview/cheatsheet/rate", json=rating).status_code == 200
    updated = client.get("/interview").context["initial_cheatsheet"]
    assert updated["card_states"][card_id] == "shaky"
    assert 0 not in updated["revised_indices"]


def test_interview_cheatsheet_export_html(client):
    res = client.get("/interview/cheatsheet/export?tech=FastAPI")
    assert res.status_code == 200
    assert "text/html" in res.headers["content-type"]
    assert "attachment;" in res.headers.get("content-disposition", "")
    assert "fastapi_interview_cheatsheet.html" in res.headers.get("content-disposition", "")
    assert "<!doctype html>" in res.text


def test_interview_page_renders_cheatsheet_elements(client):
    res = client.get("/interview")
    assert res.status_code == 200
    # Tabs exist
    assert "tabBtnSimulator" in res.text
    assert "tabBtnCheatsheet" in res.text
    assert "viewCheatsheet" in res.text
    # Cheatsheet controls exist
    assert "csTechNav" in res.text
    assert "csSearch" in res.text
    assert "csExpandAll" in res.text
    assert "csCollapseAll" in res.text
    assert "csRandomCard" in res.text
    assert "csExportHtml" in res.text
    assert "csProgressFill" in res.text
    # Resume selector elements exist
    assert "iv-selected-resume" in res.text
    assert "csResumeSelect" in res.text
    # WCAG accessibility: tabs have corresponding tabpanels and labels match visible text
    assert 'role="tabpanel" aria-labelledby="tabBtnSimulator"' in res.text
    assert 'role="tabpanel" aria-labelledby="tabBtnCheatsheet"' in res.text
    assert 'aria-label="+ Upload Resume"' in res.text


def test_resume_controls_visible_outside_cheatsheet_preferences(signed_in_client):
    from bs4 import BeautifulSoup

    page = BeautifulSoup(signed_in_client.get("/interview").text, "html.parser")
    header = page.select_one("#viewCheatsheet .cs-deck")
    bar = header.select_one(":scope > .cs-resume-bar")
    assert bar and not bar.has_attr("hidden")
    assert bar.select_one("label[for=csResumeSelect]").get_text(strip=True) == "Target resume"
    assert bar.select_one("#csResumeSelect option[selected]")
    assert bar.select_one(".cs-resume-upload").get_text(strip=True) == "Upload resume"
    assert bar.select_one("#csDeleteResumeBtn")["aria-label"] == "Delete selected resume"
    assert len(page.select("#sharedResumeFileInput")) == 1
    assert header.select_one("#csPreferences[hidden] #csJdInput")
    assert not header.select_one("#csPreferences #csResumeSelect")


def test_guest_cheatsheet_has_signin_without_private_resume_controls(client):
    from bs4 import BeautifulSoup

    page = BeautifulSoup(client.get("/interview").text, "html.parser")
    bar = page.select_one("#viewCheatsheet .cs-deck > .cs-resume-bar")
    assert bar.select_one('a[href="/login"]')
    assert not bar.select("select, button, input")


def test_api_interview_resumes(client):
    res = client.get("/api/interview/resumes")
    assert res.status_code == 200
    data = res.json()
    assert "resumes" in data
    assert "selected_resume_id" in data
    assert len(data["resumes"]) >= 1
    # Verify no report review history runs clutter the dropdown
    for r in data["resumes"]:
        assert not r["id"].startswith("report_")
        assert "Review (" not in r["title"]


def test_api_interview_select_resume(signed_in_client):
    client = signed_in_client
    # Fetch list
    list_res = client.get("/api/interview/resumes")
    assert list_res.status_code == 200
    resumes = list_res.json()["resumes"]
    first_id = resumes[0]["id"]

    # Select resume
    sel_res = client.post("/api/interview/select-resume", json={"resume_id": first_id})
    assert sel_res.status_code == 200
    sel_data = sel_res.json()
    assert sel_data["success"] is True
    assert sel_data["selected_resume_id"] == first_id
    assert "resume_technologies" in sel_data
    assert "cheatsheet" in sel_data


def test_api_interview_select_resume_invalid(signed_in_client):
    client = signed_in_client
    res = client.post("/api/interview/select-resume", json={"resume_id": "non_existent_id_12345"})
    assert res.status_code == 404


def test_api_interview_upload_resume(signed_in_client):
    client = signed_in_client
    # Test uploading a new text resume
    resume_content = b"""
    John Doe
    Backend Software Engineer
    Technologies: Python, FastAPI, Docker, PostgreSQL, Redis, Kubernetes
    Experience building high performance REST APIs with FastAPI and asyncpg.
    """
    files = {"file": ("my_custom_resume.txt", resume_content, "text/plain")}
    data = {"target_role": "Backend Engineer"}
    res = client.post("/api/interview/upload-resume", files=files, data=data)
    assert res.status_code == 200
    res_data = res.json()
    assert res_data["success"] is True
    assert "my_custom_resume" in res_data["title"]
    assert "FastAPI" in res_data["resume_technologies"]
    assert "cheatsheet" in res_data
    assert res_data["selected_resume_id"]


def test_api_interview_upload_resume_empty(signed_in_client):
    client = signed_in_client
    files = {"file": ("empty.txt", b"", "text/plain")}
    res = client.post("/api/interview/upload-resume", files=files)
    assert res.status_code == 400


def test_api_interview_upload_resume_invalid_format(signed_in_client):
    client = signed_in_client
    files = {"file": ("malware.exe", b"binarycontent", "application/octet-stream")}
    res = client.post("/api/interview/upload-resume", files=files)
    assert res.status_code == 400


def test_interview_page_error_handling_and_toast(client):
    res = client.get("/interview")
    assert res.status_code == 200
    # Toast notification container exists
    assert 'id="ivToast"' in res.text
    assert 'role="status"' in res.text
    assert 'aria-live="polite"' in res.text
    # Heading level hierarchy valid: h2 for verdict breakdown
    assert '<h2 class="iv-verdict-heading">Question Breakdown</h2>' in res.text
    # No aria-label on span tags
    assert '<span class="cs-tech-remove" title=' not in res.text
    # Tech pills use aria-pressed, not role="tab"
    assert 'class="cs-tech-pill active" onclick="selectTechnology(this.dataset.tech, this)" aria-pressed="true" data-tech="FastAPI"' in res.text


def test_global_exception_handler_returns_json_for_api_endpoints(signed_in_client, monkeypatch):
    client = signed_in_client
    import routers.interview
    def broken_func(*args, **kwargs):
        raise RuntimeError("Simulated internal backend error")

    monkeypatch.setattr(routers.interview, "resolve_resume_context", broken_func)
    res = client.get("/api/interview/cheatsheet?tech=Python")
    assert res.status_code == 500
    data = res.json()
    assert "error" in data
    assert "Simulated internal backend error" in data["error"] or "Failed to load" in data["error"]


def test_interview_page_javascript_syntax_valid(client):
    import re
    import subprocess
    import tempfile

    res = client.get("/interview")
    assert res.status_code == 200
    script_match = re.search(r"<script>(.*?)</script>", res.text, re.DOTALL)
    assert script_match, "Inline script tag not found"
    js_code = script_match.group(1)

    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as tf:
        tf.write(js_code)
        tf_path = tf.name

    result = subprocess.run(["node", "-c", tf_path], check=False, capture_output=True, text=True)
    assert result.returncode == 0, f"JavaScript syntax error in interview.html: {result.stderr}"


def test_detect_technology_domain_and_deterministic_cards():
    from services.interview.cheatsheet_generator import (
        _detect_technology_domain,
        _generate_deterministic_cards,
    )

    assert _detect_technology_domain("PostgreSQL") == "database"
    assert _detect_technology_domain("MongoDB") == "database"
    assert _detect_technology_domain("Apache Kafka") == "streaming"
    assert _detect_technology_domain("Docker") == "devops"
    assert _detect_technology_domain("Kubernetes") == "devops"
    assert _detect_technology_domain("React") == "frontend"
    assert _detect_technology_domain("FastAPI") == "framework"
    assert _detect_technology_domain("Python") == "language"

    # Verify deterministic cards have real code snippets and comprehensive Q&A coverage
    db_cards = _generate_deterministic_cards("PostgreSQL", "Database Engineer")
    assert len(db_cards) >= 12
    assert any("CREATE INDEX" in c[3] or "shared_buffers" in c[3] for c in db_cards)
    assert sum(1 for c in db_cards if c[0] == "Q&A") >= 5

    kafka_cards = _generate_deterministic_cards("Kafka", "Streaming Engineer")
    assert len(kafka_cards) >= 12
    assert any("acks" in c[3] or "group.id" in c[3] for c in kafka_cards)
    assert sum(1 for c in kafka_cards if c[0] == "Q&A") >= 5

    for domain_tech in ["React", "AWS", "FastAPI", "Node.js", "Python", "Rust", "GraphQL"]:
        cards = _generate_deterministic_cards(domain_tech, "Senior Engineer")
        assert len(cards) >= 12, f"{domain_tech} fallback should have >=12 cards"
        assert sum(1 for c in cards if c[0] == "Q&A") >= 5, f"{domain_tech} fallback should have >=5 Q&A cards"


def test_curated_decks_comprehensive_coverage():
    from services.interview.cheatsheet_generator import CURATED_DECKS

    expected_techs = [
        "fastapi", "python", "postgresql", "docker", "react", "redis",
        "sql", "kubernetes", "aws", "kafka", "git", "system_design",
        "nodejs", "typescript", "django", "mongodb", "graphql",
    ]
    for tech in expected_techs:
        assert tech in CURATED_DECKS, f"Missing curated deck for {tech}"
        deck = CURATED_DECKS[tech]
        assert len(deck) >= 12, f"{tech} curated deck should have >=12 cards, got {len(deck)}"
        qa_cards = [c for c in deck if c[0] == "Q&A"]
        assert len(qa_cards) >= 2, f"{tech} curated deck should include Q&A cards"
        for card in deck:
            assert len(card) == 6
            assert card[1].strip() and card[2].strip()


def test_extract_project_talking_points_dynamic():
    from services.interview.cheatsheet_generator import (
        extract_project_talking_points_for_tech,
    )

    sample_resume = """
    # Experience
    ### Acme Corp - Senior Infrastructure Engineer
    - Architected Kubernetes clusters across 3 regions serving 40k req/sec with sub-second response times.
    - Automated Docker container deployments using GitHub Actions pipelines.

    ### Beta Labs - Distributed Systems Architect
    - Built real-time Apache Kafka streaming ingestion pipelines processing 500GB daily.
    """
    pts = extract_project_talking_points_for_tech(sample_resume, "Kubernetes")
    assert len(pts) >= 1
    assert "Acme Corp" in pts[0]["context"]
    assert "Kubernetes clusters" in pts[0]["point"]

    kafka_pts = extract_project_talking_points_for_tech(sample_resume, "Kafka")
    assert len(kafka_pts) >= 1
    assert "Beta Labs" in kafka_pts[0]["context"]
    assert "Apache Kafka" in kafka_pts[0]["point"]


def test_interview_page_tab_accessibility_attributes(client):
    res = client.get("/interview")
    assert res.status_code == 200
    html = res.text
    # Tabs have tabindex and aria-controls
    assert 'id="tabBtnSimulator" role="tab" aria-selected="true" aria-controls="viewSimulator" tabindex="0"' in html
    assert 'id="tabBtnCheatsheet" role="tab" aria-selected="false" aria-controls="viewCheatsheet" tabindex="-1"' in html
    # Tabpanels have role="tabpanel" and tabindex="0"
    assert 'id="viewSimulator" class="iv-view-pane active" role="tabpanel" aria-labelledby="tabBtnSimulator" tabindex="0"' in html
    assert 'id="viewCheatsheet" class="iv-view-pane" role="tabpanel" aria-labelledby="tabBtnCheatsheet" tabindex="0"' in html


def test_dynamic_resume_tech_extraction_and_usage_detection():
    from services.interview.cheatsheet_generator import check_tech_used_in_resume

    resume = """
    Technical Skills: Python, Snowflake, Apache Airflow, Terraform, PySpark, dbt
    Experience:
    ### DataCorp - Senior Data Engineer
    - Built automated ETL pipelines in Apache Airflow and PySpark processing 2TB daily.
    """
    techs = extract_technologies_from_resume(resume)
    assert "Python" in techs
    assert "Snowflake" in techs
    assert "Apache Airflow" in techs
    assert "Terraform" in techs
    assert "dbt" in techs

    # Used in experience
    used_exp = check_tech_used_in_resume(resume, "Apache Airflow")
    assert used_exp["used_in_resume"] is True
    assert used_exp["resume_match_status"] == "experience"
    assert len(used_exp["project_points"]) >= 1

    # Listed in skills only
    used_skills = check_tech_used_in_resume(resume, "Snowflake")
    assert used_skills["used_in_resume"] is True
    assert used_skills["resume_match_status"] == "skills_only"

    # Not used in resume
    not_used = check_tech_used_in_resume(resume, "Rust")
    assert not_used["used_in_resume"] is False
    assert not_used["resume_match_status"] == "not_found"


def test_api_cheatsheet_add_parses_selected_resume(signed_in_client):
    client = signed_in_client
    # Upload a resume with Snowflake in experience
    resume_content = b"""
    Alex Rivera
    Data Platform Engineer
    Skills: Python, Snowflake, Terraform
    Experience:
    ### FinData Inc - Data Engineer
    - Migrated legacy warehouse workloads to Snowflake cutting query cost by 40%.
    """
    up_res = client.post(
        "/api/interview/upload-resume",
        files={"file": ("data_eng_resume.txt", resume_content, "text/plain")},
        data={"target_role": "Data Engineer"},
    )
    assert up_res.status_code == 200
    selected_id = up_res.json()["selected_resume_id"]
    assert "Snowflake" in up_res.json()["resume_technologies"]

    # Add Snowflake -> should detect used_in_resume = True
    add_used = client.post("/api/interview/cheatsheet/add", json={"tech": "Snowflake", "resume_id": selected_id})
    assert add_used.status_code == 200
    used_data = add_used.json()
    assert used_data["used_in_resume"] is True
    assert used_data["resume_match_status"] == "experience"

    # Add Rust (not on resume) -> should detect used_in_resume = False
    add_unused = client.post("/api/interview/cheatsheet/add", json={"tech": "Rust", "resume_id": selected_id})
    assert add_unused.status_code == 200
    unused_data = add_unused.json()
    assert unused_data["used_in_resume"] is False
    assert unused_data["resume_match_status"] == "not_found"


def test_two_stage_topic_discovery_and_card_coverage(monkeypatch):
    import services.interview.cheatsheet_generator as cg

    monkeypatch.setattr(cg, "get_ai_providers", lambda *args, **kwargs: [("dummy_client", ["dummy-model"], "Mock")])
    captured_prompts = []

    def fake_invoke(providers, prompt, max_tokens=4000):
        captured_prompts.append(prompt)
        if len(captured_prompts) == 1:
            return {
                "topics": [
                    {"category": "Architecture", "topic": "Micro-partitions & Clustering", "focus": "Pruning"},
                    {"category": "Performance", "topic": "Result Cache vs Warehouse Cache", "focus": "Caching"},
                    {"category": "Q&A", "topic": "Q: How does Time Travel differ from Fail-safe?", "focus": "Retention"},
                    {"category": "Security", "topic": "RBAC & Dynamic Data Masking", "focus": "Access control"},
                    {"category": "Reliability", "topic": "Snowpipe vs Streams and Tasks", "focus": "Ingestion"},
                ]
            }
        return {
            "cards": [
                {
                    "category": "Architecture",
                    "title": "Micro-partitions & Clustering",
                    "definition": "Snowflake stores tables in 50-500MB micro-partitions.",
                    "code": "ALTER TABLE events CLUSTER BY (event_date);",
                    "work_experience": "Reduced scan cost by 60%.",
                    "interview_tip": "Explain pruning.",
                },
                {
                    "category": "Performance",
                    "title": "Result Cache vs Warehouse Cache",
                    "definition": "Result cache persists 24h; local SSD cache lives on warehouse.",
                    "code": "SELECT * FROM table;",
                    "work_experience": "Cut warehouse spend.",
                    "interview_tip": "Distinguish both caches.",
                },
                {
                    "category": "Q&A",
                    "title": "Q: How does Time Travel differ from Fail-safe?",
                    "definition": "A: Time Travel is user-queryable (up to 90d); Fail-safe is 7d Snowflake-managed recovery.",
                    "code": "SELECT * FROM orders AT(OFFSET => -3600);",
                    "work_experience": "Recovered dropped table.",
                    "interview_tip": "Note edition limits.",
                },
                {
                    "category": "Security",
                    "title": "RBAC & Dynamic Data Masking",
                    "definition": "Masking policies redact PII at query time by role.",
                    "code": "CREATE MASKING POLICY email_mask AS (val STRING) ...",
                    "work_experience": "Enforced PII masking.",
                    "interview_tip": "Mention role hierarchy.",
                },
                {
                    "category": "Reliability",
                    "title": "Snowpipe vs Streams and Tasks",
                    "definition": "Snowpipe ingests continuously; Streams + Tasks transform incrementally.",
                    "code": "CREATE TASK etl_task SCHEDULE = '5 MINUTE' ...",
                    "work_experience": "Automated CDC pipeline.",
                    "interview_tip": "Compare latency vs cost.",
                },
            ]
        }

    monkeypatch.setattr(cg, "_invoke_json_llm", fake_invoke)
    cards = cg._generate_custom_cards_via_ai("Snowflake", "Data Engineer", "Built Snowflake pipelines")
    assert len(captured_prompts) == 3
    assert len(cards) == 10
    assert any(c[1].startswith("Q:") for c in cards)


def test_get_ai_providers_accepts_timeout_arg(monkeypatch):
    from services.interview import cheatsheet_generator as cg
    import services.ai.provider as provider_mod

    seen = {}

    def fake_shared(timeout=25, **kwargs):
        seen["timeout"] = timeout
        return [("mock-cli", ["mock-model"], "Mock")]

    monkeypatch.setattr(provider_mod, "get_ai_providers", fake_shared)
    res = cg.get_ai_providers(timeout=8)
    assert seen["timeout"] == 8
    assert res == [("mock-cli", ["mock-model"], "Mock")]


def test_ai_generation_failure_logs_warning_and_falls_back(monkeypatch, caplog):
    import logging
    from services.interview import cheatsheet_generator as cg

    monkeypatch.setattr(cg, "get_ai_providers", lambda timeout=25: [("mock-cli", ["mock-model"], "Mock")])

    def boom(*args, **kwargs):
        raise RuntimeError("mock provider failure")

    monkeypatch.setattr(cg, "_generate_custom_cards_via_ai", boom)
    with caplog.at_level(logging.WARNING):
        payload = cg.get_cheatsheet_for_technology("CustomTechXYZ", force_ai=True)

    assert any("AI cheatsheet generation failed" in rec.message and rec.exc_info for rec in caplog.records)
    assert payload["cards"] and len(payload["cards"]) >= 4


def test_failed_ai_provider_returns_template_not_cached_and_hides_tiers(monkeypatch):
    from services.interview import cheatsheet_generator as cg
    import db.repositories.cheatsheets as repo

    saved_calls = []
    monkeypatch.setattr(repo, "get_global_cheatsheet_deck", lambda k: None)
    monkeypatch.setattr(repo, "save_global_cheatsheet_deck", lambda *a, **kw: saved_calls.append(a))
    monkeypatch.setattr(cg, "get_ai_providers", lambda timeout=25: [("mock-cli", ["mock-model"], "Mock")])
    monkeypatch.setattr(cg, "_invoke_json_llm", lambda *a, **kw: None)

    payload = cg.get_cheatsheet_for_technology("MCP", resume_text="Skills: Python, SQL", target_role="Data Engineer")
    assert payload["source"] == "template"
    assert payload["blueprint_summary"]["status"] == "template"
    assert payload["blueprint_summary"]["must_count"] == 0
    assert payload["blueprint_summary"]["areas"] == []
    assert all("tier" not in c for c in payload["structured_cards"])
    assert saved_calls == []


def test_valid_ai_provider_returns_ai_generated_and_is_cached(monkeypatch):
    from services.interview import cheatsheet_generator as cg
    import db.repositories.cheatsheets as repo

    saved_calls = []
    monkeypatch.setattr(repo, "get_global_cheatsheet_deck", lambda k: None)
    monkeypatch.setattr(repo, "save_global_cheatsheet_deck", lambda *a, **kw: saved_calls.append((a, kw)))
    monkeypatch.setattr(cg, "get_ai_providers", lambda timeout=25: [("mock-cli", ["mock-model"], "Mock")])

    counter = {"n": 0}

    def fake_invoke(providers, prompt, max_tokens=2400):
        counter["n"] += 1
        n = counter["n"]
        return {
            "cards": [
                {
                    "category": "Basics",
                    "title": f"MCP Topic {n}A",
                    "definition": "Clear answer.",
                    "code": "print('ok')",
                    "work_experience": "Used in backend services.",
                    "interview_tip": "Avoid pitfall.",
                },
                {
                    "category": "Architecture",
                    "title": f"MCP Arch {n}B",
                    "definition": "Clear architecture answer.",
                    "code": "print('arch')",
                    "work_experience": "Used in distributed services.",
                    "interview_tip": "Watch latency.",
                },
            ]
        }

    monkeypatch.setattr(cg, "_invoke_json_llm", fake_invoke)
    payload = cg.get_cheatsheet_for_technology("MCP", resume_text="Skills: Python, SQL", target_role="Data Engineer")
    assert payload["source"] == "ai_generated"
    assert payload["blueprint_summary"]["status"] == "ai_unreviewed"
    assert len(saved_calls) == 1
    assert saved_calls[0][0][0] == "mcp"


def test_ai_timeouts_differ_by_stage(monkeypatch):
    from services.interview import cheatsheet_generator as cg

    timeouts_seen = []

    def fake_providers(timeout=25):
        timeouts_seen.append(timeout)
        return []

    monkeypatch.setattr(cg, "get_ai_providers", fake_providers)
    cg._discover_interview_topics_via_ai("MCP", "Data Engineer")
    cg._generate_custom_cards_via_ai("MCP", "Data Engineer")
    assert timeouts_seen == [8, 30]


def test_provider_logs_distinct_warning_for_402_and_429(caplog):
    import logging
    from types import SimpleNamespace
    from services.ai import provider as prov

    class FakeStatusError(Exception):
        def __init__(self, status_code, msg):
            super().__init__(msg)
            self.status_code = status_code

    def make_client(status_code, msg):
        def create(**kwargs):
            raise FakeStatusError(status_code, msg)

        return SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))

    providers = [
        (make_client(402, "insufficient credits"), ["m-402"], "OpenRouter"),
        (make_client(429, "rate limit exceeded"), ["m-429"], "Gemini"),
    ]
    with caplog.at_level(logging.WARNING, logger="services.ai.provider"):
        res = prov.invoke_json_llm(providers, "Return JSON")
    assert res is None
    msgs = [r.message for r in caplog.records]
    assert any("402" in m and "credits/quota" in m for m in msgs)
    assert any("429" in m and "rate-limited" in m for m in msgs)


def test_delete_uploaded_resume_in_cheatsheet_selector(signed_in_client):
    client = signed_in_client
    upload_resp = client.post(
        "/api/interview/upload-resume",
        files={"file": ("temp_resume.txt", b"Skills: Python, FastAPI, PostgreSQL", "text/plain")},
        data={"target_role": "Backend Developer"},
    )
    assert upload_resp.status_code == 200
    uploaded_id = upload_resp.json()["selected_resume_id"]

    bad_resp = client.delete("/api/interview/resume?resume_id=__upload__")
    assert bad_resp.status_code == 400

    del_resp = client.delete(f"/api/interview/resume?resume_id={uploaded_id}")
    assert del_resp.status_code == 200
    payload = del_resp.json()
    assert payload["success"] is True
    assert payload["deleted_resume_id"] == uploaded_id
    assert all(r["id"] != uploaded_id for r in payload["resumes"])
    assert payload["cheatsheet"]["cards"]


def test_shared_global_cache_excludes_resume_pii(monkeypatch):
    from services.interview import cheatsheet_generator as cg
    import db.repositories.cheatsheets as repo

    prompts = []
    saved_globals = []

    monkeypatch.setattr(cg, "get_ai_providers", lambda timeout=25: [("fake", ["m"], "Fake")])
    monkeypatch.setattr(repo, "get_global_cheatsheet_deck", lambda key: None)
    monkeypatch.setattr(
        repo,
        "save_global_cheatsheet_deck",
        lambda *args, **kwargs: saved_globals.append((args, kwargs)),
    )

    def fake_invoke(providers, prompt, max_tokens=2000):
        prompts.append(prompt)
        if '"topics"' in prompt:
            return {
                "topics": [
                    {"category": "Architecture" if i < 6 else "Q&A", "topic": f"Topic {i}", "focus": "Core internals"}
                    for i in range(1, 13)
                ]
            }
        start = 1 if "Topic 2" in prompt and "Topic 10" not in prompt else 7
        return {
            "cards": [
                {
                    "category": "Architecture" if i < 6 else "Q&A",
                    "title": f"CustomTechX Topic {i}",
                    "definition": "Grounded technical explanation with clear trade-offs.",
                    "code": "const x = 1;",
                    "work_experience": "Standard production integration pattern.",
                    "interview_tip": "Explain failure modes clearly.",
                }
                for i in range(start, start + 6)
            ]
        }

    monkeypatch.setattr(cg, "_invoke_json_llm", fake_invoke)

    secret_project = "SecretBankLedgerPipeline"
    payload = cg.get_cheatsheet_for_technology(
        "CustomTechX",
        resume_text=f"Projects:\n- Built {secret_project} with CustomTechX handling payment settlements.\nSkills: CustomTechX",
        target_role="Staff Engineer",
    )
    assert payload["source"] == "ai_generated"
    assert prompts
    assert all(secret_project not in p for p in prompts)
    assert len(saved_globals) == 1
    _tech_key, _tech_name, saved_bp, saved_deck = saved_globals[0][0]
    assert secret_project not in str(saved_bp)
    assert secret_project not in str(saved_deck)
    assert any(secret_project in c[5] for c in payload["cards"])


def test_force_ai_curated_source_unique_ids_and_preserves_custom_flag(signed_in_client, monkeypatch):
    from services.interview import cheatsheet_generator as cg
    import db.repositories.cheatsheets as repo
    from core.database import get_user_cheatsheets

    saved_global_keys = []
    monkeypatch.setattr(cg, "get_ai_providers", lambda timeout=25: [("fake", ["m"], "Fake")])
    monkeypatch.setattr(
        repo,
        "save_global_cheatsheet_deck",
        lambda key, *args, **kwargs: saved_global_keys.append(key),
    )

    call_n = {"n": 0}

    def fake_invoke(providers, prompt, max_tokens=2000):
        call_n["n"] += 1
        if '"topics"' in prompt:
            return {
                "topics": [
                    {"category": "Architecture" if i < 6 else "Q&A", "topic": f"Fresh Topic {i}", "focus": "Core design"}
                    for i in range(1, 13)
                ]
            }
        start = 1 if "Fresh Topic 2" in prompt and "Fresh Topic 10" not in prompt else 7
        return {
            "cards": [
                {
                    "category": "Architecture" if i < 6 else "Q&A",
                    "title": f"Fresh Topic {i}",
                    "definition": f"Detailed answer for fresh topic {i}.",
                    "code": f"x_{i} = {i}",
                    "work_experience": "Used in distributed APIs.",
                    "interview_tip": "Highlight latency trade-offs.",
                }
                for i in range(start, start + 6)
            ]
        }

    monkeypatch.setattr(cg, "_invoke_json_llm", fake_invoke)

    # 1. Regenerate a curated tech ("Python"): must return source="ai_generated", not overwrite global curated cache, and use new topic IDs
    from services.interview.blueprints import load_deck

    bundled_ids = {c["id"] for c in load_deck("python")["cards"]}
    regen_res = signed_in_client.get("/api/interview/cheatsheet?tech=Python&force_ai=1")
    assert regen_res.status_code == 200
    regen_data = regen_res.json()
    assert regen_data["source"] == "ai_generated"
    assert "python" not in saved_global_keys
    sc_ids = [c["id"] for c in regen_data["structured_cards"]]
    assert len(sc_ids) == len(set(sc_ids)) == len(regen_data["structured_cards"])
    assert set(sc_ids).isdisjoint(bundled_ids)
    assert all(cid.startswith("python-") for cid in sc_ids)

    # 2. Custom technology stays marked is_custom=True after reload with force_ai=1
    add_res = signed_in_client.post("/api/interview/cheatsheet/add", json={"tech": "CustomGraph"})
    assert add_res.status_code == 200
    reload_res = signed_in_client.get("/api/interview/cheatsheet?tech=CustomGraph&force_ai=1")
    assert reload_res.status_code == 200
    tech_list = signed_in_client.get("/api/interview/technologies").json()
    assert "CustomGraph" in tech_list["custom_technologies"]
    ctx = signed_in_client.get("/interview").context
    email = ctx["request"].session["user_email"]
    user_rows = [r for r in get_user_cheatsheets(email) if r["tech_name"].lower() == "customgraph"]
    assert user_rows and user_rows[0]["is_custom"] is True


def test_cheatsheet_study_plan_and_jd_for_custom_and_short_tech(signed_in_client, monkeypatch):
    from db.repositories.cheatsheets import get_global_cheatsheet_deck, save_global_cheatsheet_deck

    sample_cards = [
        {
            "id": f"rust-topic-{i}",
            "topic_id": f"rust-topic-{i}",
            "category": "Concurrency" if i == 1 else "Basics",
            "title": "Tokio Async Runtime & Pinning" if i == 1 else f"Rust Ownership Concept {i}",
            "answer_30s": "Tokio schedules tasks across worker threads using futures and wakers.",
            "code_example": "tokio::spawn(async move { work().await });",
            "typical_use": "High-concurrency network services.",
            "follow_ups": ["Compare Send and Sync bounds."],
            "tier": "must" if i <= 4 else "common",
            "level": "mid",
        }
        for i in range(1, 7)
    ]
    sample_bp = {
        "tech": "rust",
        "areas": [
            {
                "id": "core",
                "name": "Core Rust",
                "topics": [
                    {"id": c["topic_id"], "tier": c["tier"], "level": "mid", "weight": 8 if i == 0 else 5}
                    for i, c in enumerate(sample_cards)
                ],
            }
        ],
    }
    save_global_cheatsheet_deck("rust", "Rust", sample_bp, {"tech": "rust", "cards": sample_cards})
    assert get_global_cheatsheet_deck("rust") is not None

    # Cached custom/AI tech works in study planner
    plan_res = signed_in_client.post(
        "/api/interview/cheatsheet/plan",
        json={"tech": "Rust", "minutes_available": 30, "level": "senior", "jd_text": "Need Tokio async concurrency"},
    )
    assert plan_res.status_code == 200
    assert plan_res.json()["plan_ids"]

    # Deterministic fallback tech without global blueprint still builds a non-empty plan
    fallback_plan = signed_in_client.post(
        "/api/interview/cheatsheet/plan",
        json={"tech": "Elixir", "minutes_available": 30, "level": "senior"},
    )
    assert fallback_plan.status_code == 200
    assert fallback_plan.json()["plan_ids"]

    # JD scoring on non-bundled tech & short tech_key handling
    jd_res = signed_in_client.post(
        "/api/interview/cheatsheet/jd",
        json={"tech": "Go", "jd_text": "Experience optimizing concurrency, latency profiling, and circuit breakers"},
    )
    assert jd_res.status_code == 200
    assert jd_res.json()["matched_ids"]

    from services.interview.blueprints import score_jd_relevance

    short_cards = [{"id": "ai-1", "topic_id": "ai-1", "title": "Embeddings", "category": "Core", "answer_30s": "Vector indexing with ai retrieval."}]
    assert score_jd_relevance(short_cards, "Need ai ranking skills", tech_key="").get("ai-1", 1.0) == 1.0
    assert score_jd_relevance(short_cards, "Need ai ranking skills", tech_key="ai").get("ai-1", 1.0) > 1.0


def test_tailor_attaches_unmatched_fallback_project_once():
    from services.interview.cheatsheet_generator import tailor_cheatsheet_for_resume

    cards = [
        ["Architecture", "Memory Model", "Desc", "code", "work", "tip"],
        ["Q&A", "Q: Zero-copy buffers?", "A: Details", "code", "work", "tip"],
        ["Q&A", "Q: Graceful shutdown?", "A: Details", "code", "work", "tip"],
        ["Q&A", "Q: Connection pooling?", "A: Details", "code", "work", "tip"],
    ]
    resume_text = "Projects:\n- Built AuroraInvoice generator for quarterly billing.\n"
    tailored = tailor_cheatsheet_for_resume(cards, resume_text)
    qa_with_project = [c for c in tailored if c[0] == "Q&A" and "AuroraInvoice" in c[5]]
    assert len(qa_with_project) <= 1


def test_deterministic_fallback_clean_snippets_and_code_lang():
    from services.interview.cheatsheet_decks import build_domain_deterministic_cards
    from services.interview.cheatsheet_generator import _infer_code_lang, _strip_code_fences

    for tech, role, domain in [
        ("NextUI", "Frontend Engineer", "frontend"),
        ("Terraform", "Cloud Engineer", "cloud"),
        ("Pulumi", "Platform Engineer", "general"),
        ("Deno", "Backend Engineer", "runtime"),
        ("Zig", "Systems Engineer", "language"),
    ]:
        cards = build_domain_deterministic_cards(tech, role, domain)
        all_text = "\n".join(" ".join(str(x) for x in c) for c in cards).lower()
        for banned in ("35%", "450ms to 85ms", "10x", "saving weeks of maintenance", "import asyncio", "import logging", "import os"):
            assert banned not in all_text

    code = _strip_code_fences("```rust\nfn main() { println!(\"hi\"); }\n```")
    lang = _infer_code_lang("Rust", code)
    assert lang == "rust"
    assert code.startswith("fn main()")

    # Pseudo-code labeled for Python falls back to 'text' when invalid Python syntax
    py_lang = _infer_code_lang("Python", "Step 1 -> Validate => Persist -> Return")
    assert py_lang == "text"


