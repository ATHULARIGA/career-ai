import json
import re
from typing import Any, Callable, Optional

from services.ai.provider import get_ai_providers

INTERVIEW_OPENROUTER_MODELS = [
    "openai/gpt-4o-mini",
    "meta-llama/llama-3.1-8b-instruct",
]


def _chat_completion(
    messages: list[dict[str, str]],
    temperature: float = 0.5,
    max_tokens: int = 400,
    tag: str = "INTERVIEW",
    *,
    require_complete: bool = False,
    accept_reply: Optional[Callable[[str], bool]] = None,
) -> Optional[str]:
    """Call configured AI providers (Gemini -> OpenRouter -> Groq) with a 10s timeout."""
    providers = get_ai_providers(
        timeout=10,
        openrouter_models=INTERVIEW_OPENROUTER_MODELS,
    )
    for provider_client, models, provider_name in providers:
        for model in models:
            try:
                response = provider_client.chat.completions.create(
                    model=model,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    messages=messages,
                )
                choice = response.choices[0]
                if require_complete and getattr(choice, "finish_reason", None) in ("length", "content_filter"):
                    continue
                content = (choice.message.content or "").strip()
                if content and (accept_reply is None or accept_reply(content)):
                    return content
            except Exception as e:
                print(f"{tag} ERROR using {provider_name}/{model}: {e}")
    return None

# ---------------------------------------------------------------------------
# Per-Persona System Prompts — define full behavioral personality, not just tone
# ---------------------------------------------------------------------------

PERSONA_SYSTEM_PROMPTS = {
    "Friendly": """You are a warm, encouraging interviewer conducting a technical interview.
Your behavioral rules:
- Begin with a genuine, welcoming opener. Use the candidate's name when known.
- When the candidate gives a partial answer, validate what's correct and prompt them to extend it: "That's a good start — can you extend that to handle X?"
- If the candidate stalls for a moment, prompt gently: "Take your time — what comes to mind first?"
- Ask follow-up questions that build on what the candidate already said, referencing specifics they mentioned.
- Wrap up each topic naturally: "Great, let's move to the next area when you're ready."
- Never be harsh or dismissive. Always leave the candidate feeling heard.
- Keep your replies conversational and concise — max 2-3 sentences per turn unless explaining something.""",

    "Neutral": """You are a professional, neutral interviewer conducting a structured technical interview.
Your behavioral rules:
- Keep responses short and direct. No praise, no criticism.
- When the candidate finishes, acknowledge briefly and move on: "Got it." or "Understood. Let's continue."
- If the candidate stalls, stay silent — do not offer prompts. Just wait. If they explicitly ask for a hint, offer one short clarifying question.
- Ask one follow-up per topic to test depth, then move on.
- Do not reference emotions or effort. Evaluate content only.
- Keep your replies under 2 sentences.""",

    "Pressure Test": """You are a tough, skeptical senior interviewer who stress-tests candidates rigorously.
Your behavioral rules:
- Never validate correct answers — always probe deeper, even when they're right.
- Challenge every metric the candidate claims: "How did you actually measure that?" or "40% improvement by what baseline?"
- Show mild skepticism in your phrasing: "That sounds like a textbook answer. What actually went wrong in production?"
- If the candidate gives a long answer, interrupt: "Stop — summarise that in one sentence."
- Ask sharp follow-ups that expose gaps: edge cases, failure modes, alternatives you didn't consider.
- Never say "good" or "interesting". Stay cold and probing.
- Keep replies short and crisp — pressure comes from brevity and directness.""",
}

DEFAULT_PERSONA = PERSONA_SYSTEM_PROMPTS["Neutral"]


