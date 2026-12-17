"""Vector store repository for RAG document chunks (pgvector on Postgres, NumPy/JSON on SQLite)."""

import json
import logging
import time
from typing import Any, Optional

import numpy as np

import db.backend as db

logger = logging.getLogger(__name__)

_vector_table_initialized = False


def reset_vector_table_cache() -> None:
    """Resets the initialization flag (useful when switching test SQLite databases)."""
    global _vector_table_initialized
    _vector_table_initialized = False


def _serialize_embedding(vec: list[float]) -> Any:
    if db.is_postgres():
        return "[" + ",".join(f"{float(x):.8f}" for x in vec) + "]"
    return json.dumps([float(x) for x in vec])


def _deserialize_embedding(raw: Any) -> np.ndarray:
    if isinstance(raw, (list, tuple, np.ndarray)):
        return np.asarray(raw, dtype=np.float32)
    if isinstance(raw, str):
        return np.asarray(json.loads(raw), dtype=np.float32)
    return np.asarray(list(raw), dtype=np.float32)


def _cosine_similarity(a: np.ndarray, b: np.ndarray) -> float:
    denom = float(np.linalg.norm(a) * np.linalg.norm(b))
    if denom <= 1e-12:
        return 0.0
    return float(np.dot(a, b) / denom)


def ensure_vector_tables() -> None:
    """Initializes pgvector extension (Postgres) and the document_chunks table idempotently."""
    global _vector_table_initialized
    if _vector_table_initialized and not db.is_testing():
        return

    from core.config import settings

    conn = db.get_conn()
    cur = conn.cursor()
    dim = settings.embedding_dim
    try:
        if db.is_postgres():
            db.execute(cur, "CREATE EXTENSION IF NOT EXISTS vector")
            db.execute(
                cur,
                f"""
                CREATE TABLE IF NOT EXISTS document_chunks (
                    id {db.id_pk_col()},
                    user_email TEXT,
                    source_type TEXT NOT NULL,
                    source_id TEXT NOT NULL,
                    chunk_index INTEGER NOT NULL,
                    content TEXT NOT NULL,
                    metadata_json TEXT NOT NULL DEFAULT '{{}}',
                    embedding VECTOR({dim}) NOT NULL,
                    created_ts INTEGER NOT NULL
                )
                """,
            )
            if dim <= 2000:
                db.execute(
                    cur,
                    """
                    CREATE INDEX IF NOT EXISTS idx_document_chunks_embedding
                    ON document_chunks USING hnsw (embedding vector_cosine_ops)
                    """,
                )
        else:
            db.execute(
                cur,
                f"""
                CREATE TABLE IF NOT EXISTS document_chunks (
                    id {db.id_pk_col()},
                    user_email TEXT,
                    source_type TEXT NOT NULL,
                    source_id TEXT NOT NULL,
                    chunk_index INTEGER NOT NULL,
                    content TEXT NOT NULL,
                    metadata_json TEXT NOT NULL DEFAULT '{{}}',
                    embedding TEXT NOT NULL,
                    created_ts INTEGER NOT NULL
                )
                """,
            )

        db.execute(
            cur,
            """
            CREATE INDEX IF NOT EXISTS idx_document_chunks_owner_source
            ON document_chunks(user_email, source_type, source_id)
            """,
        )
        conn.commit()
        _vector_table_initialized = True
    except Exception as exc:
        conn.rollback()
        logger.warning("ensure_vector_tables deferred: %s", exc)
    finally:
        conn.close()


