"""Regression examples use fictional applicants. No provider account is needed."""

import io
import json

import pytest
from reportlab.pdfgen.canvas import Canvas

from services.resume import scoring
from services.resume.editor import analyze, editor_context
from services.resume.matching import extract_resume_skills
from services.resume.resume_parser import extract_pdf, extract_text_from_latex

review = scoring.score_resume_heuristically
JOB = "Required: Python, PostgreSQL and Docker. Preferred: AWS."
WORK = """Casey Example
casey@example.invalid
EXPERIENCE
Backend Engineer, Example Systems, 2021 - 2025
- Built a Python API handling 900 requests per day.
- Reduced latency by 42% using PostgreSQL indexes.
- Automated Docker deployments and cut failures by 30%.
EDUCATION
BSc in Computer Science"""
WEAK = """Casey Example
casey@example.invalid
EXPERIENCE
- Worked on improving API performance.
- Assisted with releases for clients.
- Helped with database updates.
SKILLS
Python, PostgreSQL, Docker
EDUCATION
BSc in Computer Science"""


def test_strong_ranks_above_vague_and_denied():
    strong = review(WORK, JOB)
    weak = review(WEAK, JOB)
    denial = review("No experience with Python, PostgreSQL, Docker or AWS.", JOB)
    assert strong["scores"]["Overall"] > weak["scores"]["Overall"] > denial["scores"]["Overall"]
    assert strong["scores"]["Status"] == "Interview Ready"
    assert strong["keyword_coverage"] == weak["keyword_coverage"] == 75
    assert weak["job_match_percent"] == denial["job_match_percent"] == denial["keyword_coverage"] == 0
    assert strong["job_match_percent"] == 86
    assert strong["benchmarking"]["matched_requirements"] == 3
    assert strong["benchmarking"]["missing_critical"] == []
    assert strong["keyword_gaps"][0]["priority"] == "Useful"
    assert all(t["source"] in JOB and t["evidence"] in WORK for t in strong["requirements"])


@pytest.mark.parametrize("n,expected", [(2, 50), (20, 95)])
def test_real_keyword_denominator(n, expected):
    terms = "Python SQL AWS Docker Terraform Flask PostgreSQL Redis Kafka Linux Git Java Ruby JavaScript Azure FastAPI TypeScript Kubernetes GCP Excel".split()[
        :n
    ]
    text = "Skills\n" + ", ".join(terms[:-1])
    result = review(text, "Required: " + ", ".join(terms))
    assert result["keyword_coverage"] == expected
    assert result["job_match_percent"] == 0
    assert result["benchmarking"]["total_requirements"] == n
    assert len(result["requirements"]) == n
    assert result["scores"]["Status"] == "Not Ready"


@pytest.mark.parametrize(
    "phrase",
    [
        "No experience with Python or Docker.",
        "Never used Python or Docker.",
        "Worked with Go but not Python or Docker.",
        "Unfamiliar with Python and Docker.",
        "Interested in learning Python and Docker.",
        "I have no professional experience with Python or Docker.",
        "Built a tool without Python or Docker.",
        "Python: no experience. Docker: never used.",
    ],
)
def test_negative_and_aspirational_language(phrase):
    result = review(phrase, "Python, Docker")
    assert result["keyword_coverage"] == result["job_match_percent"] == 0


def test_aliases_negation_scope_and_or_groups():
    assert set(extract_resume_skills("C++, C#, REST APIs, K8s, NodeJS, Go, Postgres, .NET")) == {
        "c++",
        "c#",
        "rest api",
        "kubernetes",
        "node.js",
        "go",
        "postgresql",
        ".net",
    }
    assert not extract_resume_skills("We go to the post office. Javascripted tools, NoSQLish.")
    result = review(
        "Built services with Postgres and K8s but never used AWS.",
        "Required: PostgreSQL or MySQL, Kubernetes. Preferred: AWS.",
    )
    assert result["benchmarking"]["total_requirements"] == 3
    assert result["keyword_coverage"] == 67 and result["job_match_percent"] == 80
    assert [t["requirement"] for t in result["requirements"]] == ["PostgreSQL or MySQL", "Kubernetes", "AWS"]