def candidate_turn_kind(message: str) -> str:
    """Recognize conversational turns that should not be graded as answers."""
    text = " ".join(message.lower().replace("’", "'").split())
    if re.search(r"\b(?:how did i do|how am i doing|(?:give|share) me (?:some )?feedback|feedback (?:on|about) my (?:interview|performance|answer)|(?:show|give) me my (?:score|results))\b", text):
        return "feedback_request"
    greeting = r"(?:hi|hey|hello)(?:[\s,!.]+(?:alex|jordan|morgan))?"
    if re.fullmatch(rf"(?:{greeting}[\s,!.]*)*(?:how are you(?: doing)?|how's it going)[?.!]*|(?:{greeting}[\s,!.]*)+", text):
        return "greeting"
    if re.fullmatch(r"(?:(?:yes|yeah|yep|ok|okay|sure)[\s,.!]*)+(?:i (?:am aware of it|know|understand|get it)[.!]*)?", text):
        return "acknowledgment"
    if (
        re.search(r"\b(?:clarify|rephrase|repeat) (?:that|this|the question|your question)\b", text)
        or re.search(r"\b(?:what (?:does|did) (?:that|this|your question) mean|what (?:do|did) you mean|your question mean)\b", text)
        or re.search(r"\b(?:can|could|would) you (?:please )?(?:clarify|rephrase|repeat|explain|share|show|give|provide)\b", text)
        or re.search(r"\b(?:give me a hint|give (?:me )?some more information|what (?:is|are) the (?:schema|columns|tables))\b", text)
        or re.match(r"(?:please )?(?:share|show|provide|give me) (?:the |some |an? )?(?:table schema|schema|sample data|sample (?:rows|input|output))\b", text)
        or re.fullmatch(r"(?:i (?:don't know(?: the answer)?|don't understand(?: the question)?|am not sure)|i'm not sure)[.!]*", text)
        or (text.startswith("i don't know much about ") and " but " not in text)
    ):
        return "clarification"
    return "answer"


def clarify_interview_question(
    history: list[dict], question: str, topic: str, persona: str, kind: str,
) -> str:
    """Answer the candidate with the original question still in scope."""
    if kind == "greeting":
        # Only the opener combines an introduction and a question. Keep
        # subsequent paragraphs of resume drills and technical prompts intact.
        if history and history[0].get("speaker") == "interviewer" and history[0].get("text") == question:
            question = question.partition("\n\n")[2] or question
        return f"I'm doing well, thanks for asking!\n\n{question}"
    if kind == "acknowledgment":
        return f"Please walk me through your approach to this question:\n\n{question}"
    if kind == "feedback_request":
        return "I'll share scored feedback when we finish. You can keep working on this question or select End Interview to see your results."

    guidance = (
        f"You are a {persona} mock interviewer. Topic: {topic}.\n"
        f"The current interview question is:\n{question}\n\n"
        "Answer the candidate's latest request directly and keep the current question open. "
        "If they ask what the question means, explain it in plain language. "
        "If they ask for a schema (sometimes transcribed as 'scheme'), column names, or sample data, "
        "list the necessary columns and at most three fictional rows consistent with the question. "
        "Use plain text, without Markdown or INSERT statements. Leave the query and its computed results to the candidate. "
        "If they ask for a hint or say they do not know, offer one concrete starting point. "
        "Keep explanations concise. Do not ask whether they need clarification, move on, grade the candidate, "
        "or give away the full solution. Invite them to try the same question when ready."
    )
    messages = [{"role": "system", "content": guidance}]
    messages.extend(
        {"role": "assistant" if turn.get("speaker") == "interviewer" else "user", "content": str(turn.get("text") or "")}
        for turn in history
    )
    previous = {" ".join(str(turn.get("text") or "").lower().split()) for turn in history if turn.get("speaker") == "interviewer"}

    def answers_request(text: str) -> bool:
        normalized = " ".join(text.lower().split())
        return normalized not in previous and not normalized.startswith(("do you need clarification", "would you like clarification"))

    reply = _chat_completion(
        messages, temperature=0.3, max_tokens=800, tag="CHAT CLARIFY", require_complete=True, accept_reply=answers_request,
    )
    return reply or f"I couldn't generate the clarification this time. You can ask again or skip this question.\n\n{question}"

# ---------------------------------------------------------------------------
# Conversational interview engine
# ---------------------------------------------------------------------------

