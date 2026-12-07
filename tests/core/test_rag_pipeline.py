from db.repositories.vectors import reset_vector_table_cache
from services.interview.interview_engine import generate_interviewer_response
from services.rag.chunker import chunk_text, format_deck_card_chunk
from services.rag.ingest import index_user_document
from services.rag.retriever import format_retrieved_context, retrieve_context


def _fake_embeddings(texts: list[str], **_kwargs) -> list[list[float]]:
    vecs: list[list[float]] = []
    for t in texts:
        low = t.lower()
        if "fastapi" in low or "postgres" in low or "api" in low:
            vecs.append([0.95, 0.05, 0.0])
        elif "react" in low or "frontend" in low:
            vecs.append([0.05, 0.95, 0.0])
        else:
            vecs.append([0.0, 0.0, 1.0])
    return vecs


def test_chunk_text_respects_size_and_overlap():
    assert chunk_text("") == []
    short = "Short resume bullet."
    assert chunk_text(short, max_chars=200) == [short]

    long_text = "\n".join(f"Line {i}: Built scalable Python backend services." for i in range(25))
    chunks = chunk_text(long_text, max_chars=220, overlap_chars=40)
    assert len(chunks) > 2
    assert all(len(c) <= 220 for c in chunks)


def test_format_deck_card_chunk():
    card = {
        "title": "Connection Pooling",
        "category": "Performance",
        "answer_30s": "Reuses open DB connections to avoid TCP/TLS handshake overhead.",
        "typical_use": "High-concurrency FastAPI services.",
        "pitfalls": ["Exhausting max_connections under serverless spikes."],
    }
    formatted = format_deck_card_chunk("postgresql", card)
    assert "[postgresql] Connection Pooling (Performance)" in formatted
    assert "Reuses open DB connections" in formatted
    assert "Exhausting max_connections" in formatted


def test_index_and_retrieve_end_to_end(monkeypatch, tmp_path):
    monkeypatch.setenv("SQLITE_PATH", str(tmp_path / "rag_test.db"))
    reset_vector_table_cache()

    monkeypatch.setattr("services.rag.ingest.get_embeddings", _fake_embeddings)
    monkeypatch.setattr("services.rag.retriever.get_embeddings", _fake_embeddings)

    resume_text = (
        "Built high-throughput FastAPI microservices backed by PostgreSQL connection pooling and async workers.\n\n"
        "Created interactive React and D3.js dashboards for internal product analytics."
    )
    count = index_user_document(
        user_email="dev@example.com",
        source_type="resume",
        source_id="cv-1",
        text=resume_text,
        max_chars=110,
        overlap_chars=0,
    )
    assert count >= 2

    hits = retrieve_context(
        query="How did you scale your API and Postgres layer?",
        user_email="dev@example.com",
        source_type="resume",
        top_k=2,
    )
    assert hits
    assert "FastAPI" in hits[0]["content"]

    formatted = format_retrieved_context(hits)
    assert "(resume, sim=" in formatted


def test_interview_engine_injects_rag_context(monkeypatch):
    captured_messages = []

    def fake_chat(messages, **_kwargs):
        captured_messages.extend(messages)
        return "How did you handle connection limits in FastAPI?"

    monkeypatch.setattr("services.interview.interview_engine._chat_completion", fake_chat)
    monkeypatch.setattr(
        "services.rag.retriever.retrieve_context",
        lambda **_kwargs: [
            {
                "source_type": "deck_card",
                "similarity": 0.91,
                "content": "[postgresql] Connection Pooling: Reuse DB connections.",
            }
        ],
    )

    reply = generate_interviewer_response(
        conversation_history=[{"speaker": "candidate", "text": "I used FastAPI with Postgres."}],
        config={"role": "Backend Engineer", "topic": "PostgreSQL", "user_email": "dev@example.com"},
        persona="Neutral",
        phase="interview",
    )
    assert "connection limits" in reply
    system_msg = captured_messages[0]["content"]
    assert "Grounded reference context" in system_msg
    assert "Connection Pooling" in system_msg