def test_lesser_known_requirements_and_exclusions():
    result = review(
        "Built reports with Metabase and SQL.", "Required: Metabase, SQL, SQL. Python is not required."
    )
    assert result["job_match_percent"] == result["keyword_coverage"] == 100
    assert result["benchmarking"]["total_requirements"] == 2


def test_years_and_education_are_separate():
    result = review(WORK, "Three years of experience. Bachelor's degree.")
    assert result["job_match_percent"] == 100
    assert review("Education\nCollege 2010 - 2020", "Requires 5 years of experience")["job_match_percent"] == 0
    assert review("No experience in sales", "Required: Sales")["job_match_percent"] == 0


def test_level_and_tier_are_real_inputs():
    entry = review(WORK, JOB, seniority="Intern", company_tier="Startup")
    lead = review(WORK, JOB, seniority="Lead", company_tier="Enterprise")
    assert entry["scores"]["Impact"] > lead["scores"]["Impact"]
    assert entry["weights"] != lead["weights"]
    assert any("ownership" in r for r in lead["recruiter_simulation"]["risks"])
    assert review(WORK, JOB, region="India")["scores"] == review(WORK, JOB, region="US")["scores"]


def test_no_target_does_not_invent_requirements():
    result = review("Jordan Example\nEducation", target_role="Unmapped specialty")
    assert not result["requirements"] and not result["keyword_gaps"]
    assert "Python" not in json.dumps(result)
    assert result["scores"]["ATS"] < 5 and result["scores"]["Overall"] < 3
    assert "Alignment" not in result["weights"]


@pytest.mark.parametrize(
    "role,expected",
    [
        ("Brand Manager", "Media buying"),
        ("Registered Nurse", "Patient care"),
        ("Accountant", "Accounting"),
        ("Sales Manager", "CRM"),
        ("School Teacher", "Lesson planning"),
        ("Product Designer", "Prototyping"),
        ("Recruiter", "Recruiting"),
        ("Customer Support", "Customer service"),
    ],
)
def test_role_profiles_do_not_default_to_engineering(role, expected):
    report = review("Example Candidate", target_role=role)
    labels = {row["requirement"] for row in report["requirements"]}
    assert expected in labels
    assert not labels.intersection({"Python", "SQL", "Docker", "Git"})
    assert not report["recruiter_simulation"]["strengths"]


def test_applied_nontechnical_skill_aliases():
    result = review(
        "Managed a $500000 annual media budget.\nLed regional campaigns for three brands.",
        "Required: media buying and campaign management.",
        "Brand Manager",
    )
    assert result["job_match_percent"] == 100
    assert "Python" not in json.dumps(result)


def test_no_duplicate_points_or_date_credit():
    result = review(
        "2021-2025\nEducation\nBSc 2020\n- Maintained the site in 2024.\n- Maintained the site in 2024.",
        "Python",
    )
    assert result["scores"]["Quantification"] == 0
    assert len(result["evidence"]) == 1


def test_model_can_only_select_source_examples(monkeypatch):
    point = "Worked on improving API performance."
    fake = {
        "evidence": [{"snippet": point, "topic": "scope"}, {"snippet": "Saved $8M.", "topic": "impact"}],
        "score": {"Impact": 10},
        "job_match_percent": 100,
        "targeted_rewrites": [{"before": point, "after": "Led a Rust team achieving 99.9% uptime."}],
        "quantification_suggestions": [{"before": point, "after": "Reduced latency by 150ms."}],
        "recruiter_simulation": {"likely_outcome": "Guaranteed job!"},
        "resume_links": [{"url": "https://invented.invalid"}],
    }
    monkeypatch.setattr(scoring, "call_ai_with_fallback", lambda *_: fake)
    report = scoring.score_resume(WEAK, JOB)
    assert report["review_mode"] == "ai_assisted"
    assert report["evidence"][0]["category"] == "Scope"
    assert report["scores"] == review(WEAK, JOB)["scores"]
    assert report["job_match_percent"] == 0
    assert all(item["snippet"] in WEAK for item in report["evidence"])
    for bad in ("$8M", "99.9%", "150ms", "Rust", "Guaranteed", "invented.invalid"):
        assert bad not in json.dumps(report)
    for change in report["targeted_rewrites"] + report["quantification_suggestions"]:
        assert change["before"] in WEAK and change["after"] != change["before"]
    assert scoring.score_resume_lightweight(WEAK, JOB, "")["score"] == report["scores"]["Overall"]


