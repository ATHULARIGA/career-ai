"""One-time / on-demand CLI script to index curated interview decks into the vector store."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")

from services.rag.ingest import index_interview_decks  # noqa: E402


def main() -> None:
    count = index_interview_decks()
    print(f"Indexed {count} interview deck cards into document_chunks.")


if __name__ == "__main__":
    main()
