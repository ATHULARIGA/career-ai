"""Semantic retrieval and prompt context formatting for RAG."""

import logging
from typing import Any, Optional

from db.repositories.vectors import search_similar_chunks
from services.ai.provider import get_embeddings

logger = logging.getLogger(__name__)


def retrieve_context(
    query: str,
    user_email: Optional[str] = None,
    source_type: Optional[str] = None,
    top_k: int = 4,
    include_global: bool = True,
    min_similarity: float = 0.25,
    source_id: Optional[str] = None,
) -> list[dict[str, Any]]:
    """Embeds a query and returns top_k matching chunks above min_similarity.

    Fails gracefully (returns []) if embedding providers or vector store are unavailable.
    """
    cleaned = (query or "").strip()
    if not cleaned:
        return []

    try:
        query_vecs = get_embeddings([cleaned], timeout=8)
        if not query_vecs:
            return []
        hits = search_similar_chunks(
            query_embedding=query_vecs[0],
            top_k=top_k,
            user_email=user_email,
            source_type=source_type,
            include_global=include_global,
            source_id=source_id,
        )
        return [h for h in hits if float(h.get("similarity", 0.0)) >= min_similarity]
    except Exception as exc:
        logger.debug("RAG retrieve_context skipped: %s", exc)
        return []


def format_retrieved_context(chunks: list[dict[str, Any]], max_chars: int = 1800) -> str:
    """Formats retrieved chunks into a compact context block for LLM prompts."""
    if not chunks:
        return ""

    lines: list[str] = []
    used = 0
    for idx, chunk in enumerate(chunks, start=1):
        source = chunk.get("source_type") or "doc"
        sim = float(chunk.get("similarity", 0.0))
        content = (chunk.get("content") or "").strip()
        if not content:
            continue
        entry = f"[{idx}] ({source}, sim={sim:.2f}) {content}"
        if used + len(entry) > max_chars and lines:
            break
        lines.append(entry)
        used += len(entry) + 1

    return "\n".join(lines)
