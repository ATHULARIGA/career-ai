from db.repositories.vectors import (
    delete_document_chunks,
    reset_vector_table_cache,
    search_similar_chunks,
    upsert_document_chunks,
)


def _setup_temp_db(monkeypatch, tmp_path):
    db_file = tmp_path / "vector_test.db"
    monkeypatch.setenv("SQLITE_PATH", str(db_file))
    reset_vector_table_cache()


def test_upsert_and_similarity_ranking(monkeypatch, tmp_path):
    _setup_temp_db(monkeypatch, tmp_path)

    chunks = [
        "Built REST APIs with FastAPI and PostgreSQL",
        "Designed D3.js frontend data visualizations",
        "Trained PyTorch image classifiers",
    ]
    embeddings = [
        [1.0, 0.0, 0.0],
        [0.0, 1.0, 0.0],
        [0.0, 0.0, 1.0],
    ]
    inserted = upsert_document_chunks(
        source_type="resume",
        source_id="resume-1",
        chunks=chunks,
        embeddings=embeddings,
        user_email="alice@example.com",
        metadata_list=[{"section": "backend"}, {"section": "frontend"}, {"section": "ml"}],
    )
    assert inserted == 3

    results = search_similar_chunks(
        query_embedding=[0.95, 0.05, 0.0],
        top_k=2,
        user_email="alice@example.com",
        source_type="resume",
    )
    assert len(results) == 2
    assert results[0]["content"] == "Built REST APIs with FastAPI and PostgreSQL"
    assert results[0]["metadata"] == {"section": "backend"}
    assert results[0]["similarity"] > results[1]["similarity"]

    # Re-upserting the same source_id replaces previous chunks instead of duplicating
    upsert_document_chunks(
        source_type="resume",
        source_id="resume-1",
        chunks=["Updated FastAPI microservice bullet"],
        embeddings=[[1.0, 0.0, 0.0]],
        user_email="alice@example.com",
    )
    after = search_similar_chunks(
        query_embedding=[1.0, 0.0, 0.0],
        top_k=5,
        user_email="alice@example.com",
        source_type="resume",
    )
    assert len(after) == 1
    assert after[0]["content"] == "Updated FastAPI microservice bullet"


def test_tenant_isolation_and_global_knowledge(monkeypatch, tmp_path):
    _setup_temp_db(monkeypatch, tmp_path)

    upsert_document_chunks(
        source_type="resume",
        source_id="r-alice",
        chunks=["Alice private resume"],
        embeddings=[[1.0, 0.0]],
        user_email="alice@example.com",
    )
    upsert_document_chunks(
        source_type="resume",
        source_id="r-bob",
        chunks=["Bob private resume"],
        embeddings=[[1.0, 0.0]],
        user_email="bob@example.com",
    )
    upsert_document_chunks(
        source_type="deck_card",
        source_id="pg-pool",
        chunks=["Global Postgres connection pooling card"],
        embeddings=[[0.9, 0.1]],
        user_email=None,
    )

    alice_with_global = search_similar_chunks(
        query_embedding=[1.0, 0.0],
        top_k=10,
        user_email="alice@example.com",
        include_global=True,
    )
    contents = {r["content"] for r in alice_with_global}
    assert "Alice private resume" in contents
    assert "Global Postgres connection pooling card" in contents
    assert "Bob private resume" not in contents

    alice_private_only = search_similar_chunks(
        query_embedding=[1.0, 0.0],
        top_k=10,
        user_email="alice@example.com",
        include_global=False,
    )
    assert [r["content"] for r in alice_private_only] == ["Alice private resume"]


def test_delete_document_chunks(monkeypatch, tmp_path):
    _setup_temp_db(monkeypatch, tmp_path)

    upsert_document_chunks(
        source_type="resume",
        source_id="r-1",
        chunks=["Chunk A"],
        embeddings=[[1.0, 0.0]],
        user_email="alice@example.com",
    )
    delete_document_chunks(source_type="resume", source_id="r-1", user_email="alice@example.com")

    results = search_similar_chunks(
        query_embedding=[1.0, 0.0],
        top_k=5,
        user_email="alice@example.com",
        include_global=False,
    )
    assert results == []
