"""Regression gates for the offline and embedding-assisted review paths."""

import json

import pytest
from fastapi.testclient import TestClient

import main
from db.repositories.vectors import reset_vector_table_cache
from scripts.eval_resume_rag import CASES, run
from scripts.eval_resume_rankings import compare, human_agreement
from services.rag.ingest import index_user_document
from services.rag.retriever import retrieve_context
from services.resume import scoring
from services.resume.knowledge import BY_ID, VERSION, retrieve_guides
from services.resume.rubric import RUBRIC_VERSION, evaluate

CV = "Experience\n- Built interactive charts for monthly sales reporting."
JOB = "Required: Data visualization"


def test_source_and_retrieval_gates():
    assert {case[0] for case in CASES} == set(BY_ID)
    metrics = run()
    assert not metrics["failures"], metrics
    assert (
        metrics["precision"] == metrics["recall"] == metrics["guide_top1"] == metrics["citation_accuracy"] == 1
    )
    assert metrics["ordered_pairs"] == metrics["preference_pairs"] == 2


def test_health_exercises_real_local_retrieval(monkeypatch):
    monkeypatch.setattr(scoring, "call_ai_with_fallback", lambda *args: pytest.fail("live call"))
    result = TestClient(main.app).get("/healthz")
    assert result.status_code == 200
    assert result.json()["resume_review"] == dict(
        scoring_version=RUBRIC_VERSION, knowledge_version=VERSION, retrieval_ok=True
    )


def test_guide_retrieval_without_a_recognized_title():
    assert retrieve_guides("", "forecasting budget finance financial reporting", "")[0]["id"] == "finance"
    guides = retrieve_guides("", "Arcane specialist", "")
    assert [g["id"] for g in guides] == ["amazon-recruiting", "mit-par"]
    assert "Arcane" not in json.dumps(guides)
    assert retrieve_guides("web", "finance accounting", "Staff")[-1]["id"] == "senior-ownership"


@pytest.mark.parametrize(
    "example",
    [
        "Implemented services with Go instead of Python.",
        "Built the workflow using Ruby rather than Python.",
        "Could have built Python services for the client.",
        "Planned to build applications in Python.",
        "Created a proposal to build Python apps.",
        "Developed training slides about Python for colleagues.",
        "Used Ruby but never used Python for services.",
        "Developed the service and considered using Python for deployment.",
        "Built reports without Python or R.",
    ],
)
def test_unsupported_tools_cannot_earn_work_credit(example):
    result = evaluate("Experience\n- " + example, "Required: Python", "", "", "General")
    assert not result["verified"]


def test_direct_evidence_uses_requirement_context():
    example = "Built weekly payroll reconciliation tools with Python."
    report = evaluate(
        "Experience\n- Developed Python reporting for supply orders.\n- " + example,
        "Required: Python for payroll",
        "",
        "",
        "General",
    )
    row = next(t for t in report["requirements"] if t["requirement"] == "Python")
    assert row["evidence"] == example
    assert row["retrieval"] == {"method": "direct", "candidates": 2}


def test_long_resume_reranks_before_prompt_limit_and_preserves_id():
    dense = "Created weekly updates for operations managers."
    related = "Built Python programs for payroll automation."
    filler = "\n".join(f"- Managed team meeting {n} for local colleagues." for n in range(48))
    cv = f"Experience\n{filler}\n- {related}\n- {dense}"
    prompt = json.loads(
        scoring.build_evaluation_prompt(
            cv, "Python for payroll automation", "Developer", "", "US", rag_matches=dense
        )
    )
    examples = prompt["examples"]
    assert len(examples) == 40
    assert [e["text"] for e in examples[:2]] == [dense, related]
    assert [e["id"] for e in examples] == list(range(1, 41))
    assert all(e["text"] in cv for e in examples)


def test_higher_scoring_ineligible_examples_do_not_hide_valid_work():
    filler = "\n".join(f"- Built a service without dashboards or charts for team {n}." for n in range(20))
    result = evaluate(CV + "\n" + filler, JOB, "Data analyst", "", "General")
    assert result["verified"][0]["evidence"] in CV


def test_isolated_vector_retrieval_and_score_parity(monkeypatch, tmp_path):
    monkeypatch.setenv("SQLITE_PATH", str(tmp_path / "review.db"))
    reset_vector_table_cache()

    def embed(texts, **kwargs):
        return [[0.9, 0.1, 0] if "charts" in text else [1.0, 0, 0] for text in texts]

    monkeypatch.setattr("services.rag.ingest.get_embeddings", embed)
    monkeypatch.setattr("services.rag.retriever.get_embeddings", embed)
    user = "review@example.invalid"
    doc = "resume:7"
    other = "Experience\n- Developed confidential unrelated tools for another office."
    for n in range(6):
        index_user_document(user, "resume", f"old:{n}", other)
    index_user_document("another@example.invalid", "resume", doc, other)
    index_user_document(None, "resume", doc, other)
    index_user_document(user, "resume", doc, CV)
    hits = retrieve_context(JOB, user, "resume", include_global=False, source_id=doc)
    assert [h["content"] for h in hits] == [CV]
    prompts = []

    def provider(system, prompt):
        prompts.append(json.loads(prompt))
        return {"evidence": [{"example_id": 1, "topic": "method"}], "scores": {"Overall": 99}}

    monkeypatch.setattr(scoring, "call_ai_with_fallback", provider)
    r = scoring.score_resume(CV, JOB, "Data Analyst", user_email=user, review_source_id=doc)
    assert "confidential" not in json.dumps(prompts)
    assert prompts[0]["guides"][0]["id"] == "analytics"
    assert "charts" in prompts[0]["<semantic_rag_matches>"]
    assert r["retrieval"]["dense_context_used"]
    assert r["retrieval"]["task_matches"] == 1
    assert r["scores"] == scoring.score_resume_heuristically(CV, JOB, "Data Analyst")["scores"]
    # A stale index for the same ID never supplies evidence for a different draft.
    changed = scoring.score_resume(other, JOB, "Data Analyst", user_email=user, review_source_id=doc)
    assert "<semantic_rag_matches>" not in prompts[-1]
    assert changed["job_match_percent"] == 0


def test_offline_provider_fallback_preserves_retrieval(monkeypatch):
    def offline(*args, **kwargs):
        raise TimeoutError

    monkeypatch.setattr("services.rag.retriever.get_embeddings", offline)
    monkeypatch.setattr(scoring, "call_ai_with_fallback", offline)
    result = scoring.score_resume(CV, JOB, "Data Analyst", user_email="test@example.invalid")
    assert result["review_mode"] == "rules"
    assert result["job_match_percent"] == 100 and result["keyword_coverage"] == 0
    assert result["retrieval"]["task_matches"] == 1
    assert not result["retrieval"]["dense_context_used"]


def test_rank_comparison_counts_ties_and_excludes_bad_labels():
    compared = compare([[1, 1, 0]], [[[1, 2, 3]], [[1, 2, 2]]])
    assert compared["invalid_rankings"] == 1
    assert compared["pairs"] == 3 and compared["ties"] == 1
    assert compared["pairwise_agreement"] == 0.8333 and compared["top1"] == 0.5
    with pytest.raises(ValueError):
        compare([[1, 2]], [[[1, 1]]])
    assert human_agreement([[[1, 2, 3, 4, 5]], [[5, 4, 3, 2, 1]]])["pairwise_agreement"] == 0