@pytest.mark.parametrize(
    "bad",
    [
        None,
        "nonsense",
        {},
        {"evidence": [None]},
        {"evidence": []},
        {"evidence": [{"snippet": "Led sales.", "topic": "ownership"}]},
        {"evidence": [{"snippet": "Worked on improving API performance.", "topic": "invent"}]},
    ],
)
def test_bad_model_output_fails_closed(monkeypatch, bad):
    monkeypatch.setattr(scoring, "call_ai_with_fallback", lambda *_: bad)
    report = scoring.score_resume(WEAK, JOB)
    assert report["review_mode"] == "rules"
    assert report["notice"] in report["critical_changes_required"][0]
    assert report["scores"] == review(WEAK, JOB)["scores"]


def test_outage_grades_identically(monkeypatch):
    def unavailable(*args):
        raise TimeoutError()

    monkeypatch.setattr(scoring, "call_ai_with_fallback", unavailable)
    result = scoring.score_resume(WORK, JOB, "Backend Engineer", "Senior", "India", "FAANG")
    assert result["review_mode"] == "rules"
    assert result["scores"] == review(WORK, JOB, "Backend Engineer", "Senior", "India", "FAANG")["scores"]
    result.update(jd_text=JOB, resume_text=WORK)
    comparison = analyze(result, WORK, WEAK)
    assert comparison["before"] == result["scores"]["Overall"] > comparison["after"]


def test_editor_never_inserts_missing_tools_or_changes_source():
    report = review(WEAK, "Kafka and Snowflake", "Analyst")
    report["resume_text"] = WEAK
    proposed = scoring.generate_tailored_latex_resume(WEAK, report, "Kafka and Snowflake")
    assert proposed["diff_changes"]
    assert "Kafka" not in json.dumps(proposed) and "Snowflake" not in json.dumps(proposed)
    assert proposed["latex_code"] == editor_context(report)["original"]
    assert all(d["original"] in WEAK for d in proposed["diff_changes"])
    assert scoring.generate_tailored_latex_resume(WORK, {}, "Kafka")["diff_changes"] == []


def test_latex_escape_and_comments():
    raw = r"""\documentclass{article}
\begin{document}
\section*{Work Experience}
\begin{itemize}
\item Increased sales by 32\% through \textbf{media buying}. % Python
\resumeItem{Managed a \$500 daily budget.}
\end{itemize}
\end{document}"""
    text = extract_text_from_latex(raw)
    assert "32%" in text and "$500" in text and "Python" not in text
    assert "itemize" not in text
    assert review(text, "Media buying")["scores"]["Quantification"] == 10
    assert review(text, "Media buying")["scores"] == review(raw, "Media buying")["scores"]
    assert (
        review(text, "Media buying")["scores"] == review(text.replace("32%", "32 %"), "Media buying")["scores"]
    )


def make_pdf(size=11, variant=""):
    out = io.BytesIO()
    c = Canvas(out, pagesize=(600, 800))
    c.setFont("Helvetica", size)
    for i, line in enumerate(WORK.splitlines()):
        y = 746 - i * 18
        c.drawString(4 if variant == "margin" else 36, y, line)
        if variant == "columns":
            c.drawString(342, y, "Another substantial text column")
        if variant == "overlap":
            c.drawString(37, y - 1, "Overlapping sample line")
    if variant == "link":
        c.linkURL("https://example.org/profile", (36, 730, 220, 750))
    if variant == "blank":
        c.showPage()
        c.showPage()
    if variant == "sparse":
        c.showPage()
        c.drawString(36, 745, "Last line")
    c.save()
    return out.getvalue()


@pytest.mark.parametrize(
    "size,variant,risk",
    [
        (5, "", "8.5 pt"),
        (11, "margin", "page edge"),
        (11, "columns", "columns"),
        (11, "overlap", "overlapping"),
        (11, "sparse", "last page"),
        (11, "blank", "selectable"),
    ],
)
def test_pdf_layout(size, variant, risk):
    text, layout = extract_pdf(make_pdf(size, variant))
    assert layout["body_font_pt"] == size
    assert any(risk in issue for issue in layout["issues"])
    clean_text, clean = extract_pdf(make_pdf())
    assert not clean["issues"]
    if size == 5:
        assert clean_text == text
    for key in ["ATS", "Formatting"]:
        assert (
            review(text, JOB, layout=layout)["scores"][key]
            < review(clean_text, JOB, layout=clean)["scores"][key]
        )


