"""Document and knowledge-base ingestion into the vector store."""

import json
import logging
import time
from pathlib import Path
from typing import Any, Optional

import db.backend as db
from db.repositories.vectors import ensure_vector_tables, upsert_document_chunks
from services.ai.provider import get_embeddings
from services.rag.chunker import chunk_text, format_deck_card_chunk

logger = logging.getLogger(__name__)

DEFAULT_DECKS_DIR = (
    Path(__file__).resolve().parent.parent / "interview" / "data" / "decks"
)


def index_user_document(
    user_email: Optional[str],
    source_type: str,
    source_id: str,
    text: str,
    metadata: Optional[dict[str, Any]] = None,
    max_chars: int = 900,
    overlap_chars: int = 120,
    embedding_timeout: int = 20,
) -> int:
    """Chunks a user document, generates embeddings, and upserts into the vector store."""
    chunks = chunk_text(text, max_chars=max_chars, overlap_chars=overlap_chars)
    if not chunks:
        return 0

    embeddings = get_embeddings(chunks, timeout=embedding_timeout)
    base_meta = dict(metadata or {})
    meta_list = [{**base_meta, "chunk_index": i} for i in range(len(chunks))]

    return upsert_document_chunks(
        source_type=source_type,
        source_id=source_id,
        chunks=chunks,
        embeddings=embeddings,
        user_email=user_email,
        metadata_list=meta_list,
    )


def _get_existing_deck_source_ids() -> set[str]:
    ensure_vector_tables()
    conn = db.get_conn()
    cur = conn.cursor()
    try:
        db.execute(
            cur,
            "SELECT DISTINCT source_id FROM document_chunks WHERE user_email IS NULL AND source_type='deck_card'",
        )
        return {str(r[0]) for r in cur.fetchall() if r and r[0]}
    except Exception:
        return set()
    finally:
        conn.close()


def _embed_batch_with_retry(batch: list[str], max_retries: int = 3) -> list[list[float]]:
    for attempt in range(max_retries + 1):
        try:
            return get_embeddings(batch)
        except Exception as exc:
            msg = str(exc)
            is_transient = (
                "429" in msg
                or "RESOURCE_EXHAUSTED" in msg
                or "All embedding providers failed" in msg
                or "rate" in msg.lower()
            )
            if is_transient and attempt < max_retries:
                wait_s = 55
                logger.info("Embedding rate-limited; sleeping %ss before retry (%s/%s)...", wait_s, attempt + 1, max_retries)
                time.sleep(wait_s)
                continue
            raise
    return []


def index_interview_decks(
    decks_dir: Optional[Path] = None,
    batch_size: int = 20,
    skip_existing: bool = True,
) -> int:
    """Indexes curated interview deck JSON files as global (user_email=None) RAG chunks."""
    target_dir = decks_dir or DEFAULT_DECKS_DIR
    if not target_dir.exists():
        logger.warning("Decks directory not found: %s", target_dir)
        return 0

    existing_ids = _get_existing_deck_source_ids() if skip_existing else set()
    total_indexed = 0
    for json_path in sorted(target_dir.glob("*.json")):
        try:
            payload = json.loads(json_path.read_text(encoding="utf-8"))
        except Exception as exc:
            logger.warning("Skipping unreadable deck %s: %s", json_path.name, exc)
            continue

        tech_key = (payload.get("tech_key") or json_path.stem).strip().lower()
        source_id = f"deck:{tech_key}"
        if skip_existing and source_id in existing_ids:
            continue

        cards = payload.get("cards") or []
        if not cards:
            continue

        chunk_texts: list[str] = []
        meta_list: list[dict[str, Any]] = []
        for card in cards:
            text = format_deck_card_chunk(tech_key, card)
            if not text:
                continue
            chunk_texts.append(text)
            meta_list.append(
                {
                    "tech_key": tech_key,
                    "topic_id": card.get("topic_id") or "",
                    "title": card.get("title") or "",
                    "category": card.get("category") or "",
                }
            )

        if not chunk_texts:
            continue

        embeddings: list[list[float]] = []
        for i in range(0, len(chunk_texts), max(1, batch_size)):
            batch = chunk_texts[i : i + batch_size]
            embeddings.extend(_embed_batch_with_retry(batch))

        total_indexed += upsert_document_chunks(
            source_type="deck_card",
            source_id=source_id,
            chunks=chunk_texts,
            embeddings=embeddings,
            user_email=None,
            metadata_list=meta_list,
        )

    return total_indexed
