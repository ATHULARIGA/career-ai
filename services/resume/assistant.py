"""Small, safe command assistant for iterative resume editing."""
from __future__ import annotations

import re
from typing import Optional


def _local_command(source: str, command: str) -> Optional[tuple[str, str]]:
    text = command.casefold()
    fit = re.search(r"\b(?:one|1)[ -]page\b", text)
    compact = re.search(r"\b(?:spacing|compact|tighten)\b", text)
    tidy = re.search(r"\b(?:format|formatting|clean up|organi[sz]e)\b", text)
    if not (fit or compact or tidy):
        return None

    # Apply layout settings after the template's own margin adjustments.
    # Keep these overrides separate from the candidate's content and macros.
    preamble, start, body = source.partition(r"\begin{document}")
    if not start or r"\end{document}" not in body:
        raise ValueError("Complete the LaTeX document before changing its layout.")
    settings = []
    if fit:
        if not re.search(r"\\usepackage(?:\[[^]]*\])?\{geometry\}", preamble):
            settings.append(r"\usepackage{geometry}")
        settings.append(r"\geometry{margin=0.55in}")
    if fit or compact:
        settings.append(r"\setlength{\parskip}{0pt}")
        if re.search(r"\\usepackage(?:\[[^]]*\])?\{enumitem\}", preamble):
            settings.append(r"\setlist{nosep}")
        else:
            settings.append(r"\linespread{0.96}")
        summary = ("Tightened margins and spacing to target one page. Check the page count in the preview."
                   if fit else "Tightened spacing without changing the wording.")
    else:
        settings.extend([r"\setlength{\parindent}{0pt}", r"\raggedbottom"])
        if r"\usepackage{enumitem}" in preamble and r"\setlist" not in preamble:
            settings.append(r"\setlist[itemize]{itemsep=2pt,topsep=3pt}")
        summary = "Aligned paragraphs and standardized spacing without changing the wording."

    for setting in settings:
        if setting not in preamble:
            preamble = preamble.rstrip() + "\n" + setting + "\n"
    return preamble + start + body, summary


def apply_resume_command(source: str, command: str, *, allow_ai: bool = True) -> tuple[str, str]:
    """Keep sample sessions local, including when the command is unsupported."""
    local = _local_command(source, command)
    if local:
        return local
    if not allow_ai:
        raise ValueError("The sample supports summaries, formatting and spacing. Open your own resume for custom rewrites.")
    from services.ai.provider import get_ai_providers, invoke_json_llm

    prompt = f"""You are editing a candidate's existing LaTeX resume.
User command: {command}

Return JSON only with keys latex_code and summary. Preserve every factual claim, name,
company, date, metric, contact detail, package, macro, and document structure unless
the command explicitly asks for that change. Make only the requested formatting or
wording change. Return complete compilable LaTeX from \\documentclass through
\\end{{document}}. Never add invented facts or placeholders.

Current source:
{source}"""
    result = invoke_json_llm(get_ai_providers(timeout=18), prompt, max_tokens=7000, temperature=0.1, budget_sec=22)
    candidate = (result or {}).get("latex_code") if isinstance(result, dict) else None
    summary = (result or {}).get("summary") if isinstance(result, dict) else None
    if isinstance(candidate, str) and r"\begin{document}" in candidate and r"\end{document}" in candidate:
        return candidate.strip(), str(summary or "Applied your requested resume change.")[:300]
    raise RuntimeError("The assistant could not safely apply that command. Try a more specific formatting request.")