def upsert_document_chunks(
    source_type: str,
    source_id: str,
    chunks: list[str],
    embeddings: list[list[float]],
    user_email: Optional[str] = None,
    metadata_list: Optional[list[dict[str, Any]]] = None,
) -> int:
    """Replaces all chunks for (user_email, source_type, source_id) and inserts new embeddings."""
    if len(chunks) != len(embeddings):
        raise ValueError("chunks and embeddings must have the same length")

    ensure_vector_tables()
    owner = (user_email or "").strip().lower() or None
    now = int(time.time())
    metas = metadata_list or [{} for _ in chunks]

    conn = db.get_conn()
    cur = conn.cursor()
    try:
        if owner is None:
            db.execute(
                cur,
                "DELETE FROM document_chunks WHERE user_email IS NULL AND source_type=? AND source_id=?",
                (source_type, source_id),
            )
        else:
            db.execute(
                cur,
                "DELETE FROM document_chunks WHERE user_email=? AND source_type=? AND source_id=?",
                (owner, source_type, source_id),
            )

        insert_sql = (
            """
            INSERT INTO document_chunks
                (user_email, source_type, source_id, chunk_index, content, metadata_json, embedding, created_ts)
            VALUES (?, ?, ?, ?, ?, ?, ?::vector, ?)
            """
            if db.is_postgres()
            else """
            INSERT INTO document_chunks
                (user_email, source_type, source_id, chunk_index, content, metadata_json, embedding, created_ts)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """
        )

        rows = [
            (
                owner,
                source_type,
                source_id,
                idx,
                chunk_text,
                json.dumps(metas[idx] if idx < len(metas) else {}),
                _serialize_embedding(emb),
                now,
            )
            for idx, (chunk_text, emb) in enumerate(zip(chunks, embeddings))
        ]
        if rows:
            db.executemany(cur, insert_sql, rows)

        conn.commit()
        return len(rows)
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def delete_document_chunks(
    source_type: str,
    source_id: str,
    user_email: Optional[str] = None,
) -> None:
    """Deletes stored chunks for a given document."""
    ensure_vector_tables()
    owner = (user_email or "").strip().lower() or None
    conn = db.get_conn()
    cur = conn.cursor()
    try:
        if owner is None:
            db.execute(
                cur,
                "DELETE FROM document_chunks WHERE user_email IS NULL AND source_type=? AND source_id=?",
                (source_type, source_id),
            )
        else:
            db.execute(
                cur,
                "DELETE FROM document_chunks WHERE user_email=? AND source_type=? AND source_id=?",
                (owner, source_type, source_id),
            )
        conn.commit()
    finally:
        conn.close()


def search_similar_chunks(
    query_embedding: list[float],
    top_k: int = 5,
    user_email: Optional[str] = None,
    source_type: Optional[str] = None,
    include_global: bool = True,
    source_id: Optional[str] = None,
) -> list[dict[str, Any]]:
    """Returns top_k most similar chunks filtered by tenant (user_email) and optional source_type."""
    ensure_vector_tables()
    limit = max(1, int(top_k))
    owner = (user_email or "").strip().lower() or None

    where_clauses: list[str] = []
    params: list[Any] = []

    if owner is None:
        where_clauses.append("user_email IS NULL")
    elif include_global:
        where_clauses.append("(user_email = ? OR user_email IS NULL)")
        params.append(owner)
    else:
        where_clauses.append("user_email = ?")
        params.append(owner)

    if source_type:
        where_clauses.append("source_type = ?")
        params.append(source_type)

    if source_id is not None:
        where_clauses.append("source_id = ?")
        params.append(source_id)

    where_sql = " AND ".join(where_clauses)

    conn = db.get_conn()
    cur = conn.cursor()
    try:
        if db.is_postgres():
            vec_lit = _serialize_embedding(query_embedding)
            sql = f"""
                SELECT id, user_email, source_type, source_id, chunk_index, content, metadata_json,
                       1 - (embedding <=> ?::vector) AS similarity
                FROM document_chunks
                WHERE {where_sql}
                ORDER BY embedding <=> ?::vector
                LIMIT ?
            """
            db.execute(cur, sql, [vec_lit, *params, vec_lit, limit])
            rows = cur.fetchall()
            return [
                {
                    "id": r[0],
                    "user_email": r[1],
                    "source_type": r[2],
                    "source_id": r[3],
                    "chunk_index": r[4],
                    "content": r[5],
                    "metadata": json.loads(r[6] or "{}"),
                    "similarity": round(float(r[7] or 0.0), 4),
                }
                for r in rows
            ]

        sql = f"""
            SELECT id, user_email, source_type, source_id, chunk_index, content, metadata_json, embedding
            FROM document_chunks
            WHERE {where_sql}
        """
        db.execute(cur, sql, params)
        rows = cur.fetchall()
    finally:
        conn.close()

    q_vec = np.asarray(query_embedding, dtype=np.float32)
    scored: list[dict[str, Any]] = []
    for r in rows:
        emb_vec = _deserialize_embedding(r[7])
        sim = _cosine_similarity(q_vec, emb_vec)
        scored.append(
            {
                "id": r[0],
                "user_email": r[1],
                "source_type": r[2],
                "source_id": r[3],
                "chunk_index": r[4],
                "content": r[5],
                "metadata": json.loads(r[6] or "{}"),
                "similarity": round(sim, 4),
            }
        )

    scored.sort(key=lambda item: item["similarity"], reverse=True)
    return scored[:limit]
