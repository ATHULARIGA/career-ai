import json

from services.ai.provider import get_ai_providers, invoke_json_llm


def generate_ideal_answer(
    question: str,
    *,
    role: str = "",
    difficulty: str = "",
    company: str = "",
    round_type: str = "",
) -> str:
    diff = (difficulty or "intermediate").strip().lower()
    rtype = (round_type or "technical").strip().lower()
    diff_guide = {
        "beginner": "Calibrate for beginner level: clear core concepts, plain working mechanics, and one practical example.",
        "advanced": "Calibrate for senior/advanced level: internal mechanisms, scalability bottlenecks, failure modes, edge cases, and concrete trade-offs.",
    }.get(diff, "Calibrate for intermediate level: practical production design, edge cases, error handling, and trade-offs.")
    round_guide = {
        "behavioral": "For behavioral prompts, outline what a high-bar answer covers using STAR (context, personal ownership, key decision/trade-off, quantified outcome, lesson learned) rather than inventing fake employer names.",
        "system_design": "For system design prompts, cover components, data/control flow, storage/caching/queueing choices, failure handling, scaling limits, and trade-offs.",
    }.get(rtype, "Give a direct, senior-level technical reference answer with clear trade-offs and failure considerations.")

    ctx_parts = []
    if role:
        ctx_parts.append(f"Target role: {role}")
    if company:
        ctx_parts.append(f"Company style: {company}")
    ctx_line = (" | ".join(ctx_parts) + "\n") if ctx_parts else ""

    prompt = f"""
You are a calibrated senior interviewer preparing a reference rubric answer.
{ctx_line}Difficulty: {diff} | Round type: {rtype}
{diff_guide}
{round_guide}
Keep it concise (4-7 sentences). Return JSON only:
{{"answer":"Reference answer here"}}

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

    return ""