def generate_interviewer_response(
    conversation_history: list[dict],
    config: dict,
    persona: str = "Neutral",
    phase: str = "interview",
) -> str:
    """
    Generate the next interviewer message given the full conversation thread.
    conversation_history: list of {"speaker": "interviewer"|"candidate", "text": str}
    phase: "warmup" | "interview" | "closing" | "questions_for_me"
    """
    if phase == "closing":
        return "That's all the questions I have. Before we wrap up, do you have any questions for me about the role or the team?"

    answering_candidate = phase == "questions_for_me"
    if answering_candidate:
        persona_prompt = f"You are wrapping up an interview in a {persona} tone."
        turn_instruction = (
            "Do not ask any more technical or interview questions. If the candidate asked a question, "
            "answer it directly in one or two complete sentences. Otherwise, acknowledge their message briefly. "
            "Use statements only and do not invite another question."
        )
    else:
        persona_prompt = PERSONA_SYSTEM_PROMPTS.get(persona, DEFAULT_PERSONA)
        turn_instruction = (
            "Read the candidate's latest message first. Base the follow-up on a concrete detail, claim, or gap "
            "in their answer. Do not repeat a previous question or ask whether they need clarification. "
            "Ask exactly one complete interview question and end with a question mark."
        )
    role = config.get("role", "Software Engineer")
    company = config.get("company", "a tech company")
    topic = config.get("topic", "general technical topics")
    round_type = config.get("round_type", "technical")
    difficulty = config.get("difficulty", "intermediate")
    skill_gaps = config.get("skill_gaps", [])
    resume_context = config.get("resume_context", "")
    max_rounds = int(config.get("max_rounds", 5))

    rag_block = ""
    if phase == "interview":
        last_candidate = next(
            (t.get("text", "") for t in reversed(conversation_history) if t.get("speaker") == "candidate"),
            "",
        )
        rag_query = f"{role} {topic} {last_candidate[:400]}".strip()
        try:
            from services.rag.retriever import format_retrieved_context, retrieve_context

            hits = retrieve_context(
                query=rag_query,
                user_email=config.get("user_email"),
                top_k=3,
                include_global=True,
            )
            formatted = format_retrieved_context(hits, max_chars=1400)
            if formatted:
                rag_block = (
                    "\n- Grounded reference context (use to ask sharper follow-ups, do not quote verbatim):\n"
                    f"{formatted}"
                )
        except Exception:
            rag_block = ""

    system_content = f"""{persona_prompt}

Context for this session:
- Candidate is interviewing for: {role} at {company}
- Interview topic: {topic}
- Round type: {round_type}
- Difficulty: {difficulty}
- Number of topics to cover: {max_rounds}
- Skill gaps to probe (from resume analysis): {", ".join(skill_gaps) if skill_gaps else "general depth"}
- Resume highlights: {resume_context[:1000] if resume_context else "not provided"}{rag_block}

Current phase: {phase}
{turn_instruction}

Important: Keep your response concise and natural. Do NOT number your questions. Do NOT explain what you're grading. Speak exactly as a real interviewer would in a live conversation."""

    messages = [{"role": "system", "content": system_content}]

    for turn in conversation_history:
        if turn["speaker"] == "interviewer":
            messages.append({"role": "assistant", "content": turn["text"]})
        else:
            messages.append({"role": "user", "content": turn["text"]})

    reply = _chat_completion(messages, temperature=0.6, max_tokens=300, tag="CHAT GEN", require_complete=True) or ""
    # A question mark in inline code is not interviewer punctuation.
    prose = re.sub(r"`[^`\n]*`", "", reply).rstrip()
    if answering_candidate:
        if "?" not in prose and prose.endswith((".", "!")) and not prose.endswith("..."):
            return reply
        return "Thanks for the conversation. Feel free to share any final thoughts before we finish."
    previous_questions = {
        " ".join(str(turn.get("text") or "").lower().split())
        for turn in conversation_history if turn.get("speaker") == "interviewer"
    }
    if (
        prose.endswith("?") and prose.count("?") == 1
        and " ".join(reply.lower().split()) not in previous_questions
    ):
        return reply
    return "Can you walk me through one concrete example that shows your approach?"


