"""
Content quality gates for cheat sheet decks and blueprints.

Run: pytest tests/interview/test_deck_coverage.py
Works inside the app repo (services.interview.blueprints) or standalone (services/interview on sys.path).
"""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from services.interview import blueprints as bp

import lint_decks  # noqa: E402

jsonschema = pytest.importorskip("jsonschema")

SCHEMAS = ROOT / "services" / "interview" / "data" / "schemas"
CARD_SCHEMA = json.loads((SCHEMAS / "card.schema.json").read_text())
BLUEPRINT_SCHEMA = json.loads((SCHEMAS / "blueprint.schema.json").read_text())
TECHS = bp.list_available_blueprints()

from tests.interview.known_gaps import KNOWN_MUST_GAPS


def _gaps(tech: str):
    blueprint = bp.load_blueprint(tech)
    deck = bp.load_deck(tech)
    assert blueprint is not None and deck is not None
    errors = bp.validate_blueprint_and_deck(blueprint, deck)
    return {e.split()[2] for e in errors if e.startswith("Must-know topic")}, [
        e for e in errors if not e.startswith("Must-know topic")
    ]


def test_every_blueprint_has_a_deck():
    assert TECHS, "no blueprints found"
    for tech in TECHS:
        assert bp.load_deck(tech), f"{tech} has a blueprint but no deck"


@pytest.mark.parametrize("tech", TECHS)
def test_json_schema_valid(tech):
    jsonschema.validate(bp.load_deck(tech), CARD_SCHEMA)
    jsonschema.validate(bp.load_blueprint(tech), BLUEPRINT_SCHEMA)


@pytest.mark.parametrize("tech", TECHS)
def test_no_structural_errors(tech):
    _, other_errors = _gaps(tech)
    assert other_errors == []


@pytest.mark.parametrize("tech", TECHS)
def test_must_gaps_do_not_grow(tech):
    gaps, _ = _gaps(tech)
    allowed = KNOWN_MUST_GAPS.get(tech, set())
    assert gaps <= allowed, f"new must-know gaps in {tech}: {sorted(gaps - allowed)}"


def test_known_gap_list_is_not_stale():
    for tech, allowed in KNOWN_MUST_GAPS.items():
        gaps, _ = _gaps(tech)
        assert allowed <= gaps, f"{tech}: gaps already closed, remove from KNOWN_MUST_GAPS: {sorted(allowed - gaps)}"


@pytest.mark.parametrize("tech", TECHS)
def test_card_ids_are_stable_hashes(tech):
    deck = bp.load_deck(tech)
    assert deck is not None
    for c in deck["cards"]:
        assert c["id"] == bp.compute_topic_id(deck["tech_key"], c["category"], c["title"])


def test_card_ids_unique_across_all_decks():
    ids = []
    for t in TECHS:
        deck = bp.load_deck(t)
        assert deck is not None
        ids.extend(c["id"] for c in deck["cards"])
    assert len(ids) == len(set(ids))


@pytest.mark.parametrize("tech", TECHS)
def test_lint_has_no_errors(tech):
    errors = [f for f in lint_decks.lint_deck(bp.load_deck(tech)) if f[0] == "ERROR"]
    assert errors == []


@pytest.mark.parametrize("tech", TECHS)
def test_no_measured_claims_in_typical_use(tech):
    hits = [f for f in lint_decks.lint_deck(bp.load_deck(tech)) if "personal/measured claim" in f[2]]
    assert hits == [], hits


@pytest.mark.parametrize("tech", TECHS)
def test_legacy_row_shape_for_current_frontend(tech):
    deck = bp.load_deck(tech)
    assert deck is not None
    for c in deck["cards"]:
        row = bp.card_to_legacy_row(c)
        assert len(row) == 6 and all(isinstance(x, str) for x in row)
        assert row[1] and row[2]