def test_score_resume_injects_semantic_rag_matches(monkeypatch):
    from services.resume.scoring import score_resume

    captured = {}

    def fake_ai(system, user_prompt, **_kwargs):
        captured["prompt"] = user_prompt
        return {
            "score": {k: 7.5 for k in [
                "Impact", "Skills", "Projects", "ATS", "ActionVerbs",
                "Alignment", "Quantification", "Clarity", "Formatting", "Keywords",
            ]},
            "keyword_gaps": [],
            "critical_changes_required": ["Add latency metrics", "Clarify scope", "Quantify scale"],
            "evidence": [],
            "targeted_rewrites": [],
            "quantification_suggestions": [],
            "recruiter_simulation": {"first_impression": "Good", "strengths": [], "risks": [], "likely_outcome": "Advance to phone screen"},
            "benchmarking": {"matched_requirements": 3, "total_requirements": 4, "missing_critical": [], "summary": "Solid"},
            "interview_questions": [],
            "region_advice": [],
            "resume_links": [],
            "job_match_percent": 82,
        }

    monkeypatch.setattr("services.resume.scoring.call_ai_with_fallback", fake_ai)
    monkeypatch.setattr(
        "services.rag.retriever.retrieve_context",
        lambda **_kwargs: [
            {
                "source_type": "resume",
                "similarity": 0.89,
                "content": "Built FastAPI services with PostgreSQL connection pooling.",
            }
        ],
    )

    report = score_resume(
        text="Built FastAPI services with PostgreSQL connection pooling.",
        job_description="Looking for backend engineer experienced in Python APIs and SQL.",
        target_role="Backend Engineer",
        user_email="dev@example.com",
    )
    assert report["job_match_percent"] == 82
    assert "<semantic_rag_matches>" in captured["prompt"]
    assert "PostgreSQL connection pooling" in captured["prompt"]


def test_grader_uses_embeddings_and_falls_back_to_tfidf(monkeypatch):
    from services.coding.grader import grade_answer

    monkeypatch.setattr(
        "services.coding.grader._embedding_similarity",
        lambda *_args: 0.85,
    )
    res_emb = grade_answer("paraphrased correct answer", "ideal answer")
    assert res_emb["method"] == "embedding"
    assert res_emb["correctness"] > 7.0

    monkeypatch.setattr(
        "services.coding.grader._embedding_similarity",
        lambda *_args: None,
    )
    res_tfidf = grade_answer("ideal answer words", "ideal answer")
    assert res_tfidf["method"] == "tfidf"


def test_merged_links_dedupes_no_links_found_when_ai_links_present(monkeypatch):
    from services.resume.scoring import score_resume

    monkeypatch.setattr(
        "services.resume.scoring.call_ai_with_fallback",
        lambda *_args, **_kwargs: {
            "score": {k: 7.0 for k in [
                "Impact", "Skills", "Projects", "ATS", "ActionVerbs",
                "Alignment", "Quantification", "Clarity", "Formatting", "Keywords",
            ]},
            "keyword_gaps": [],
            "critical_changes_required": ["A", "B", "C"],
            "evidence": [],
            "targeted_rewrites": [],
            "quantification_suggestions": [],
            "recruiter_simulation": {"first_impression": "Ok", "strengths": [], "risks": [], "likely_outcome": "Hold for later review"},
            "benchmarking": {"matched_requirements": 1, "total_requirements": 2, "missing_critical": [], "summary": "Ok"},
            "interview_questions": [],
            "region_advice": [],
            "resume_links": [{"url": "LinkedIn", "status": "needs_fix", "note": "Missing URL"}],
            "job_match_percent": 50,
        },
    )
    report = score_resume(text="Software engineer resume without raw urls", target_role="Backend")
    urls = [item.get("url") for item in report["link_validation"]]
    assert "LinkedIn" in urls
    assert "No links found" not in urls


def test_extract_resume_bullets_skips_contact_header_and_formats_rest_api():
    from services.resume.scoring import _extract_resume_bullets, _format_skill_label

    sample = (
        "Athul Ariga\n"
        "athulariga12@gmail.com • +918310438364 • LinkedIn • GitHub\n"
        "Built scalable REST APIs using FastAPI and PostgreSQL reducing latency by 40%.\n"
    )
    bullets = _extract_resume_bullets(sample)
    assert len(bullets) == 1
    assert "athulariga12@gmail.com" not in bullets[0]
    assert "FastAPI" in bullets[0]
    assert _format_skill_label("rest api") == "REST API"