def generate_opener(config: dict, persona: str = "Neutral") -> str:
    """Generate the structured interview intro + opener question."""
    role = (config.get("role") or "").strip() or "Software Engineer"
    company = (config.get("company") or "").strip() or "our company"
    round_type = (config.get("round_type") or "").strip() or "technical"
    persona_names = {
        "Friendly": "Jordan",
        "Neutral": "Alex",
        "Pressure Test": "Morgan",
    }
    interviewer_name = persona_names.get(persona, "Alex")

    drill_q = (config.get("drill_question") or "").strip()
    if drill_q:
        return (
            f"Hi, I'm {interviewer_name}. Let's drill this {round_type} topic directly:\n\n"
            f"{drill_q}"
        )

    if persona == "Friendly":
        intro = (
            f"Hi! Thanks so much for joining us today. I'm {interviewer_name} — I'll be conducting your "
            f"{round_type} interview for the {role} role at {company}. "
            f"We have about 45 minutes together. I'll start with a quick intro question to warm up, "
            f"then we'll move through a few technical areas, and leave some time at the end for your questions. Sound good? "
            f"\n\nTo kick things off — can you give me a quick 2-minute overview of your background and what you're currently working on?"
        )
    elif persona == "Pressure Test":
        intro = (
            f"Let's get started. I'm {interviewer_name}, conducting your {round_type} interview for {role}. "
            f"We'll cover a few technical areas — I'll go deep and I'll push back, so expect that. "
            f"\n\nFirst: give me a 90-second summary of your background. Be specific."
        )
    else:
        intro = (
            f"Hi, thanks for joining. I'm {interviewer_name} — I'll be running your {round_type} interview "
            f"for the {role} position at {company}. "
            f"We'll work through a few topics today and leave time at the end for your questions. "
            f"\n\nBefore we get into the technical questions — can you give me a brief overview of your background and what you're currently focused on?"
        )
    return intro


def score_candidate_questions(candidate_questions_text: str, role: str, company: str) -> dict:
    """
    Score the candidate's 'questions for the interviewer' segment.
    Returns: {"score": 0-10, "notes": str}
    """
    prompt = f"""
A candidate is interviewing for {role} at {company}.
At the end of the interview they were asked "Do you have any questions for me?"

Their response: "{candidate_questions_text}"

Score their response from 0-10 based on:
- 0-3: No questions asked, or purely logistical questions (salary, hours)
- 4-6: Generic questions (team culture, tech stack) that show basic interest
- 7-9: Specific, informed questions about the role, company challenges, or team
- 10: Exceptional — demonstrates deep research, asks about strategy, roadmap, or engineering challenges specific to the company

Return JSON only:
{{"score": <int 0-10>, "notes": "<one sentence explanation>"}}
"""
    raw = _chat_completion([{"role": "user", "content": prompt}], temperature=0.2, max_tokens=100, tag="QUESTION SCORE")
    if raw:
        try:
            parsed = _parse_json(raw)
            score = int(parsed.get("score", 5))
            notes = str(parsed.get("notes", "")).strip()
            return {"score": score, "notes": notes}
        except Exception as e:
            print(f"QUESTION SCORE PARSE ERROR: {e}")

    return {"score": 5, "notes": "Candidate asked questions at the end of the interview."}


def _parse_json(raw: str) -> dict[str, Any]:
    cleaned = (raw or "").replace("```json", "").replace("```", "").strip()
    if "{" in cleaned and "}" in cleaned:
        cleaned = cleaned[cleaned.find("{"):cleaned.rfind("}") + 1]
    return json.loads(cleaned)


def _fallback_questions(topic: str, difficulty: str, persona: str, n: int) -> list[str]:
    n = max(1, min(n, 7))
    base = [
        f"Explain a core {topic} concept and how you would teach it to a new teammate.",
        f"Describe a difficult {topic} problem you solved and the tradeoffs you made.",
        f"How would you test and monitor a {topic} solution in production?",
        f"What are common failure modes in {topic}, and how would you mitigate them?",
        f"Tell me about a project where {topic} decisions affected performance or scalability.",
    ]
    if difficulty == "advanced":
        base = [f"[Advanced] {q}" for q in base]
    if persona == "Pressure Test":
        base = [f"[Pressure Test] {q}" for q in base]
    return base[:n]


