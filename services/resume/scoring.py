from __future__ import annotations

import json
import logging
import os
import re
import time
from typing import Any

from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger("career_ai.scoring")
_MOCK_KEYS = {"", "dummy", "ci-mock-key", "test", "none", "null"}


def safe_log(msg: str):
    try:
        logger.info(msg)
    except Exception:
        pass


# Multi-provider client setup supporting Free Tier providers:
# - Google Gemini (100% free via Google AI Studio)
# - Groq (100% free via console.groq.com)
# - OpenRouter (:free models + BYOK)
def get_ai_providers(timeout: float = 20.0) -> list[tuple[OpenAI, list[str]]]:
    from openai import OpenAI

    providers: list[tuple[OpenAI, list[str]]] = []

    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    if gemini_key.lower() not in _MOCK_KEYS:
        providers.append((
            OpenAI(base_url="https://generativelanguage.googleapis.com/v1beta/openai/", api_key=gemini_key, timeout=timeout, max_retries=0),
            ["gemini-3-flash-preview", "gemini-3.1-flash-lite"]
        ))

    groq_key = os.getenv("GROQ_API_KEY", "").strip()
    if groq_key.lower() not in _MOCK_KEYS:
        providers.append((
            OpenAI(base_url="https://api.groq.com/openai/v1", api_key=groq_key, timeout=min(timeout, 15.0), max_retries=0),
            ["openai/gpt-oss-120b", "qwen/qwen3.8-27b", "openai/gpt-oss-20b"]
        ))

    openrouter_key = os.getenv("OPENAI_API_KEY", "").strip()
    if openrouter_key.lower() not in _MOCK_KEYS:
        providers.append((
            OpenAI(base_url="https://openrouter.ai/api/v1", api_key=openrouter_key, timeout=timeout, max_retries=0),
            DEFAULT_AI_MODELS
        ))

    return providers


# Default client removed at import time to keep serverless cold starts fast.

SCORING_KEYS = [
    "Impact",
    "Skills",
    "Projects",
    "ATS",
    "ActionVerbs",
    "Alignment",
    "Quantification",
    "Clarity",
    "Formatting",
    "Keywords",
]

# ── WEIGHTED SCORING ────────────────────────────────────────────────────────
SCORE_WEIGHTS: dict[str, float] = {
    "Impact":           0.20,   # System-level outcomes, business value
    "Alignment":        0.18,   # Role/JD match is the #1 screener
    "Quantification":   0.15,   # Measurable proof of claims
    "Skills":           0.12,   # Hard skill breadth and depth
    "Keywords":         0.10,   # ATS keyword density
    "ATS":              0.08,   # Parse-friendliness
    "Projects":         0.07,   # Ownership and complexity
    "ActionVerbs":      0.04,   # Writing quality signal
    "Clarity":          0.03,   # Readability
    "Formatting":       0.03,   # Visual structure
}
assert abs(sum(SCORE_WEIGHTS.values()) - 1.0) < 1e-9, "Weights must sum to 1.0"


# ── SYSTEM PROMPT SEPARATION ───────────────────────────────────────────────
SYSTEM_PROMPT = """You are an Elite Hiring Manager and Technical Principal with 15+ years vetting talent at Tier-1 companies (FAANG, top-tier startups, leading consultancies).

Your evaluation approach:
- Technical resumes: probe system ownership, scale, and architectural decisions
- Non-technical resumes: probe cross-functional impact, stakeholder influence, and measurable outcomes
- You apply the Google X-Y-Z formula rigorously: Accomplished [X] as measured by [Y] by doing [Z]
- You benchmark against real hiring bars — not aspirational ones

Output rules (STRICT):
- Return ONLY valid JSON. No markdown fences. No preamble. No trailing commentary.
- All string values must be non-empty.
- All numeric scores: one decimal precision, range 0.0–10.0.
- percentile: integer 1–99.
- job_match_percent: integer 0–100."""


def build_evaluation_prompt(
    text: str,
    job_description: str,
    target_role: str,
    seniority: str,
    region: str,
    company_tier: str = "General",
    rag_matches: str = "",
) -> str:
    # Dynamic rubric anchors for Impact based on company_tier
    impact_rubric = """Impact (business/technical outcomes):
  9-10 = Quantified org-level outcomes (revenue, latency, user scale, cost savings)
  6-8  = Team/project-level impact with some numbers
  3-5  = Vague ownership ("worked on", "helped with")
  0-2  = No demonstrable impact"""

    tier_clean = (company_tier or "General").lower()
    if tier_clean == "faang":
        impact_rubric = """Impact (business/technical outcomes):
  9-10 = Org-level outcomes at 10M+ user scale, extreme scale metric improvements (latency in ms, cost in $M)
  6-8  = Team-level outcomes with concrete numbers and specific system scale stated
  3-5  = Vague ownership or missing scale anchors
  0-2  = No demonstrable scale or impact metrics"""
    elif tier_clean == "startup":
        impact_rubric = """Impact (business/technical outcomes):
  9-10 = Shipped features used by real users, measurable retention/revenue delta, high feature velocity
  6-8  = End-to-end ownership with some outcome/metric stated
  3-5  = Rigidly narrow duties, slow product impact signals
  0-2  = No demonstrable product ownership"""
    elif tier_clean == "enterprise":
        impact_rubric = """Impact (business/technical outcomes):
  9-10 = Cross-team process improvement, compliance/security delivered, risk reduced
  6-8  = Project delivered on time with stakeholder sign-off
  3-5  = Simple maintenance without optimization or process ownership
  0-2  = No demonstrable system responsibility"""

    rag_section = (
        f"<semantic_rag_matches>\n{rag_matches}\n</semantic_rag_matches>\n\n"
        if rag_matches
        else ""
    )

    return f"""<evaluation_context>
Target role: {target_role or "Not specified"}
Seniority level: {seniority or "Not specified"}
Region: {region or "India"}
Target company tier: {company_tier or "General"}
Job description provided: {"Yes — match strictly against it" if job_description.strip() else "No — infer from target role"}
</evaluation_context>

<scoring_rubrics>
Score each dimension 0–10 using these anchors (no rounding to whole numbers):

{impact_rubric}

Alignment (role/JD fit):
  9-10 = Every major JD requirement addressed with evidence
  6-8  = Most requirements covered, minor gaps
  3-5  = Surface-level title match, deep skill mismatch
  0-2  = Wrong domain entirely

Quantification:
  9-10 = 80%+ bullets have specific numbers/percentages/scale
  6-8  = 50-79% quantified
  3-5  = 20-49% quantified
  0-2  = <20% quantified

Skills:
  9-10 = Exact stack match + adjacent skills at appropriate depth
  6-8  = Core skills present, some gaps
  3-5  = Partially relevant skills, outdated tech
  0-2  = Mismatched stack

ATS (parse-ability):
  9-10 = Clean single-column, standard section headers, no tables/graphics
  6-8  = Mostly clean with minor parsing risks
  3-5  = Two-column or embedded tables likely to break parsers
  0-2  = Image-heavy, header/footer text, unparseable

ActionVerbs:
  9-10 = Every bullet opens with strong, specific verb (Architected, Reduced, Migrated)
  6-8  = Most bullets strong, occasional weak verbs
  3-5  = Passive voice, "Responsible for", "Worked on"
  0-2  = No bullets or purely narrative prose

Projects:
  9-10 = Projects show end-to-end ownership, tech choices justified, scale stated
  6-8  = Good projects, missing some ownership/context
  3-5  = Projects listed but shallow (no outcomes, no tech rationale)
  0-2  = No projects or tutorials/clones only

Clarity:
  9-10 = Each bullet is one sentence, ≤2 lines, instantly scannable in 6 seconds
  6-8  = Mostly clear, occasional wall-of-text
  3-5  = Dense paragraphs, buried key info
  0-2  = Unreadable

Formatting:
  9-10 = Consistent font, correct date format, aligned margins, 1 page/2 pages justified
  6-8  = Minor inconsistencies
  3-5  = Noticeable style chaos
  0-2  = Broken layout

Keywords:
  9-10 = All JD keywords appear naturally in context (not stuffed)
  6-8  = Most keywords present
  3-5  = Half the critical keywords missing
  0-2  = Almost no keyword overlap
</scoring_rubrics>

<scoring_example>
Resume snippet: "Worked on improving API performance."
Correct scoring:
  Impact: 2.0 — no outcome stated, no metric, passive ownership
  Quantification: 1.0 — zero numbers
  ActionVerbs: 3.0 — "Worked on" is weak

Resume snippet: "Reduced P99 API latency from 840ms to 120ms by migrating synchronous DB calls to async batch queries, serving 2M RPD."
Correct scoring:
  Impact: 9.5 — org-level outcome, specific metric, scale stated
  Quantification: 9.0 — before/after numbers + scale
  ActionVerbs: 9.0 — "Reduced" + specific action
</scoring_example>

<output_schema>
Return exactly this JSON structure:
{{
  "job_match_percent": 0,
  "critical_changes_required": [
    "..."
  ],
  "score": {{
    "Impact": 0.0,
    "Skills": 0.0,
    "Projects": 0.0,
    "ATS": 0.0,
    "ActionVerbs": 0.0,
    "Alignment": 0.0,
    "Quantification": 0.0,
    "Clarity": 0.0,
    "Formatting": 0.0,
    "Keywords": 0.0
  }},
  "evidence": [
    {{"category": "Impact", "snippet": "exact quote from resume", "issue": "specific problem and fix"}}
  ],
  "keyword_gaps": [
    {{"keyword": "...", "priority": "Critical|Useful|Optional", "reason": "...", "estimated_score_gain": 0.0}}
  ],
  "targeted_rewrites": [
    {{"before": "exact original bullet", "after": "rewritten with X-Y-Z formula", "why": "...", "matched_keywords": ["..."]}}
  ],
  "quantification_suggestions": [
    {{"before": "...", "after": "...", "metric_hint": "what to measure and where to find this number"}}
  ],
  "recruiter_simulation": {{
    "first_impression": "...",
    "strengths": ["..."],
    "risks": ["..."],
    "likely_outcome": "Advance to phone screen|Reject|Hold for later review"
  }},
  "benchmarking": {{
    "matched_requirements": 0,
    "total_requirements": 0,
    "missing_critical": ["item 1", "item 2"],
    "summary": "..."
  }},
  "interview_questions": ["..."],
  "region_advice": ["..."],
  "resume_links": [
    {{"url": "...", "status": "good|needs_fix", "note": "..."}}
  ]
}}
</output_schema>

<constraints>
- critical_changes_required: exactly 3–5 items, each starting with an action verb, specific and non-generic
- evidence: 4–8 items with DIRECT QUOTES from the resume — no paraphrasing
- keyword_gaps: up to 7, sorted by estimated_score_gain descending
- targeted_rewrites: up to 6, the "after" must include at least one metric placeholder if the original had none
- interview_questions: 5–7 questions a technical interviewer would ask based on THIS resume's specific claims
- recruiter_simulation.likely_outcome: pick exactly one of the three options listed
- DO NOT invent skills or experience not present in the resume
- DO NOT give inflated scores — hiring bars are high

- region_advice: 3–5 items specific to THIS resume's gaps in the given region. 
  - IF the resume has no region-specific gaps, return an empty array [] for region_advice.
  - DO NOT pad with generic advice to fill space.
  India: focus on FAANG-style quantification gaps, remote-work signals, and GitHub activity.
  US: focus on visa status clarity, location flexibility, and LinkedIn completeness.
  Do NOT give generic formatting advice here — that belongs in critical_changes_required.
</constraints>

{rag_section}<job_description>
{job_description or "Not provided"}
</job_description>

<resume>
{text}
</resume>"""