# --- the validator itself must be able to fail -------------------------------------------------
def _mini():
    blueprint: dict[str, object] = {"areas": [{"id": "a", "name": "A", "topics": [
        {"id": "t1", "title": "T1", "tier": "must", "level": "mid", "weight": 5},
        {"id": "t2", "title": "T2", "tier": "must", "level": "mid", "weight": 5}]}]}
    card: dict[str, object] = {"id": "x-0000000001", "topic_id": "t1", "answer_30s": "ok", "code": {"lang": "text", "body": ""}}
    return blueprint, card


def test_validator_flags_uncovered_must_topic():
    blueprint, card = _mini()
    errs = bp.validate_blueprint_and_deck(blueprint, {"cards": [card]})
    assert any("t2" in e for e in errs)


def test_validator_honours_covers():
    blueprint, card = _mini()
    card["covers"] = ["t2"]
    assert bp.validate_blueprint_and_deck(blueprint, {"cards": [card]}) == []


def test_validator_flags_duplicate_ids_and_orphans():
    blueprint, card = _mini()
    dup = dict(card, topic_id="t2")
    errs = bp.validate_blueprint_and_deck(blueprint, {"cards": [card, dup]})
    assert any("Duplicate card id" in e for e in errs)
    orphan = dict(card, id="x-0000000002", topic_id="nope", covers=["t2"])
    errs = bp.validate_blueprint_and_deck(blueprint, {"cards": [card, orphan]})
    assert any("unknown topic nope" in e for e in errs)
    orphan_partial = dict(card, id="x-0000000003", topic_id=None, partially_covers=["nope_partial"])
    errs = bp.validate_blueprint_and_deck(blueprint, {"cards": [card, orphan_partial]})
    assert any("unknown topic nope_partial" in e for e in errs)
    empty_refs = dict(card, id="x-0000000004", topic_id=None, partially_covers=[])
    errs = bp.validate_blueprint_and_deck(blueprint, {"cards": [card, empty_refs]})
    assert any("neither topic_id nor partially_covers" in e for e in errs)
    both_refs = dict(card, id="x-0000000005", topic_id="t1", partially_covers=["t1"])
    errs = bp.validate_blueprint_and_deck(blueprint, {"cards": [both_refs]})
    assert any("both full coverage and partially_covers" in e for e in errs)


def test_validator_does_not_count_partially_covers_as_coverage():
    blueprint, card = _mini()
    partial_card = dict(card, id="x-0000000002", topic_id=None, partially_covers=["t2"])
    errs = bp.validate_blueprint_and_deck(blueprint, {"cards": [card, partial_card]})
    assert any("Must-know topic t2 has no matching card in deck" in e for e in errs)
    summary = bp.summarize_blueprint(blueprint, {"cards": [card, partial_card]})
    assert summary["covered_topics"] == 1
    assert summary["must_covered"] == 1
    assert summary["partial_only_topics"] == 1
    assert summary["weighted_coverage_pct"] == 50


def test_card_schema_allows_null_topic_id_with_partially_covers():
    sample_deck = {
        "tech": "Mini",
        "tech_key": "mini",
        "deck_version": 3,
        "cards": [
            {
                "id": "mini-0123456789",
                "topic_id": None,
                "partially_covers": ["t1"],
                "category": "Core",
                "title": "Partial",
                "question": "Q?",
                "answer_30s": "Short answer.",
                "code": {"lang": "text", "body": ""},
                "pitfalls": ["Watch out"],
                "typical_use": "Common scenario.",
                "status": "unreviewed",
            }
        ],
    }
    jsonschema.validate(sample_deck, CARD_SCHEMA)


def test_lint_flags_bad_snippets_and_claims():
    bad = {"cards": [{"id": "x", "title": "t", "category": "Basics", "answer_30s": "",
                      "typical_use": "Cut latency by 40%", "code": {"lang": "python", "body": "def f(:"}}]}
    sev = {f[0] for f in lint_decks.lint_deck(bad)}
    assert "ERROR" in sev and "WARN" in sev