def test_pdf_preserves_real_links():
    text, _ = extract_pdf(make_pdf(variant="link"))
    assert "https://example.org/profile" in text


@pytest.fixture
def review_client(monkeypatch, tmp_path):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from core.database import init_resume_tables, init_user_tables
    from routers import resume
    from services.rag import ingest

    monkeypatch.setenv("SQLITE_PATH", str(tmp_path / "reviews.db"))
    monkeypatch.setenv("DATABASE_URL", "")
    init_resume_tables()
    init_user_tables()
    owner = "review-fixture@example.invalid"
    app = FastAPI()
    health, usage = [], []

    @app.middleware("http")
    async def login(request, call_next):
        request.scope["session"] = {"user_email": owner}
        return await call_next(request)

    app.include_router(resume.router)
    monkeypatch.setattr(ingest, "index_user_document", lambda **kw: None)
    monkeypatch.setattr(scoring, "_retrieve_resume_rag_block", lambda *args: "")
    monkeypatch.setattr(scoring, "get_ai_providers", lambda **kw: [])
    monkeypatch.setattr(resume, "resume_quota_state", lambda req: {"remaining": 10})
    monkeypatch.setattr(resume, "consume_resume_quota", lambda req: usage.append(1))
    monkeypatch.setattr(resume, "get_user_memory", lambda email: {})
    monkeypatch.setattr(resume, "save_user_memory", lambda *a, **kw: None)
    monkeypatch.setattr(resume, "current_user_plan", lambda req: "premium")
    monkeypatch.setattr(resume, "safe_user_progress_summary", lambda email: {})
    monkeypatch.setattr(resume, "log_event", lambda *a, **kw: None)
    monkeypatch.setattr(resume, "log_model_health", lambda *a, **kw: health.append(kw))
    with TestClient(app) as client:
        yield client, owner, health, usage


def test_upload_save_reopen_and_compare(review_client):
    from core.database import get_user_saved_resumes, get_saved_resume_by_id

    client, email, health, usage = review_client
    inputs = dict(
        target_role="Backend Engineer",
        seniority="Senior",
        company_tier="Enterprise",
        region="EU",
        job_description=JOB,
    )
    res = client.post(
        "/upload",
        data=dict(inputs, save_resume="on"),
        files={"file": ("resume.pdf", make_pdf(5), "application/pdf")},
        follow_redirects=False,
    )
    assert res.status_code == 200, res.headers
    report = res.context["report"]
    assert health[-1]["fallback_used"] and health[-1]["success"]
    assert report["notice"] and report["notice"] in res.text
    assert report["layout"]["body_font_pt"] == 5
    path = f"/resume/{report['id']}"
    reopened = client.get(path)
    assert report["notice"] in reopened.text and "8.5 pt" in reopened.text
    assert reopened.context["report"]["requirements"] == report["requirements"]
    (saved,) = get_user_saved_resumes(email)
    assert saved == get_saved_resume_by_id(saved["id"], email)
    assert saved["resume_type"] == "pdf_text" and saved["raw_content"] == report["resume_text"]
    assert saved["layout"] == report["layout"]
    second = client.post("/upload", data=dict(inputs, source_type="saved", saved_resume_id=saved["id"]))
    assert second.context["report"]["scores"] == report["scores"]
    assert len(usage) == 2
    check = client.post(
        path + "/test_fit",
        data=dict(target_role=inputs["target_role"], company_tier=inputs["company_tier"], jd_text=JOB),
    )
    (fit,) = check.context["report"]["alternative_fits"]
    assert (fit["score"], fit["match"]) == (report["scores"]["Overall"], report["job_match_percent"])