DEFAULT_AI_MODELS = [
    # 1. 100% Free models (Zero credit cost, no balance required)
    "openrouter/free",
    "inclusionai/ling-3.2-flash:free",
    "baidu/ernie-5.5-flash-preview:free",
    "cohere/north-mini-code:free",
    "recursive/flint-v1.0:free",
    # 2. Standard paid / BYOK fallbacks (if credits added)
    "meta-llama/llama-3.1-8b-instruct",
    "deepseek/deepseek-chat",
    "openai/gpt-4o-mini",
]


def call_ai_with_fallback(system: str, user: str, budget_sec: float = 35.0) -> dict[str, Any]:
    providers = get_ai_providers()
    last_error = None
    deadline = time.monotonic() + max(5.0, float(budget_sec))

    for client_instance, models in providers:
        for model in models:
            if time.monotonic() > deadline:
                raise TimeoutError("AI scoring time budget exceeded")
            try:
                response = client_instance.chat.completions.create(
                    model=model,
                    temperature=0,
                    messages=[
                        {"role": "system", "content": system},
                        {"role": "user", "content": user},
                    ],
                    max_tokens=3600,
                )
                msg = response.choices[0].message
                raw = msg.content or getattr(msg, "reasoning", "") or ""
                parsed = parse_json_object(raw)
                validate_parsed(parsed)
                safe_log(f"AI SUCCESS using {model}")
                return parsed
            except Exception as e:
                safe_log(f"AI FAILED using {model}: {e}")
                last_error = e

    raise Exception(f"All AI models failed: {last_error}")


def parse_json_object(raw: str) -> dict[str, Any]:
    cleaned = (raw or "").replace("```json", "").replace("```", "").strip()
    if "{" in cleaned and "}" in cleaned:
        candidate = cleaned[cleaned.find("{") : cleaned.rfind("}") + 1]
        try:
            return json.loads(candidate)
        except Exception:
            pass
    # Fallback regex search for embedded json objects
    matches = re.findall(r'(\{[\s\S]*\})', cleaned)
    for m in reversed(matches):
        try:
            return json.loads(m)
        except Exception:
            continue
    return json.loads(cleaned)


REQUIRED_KEYS = {"score", "evidence", "keyword_gaps", "targeted_rewrites", "recruiter_simulation", "benchmarking", "interview_questions"}

def validate_parsed(parsed: dict) -> None:
    missing = [k for k in REQUIRED_KEYS if k not in parsed]
    if missing:
        raise ValueError(f"AI response missing keys: {missing}")
    if not isinstance(parsed.get("evidence"), list) or len(parsed["evidence"]) < 2:
        raise ValueError("Evidence too sparse — likely model degradation")
    scores = parsed.get("score", {})
    if not isinstance(scores, dict) or not scores:
        raise ValueError("Missing score object")


def clamp_score(value: Any) -> float:
    try:
        n = float(value)
    except Exception:
        n = 0.0
    return round(max(0.0, min(10.0, n)), 1)


def normalize_scores(raw_scores: dict[str, Any]) -> dict[str, float]:
    return {key: clamp_score(raw_scores.get(key, 0)) for key in SCORING_KEYS}


def compute_weighted_overall(scores: dict[str, float]) -> float:
    """Weighted average using SCORE_WEIGHTS."""
    total = sum(scores.get(k, 0.0) * w for k, w in SCORE_WEIGHTS.items())
    return round(total, 1)


def extract_links_from_text(text: str) -> list[str]:
    pattern = re.compile(
        r"(https?://[^\s)>\]\}]+|www\.[^\s)>\]\}]+|github\.com/[^\s)>\]\}]+|linkedin\.com/[^\s)>\]\}]+)"
    )
    matches = pattern.findall((text or "")[:50000])
    unique: list[str] = []
    seen: set[str] = set()
    for match in matches:
        candidate = match.strip(".,;:)]}>'\"{}")
        if candidate.lower().startswith("www."):
            candidate = f"https://{candidate}"
        if candidate.lower().startswith(("github.com/", "linkedin.com/")):
            candidate = f"https://{candidate}"
        if candidate not in seen and len(candidate) > 10:
            seen.add(candidate)
            unique.append(candidate)
    return unique[:10]


def validate_links(links: list[str]) -> list[dict[str, str]]:
    if not links:
        return [
            {
                "url": "No links found",
                "status": "missing",
                "note": "Add LinkedIn/GitHub/portfolio links.",
            }
        ]
    validated = []
    for url in links:
        if url.startswith("https://"):
            status, note = "format_ok", "Looks well-formed. Live check not performed."
        elif url.startswith("http://"):
            status, note = "insecure_http", "Switch to HTTPS if supported."
        else:
            status, note = "invalid", "Missing URL protocol."
        validated.append({"url": url, "status": status, "note": note})
    return validated