# --- planner behaviour --------------------------------------------------------------------------
def test_plan_short_session_is_must_only_and_budgeted():
    blueprint = bp.load_blueprint("postgresql")
    assert blueprint is not None
    tiers = {t["id"]: t["tier"] for a in blueprint["areas"] for t in a["topics"]}
    plan = bp.build_plan(blueprint, minutes_available=30, level="senior")
    assert plan and len(plan) <= 5  # 6 minutes per must topic
    assert all(tiers[t] == "must" for t in plan)


def test_plan_respects_level_filter():
    blueprint = bp.load_blueprint("postgresql")
    assert blueprint is not None
    levels = {t["id"]: t["level"] for a in blueprint["areas"] for t in a["topics"]}
    plan = bp.build_plan(blueprint, minutes_available=600, level="junior")
    assert plan and all(levels[t] == "junior" for t in plan)


def test_plan_deprioritises_mastered_topics():
    blueprint = bp.load_blueprint("postgresql")
    assert blueprint is not None
    first = bp.build_plan(blueprint, minutes_available=12)[0]
    state = {first: "got_it"}
    again = bp.build_plan(blueprint, state=state, minutes_available=12)
    assert first not in again


def test_jd_scoring_boosts_matching_cards():
    deck = bp.load_deck("postgresql")
    assert deck is not None
    cards = deck["cards"]
    weights = bp.score_jd_relevance(cards, "We need strong PostgreSQL replication and failover experience")
    best = max(weights, key=lambda k: weights[k])
    assert weights[best] > 1.0
    repl = next(c for c in cards if "Replication" in c["title"])
    assert weights[repl["topic_id"]] > 1.0

    # Verify build_plan boosts the JD-matched topic_id into a tight budget plan
    blueprint = bp.load_blueprint("postgresql")
    assert blueprint is not None
    plan = bp.build_plan(blueprint, jd_weights=weights, minutes_available=12, level="senior")
    assert repl["topic_id"] in plan

    # Verify cards with topic_id: None still boost their partially_covers topic_ids
    partial_only_cards = [{
        "id": "x-0000000001",
        "topic_id": None,
        "partially_covers": ["pg-replication"],
        "category": "Reliability",
        "title": "PostgreSQL Replication",
        "answer_30s": "Streaming replication and failover.",
    }]
    p_weights = bp.score_jd_relevance(partial_only_cards, "PostgreSQL replication failover")
    assert p_weights["pg-replication"] > 1.0


def test_jd_short_and_symbolic_tokens():
    cards = [
        {"id": "cs-1", "topic_id": "cs-async", "category": "C#", "title": "C# async/await", "answer_30s": "Task-based async."},
        {"id": "cpp-1", "topic_id": "cpp-raii", "category": "C++", "title": "C++ RAII & Smart Pointers", "answer_30s": "Deterministic cleanup."},
        {"id": "go-1", "topic_id": "go-goroutines", "category": "Go", "title": "Go Goroutines & Channels", "answer_30s": "Lightweight concurrency."},
        {"id": "r-1", "topic_id": "r-df", "category": "R", "title": "R Dataframes", "answer_30s": "Vectorized tabular operations."},
    ]
    w_c = bp.score_jd_relevance(cards, "Senior C# and C++ developer")
    assert w_c["cs-async"] > 1.0
    assert w_c["cpp-raii"] > 1.0

    w_english_go = bp.score_jd_relevance(cards, "we like to go fast")
    assert w_english_go.get("go-goroutines", 1.0) == 1.0

    w_golang = bp.score_jd_relevance(cards, "Experience with Golang")
    assert w_golang["go-goroutines"] > 1.0

    w_r = bp.score_jd_relevance(cards, "Data scientist using R and ggplot2")
    assert w_r["r-df"] > 1.0