def test_legacy_saved_pdf_text(review_client):
    from core.database import save_user_resume

    client, email, _, _ = review_client
    key = save_user_resume(email, "Previous", "pdf_text", WORK, "Engineer")
    res = client.post("/upload", data=dict(source_type="saved", saved_resume_id=key, job_description=JOB))
    report = res.context["report"]
    assert report["resume_text"] == WORK and report["target_role"] == "Engineer"
    assert not report["layout"]["measured"]
    assert report["scores"] == review(WORK, JOB, "Engineer")["scores"]


def test_latex_from_review_to_editor(review_client, monkeypatch):
    client, _, health, _ = review_client
    original = "\\begin{document}\n" + WEAK + "\n\\end{document}"
    point = "Helped with database updates."
    monkeypatch.setattr(
        scoring, "call_ai_with_fallback", lambda *args: {"evidence": [{"snippet": point, "topic": "method"}]}
    )
    response = client.post("/upload", data=dict(source_type="latex", latex_code=original, job_description=JOB))
    report = response.context["report"]
    assert not health[-1]["fallback_used"]
    assert report["review_mode"] == "ai_assisted" and point in response.text
    path = f"/resume/{report['id']}"
    assert client.post(path + "/fix").status_code == 200
    after = editor_context(client.get(path).context["report"])
    assert after["draft"] == after["original"] == original
    assert any(p["original"] == point for p in after["changes"])
    assert "AWS" not in json.dumps(after["changes"])


def test_empty_upload_does_not_consume_quota(review_client):
    client, _, health, usage = review_client
    res = client.post("/upload", data=dict(source_type="latex", latex_code="% blank"), follow_redirects=False)
    assert res.status_code == 303 and "error=" in res.headers["location"]
    assert not usage and not health[-1]["success"]


@pytest.mark.parametrize(
    "line",
    [
        "Sales Rep, 2010 - 2020\nBuilt a Python reporting tool.",
        "Marketing Director with 12 years of campaign management.\nBuilt a Python reporting tool.",
        "No experience with Python.\nDeveloper for 10 years using Java.",
        "Developed tools using Python for 2 years.\nFive years of professional experience in Java.",
    ],
)
def test_duration_is_tied_to_skill(line):
    report = review(line, "Required: 5+ years of experience with Python")
    (duration,) = [r for r in report["requirements"] if not r["keyword"]]
    assert not duration["verified"] and "Python" in duration["requirement"]
    assert report["job_match_percent"] <= 50


@pytest.mark.parametrize(
    "line",
    [
        "Backend engineer with five years of experience using Python.",
        "Java developer, January 2018 – December 2024",
        "Python developer, 2015 - present",
        "Java experience: 6 years",
    ],
)
def test_specific_duration_positive(line):
    report = review(line, "Required: 5+ years of experience with Python or Java")
    (duration,) = [r for r in report["requirements"] if not r["keyword"]]
    assert duration["verified"] and duration["evidence"] == line


@pytest.mark.parametrize(
    "text",
    [
        "- Used Python, SQL, Docker and AWS.",
        "- Worked with SQL, Docker, Python, AWS.",
        "Skills\n- Python and SQL with Docker and AWS",
    ],
)
def test_relabelled_list_does_not_demonstrate_work(text):
    report = review(text, "Python, SQL, Docker, AWS")
    assert report["job_match_percent"] == 0 and report["keyword_coverage"] == 100
    assert not report["evidence"]


def test_wrapped_excerpts_do_not_join_unrelated_sections():
    text = "Built an API with\nPython and Flask.\nManaged the rollout\nSKILLS\nredis and SQL"
    result = review(text, "Python, Flask, SQL, Redis")
    assert result["job_match_percent"] == 50
    assert all(e["snippet"] in " ".join(text.split()) for e in result["evidence"])
    assert (
        review("Built an API at https://example.org/python with Flask.", "Python, Flask")["job_match_percent"]
        == 50
    )


def test_requirements_section_boundaries():
    jd = "About us\nWe use Java.\nRequirements:\n- Python\n- SQL\nPreferred skills:\n- Docker\nBenefits:\n- AWS training"
    report = review(WORK, jd)
    assert [(r["requirement"], r["optional"]) for r in report["requirements"]] == [
        ("Python", False),
        ("SQL", False),
        ("Docker", True),
    ]
    assert report["job_match_percent"] == 60