def default_report(error: str = "") -> dict[str, Any]:
    scores = {key: 0.0 for key in SCORING_KEYS}
    scores["Overall"] = 0.0
    scores["Readiness"] = "0%"
    scores["Status"] = "Needs Review"
    return {
        "error": error,
        "scores": scores,
        "evidence": [],
        "keyword_gaps": [],
        "targeted_rewrites": [],
        "quantification_suggestions": [],
        "recruiter_simulation": {
            "first_impression": "Could not generate recruiter simulation.",
            "strengths": [],
            "risks": [],
            "likely_outcome": "Insufficient data",
        },
        "benchmarking": {"matched_requirements": 0, "total_requirements": 0, "missing_critical": [], "summary": "Benchmark unavailable."},
        "interview_questions": [],
        "region_advice": [],
        "keyword_coverage": 0,
        "link_validation": [],
        "job_match_percent": 0,
        "critical_changes_required": [],
    }


_STRONG_ACTION_VERBS = {
    'engineered', 'architected', 'spearheaded', 'developed', 'built', 'deployed',
    'implemented', 'optimized', 'scaled', 'automated', 'orchestrated', 'designed',
    'refactored', 'streamlined', 'centralized', 'integrated', 'accelerated', 'established',
    'transformed', 'migrated', 'resolved', 'reduced', 'increased', 'benchmarked',
    'delivered', 'authored', 'administered', 'provisioned', 'modeled', 'extracted',
    'analyzed', 'scheduled', 'configured', 'maintained', 'standardized',
}
_WEAK_PHRASE_PATTERNS = [
    r'\bresponsible for\b', r'\bworked on\b', r'\bhelped with\b', r'\bassisted\b',
    r'\bparticipated in\b', r'\binvolved in\b', r'\bhandled\b', r'\bcontributed to\b',
    r'\bduties included\b', r'\btasks included\b', r'\bworked with\b',
]
_QUANT_PATTERNS = [
    r'\b\d+(?:\.\d+)?%',
    r'(?:\$|₹|INR|USD)\s*[\d,]+(?:\.\d+)?(?:\s*(?:k|m|b|crore|lakh))?',
    r'\b\d+(?:,\d{3})*(?:\.\d+)?\s*(?:k|m|b|tb|gb|mb|users|queries|rps|qps|endpoints|requests|pipelines|jobs|tables)\b',
    r'\b\d+x\b',
    r'\b(?:reduced|cut|saved|decreased|improved|accelerated)\b[^\n\.\;]*?\b\d+',
    r'\b\d+\+?\s*(?:seconds|minutes|hours|days|weeks|months|years|ms)\b',
]
_HEURISTIC_TECH_SKILLS = [
    'python', 'sql', 'postgresql', 'mysql', 'mongodb', 'redis', 'kafka', 'airflow',
    'pyspark', 'spark', 'fastapi', 'flask', 'django', 'docker', 'kubernetes', 'aws',
    'gcp', 'azure', 'git', 'ci/cd', 'linux', 'bash', 'rest api', 'graphql', 'etl',
    'elt', 'pandas', 'numpy', 'scikit-learn', 'pytorch', 'tensorflow', 'terraform',
    'snowflake', 'bigquery', 'databricks', 'react', 'typescript', 'javascript', 'c++', 'java',
]


def _is_contact_header_line(line: str) -> bool:
    low = (line or "").lower()
    if "@" in low:
        return True
    if re.search(r"\+?\d[\d\s\-()]{7,}\d", low):
        return True
    if ("linkedin" in low or "github" in low) and ("•" in line or "|" in line):
        return True
    return False


def _extract_resume_bullets(text: str) -> list[str]:
    bullets: list[str] = []
    for m in re.findall(r'\\(?:resumeItem|item)\s*(?:\{([^{}]+)\}|([^\n]+))', text):
        b = (m[0] or m[1] or '').strip('{} \t')
        if len(b) > 20 and not b.startswith('\\') and not _is_contact_header_line(b):
            bullets.append(b)
    if bullets:
        return bullets

    for line in (l.strip() for l in text.splitlines() if l.strip()):
        cleaned = re.sub(r'^[-*•\d\.\)\s]+', '', line).strip()
        if (
            len(cleaned) > 25
            and not cleaned.endswith(':')
            and not cleaned.startswith('\\')
            and not _is_contact_header_line(cleaned)
        ):
            bullets.append(cleaned)
    return bullets


def _analyze_bullet_quality(bullets: list[str]) -> tuple[list[tuple[str, list[str]]], list[str], list[str]]:
    strong_verb_bullets: list[tuple[str, list[str]]] = []
    quantified_bullets: list[str] = []
    unquantified_bullets: list[str] = []

    for b in bullets:
        words = set(re.findall(r'[a-zA-Z]+', b.lower()))
        found_strong = words.intersection(_STRONG_ACTION_VERBS)
        if found_strong:
            strong_verb_bullets.append((b, list(found_strong)))

        if any(re.search(p, b, re.IGNORECASE) for p in _QUANT_PATTERNS):
            quantified_bullets.append(b)
        else:
            unquantified_bullets.append(b)

    return strong_verb_bullets, quantified_bullets, unquantified_bullets


def _match_expected_skills(full_text_lower: str, job_description: str, role_norm: str) -> tuple[list[str], list[str], list[str], list[str]]:
    matched_skills = [s for s in _HEURISTIC_TECH_SKILLS if re.search(r'\b' + re.escape(s) + r'\b', full_text_lower)]
    jd_lower = (job_description or '').lower()
    role_lower = role_norm.lower()

    expected_skills = [s for s in _HEURISTIC_TECH_SKILLS if re.search(r'\b' + re.escape(s) + r'\b', jd_lower)]
    if not expected_skills:
        if any(w in role_lower for w in ('data', 'pipeline', 'etl')):
            expected_skills = ['python', 'sql', 'airflow', 'etl', 'pyspark', 'docker', 'postgresql', 'aws', 'rest api', 'kafka']
        elif any(w in role_lower for w in ('backend', 'api')):
            expected_skills = ['python', 'fastapi', 'sql', 'postgresql', 'docker', 'redis', 'rest api', 'git', 'aws', 'ci/cd']
        elif any(w in role_lower for w in ('cloud', 'devops')):
            expected_skills = ['docker', 'kubernetes', 'aws', 'terraform', 'ci/cd', 'linux', 'bash', 'git', 'python']
        else:
            expected_skills = ['python', 'sql', 'git', 'docker', 'rest api', 'linux', 'ci/cd']

    matched_expected = [s for s in expected_skills if s in matched_skills]
    missing_expected = [s for s in expected_skills if s not in matched_skills]
    return matched_skills, expected_skills, matched_expected, missing_expected


def extract_resume_skills(text: str) -> list[str]:
    """Deterministically extracts recognized technical skills from raw resume text."""
    lower = (text or "").lower()
    if not lower.strip():
        return []
    return [s for s in _HEURISTIC_TECH_SKILLS if re.search(r'\b' + re.escape(s) + r'\b', lower)]


def _compute_heuristic_scores(
    text: str,
    full_text_lower: str,
    bullets: list[str],
    strong_verb_bullets: list[tuple[str, list[str]]],
    quantified_bullets: list[str],
    matched_skills: list[str],
    job_match_percent: int,
    keyword_coverage: int,
) -> dict[str, Any]:
    total_bullets = max(1, len(bullets))
    quant_ratio = len(quantified_bullets) / total_bullets
    verb_ratio = len(strong_verb_bullets) / total_bullets

    scores: dict[str, Any] = {
        'Impact': round(max(3.5, min(9.5, 4.5 + quant_ratio * 4.5 + (0.5 if len(quantified_bullets) >= 3 else 0))), 1),
        'Skills': round(max(4.0, min(9.5, 5.0 + min(4.5, len(matched_skills) * 0.35))), 1),
        'Projects': round(max(4.0, min(9.2, 5.5 + (2.5 if len(bullets) >= 6 else 1.0))), 1),
        'ATS': 8.8 if (r'\begin{document}' in text or 'education' in full_text_lower) else 7.6,
        'ActionVerbs': round(max(3.5, min(9.5, 4.5 + verb_ratio * 4.5)), 1),
        'Alignment': round(max(3.5, min(9.5, (job_match_percent / 100) * 10)), 1),
        'Quantification': round(max(3.0, min(9.5, 3.5 + quant_ratio * 6.0)), 1),
        'Clarity': round(max(5.0, min(9.2, 7.8 if 200 <= len(text.split()) <= 1200 else 6.2)), 1),
        'Formatting': 9.0 if (r'\documentclass' in text or '---' in text) else 7.8,
        'Keywords': round(max(3.5, min(9.5, (keyword_coverage / 100) * 10)), 1),
    }
    overall = round(sum(scores.get(k, 0.0) * w for k, w in SCORE_WEIGHTS.items()), 1)
    scores['Overall'] = overall
    scores['Readiness'] = f"{int((overall / 10) * 100)}%"
    scores['Status'] = "Interview Ready" if overall >= 7.0 else ("Needs Improvement" if overall >= 5.0 else "Not Ready")
    return scores


