"""Small, safe command assistant for iterative resume editing."""
from __future__ import annotations

import re
from typing import Optional


def _local_command(source: str, command: str) -> Optional[tuple[str, str]]:
    text = command.casefold()
    updated = source
    if any(token in text for token in ("one page", "1 page", "fit on one")):
        geometry = r"\usepackage[margin=0.55in]{geometry}"
        if re.search(r"\\usepackage(?:\[[^]]*\])?\{geometry\}", updated):
            updated = re.sub(r"\\usepackage(?:\[[^]]*\])?\{geometry\}", geometry, updated, count=1)
        elif r"\begin{document}" in updated:
            document_class = re.search(r"\\documentclass(?:\[[^]]*\])?\{[^{}]+\}", updated)
            if document_class:
                updated = updated[:document_class.end()] + "\n" + geometry + updated[document_class.end():]
        if r"\setlength{\parskip}" not in updated:
            updated = updated.replace(r"\begin{document}", "\\setlength{\\parskip}{0pt}\n\\begin{document}", 1)
        return updated, "Tightened the page geometry and paragraph spacing to target a one-page layout."
    if any(token in text for token in ("format", "formatting", "clean up", "organize", "organise")):
        updated = re.sub(r"\n{3,}", "\n\n", updated).strip() + "\n"
        return updated, "Cleaned spacing and normalized the LaTeX source without changing resume facts."
    if "spacing" in text or "compact" in text:
        if r"\setlist" not in updated and r"\usepackage{enumitem}" in updated and r"\begin{document}" in updated:
            updated = updated.replace(r"\begin{document}", "\\setlist{nosep}\n\\begin{document}", 1)
        return updated, "Reduced list spacing to make the document more compact."
    return None


def apply_resume_command(source: str, command: str) -> tuple[str, str]:
    """Apply a formatting command with AI assistance, falling back locally."""
    local = _local_command(source, command)
    if local:
        return local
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