def test_editor_checks_negations_and_alternatives():
    jd = "Required: AWS or Azure, Kubernetes, Python"
    before = "Built a service using AWS and K8s."
    after = "Built a service with Azure and Kubernetes. Never used Python."
    result = analyze({"jd_text": jd}, before, after)
    assert result["keywords"] == {
        "matched": ["aws or azure", "kubernetes"],
        "missing": ["python"],
        "confirm": [],
    }


def test_scanned_pdf_and_empty_tex_cannot_be_saved(review_client):
    from core.database import get_user_saved_resumes

    client, email, health, usage = review_client
    out = io.BytesIO()
    c = Canvas(out)
    c.rect(0, 0, 200, 200, fill=1)
    c.save()
    for file in [("scan.pdf", out.getvalue(), "application/pdf"), ("blank.tex", b"% test", "text/plain")]:
        res = client.post("/upload", data=dict(save_resume="on"), files={"file": file}, follow_redirects=False)
        assert res.status_code == 303 and "error=" in res.headers["location"]
    assert not get_user_saved_resumes(email) and not usage


def test_outcomes_score_higher_than_scope_only():
    activity = review("Served 100 customers through the support queue.")
    outcome = review("Reduced waiting times for 100 customers in the support queue.")
    assert activity["scores"]["Quantification"] == outcome["scores"]["Quantification"]
    assert outcome["scores"]["Impact"] > activity["scores"]["Impact"]


def test_region_tailors_advice_without_changing_scores():
    text = "Managed a $1000 monthly advertising budget."
    us = review(text, region="US")
    eu = review(text, region="EU")
    assert us["scores"] == eu["scores"]
    assert not us["region_advice"] and "currency" in eu["region_advice"][0]


def test_multiple_providers_and_rules_agree_on_scores(monkeypatch):
    from types import SimpleNamespace

    def provider(topic, rating):
        def create(**kwargs):
            answer = dict(
                evidence=[dict(snippet="Assisted with releases for clients.", topic=topic)],
                job_match_percent=rating,
            )
            return SimpleNamespace(
                choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(answer)))]
            )

        return SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))

    for topic, prediction in [("impact", 99), ("method", 38), ("clarity", 0)]:
        clients = [(provider("bad", 100), ["invalid"]), (provider(topic, prediction), ["valid"])]
        monkeypatch.setattr(scoring, "get_ai_providers", lambda **kw: clients)
        report = scoring.score_resume(WEAK, JOB, "Developer")
        assert report["review_mode"] == "ai_assisted"
        assert report["evidence"][0]["category"] == topic.title()
        baseline = review(WEAK, JOB, "Developer")
        for field in ["scores", "job_match_percent", "keyword_coverage", "requirements"]:
            assert report[field] == baseline[field]


def test_old_generated_claim_never_enters_existing_draft():
    draft = "\\begin{document}\nMy own draft.\n\\end{document}"
    report = dict(
        resume_text=WEAK,
        latex_code=draft,
        editor_revision=4,
        targeted_rewrites=[dict(before="Helped with database updates.", after="Delivered 99.9% uptime.")],
        diff_changes=[dict(original="Assisted with sales.", tailored="Supported sales.")],
    )
    context = editor_context(report)
    assert context["draft"] == draft
    assert context["changes"] == [] and context["revision"] == 4
    assert report["targeted_rewrites"]  # Read-only filtering, no lost history.


def test_exports_preserve_review_method_and_requirements(review_client, monkeypatch):
    from routers import resume

    client, _, _, _ = review_client
    monkeypatch.setattr(resume, "is_premium_user", lambda req: True)
    res = client.post("/upload", data=dict(source_type="latex", latex_code=WEAK, job_description=JOB))
    report = res.context["report"]
    exported = client.get("/resume/export?format=json").json()
    assert exported["requirements"] == report["requirements"]
    assert exported["review_mode"] == "rules" and exported["scoring_version"]
    txt = client.get("/resume/export?format=txt")
    assert report["notice"] in txt.text and "Job Match: 0%" in txt.text and "Keyword Coverage: 75%" in txt.text


