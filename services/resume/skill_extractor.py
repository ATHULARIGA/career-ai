from __future__ import annotations

import json
import os
import re

_MOCK_KEYS = {"", "dummy", "ci-mock-key", "test", "none", "null"}


def _clean_key(val: str | None) -> str:
    v = (val or "").strip()
    return "" if v.lower() in _MOCK_KEYS else v


def extract_skills(text):
    raw_text = str(text or "")
    if not raw_text.strip():
        return []

    prompt = f"""Extract technical skills from this resume.

Return ONLY valid JSON in this format:

{{
  "skills": ["Python", "SQL", "Machine Learning"]
}}

Resume:
{raw_text[:6000]}
"""

    api_key = _clean_key(os.getenv("OPENAI_API_KEY"))
    if api_key:
        try:
            from openai import OpenAI

            client = OpenAI(
                base_url="https://openrouter.ai/api/v1",
                api_key=api_key,
                timeout=15.0,
            )
            response = client.chat.completions.create(
                model="openai/gpt-4o-mini",
                temperature=0,
                timeout=15.0,
                messages=[{"role": "user", "content": prompt}],
            )
            raw = (response.choices[0].message.content or "") if response.choices else ""
            cleaned = re.sub(r"```(?:json)?|```", "", raw).strip()
            if "{" in cleaned and "}" in cleaned:
                cleaned = cleaned[cleaned.find("{"):cleaned.rfind("}") + 1]
            data = json.loads(cleaned)
            skills = data.get("skills", [])
            if isinstance(skills, list) and skills:
                return [str(s).strip() for s in skills if str(s).strip()]
        except Exception:
            pass

    from services.resume.scoring import extract_resume_skills

    return extract_resume_skills(raw_text)