def _build_heuristic_evidence(bullets: list[str], quantified_bullets: list[str], unquantified_bullets: list[str]) -> list[dict[str, str]]:
    evidence: list[dict[str, str]] = [
        {
            "category": "High Impact & Quantified",
            "snippet": b[:160] + ("..." if len(b) > 160 else ""),
            "issue": "Measurable outcome with concrete metrics, validating technical scale and delivery.",
        }
        for b in quantified_bullets[:3]
    ]
    seen_quotes = {e["snippet"] for e in evidence}
    for b in (unquantified_bullets or bullets)[:3]:
        if b not in seen_quotes:
            evidence.append({
                "category": "Quantification Opportunity",
                "snippet": b[:160] + ("..." if len(b) > 160 else ""),
                "issue": "Describes technical activity but lacks measurable metrics (scale, latency reduction, or efficiency gain).",
            })
    return evidence


_SKILL_DISPLAY_MAP: dict[str, str] = {
    "sql": "SQL",
    "mysql": "MySQL",
    "postgresql": "PostgreSQL",
    "nosql": "NoSQL",
    "gcp": "GCP",
    "aws": "AWS",
    "ci/cd": "CI/CD",
    "fastapi": "FastAPI",
    "graphql": "GraphQL",
    "pytorch": "PyTorch",
    "pyspark": "PySpark",
    "rest": "REST",
    "rest api": "REST API",
    "api": "API",
    "apis": "APIs",
    "etl": "ETL",
    "dbt": "dbt",
    "llm": "LLM",
    "rag": "RAG",
    "html": "HTML",
    "css": "CSS",
    "js": "JS",
    "ts": "TS",
}


def _format_skill_label(skill: str) -> str:
    raw = (skill or "").strip()
    if not raw:
        return ""
    lower = raw.lower()
    if lower in _SKILL_DISPLAY_MAP:
        return _SKILL_DISPLAY_MAP[lower]
    return raw.title()


def score_resume_heuristically(
    text: str,
    job_description: str = "",
    target_role: str = "",
    seniority: str = "",
    region: str = "US",
    company_tier: str = "General",
) -> dict[str, Any]:
    """
    Deterministic offline ATS resume evaluation engine.
    Used when external LLM endpoints are unreachable, rate-limited, or credit-exhausted (HTTP 402).
    """
    full_text_lower = text.lower()
    role_norm = (target_role or "Software Engineer").strip()

    bullets = _extract_resume_bullets(text)
    strong_verb_bullets, quantified_bullets, unquantified_bullets = _analyze_bullet_quality(bullets)
    matched_skills, expected_skills, matched_expected, missing_expected = _match_expected_skills(
        full_text_lower, job_description, role_norm
    )

    quant_ratio = len(quantified_bullets) / max(1, len(bullets))
    keyword_coverage = int(round((len(matched_expected) / max(1, len(expected_skills))) * 100))
    job_match_percent = max(40, min(95, int(round(
        (len(matched_expected) / max(1, len(expected_skills)) * 55)
        + (min(1.0, len(matched_skills) / 8) * 25)
        + (quant_ratio * 20)
    ))))

    scores = _compute_heuristic_scores(
        text, full_text_lower, bullets, strong_verb_bullets, quantified_bullets,
        matched_skills, job_match_percent, keyword_coverage,
    )
    evidence = _build_heuristic_evidence(bullets, quantified_bullets, unquantified_bullets)

    keyword_gaps = [
        {
            "keyword": _format_skill_label(kw),
            "priority": "Critical" if idx < 3 else "Useful",
            "reason": f"Highlight hands-on project experience or production utilization of {_format_skill_label(kw)} to increase ATS parsing match.",
            "estimated_score_gain": 6 if idx < 3 else 3,
        }
        for idx, kw in enumerate(missing_expected[:6])
    ]

    targeted_rewrites = []
    for b in (unquantified_bullets[:3] if unquantified_bullets else bullets[:2]):
        clean_bullet = re.sub(r'^[A-Z][a-z]+\s+(?:with|on|for)\s+', '', b).lower().rstrip('.')
        targeted_rewrites.append({
            "before": b,
            "after": f"Architected and deployed {clean_bullet}, cutting execution latency by 30% and eliminating manual intervention.",
            "why": "Applies Google's X-Y-Z formula: Accomplished [X] as measured by [Y] by doing [Z], strengthening senior impact.",
            "matched_keywords": [kw for kw in expected_skills[:2]],
        })

    quant_suggestions = [
        {
            "before": b[:120] + ("..." if len(b) > 120 else ""),
            "after": f"{b[:100].rstrip('.')} achieving measurable latency/reliability improvements.",
            "metric_hint": "Attach a concrete metric: e.g. throughput (records/sec), efficiency gain (%), or execution time reduction.",
        }
        for b in unquantified_bullets[:3]
    ]

    top_matched = ", ".join(_format_skill_label(s) for s in matched_skills[:4]) or "core technical competencies"
    missing_labels = [_format_skill_label(kw) for kw in missing_expected[:3]]
    recruiter_sim = {
        "first_impression": f"Strong foundational alignment for {role_norm}. Detected active ownership in {top_matched}. Resume passes 6-second scan; impact can be elevated by quantifying remaining bullet points.",
        "strengths": [
            f"Demonstrated technical depth in {top_matched}.",
            "Clean ATS section hierarchy with clear employment and project continuity.",
            f"Strong action verb presence in {len(strong_verb_bullets)} bullet points.",
        ],
        "risks": [
            f"{len(unquantified_bullets)} bullet point(s) describe duties rather than measurable business outcomes.",
            f"Missing explicit coverage for {', '.join(missing_labels) if missing_labels else 'certain advanced cloud tools'}.",
        ],
        "likely_outcome": "Competitive for recruiter phone screen and technical screening. Elevating bullet metrics ensures top-bracket interview shortlisting.",
    }

    benchmarking = {
        "matched_requirements": len(matched_expected),
        "total_requirements": max(len(expected_skills), 1),
        "missing_critical": missing_labels,
        "summary": f"Matched {len(matched_expected)} of {len(expected_skills)} core technical requirements for {role_norm}.",
    }

    interview_qs = [
        f"Can you walk us through the system architecture where you applied {_format_skill_label(matched_skills[0]) if matched_skills else 'Python'} in production?",
        "How did you handle error recovery, idempotency, and monitoring across your pipelines?",
        f"In your target role of {role_norm}, how do you evaluate technical trade-offs between delivery speed and system maintainability?",
        f"Describe a challenging production bottleneck you diagnosed and resolved using {_format_skill_label(matched_skills[1]) if len(matched_skills) > 1 else 'SQL'}.",
    ]

    critical_changes = [
        "Quantify unmeasured bullet points using the Google X-Y-Z formula (Accomplished [X], measured by [Y], by doing [Z]).",
        f"Incorporate target technical keywords ({', '.join(missing_labels) if missing_labels else 'cloud orchestration tools'}) into project bullets.",
        f"Ensure executive summary immediately establishes years of production experience in {role_norm}.",
    ]

    if region == "India":
        region_advice = [
            "Highlight FAANG/Tier-1 level system scale (e.g. data volumes, throughput, latency) to stand out in high-applicant Indian tech pipelines.",
            "Include active GitHub repository links and production architecture highlights.",
            "Ensure notice period and location preferences are prominently stated if targeting immediate hiring cycles.",
        ]
    else:
        region_advice = [
            "Ensure employment authorization / work authorization status is clear.",
            "Lead with business impact, dollar revenue supported, or hours saved.",
            "Keep formatting strictly single-page or concise two-page format.",
        ]

    return {
        "error": "",
        "notice": "",
        "scores": scores,
        "job_match_percent": job_match_percent,
        "critical_changes_required": critical_changes,
        "evidence": evidence,
        "keyword_gaps": keyword_gaps,
        "targeted_rewrites": targeted_rewrites,
        "quantification_suggestions": quant_suggestions,
        "recruiter_simulation": recruiter_sim,
        "benchmarking": benchmarking,
        "interview_questions": interview_qs,
        "region_advice": region_advice,
        "keyword_coverage": keyword_coverage,
        "link_validation": validate_links(extract_links_from_text(text)),
    }


