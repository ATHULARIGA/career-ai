"""
Step 1 Learning Script: Compare Previous (TF-IDF / Keyword) vs Current (Dense Embeddings)
on real career-ai tasks:
  1. Conceptual Answer Grading (services/coding/grader.py)
  2. Resume Bullet Retrieval for a Job Description (RAG Retrieval)
"""

import os
import sys
from pathlib import Path

import numpy as np
from dotenv import load_dotenv
from openai import OpenAI
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity as sklearn_cosine

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from services.coding.grader import grade_answer  # noqa: E402

load_dotenv(ROOT / ".env")

EMBED_MODEL = "gemini-embedding-001"


def get_embeddings(texts: list[str]) -> np.ndarray:
    """Fetch dense vector embeddings using the configured Gemini OpenAI-compatible endpoint."""
    api_key = (os.getenv("GEMINI_API_KEY") or "").strip()
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is not set in .env")
    client = OpenAI(
        base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
        api_key=api_key,
        timeout=20,
    )
    resp = client.embeddings.create(model=EMBED_MODEL, input=texts)
    return np.array([item.embedding for item in resp.data], dtype=np.float32)


def cosine_sim(a: np.ndarray, b: np.ndarray) -> float:
    denom = (np.linalg.norm(a) * np.linalg.norm(b)) or 1e-9
    return float(np.dot(a, b) / denom)


def tfidf_sim(a: str, b: str) -> float:
    vec = TfidfVectorizer(stop_words="english")
    mat = vec.fit_transform([a, b])
    return float(sklearn_cosine(mat[0:1], mat[1:2])[0][0])


def run_grading_comparison() -> None:
    print("=" * 72)
    print("1. ANSWER GRADING: Previous (TF-IDF) vs Current (Embeddings)")
    print("=" * 72)

    ideal = (
        "RAG retrieves relevant document chunks from a vector database using "
        "semantic similarity and injects them into the LLM prompt to ground "
        "the response and reduce hallucinations."
    )
    cases = [
        (
            "Correct (Paraphrased, different words)",
            "Instead of letting the model guess from memory, we search a database "
            "by meaning, pull the best matching snippets, and pass them as context "
            "to the language model so its answer stays factual.",
        ),
        (
            "Keyword-stuffed (Buzzwords, wrong meaning)",
            "RAG vector database semantic similarity LLM prompt hallucinations "
            "document chunks.",
        ),
        (
            "Wrong / Off-topic",
            "You should normalize SQL tables to third normal form and add B-tree "
            "indexes on foreign keys for faster joins.",
        ),
    ]

    texts = [ideal] + [c[1] for c in cases]
    embs = get_embeddings(texts)
    ideal_emb = embs[0]

    print(f"Ideal Answer: {ideal}\n")
    for idx, (label, ans) in enumerate(cases, start=1):
        prev = grade_answer(ans, ideal)["correctness"]  # 0-10 scale
        emb_cos = cosine_sim(ideal_emb, embs[idx])
        # Scale typical semantic similarity [0.45..0.90] to 0..10 for side-by-side view
        emb_score_10 = round(max(0.0, min(10.0, ((emb_cos - 0.45) / (0.90 - 0.45)) * 10)), 1)
        print(f"Case: {label}")
        print(f"  Answer  : {ans}")
        print(f"  Previous (TF-IDF grader.py) : {prev}/10")
        print(f"  Current  (Embedding cosine) : {emb_score_10}/10  (raw cosine={emb_cos:.3f})\n")


def run_retrieval_comparison() -> None:
    print("=" * 72)
    print("2. RESUME-TO-JD RETRIEVAL: Previous (TF-IDF) vs Current (Vector Search)")
    print("=" * 72)

    jd_requirement = (
        "Looking for an engineer who has built scalable backend web APIs "
        "and optimized relational data stores."
    )
    resume_bullets = [
        "Designed 20+ ETL pipelines on Microsoft Fabric and PySpark processing 1.5TB daily.",
        "Created REST endpoints using FastAPI with Pydantic validation and PostgreSQL schema indexes.",
        "Implemented real-time clickstream ingestion with Apache Kafka and Delta Lake.",
        "Built responsive frontend dashboards using HTML5, CSS3, and D3.js visualizations.",
        "Automated web-scraping workers in Python using BeautifulSoup and Pandas.",
    ]

    embs = get_embeddings([jd_requirement] + resume_bullets)
    jd_emb = embs[0]

    scored = []
    for i, bullet in enumerate(resume_bullets):
        t_score = tfidf_sim(jd_requirement, bullet)
        e_score = cosine_sim(jd_emb, embs[i + 1])
        scored.append((i + 1, bullet, t_score, e_score))

    print(f"JD Requirement: {jd_requirement}\n")
    print("Previous (TF-IDF) Ranking:")
    for rank, (idx, b, t_s, _) in enumerate(sorted(scored, key=lambda x: x[2], reverse=True), 1):
        print(f"  #{rank} [tfidf={t_s:.3f}] Bullet {idx}: {b}")

    print("\nCurrent (Vector Embedding) Ranking:")
    for rank, (idx, b, _, e_s) in enumerate(sorted(scored, key=lambda x: x[3], reverse=True), 1):
        print(f"  #{rank} [cos={e_s:.3f}]   Bullet {idx}: {b}")


if __name__ == "__main__":
    run_grading_comparison()
    run_retrieval_comparison()
