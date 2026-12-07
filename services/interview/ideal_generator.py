import json

from services.ai.provider import get_ai_providers, invoke_json_llm


def generate_ideal_answer(question: str) -> str:
    prompt = f"""
You are a senior technical interviewer.
Generate a concise ideal answer for this interview question.
Return JSON only:
{{"answer":"Ideal answer here"}}

Question:
{question}
"""
    providers = get_ai_providers(
        timeout=12,
        openrouter_models=[
            "meta-llama/llama-3.1-8b-instruct",
            "meta-llama/llama-3.3-70b-instruct",
            "openai/gpt-4o-mini",
        ],
    )
    if providers:
        parsed = invoke_json_llm(providers, prompt, max_tokens=600, temperature=0.0, budget_sec=20.0)
        if isinstance(parsed, dict):
            answer = str(parsed.get("answer", "")).strip()
            if answer:
                return answer

    return "Ideal answer unavailable. Focus on clear structure, core concept, tradeoffs, and measurable impact."
