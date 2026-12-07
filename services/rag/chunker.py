"""Text chunking utilities for resumes, job descriptions, and interview decks."""

import re
from typing import Any


def chunk_text(text: str, max_chars: int = 900, overlap_chars: int = 120) -> list[str]:
    """Splits text into overlapping chunks along paragraph/sentence boundaries."""
    cleaned = re.sub(r"\r\n?", "\n", (text or "")).strip()
    if not cleaned:
        return []

    max_len = max(100, int(max_chars))
    overlap = max(0, min(int(overlap_chars), max_len // 2))

    if len(cleaned) <= max_len:
        return [cleaned]

    chunks: list[str] = []
    start = 0
    total = len(cleaned)

    while start < total:
        end = min(total, start + max_len)
        if end < total:
            # Prefer breaking on paragraph, newline, or sentence boundary
            window = cleaned[start:end]
            for sep in ("\n\n", "\n", ". ", "; ", " "):
                pos = window.rfind(sep)
                if pos > max_len // 3:
                    end = start + pos + len(sep)
                    break

        piece = cleaned[start:end].strip()
        if piece:
            chunks.append(piece)

        if end >= total:
            break
        next_start = max(start + 1, end - overlap)
        start = next_start

    return chunks


def format_deck_card_chunk(tech_key: str, card: dict[str, Any]) -> str:
    """Formats a structured interview deck card into a dense semantic chunk."""
    title = (card.get("title") or "").strip()
    category = (card.get("category") or "").strip()
    answer = (card.get("answer_30s") or "").strip()
    typical_use = (card.get("typical_use") or "").strip()
    pitfalls = card.get("pitfalls") or []
    pitfall_text = " ".join(str(p).strip() for p in pitfalls[:2] if str(p).strip())

    parts = [f"[{tech_key}] {title} ({category})".strip()]
    if answer:
        parts.append(f"Summary: {answer}")
    if typical_use:
        parts.append(f"Use case: {typical_use}")
    if pitfall_text:
        parts.append(f"Pitfalls: {pitfall_text}")
    return "\n".join(parts)