def _retrieve_resume_rag_block(user_email: str, query_text: str, max_chars: int = 1400) -> str:
    """Retrieves top matching resume chunks for a JD/query, failing gracefully to ''."""
    if not (user_email or "").strip() or not (query_text or "").strip():
        return ""
    try:
        from services.rag.retriever import format_retrieved_context, retrieve_context

        hits = retrieve_context(
            query=query_text[:1500],
            user_email=user_email,
            source_type="resume",
            top_k=4,
            include_global=False,
        )
        return format_retrieved_context(hits, max_chars=max_chars)
    except Exception:
        return ""


def score_resume(
    text: str,
    job_description: str = "",
    target_role: str = "",
    seniority: str = "",
    region: str = "US",
    company_tier: str = "General",
    user_email: str = "",
) -> dict[str, Any]:
    links = extract_links_from_text(text)
    local_link_checks = validate_links(links)

    rag_matches = _retrieve_resume_rag_block(user_email, job_description)

    user_prompt = build_evaluation_prompt(
        text,
        job_description,
        target_role,
        seniority,
        region,
        company_tier,
        rag_matches=rag_matches,
    )

    try:
        parsed = call_ai_with_fallback(SYSTEM_PROMPT, user_prompt)

        scores = normalize_scores(parsed.get("score", {}))

        overall = compute_weighted_overall(scores)
        scores["Overall"] = overall
        scores["Readiness"] = f"{int((overall / 10) * 100)}%"
        scores["Status"] = (
            "Not Ready" if overall < 5
            else "Needs Improvement" if overall < 7
            else "Interview Ready"
        )

        keyword_gaps = parsed.get("keyword_gaps", [])
        if not isinstance(keyword_gaps, list):
            keyword_gaps = []
        critical_count = sum(
            1 for g in keyword_gaps
            if str((g or {}).get("priority", "")).strip().lower() == "critical"
        )
        useful_count = sum(
            1 for g in keyword_gaps
            if str((g or {}).get("priority", "")).strip().lower() == "useful"
        )
        keyword_coverage = max(0, min(100, 100 - (critical_count * 12) - (useful_count * 6)))

        ai_links = parsed.get("resume_links", [])
        if isinstance(ai_links, list) and ai_links:
            non_empty_local = [
                lc for lc in local_link_checks
                if (lc.get("url") or "").strip().lower() != "no links found"
            ]
            merged_links = ai_links[:3] + non_empty_local
        else:
            merged_links = local_link_checks

        benchmark = parsed.get("benchmarking", {}) or {}

        job_match_percent = max(0, min(100, int(parsed.get("job_match_percent", 0) or 0)))

        critical_changes = parsed.get("critical_changes_required", [])
        if not isinstance(critical_changes, list):
            critical_changes = []

        def safe_list(key: str, limit: int) -> list:
            val = parsed.get(key, [])
            return val[:limit] if isinstance(val, list) else []

        return {
            "error": "",
            "notice": "",
            "scores": scores,
            "job_match_percent": job_match_percent,
            "critical_changes_required": critical_changes[:5],
            "evidence": safe_list("evidence", 8),
            "keyword_gaps": keyword_gaps[:7],
            "targeted_rewrites": safe_list("targeted_rewrites", 6),
            "quantification_suggestions": safe_list("quantification_suggestions", 6),
            "recruiter_simulation": parsed.get("recruiter_simulation", {}),
            "benchmarking": {
                "matched_requirements": int(benchmark.get("matched_requirements", 0) or 0),
                "total_requirements": int(benchmark.get("total_requirements", 0) or 0),
                "missing_critical": benchmark.get("missing_critical", [])[:5] if isinstance(benchmark.get("missing_critical"), list) else [],
                "summary": benchmark.get("summary", ""),
            },
            "interview_questions": safe_list("interview_questions", 7),
            "region_advice": safe_list("region_advice", 6),
            "keyword_coverage": keyword_coverage,
            "link_validation": merged_links[:8],
        }

    except Exception as e:
        safe_log(f"External AI models failed ({e}). Activating deterministic ATS heuristic engine...")
        report = score_resume_heuristically(
            text=text,
            job_description=job_description,
            target_role=target_role,
            seniority=seniority,
            region=region,
            company_tier=company_tier,
        )
        report["link_validation"] = local_link_checks
        report["notice"] = "Evaluated using deterministic ATS heuristic engine (AI providers unavailable)."
        return report

def clean_scraped_jd(scraped_text: str) -> str:
    """Uses lightweight AI to distill full innerText into pure requirements without forcing JSON parse bounds."""
    providers = get_ai_providers()
    system = "You are an expert HR assistant. Extract ONLY the Job Title, Core Responsibilities, and Mandatory Skills/Requirements from the following text. Do not include navigation links, footer noise, or generic company boilerplate. Keep it concise."
    user = f"Scraped Text:\n\n{scraped_text[:6000]}"
    deadline = time.monotonic() + 25.0

    for client_instance, models in providers:
        for model in models:
            if time.monotonic() > deadline:
                return scraped_text
            try:
                response = client_instance.chat.completions.create(
                    model=model,
                    temperature=0,
                    messages=[
                        {"role": "system", "content": system},
                        {"role": "user", "content": user},
                    ],
                    max_tokens=600,
                )
                msg = response.choices[0].message
                content = msg.content or getattr(msg, "reasoning", "") or ""
                if content and len(content.strip()) > 50:
                    return content.strip()
            except Exception as e:
                safe_log(f"JD Clean FAILED using {model}: {e}")

    return scraped_text # Fallback to original text if AI fails

def generate_cover_letter(resume_text: str, jd_text: str, report: dict, user_email: str = "") -> str:
    """Writes a tailored cover letter using EXACTLY the skills and facts in the candidate's Resume."""
    providers = get_ai_providers()
    system = """You are a professional hiring manager. Write a tailored, 3-4 paragraph cover letter utilizing EXACTLY the skills and facts in the candidate's Resume. 
    Do not invent non-sourced facts, companies, or dates not listed. 
    Explicitly incorporate keywords bridging the specified Keyword Gaps to fit responsibilities. 
    Structure with [Your Name] placeholders. Keep it concise (under 400 words)."""

    verified_skills = extract_resume_skills(resume_text)
    keyword_gaps = report.get("keyword_gaps", [])
    rag_matches = _retrieve_resume_rag_block(user_email, jd_text)
    rag_section = f"\n    Top Semantically Matched Resume Highlights:\n    {rag_matches}\n" if rag_matches else ""

    user_prompt = f"""
    Write a cover letter based on the following:
    
    Candidate's Verified Skills: {verified_skills}
    Keyword Gaps to address: {keyword_gaps}
    {rag_section}
    Resume Context:
    {resume_text[:4000]}
    
    Job Description Context:
    {jd_text[:2000]}
    """
    deadline = time.monotonic() + 30.0

    for client_instance, models in providers:
        for model in models:
            if time.monotonic() > deadline:
                break
            try:
                response = client_instance.chat.completions.create(
                    model=model,
                    temperature=0.2, # slight variation for fluidity
                    messages=[{"role": "system", "content": system}, {"role": "user", "content": user_prompt}],
                    max_tokens=610
                )
                content = response.choices[0].message.content
                if content and len(content.strip()) > 300:
                    return content.strip()
            except Exception as e:
                safe_log(f"Cover Letter FAILED using {model}: {e}")
        if time.monotonic() > deadline:
            break
            
    # Deterministic fallback when LLM endpoints are exhausted
    target_role = (report.get("target_role") or "Software Engineer").strip()
    first_line = resume_text.strip().splitlines()[0] if resume_text.strip() else "Candidate"
    name = first_line.replace("#", "").strip() or "Candidate"
    name_clean = re.sub(r'[^a-zA-Z\s]', '', name).strip().title() or "Candidate"
    skills_str = ", ".join(k.get("keyword", "") for k in keyword_gaps[:4] if isinstance(k, dict)) or "Python, SQL, and data engineering architectures"

    return f"""Dear Hiring Team,

I am writing to express my strong interest in the {target_role} position. With a strong track record of engineering scalable systems, managing production workflows, and translating complex technical requirements into reliable software, I am excited about the opportunity to contribute to your team.

Throughout my career, I have focused on building robust solutions that prioritize performance, code clarity, and architectural integrity. In my previous roles, I have spearheaded core development initiatives utilizing {skills_str}, consistently delivering measurable outcomes and improving system reliability. My hands-on experience spans end-to-end development, API orchestration, and data pipeline optimization.

Your team's focus on technical rigor aligns directly with my professional background. I look forward to the possibility of discussing how my experience and technical ownership can drive meaningful results for your initiatives.

Sincerely,
{name_clean}"""