def test_jd_filler_words_give_unit_weights():
    deck = bp.load_deck("postgresql")
    assert deck is not None
    cards = deck["cards"]
    weights = bp.score_jd_relevance(
        cards,
        "a team of engineers to build it, and we like to work in an open way",
    )
    assert all(w == 1.0 for w in weights.values())


REALISTIC_BACKEND_JD_139 = (
    "We are hiring a Senior Backend Engineer to design and scale distributed data-intensive services. "
    "You will architect high-throughput event streaming pipelines using Apache Kafka with idempotent "
    "producers, schema registry evolution, consumer groups, and dead-letter queue retry workflows. "
    "Our primary transactional store is PostgreSQL, where you will tune B-Tree and GIN indexes, "
    "investigate MVCC bloat and autovacuum behavior, debug isolation anomalies, manage connection "
    "pooling with PgBouncer, and plan point-in-time recovery backups. Services run in Docker containers "
    "deployed on AWS ECS and EKS inside private VPC subnets behind Application Load Balancers, with "
    "IAM least-privilege roles, KMS envelope encryption, S3 object storage, and CloudWatch/X-Ray "
    "observability. Experience writing clean Python services, optimizing slow SQL queries with EXPLAIN "
    "ANALYZE, and maintaining zero-downtime schema migrations in production is required. Familiarity "
    "with Redis caching, circuit breakers, and backpressure patterns is a strong plus for this role."
)


def test_jd_plan_c_rollout_does_not_boost_python():
    deck = bp.load_deck("python")
    assert deck is not None
    weights = bp.score_jd_relevance(
        deck["cards"],
        "Plan C rollout, R&D team, we like to go fast",
        tech_key="python",
    )
    assert all(w == 1.0 for w in weights.values())


def test_jd_realistic_139_word_distribution_and_spread():
    import statistics

    for tech in ("postgresql", "kafka", "python"):
        deck = bp.load_deck(tech)
        assert deck is not None
        weights = bp.score_jd_relevance(deck["cards"], REALISTIC_BACKEND_JD_139, tech_key=tech)
        vals = list(weights.values())
        pct_high = sum(1 for v in vals if v >= 1.9) / len(vals)
        assert pct_high < 0.30, f"{tech}: {pct_high:.1%} >= 1.9"
        assert max(vals) - statistics.median(vals) >= 0.4, f"{tech}: spread too small"


def test_jd_single_body_token_capped_at_1_3():
    cards = [
        {"id": "c1", "topic_id": "t1", "category": "Core", "title": "Storage Engine", "answer_30s": "Uses wal archiving."},
        {"id": "c2", "topic_id": "t2", "category": "Core", "title": "WAL Archiving", "answer_30s": "Details here."},
    ]
    weights = bp.score_jd_relevance(cards, "wal")
    assert weights["t1"] <= 1.3
    assert weights["t2"] > 1.3


def test_infer_tier_level_weight_produces_all_three_tiers():
    sample = [
        ("Concurrency", "Async FastAPI endpoints"),
        ("Concurrency", "Thread-safe cache updates with locks"),
        ("Concurrency", "Limiting jobs with asyncio.Semaphore"),
        ("Performance", "Latency profiling with cProfile"),
        ("Performance", "Database connection pooling"),
        ("Performance", "Horizontal scaling with sharding"),
        ("Basics", "RAG Overview"),
        ("Basics", "Vector Store Fundamentals"),
        ("Basics", "Prompt Engineering"),
        ("Architecture", "Core Runtime Model"),
        ("Architecture", "Internals of FAISS Integration"),
    ]
    tiers = {bp.infer_tier_level_weight(cat, title, i)[0] for i, (cat, title) in enumerate(sample)}
    assert tiers == {"must", "common", "advanced"}