def test_pdf_and_tex_same_content_same_match(review_client):
    client, _, _, _ = review_client
    pdf = client.post(
        "/upload", data=dict(job_description=JOB), files={"file": ("case.pdf", make_pdf(), "application/pdf")}
    ).context["report"]
    source = "\\begin{document}\n" + WORK.replace("%", r"\%") + "\n\\end{document}"
    tex = client.post(
        "/upload", data=dict(job_description=JOB), files={"file": ("case.tex", source.encode(), "text/plain")}
    ).context["report"]
    assert pdf["layout"]["measured"] and not tex["layout"]["measured"]
    for field in ("job_match_percent", "keyword_coverage", "requirements", "evidence"):
        assert pdf[field] == tex[field]
    assert tex["scores"]["Quantification"] == pdf["scores"]["Quantification"] == 10


def test_jd_priority_scope_duplicate_groups_and_noise():
    jd = """About the role:
We need a Backend Engineer (Python/FastAPI).
Responsibilities:
- Build and maintain REST APIs using Python, FastAPI, SQLAlchemy and PostgreSQL.
- Own testing, deployments and monitoring.
Required skills:
- Experience with Git and CI/CD.
Preferred qualifications:
- Familiarity with Docker, AWS and Kubernetes.
Benefits:
- Paid training in Java."""
    result = review(WORK, jd)
    assert [r["requirement"] for r in result["requirements"]] == [
        "REST API",
        "Python",
        "FastAPI",
        "SQLAlchemy",
        "PostgreSQL",
        "Testing",
        "Deployment",
        "Monitoring",
        "Git",
        "CI/CD",
        "Docker",
        "AWS",
        "Kubernetes",
    ]
    assert sum(r["optional"] for r in result["requirements"]) == 3
    assert (
        review("Built wireframes using Figma.", "Figma preferred, Excel mandatory")["job_match_percent"] == 33
    )
    assert (
        review("Built SQL reports.", "Required: Python, no Docker required, experience with SQL")[
            "job_match_percent"
        ]
        == 50
    )


def test_year_range_is_not_a_contact_number():
    plain = review("EXPERIENCE\nAssistant")
    dated = review("EXPERIENCE\nAssistant, 2010 - 2020")
    with_phone = review("555-123-4567\nEXPERIENCE\nAssistant, 2010 - 2020")
    assert plain["scores"]["ATS"] == dated["scores"]["ATS"] < with_phone["scores"]["ATS"]


def test_provider_ids_resolve_locally_and_unmatched_quotes_retry(monkeypatch):
    from types import SimpleNamespace

    tried = []
    replies = [
        {"snippet": "Invented 2x performance.", "topic": "scope"},
        {"example_id": 500, "topic": "method"},
        {"example_id": True, "topic": "ownership"},
        {"example_id": 2, "topic": "scope", "snippet": "Invented 2x performance."},
    ]

    def create(**params):
        tried.append(params["model"])
        raw = json.dumps({"evidence": [replies[len(tried) - 1]]})
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=raw))])

    fake = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    monkeypatch.setattr(scoring, "get_ai_providers", lambda **kw: [(fake, ["a", "b", "c", "d"])])
    report = scoring.score_resume(WEAK, JOB)
    assert tried == ["a", "b", "c", "d"]
    assert report["review_mode"] == "ai_assisted"
    assert report["evidence"][0]["snippet"] == "Assisted with releases for clients."
    assert "Invented" not in json.dumps(report)


@pytest.mark.parametrize(
    "title,skill",
    [
        ("Python Developer", "Python"),
        ("AWS Cloud Engineer", "AWS"),
        ("Salesforce Administrator", "Salesforce"),
        ("React Frontend Developer", "React"),
    ],
)
def test_named_specialty_in_role_only_reviews(title, skill):
    report = review("Built applications with " + skill + " for internal customers.", target_role=title)
    named = [item for item in report["requirements"] if item["requirement"] == skill]
    assert len(named) == 1 and named[0]["verified"]
    assert review(WORK, "Required: SQL", title)["benchmarking"]["total_requirements"] == 1


def test_inline_skills_and_pending_credentials_are_mentions_only():
    report = review(
        "Built reporting tools using Python. Skills: Docker, AWS.\nPursuing a master's degree.",
        "Required: Python, Docker, AWS, master's degree.",
    )
    assert report["keyword_coverage"] == 100
    assert report["job_match_percent"] == 25
    assert [item["requirement"] for item in report["requirements"] if item["verified"]] == ["Python"]