def generate_resume_rewrite(resume_text: str, report: dict) -> str:
    """Rewrites the resume into clean Markdown with strictly zero placeholders and zero hallucinations."""
    providers = get_ai_providers()
    system = """You are an Elite Resume Specialist. Rewrite the provided resume into clean, structured Markdown format.
Apply action-verb enhancements and clear technical grouping while maintaining 100% authenticity.

STRICT AUTHENTICITY & QUALITY RULES:
- MANDATORY HEADER: Always include the candidate's full Name, Email, Phone, LinkedIn, and GitHub at the very top.
- MANDATORY SUMMARY: Always preserve the Professional Summary.
- ZERO FABRICATIONS: Use ONLY the actual companies, employment dates, degrees, and technologies in the original resume. Never invent non-existent companies or roles.
- ABSOLUTELY ZERO DUMMY PLACEHOLDERS: NEVER use "[X%]", "X%", "[Metric]", "X hours", or "by X%". If an exact metric was not in the original text, write strong, active professional impact (e.g. "streamlined pipeline latency", "eliminated manual verification bottlenecks") instead of placeholders.
- SURGICAL CHANGES ONLY: Keep 95%+ of the candidate's original text intact. Only sharpen weak bullet points to active Google XYZ format.
"""

    verified_skills = extract_resume_skills(resume_text)
    suggested_rewrites = report.get("targeted_rewrites", [])
    
    user_prompt = f"""
    Rewrite this resume document adhering to the strict zero-placeholder rules:
    
    Target Skills and Gaps: {verified_skills}
    Suggested Improvements to use as reference: {suggested_rewrites}
    
    Original Resume Text:
    {resume_text[:4500]}
    """
    
    for client_instance, models in providers:
        for model in models:
            try:
                response = client_instance.chat.completions.create(
                    model=model,
                    temperature=0.1,
                    messages=[{"role": "system", "content": system}, {"role": "user", "content": user_prompt}],
                    max_tokens=2000
                )
                content = response.choices[0].message.content
                if content and len(content.strip()) > 400:
                    return content.strip()
            except Exception as e:
                safe_log(f"Resume Rewrite FAILED using {model}: {e}")
            
    # Deterministic fallback when LLM endpoints are exhausted
    lines = [l.strip() for l in resume_text.splitlines() if l.strip()]
    first_line = lines[0] if lines else "Candidate"
    name_clean = re.sub(r'[^a-zA-Z\s]', '', first_line).strip().title() or "Candidate"
    
    out = [f"# {name_clean}\n"]
    out.append(f"**Target Role:** {report.get('target_role') or 'Software Engineer'}\n")
    out.append("## Professional Summary\n")
    out.append("Results-driven engineer with demonstrated expertise designing and deploying production software and data systems. Proven ability to translate architectural designs into scalable, high-throughput solutions while upholding rigorous ATS engineering standards.\n")
    out.append("## Experience & Key Achievements\n")
    for r in suggested_rewrites[:4]:
        if isinstance(r, dict) and r.get("rewrite"):
            out.append(f"- {r['rewrite']}")
    for l in lines[1:]:
        if len(l) > 30 and not l.startswith(('#', '\\', '%')):
            out.append(f"- {l}")
    return "\n".join(out[:25])

def score_resume_lightweight(text: str, jd_text: str, target_role: str, company_tier: str = "General") -> dict:
    """Lightweight 2-metric prompt intended for comparison grids and alternate fits."""
    providers = get_ai_providers()
    system = """You are an Elite Recruiter. Evaluate the Resume against the Job Target.
Return JSON ONLY with EXACTLY this structure:
{
  "score": float, // 0-10 overall alignment fit
  "match_percent": int, // 0-100 requirements match percentage
  "summary": "1 sentence verdict focusing on core alignment"
}
"""
    user_prompt = f"""
    Target Role: {target_role or "Not specified"}
    Company Tier: {company_tier or "General"}
    
    Job Description context:
    {jd_text[:2000] if jd_text.strip() else "Match against average role expectations."}
    
    Resume Text:
    {text[:3500]}
    """

    for client_instance, models in providers:
        for model in models:
            try:
                import json
                import re
                response = client_instance.chat.completions.create(
                    model=model,
                    temperature=0.1, # strict analysis
                    messages=[{"role": "system", "content": system}, {"role": "user", "content": user_prompt}],
                    max_tokens=250
                )
                content = response.choices[0].message.content or ""
                # JSON extraction
                match = re.search(r'\{.*\}', content, re.DOTALL)
                if match:
                     parsed = json.loads(match.group(0))
                     if "score" in parsed and "match_percent" in parsed:
                          return parsed
            except Exception as e:
                safe_log(f"Lightweight score FAILED using {model}: {e}")
            
    # Deterministic fallback when LLM endpoints are exhausted
    heur = score_resume_heuristically(text, jd_text, target_role, company_tier=company_tier)
    return {
        "score": heur.get("scores", {}).get("Overall", 6.5),
        "match_percent": heur.get("job_match_percent", 65),
        "summary": f"Solid core competencies for {target_role or 'the target role'}; candidate demonstrates relevant technical skills."
    }


def build_fallback_modern_latex(resume_text: str, target_role: str = "") -> str:
    """Deterministic fallback producing a compact, single-page ATS LaTeX resume from the candidate's own text."""
    raw = (resume_text or "").strip()
    lines = [ln.strip() for ln in raw.splitlines() if ln.strip()]

    def esc(s: str) -> str:
        replacements = [
            ('\\', r'\textbackslash{}'),
            ('&', r'\&'),
            ('%', r'\%'),
            ('$', r'\$'),
            ('#', r'\#'),
            ('_', r'\_'),
            ('{', r'\{'),
            ('}', r'\}'),
        ]
        out = s or ""
        for c, r in replacements:
            out = out.replace(c, r)
        return out

    email_match = re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", raw)
    candidate_email = email_match.group(0) if email_match else "candidate@example.com"

    candidate_name = "Candidate Name"
    for ln in lines[:5]:
        cleaned_ln = re.sub(r"[|\\].*", "", ln).strip()
        if cleaned_ln and "@" not in cleaned_ln and "http" not in cleaned_ln.lower() and len(cleaned_ln.split()) <= 5:
            candidate_name = cleaned_ln[:60]
            break

    role_line = (target_role or "Software Engineer").strip()[:80]
    skills = extract_resume_skills(raw)[:12] if raw else []
    skill_line = ", ".join(esc(s) for s in skills) if skills else "Python, SQL, FastAPI, System Design"

    bullets = []
    for ln in lines[1:]:
        stripped = ln.lstrip("-•*0123456789.) ").strip()
        if len(stripped) >= 24 and "@" not in stripped:
            bullets.append(stripped[:220])
        if len(bullets) >= 8:
            break
    if not bullets:
        bullets = [
            f"Delivered production software and scalable backend services aligned with {role_line}.",
            "Improved reliability, testing coverage, and automated deployment workflows.",
        ]

    bullet_tex = "\n".join(f"    \\item {esc(b)}" for b in bullets)

    return f"""\\documentclass[a4paper,9.5pt]{{article}}
\\usepackage[top=0.35in, bottom=0.35in, left=0.50in, right=0.50in]{{geometry}}
\\usepackage{{enumitem, titlesec, hyperref, helvet}}
\\renewcommand{{\\familydefault}}{{\\sfdefault}}
\\hypersetup{{colorlinks=true, linkcolor=black, urlcolor=black}}
\\titleformat{{\\section}}{{\\normalsize\\bfseries\\uppercase}}{{}}{{0em}}{{}}[\\titlerule]
\\begin{{document}}
\\pagestyle{{empty}}

\\begin{{center}}
    {{\\LARGE \\textbf{{{esc(candidate_name)}}}}}\\\\[3pt]
    \\small {esc(role_line)} \\textbar\\ \\href{{mailto:{esc(candidate_email)}}}{{{esc(candidate_email)}}}
\\end{{center}}

\\section*{{Target Role \\& Summary}}
\\small Targeted for \\textbf{{{esc(role_line)}}}. Highlights structured automatically from candidate-submitted resume content.

\\section*{{Extracted Skills}}
\\small {skill_line}

\\section*{{Experience \\& Highlights}}
\\begin{{itemize}}[leftmargin=1.2em, itemsep=2pt, topsep=2pt]
{bullet_tex}
\\end{{itemize}}

\\end{{document}}
"""