def test_resolve_tech_key_aliases():
    from pathlib import Path
    from services.interview.cheatsheet_generator import EXTENDED_TECH_ALIASES, TECH_REGISTRY
    from services.interview.tech_keys import resolve_tech_key

    assert bp.resolve_tech_key("Postgres") == "postgresql"
    assert bp.resolve_tech_key("Node.js") == "nodejs"
    assert bp.resolve_tech_key("k8s") == "kubernetes"
    assert bp.resolve_tech_key("System Design") == "system_design"
    assert bp.resolve_tech_key("DRF") == "django"
    assert bp.resolve_tech_key("TS") == "typescript"
    assert bp.resolve_tech_key("Apache Kafka") == "kafka"

    # C, C++, C# must resolve to three distinct keys
    c_keys = {resolve_tech_key("C"), resolve_tech_key("C++"), resolve_tech_key("C#")}
    assert c_keys == {"c", "cpp", "csharp"}
    assert resolve_tech_key(".NET") == "dotnet"
    assert resolve_tech_key("Next.js") == "nextjs"
    assert resolve_tech_key("Vue.js") == "vuejs"

    # Every file stem in data/blueprints is a fixed point
    for p in Path("services/interview/data/blueprints").glob("*.json"):
        assert resolve_tech_key(p.stem) == p.stem

    # Idempotent
    for sample in ["Apache Kafka", "System Design", "Node.js", "C++", "C#", ".NET", "PostgreSQL"]:
        once = resolve_tech_key(sample)
        assert resolve_tech_key(once) == once

    # All canonical names and extended alias keys resolve non-empty
    for meta in TECH_REGISTRY.values():
        assert resolve_tech_key(meta["canonical"])
    for canonical, aliases in EXTENDED_TECH_ALIASES.items():
        assert resolve_tech_key(canonical)
        for alias in aliases:
            assert resolve_tech_key(alias)


def test_jd_weights_are_graded_by_idf_overlap():
    deck = bp.load_deck("postgresql")
    assert deck is not None
    cards = deck["cards"]
    weights = bp.score_jd_relevance(
        cards,
        "PostgreSQL MVCC vacuum autovacuum transaction ID wraparound tuple visibility replication",
    )
    mvcc_w = weights["pg-mvcc"]
    repl_w = weights["pg-replication"]
    assert 1.0 < repl_w < mvcc_w <= 2.0


def test_structured_cards_preserve_tiers_for_curated_and_ai_decks(monkeypatch):
    from services.interview import cheatsheet_generator as cg

    kafka = cg.get_cheatsheet_for_technology("Kafka")
    kafka_tiers = {c.get("tier") for c in kafka["structured_cards"]}
    assert "must" in kafka_tiers
    assert "common" in kafka_tiers
    assert None not in kafka_tiers

    sample_ai_cards = [
        ["Basics", "gRPC Overview", "RPC framework.", "service S {}", "Microservices.", "Define schemas."],
        ["Basics", "Protobuf Encoding", "Binary wire format.", "message M {}", "Payloads.", "Field tags."],
        ["Architecture", "HTTP/2 Multiplexing", "Single TCP stream.", "", "Low latency.", "Head-of-line."],
        ["Architecture", "Internals of gRPC Streaming", "Flow control windows.", "", "Backpressure.", "Keepalive."],
        ["Performance", "Horizontal scaling with sharding", "L7 proxy.", "", "Scale.", "Keepalive."],
        ["Concurrency", "Async gRPC with asyncio", "Non-blocking.", "", "High QPS.", "Deadlines."],
    ]
    monkeypatch.setattr(cg, "get_ai_providers", lambda: [("mock", object())])
    monkeypatch.setattr(cg, "_generate_custom_cards_via_ai", lambda *a, **kw: sample_ai_cards)
    import db.repositories.cheatsheets as cs_repo
    monkeypatch.setattr(cs_repo, "save_global_cheatsheet_deck", lambda *a, **kw: None)

    grpc = cg.get_cheatsheet_for_technology("CustomGrpcTestTech", force_ai=True)
    grpc_tiers = {c.get("tier") for c in grpc["structured_cards"]}
    assert grpc_tiers == {"must", "common", "advanced"}
