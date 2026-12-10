def token_overlap_score(a: str, b: str) -> float:
    tokens_a = set(a.lower().split())
    tokens_b = set(b.lower().split())
    if not tokens_a or not tokens_b:
        return 0.0
    return len(tokens_a & tokens_b) / len(tokens_a | tokens_b)


def _embedding_similarity(ideal_answer: str, user_answer: str):
    """Returns cosine similarity using dense embeddings, or None if unavailable."""
    try:
        import numpy as np

        from services.ai.provider import get_embeddings

        vecs = get_embeddings([ideal_answer, user_answer], timeout=8)
        if len(vecs) != 2:
            return None
        a = np.asarray(vecs[0], dtype=np.float32)
        b = np.asarray(vecs[1], dtype=np.float32)
        denom = float(np.linalg.norm(a) * np.linalg.norm(b))
        if denom <= 1e-12:
            return None
        return float(np.dot(a, b) / denom)
    except Exception:
        return None


def grade_answer(user_answer, ideal_answer):
    if not user_answer or not user_answer.strip():
        return {"correctness": 0.0, "error": "empty_answer"}

    overlap = token_overlap_score(user_answer, ideal_answer)
    overlap_scaled = min(10, overlap * 14)

    emb_sim = _embedding_similarity(ideal_answer, user_answer)
    if emb_sim is not None:
        semantic_scaled = max(0.0, min(10.0, ((emb_sim - 0.45) / (0.90 - 0.45)) * 10.0))
        score = round((semantic_scaled * 0.85) + (overlap_scaled * 0.15), 1)
        return {"correctness": score, "method": "embedding"}

    try:
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.metrics.pairwise import cosine_similarity

        local_vectorizer = TfidfVectorizer(stop_words="english", max_features=1000)
        tfidf_matrix = local_vectorizer.fit_transform([ideal_answer, user_answer])
        similarity = cosine_similarity(tfidf_matrix[0:1], tfidf_matrix[1:2])[0][0]
    except Exception:
        similarity = overlap

    tfidf_scaled = max(0, min(10, ((float(similarity) - 0.2) / (0.85 - 0.2)) * 10))
    score = round((tfidf_scaled * 0.7) + (overlap_scaled * 0.3), 1)

    return {"correctness": score, "method": "tfidf"}