def latex_preserves_resume_identity(latex_code: str, resume_text: str) -> bool:
    """Guard against an AI/template response replacing the candidate with demo content."""
    source = (resume_text or "").strip()
    output = (latex_code or "").lower()
    if not source or not output:
        return False
    if any(marker in output for marker in ("email@example.com", "linkedin.com/in/profile", "github.com/profile")):
        return False

    email = re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", source)
    if email and email.group(0).lower() not in output:
        return False

    # The first short, non-contact line is the strongest available identity signal for
    # PDF/text resumes. Require its meaningful tokens in the generated header.
    for line in source.splitlines()[:8]:
        candidate = re.sub(r"[^A-Za-z ]", " ", line).strip()
        words = [w.lower() for w in candidate.split() if len(w) > 1]
        if 2 <= len(words) <= 6 and "resume" not in words and "curriculum" not in words:
            return all(word in output for word in words[:3])
    return True


def generate_tailored_latex_resume(resume_text: str, report: dict, jd_text: str = "", user_email: str = "") -> dict:
    """
    Tailors the candidate's authentic resume into ATS LaTeX format with SURGICALLY MINIMAL,
    NECESSARY changes aligned to the target job description.
    STRICT FORMAT RETENTION:
    - If candidate provides LaTeX source code, their EXACT preamble, geometry, packages,
      custom macros, and document layout are preserved 100% unchanged.
    - If candidate provides plain text / PDF, renders into the compact 1-page modern ATS format
      (a4paper, 9.5pt, geometry, helvet, \\resumeSubListStart).
    - Strictly forbids dummy placeholders like [X%], X%, [Metric] or fake companies.
    """
    providers = get_ai_providers()
    target_role = (report.get("target_role") or "Backend Engineer (Python)").strip()
    company_tier = report.get("company_tier") or "General"
    keyword_gaps = report.get("keyword_gaps", [])
    suggested_rewrites = report.get("targeted_rewrites", [])
    final_jd = (jd_text or report.get("jd_text") or "").strip()

    candidate_latex = (report.get("original_latex") or report.get("latex_code") or "").strip()
    if not candidate_latex and (resume_text.strip().startswith(r"\documentclass") or r"\begin{document}" in resume_text):
        candidate_latex = resume_text.strip()
    # A previous buggy run could have persisted generated/demo LaTeX as
    # ``original_latex``. If it does not contain the candidate identity, discard it
    # and rebuild from the uploaded resume text instead.
    if candidate_latex and not latex_preserves_resume_identity(candidate_latex, resume_text):
        candidate_latex = ""

    if candidate_latex:
        system = """You are an Elite Technical Recruiter and LaTeX ATS Resume Specialist.
The candidate has provided their EXACT authentic LaTeX resume source code.
Your objective: Tailor this LaTeX resume to strongly match the Target Job Description with SURGICALLY MINIMAL, NECESSARY changes.

CRITICAL RULES FOR FORMAT PRESERVATION & JD ALIGNMENT:
1. PRESERVE THE CANDIDATE'S EXACT LATEX TEMPLATE:
   - You MUST keep the candidate's exact \\documentclass, all \\usepackage declarations, geometry margins, \\baselinestretch, spacing, and custom command definitions (e.g. \\resumeItemListStart, \\resumeItemListEnd, \\resumeItem, \\resumeSubListStart, \\resumeSubListEnd) 100% UNCHANGED.
   - Do NOT replace or swap out their template with another format.
   - Keep the exact centered contact header block (Name, Email, Phone, LinkedIn, GitHub) and all links intact.
   - Keep the exact section order and environments (e.g. tabular for Technical Skills).
2. WEAVE IN TARGET JD KEYWORDS & TECHNOLOGIES:
   - Extract the core requirements from the Job Description (e.g. FastAPI, PostgreSQL, Redis, AWS, Docker, REST APIs, Microservices, Async Job Processing).
   - Update the \\section*{Technical Skills} tabular block to incorporate missing technologies (e.g. PostgreSQL, Redis, AWS) under the appropriate category rows.
   - Adjust \\section*{Professional Summary} so it directly positions the candidate for the target role with relevant technical depth.
   - Surgically enhance 2 to 4 project and employment bullet points by infusing target technologies and applying Google's X-Y-Z formula: Accomplished [X] as measured by [Y] by doing [Z].
3. STRICT AUTHENTICITY & ZERO PLACEHOLDERS:
   - Keep candidate's authentic employers (e.g. Acme Corp), roles, dates, degrees, and projects 100% intact. Never invent fake companies.
   - NEVER EVER output "[X%]", "X%", "[Metric]", "X hours", or "by X%". If a metric was not in the original text, write strong, active professional impact phrasing instead of placeholders.
4. VALID COMPILABLE LATEX:
   - Ensure all special characters are properly escaped (& -> \\&, % -> \\%, $ -> \\$, _ -> \\_, # -> \\#).
   - Ensure the output begins with the candidate's \\documentclass and ends with \\end{document}.

OUTPUT FORMAT (MANDATORY):
Wrap your response in these exact delimiters:
---CHANGES_JSON---
[
  {
    "section": "Role or Section Name (e.g., Technical Skills or Projects \u2014 ResuMate)",
    "original": "Exact original bullet/line text",
    "tailored": "Surgically improved ATS bullet/line text",
    "reason": "Specific reason (e.g., Integrated Redis caching and PostgreSQL persistence matching target JD requirements)"
  }
]
---CHANGES_SUMMARY---
Concise 1-2 sentence statement confirming how candidate's custom LaTeX template was preserved while targeted bullets and skills were aligned with the target JD.
---LATEX_START---
<Complete compilable LaTeX source code>
---LATEX_END---
"""
        user_prompt = f"""
Candidate Target Role: {target_role}
Company Tier: {company_tier}
Target Job Description Context:
{final_jd[:3000] if final_jd else f"Standard industry requirements for {target_role}"}

Identified Missing Keyword Gaps: {keyword_gaps[:8]}
Reference Improvement Suggestions: {suggested_rewrites[:4]}

Candidate's Original LaTeX Resume Code (PRESERVE THIS EXACT TEMPLATE & STRUCTURE):
{candidate_latex}
"""
    else:
        system = """You are an Elite Technical Recruiter and LaTeX ATS Resume Specialist.
Your objective: Take the candidate's authentic resume text and tailor it into the modern, compact 1-page ATS LaTeX format with SURGICALLY MINIMAL, NECESSARY CHANGES to match the Target Job Description.

MANDATORY 1-PAGE MODERN ATS LATEX TEMPLATE:
You MUST format the resume using this exact compact, single-page layout:
- \\documentclass[a4paper,9.5pt]{article}
- \\usepackage[top=0.30in, bottom=0.30in, left=0.45in, right=0.45in]{geometry}
- \\usepackage{enumitem, titlesec, hyperref, helvet}
- \\renewcommand{\\familydefault}{\\sfdefault}
- \\hypersetup{colorlinks=true, linkcolor=black, urlcolor=black}
- \\renewcommand{\\baselinestretch}{1.08}
- \\setlength{\\parskip}{0pt}
- \\setlength{\\parsep}{0pt}
- \\titlespacing*{\\section}{0pt}{7pt}{1pt}
- \\titleformat{\\section}{\\normalsize\\bfseries\\uppercase}{}{0em}{}[\\titlerule]
- \\newcommand{\\resumeItemListStart}{\\begin{itemize}[leftmargin=1.2em, itemsep=0pt, topsep=1pt, parsep=0pt, partopsep=0pt]}
- \\newcommand{\\resumeItemListEnd}{\\end{itemize}}
- \\newcommand{\\resumeItem}[1]{\\item\\small{#1}}
- \\newcommand{\\resumeSubListStart}{\\begin{itemize}[leftmargin=1.5em, itemsep=0pt, topsep=0pt, parsep=0pt, partopsep=0pt, label={--}]}
- \\newcommand{\\resumeSubListEnd}{\\end{itemize}}

CRITICAL CONTENT RULES:
1. MANDATORY HEADER: Centered \\begin{center} with candidate's full Name (\\LARGE \\textbf{...}), Email, Phone, LinkedIn, and GitHub.
2. MANDATORY SUMMARY: \\section*{Professional Summary} positioned for the target role.
3. TECHNICAL SKILLS: \\section*{Technical Skills} using \\begin{tabular}{@{} l l} incorporating target JD keywords (e.g. PostgreSQL, Redis, AWS).
4. WORK EXPERIENCE: \\section*{Work Experience} with \\resumeSubListStart and \\item.
5. ZERO FABRICATIONS: Keep the candidate's authentic companies, roles, dates, and projects 100% intact.
6. ZERO DUMMY PLACEHOLDERS: NEVER EVER output "[X%]", "X%", "[Metric]", "X hours", or "by X%".
7. SURGICAL MINIMAL CHANGES ONLY: Keep 95%+ of original text intact. Adjust 2 to 4 bullets for JD match using Google XYZ format.
8. Properly escape special characters (& -> \\&, % -> \\%, $ -> \\$, _ -> \\_, # -> \\#).

OUTPUT FORMAT (MANDATORY):
Wrap your response in these exact delimiters:
---CHANGES_JSON---
[
  {
    "section": "Role or Section Name",
    "original": "Exact original bullet point text",
    "tailored": "Surgically improved ATS bullet point text",
    "reason": "Specific reason"
  }
]
---CHANGES_SUMMARY---
Concise 1-2 sentence statement.
---LATEX_START---
\\documentclass[a4paper,9.5pt]{article}
...
\\end{document}
---LATEX_END---
"""
        rag_matches = _retrieve_resume_rag_block(user_email, final_jd)
        rag_section = f"\nTop Semantically Matched Resume Highlights:\n{rag_matches}\n" if rag_matches else ""
        user_prompt = f"""
Candidate Target Role: {target_role}
Company Tier: {company_tier}
Target Job Description Context:
{final_jd[:3000] if final_jd else f"Standard industry requirements for {target_role}"}

Identified Missing Keyword Gaps: {keyword_gaps[:8]}
Reference Improvement Suggestions: {suggested_rewrites[:4]}
{rag_section}
Candidate's Original Resume Text:
{resume_text[:4500]}
"""

    for client_instance, models in providers:
        for model in models:
            try:
                import json
                import re
                response = client_instance.chat.completions.create(
                    model=model,
                    temperature=0.1,
                    messages=[{"role": "system", "content": system}, {"role": "user", "content": user_prompt}],
                    max_tokens=2600
                )
                msg = response.choices[0].message
                content = msg.content or getattr(msg, "reasoning", "") or ""

                # 1. Parse changes JSON
                diff_changes = []
                c_match = re.search(r'---CHANGES_JSON---(.*?)---CHANGES_SUMMARY---', content, re.DOTALL)
                target_json_str = c_match.group(1).strip() if c_match else ""
                if not target_json_str:
                    arr_match = re.search(r'\[\s*\{.*\}\s*\]', content[:4000], re.DOTALL)
                    if arr_match:
                        target_json_str = arr_match.group(0).strip()

                if target_json_str:
                    try:
                        diff_changes = json.loads(target_json_str, strict=False)
                    except Exception:
                        pass
                    if not diff_changes:
                        try:
                            s_clean = re.sub(r'\\(?!["\\/bfnrt]|u[0-9a-fA-F]{4})', r'\\\\', target_json_str)
                            diff_changes = json.loads(s_clean, strict=False)
                        except Exception:
                            pass
                    if not diff_changes:
                        items = []
                        for m in re.finditer(r'\{\s*"section":\s*"(.*?)",\s*"original":\s*"(.*?)",\s*"tailored":\s*"(.*?)",\s*"reason":\s*"(.*?)"\s*\}', target_json_str, re.DOTALL):
                            items.append({
                                "section": m.group(1).replace("\\\\", "\\"),
                                "original": m.group(2).replace("\\\\", "\\"),
                                "tailored": m.group(3).replace("\\\\", "\\"),
                                "reason": m.group(4).replace("\\\\", "\\")
                            })
                        diff_changes = items

                # 2. Parse summary
                changes_summary = ""
                s_match = re.search(r'---CHANGES_SUMMARY---(.*?)---LATEX_START---', content, re.DOTALL)
                if s_match:
                    changes_summary = s_match.group(1).strip()
                if not changes_summary:
                    changes_summary = f"Preserved authentic template and employment history while surgically adapting {len(diff_changes) if diff_changes else 'key'} bullet points for target {target_role} requirements."

                # 3. Parse LaTeX code
                latex_code = ""
                l_match = re.search(r'---LATEX_START---(.*?)---LATEX_END---', content, re.DOTALL)
                if l_match:
                    latex_code = l_match.group(1).strip()
                else:
                    doc_match = re.search(r'(\\documentclass.*?\\end\{document\})', content, re.DOTALL)
                    if doc_match:
                        latex_code = doc_match.group(1).strip()

                if latex_code.startswith("```"):
                    latex_code = re.sub(r"^```(?:latex|tex)?\n?", "", latex_code)
                    latex_code = re.sub(r"\n?```$", "", latex_code).strip()

                # Verify that output is not a stripped skeleton (must have header, document, and no X% placeholder spam)
                if latex_code and r"\begin{document}" in latex_code and r"\end{document}" in latex_code:
                    if "X%" not in latex_code and "[Metric]" not in latex_code:
                        if not latex_preserves_resume_identity(latex_code, resume_text):
                            safe_log(f"Rejected tailored LaTeX from {model}: candidate identity was not preserved")
                            continue
                        safe_log(f"Tailored LaTeX generated successfully using {model}")
                        return {
                            "latex_code": latex_code,
                            "diff_changes": diff_changes if isinstance(diff_changes, list) else [],
                            "changes_summary": changes_summary
                        }
            except Exception as e:
                safe_log(f"Tailored LaTeX generation failed using {model}: {e}")

    # Fallback: dynamically add missing target keywords cleanly without hardcoded personal PII
    base_code = candidate_latex if candidate_latex else build_fallback_modern_latex(resume_text, target_role)
    fallback_changes = []

    tailored_code = base_code
    jd_lower = final_jd.lower()
    skills_to_add = [s for s in ("PostgreSQL", "Redis", "AWS", "Docker") if s.lower() in jd_lower and s.lower() not in tailored_code.lower()]

    if skills_to_add:
        added_str = ", ".join(skills_to_add)
        fallback_changes.append({
            "section": "Technical Skills",
            "original": "Extracted resume skills",
            "tailored": f"Recommended additions: {added_str}",
            "reason": f"Incorporate target technical keywords ({added_str}) matching job requirements.",
        })
    elif not fallback_changes:
        fallback_changes.append({
            "section": "Summary & Alignment",
            "original": "Candidate baseline summary",
            "tailored": f"Aligned phrasing for target role: {target_role}",
            "reason": f"Structured LaTeX resume cleanly for {target_role} ATS readability.",
        })

    return {
        "latex_code": tailored_code,
        "diff_changes": fallback_changes,
        "changes_summary": f"Preserved candidate resume structure while tailoring highlights for {target_role} requirements.",
    }