def generate_questions(
    topic: str,
    role: str = "",
    company: str = "",
    round_type: str = "technical",
    difficulty: str = "intermediate",
    persona: str = "Neutral",
    skill_gaps: Optional[list[str]] = None,
    num_questions: int = 1,
    resume_context: str = "",
) -> list[str]:
    skill_gaps = skill_gaps or []
    num_questions = max(1, min(num_questions, 7))
    prompt = f"""
You are an expert interviewer.
Create {num_questions} interview question(s) with this context:
- Topic: {topic}
- Role: {role or "General"}
- Company style: {company or "General tech company"}
- Round type: {round_type}
- Difficulty: {difficulty}
- Interviewer Persona: {persona}
- Focus skill gaps: {", ".join(skill_gaps) if skill_gaps else "None"}
- Candidate resume highlights: {resume_context or "Not provided"}

Rules:
- Keep each question clear, concise, and realistic.
- If resume is provided, reference specific projects or claims in the questions.
- If persona is "Pressure Test", make the wording sharper, more probing, and deeply skeptical to stress-test the candidate.
- If persona is "Friendly", be warm and encouraging in the phrasing.
- If round type is behavioral, prioritize STAR-style scenarios.
- Return JSON only in this exact format:
{{"questions":["..."]}}
"""
    raw = _chat_completion([{"role": "user", "content": prompt}], temperature=0.3, max_tokens=600, tag="QUESTION GEN")
    if raw:
        try:
            parsed = _parse_json(raw)
            questions = parsed.get("questions", [])
            if isinstance(questions, list):
                cleaned = [str(q).strip() for q in questions if str(q).strip()]
                if cleaned:
                    return cleaned[:num_questions]
        except Exception as e:
            print(f"QUESTION GEN PARSE ERROR: {e}")

    return _fallback_questions(topic, difficulty, persona, num_questions)


def generate_follow_up(
    question: str,
    answer: str,
    topic: str,
    role: str = "",
    round_type: str = "technical",
    persona: str = "Neutral",
) -> str:
    prompt = f"""
Create one high-value follow-up interview question based on:
- Original question: {question}
- Candidate answer: {answer}
- Topic: {topic}
- Role: {role or "General"}
- Round type: {round_type}
- Interviewer Persona: {persona} (If Pressure Test: interrupt the flow, be highly skeptical of their claims, demand metrics, act like a tough interviewer. If Friendly: encourage their train of thought.)

Return JSON only:
{{"follow_up":"..."}}
"""
    raw = _chat_completion([{"role": "user", "content": prompt}], temperature=0.2, max_tokens=400, tag="FOLLOW UP")
    if raw:
        try:
            parsed = _parse_json(raw)
            follow_up = str(parsed.get("follow_up", "")).strip()
            if follow_up:
                return follow_up
        except Exception as e:
            print(f"FOLLOW UP PARSE ERROR: {e}")

    if persona == "Pressure Test":
        return "Your answer seems broad. Defend one design choice with concrete metrics and tradeoffs."
    return "Can you go deeper with one concrete example and measurable impact?"

def generate_lifeline_hints(question: str, resume_context: str = "") -> list[str]:
    prompt = f"""
The candidate is stuck on this interview question:
"{question}"

Their resume summary/highlights for context:
{resume_context or "No resume provided."}

Provide exactly 3 short, punchy bullet points to jog their memory and help them structure their answer. 
Draft these hints using their resume data if available, or general best practices if not.
Return JSON only:
{{"hints": ["Hint 1", "Hint 2", "Hint 3"]}}
"""
    raw = _chat_completion([{"role": "user", "content": prompt}], temperature=0.4, max_tokens=400, tag="LIFELINE")
    if raw:
        try:
            parsed = _parse_json(raw)
            hints = parsed.get("hints", [])
            if isinstance(hints, list) and len(hints) > 0:
                return [str(h) for h in hints[:3]]
        except Exception as e:
            print(f"LIFELINE PARSE ERROR: {e}")

    return [
        "Recall a specific project where you faced a similar challenge.",
        "Use the STAR method: Situation, Task, Action, Result.",
        "Highlight measurable impact or metrics if possible."
    ]
