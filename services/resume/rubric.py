"""Versioned, provider-independent scoring over document evidence."""

from __future__ import annotations

import re
from functools import lru_cache

from .knowledge import ACTION_WORDS
from .matching import denied, extract_resume_skills, match_requirements, tool_list
from .resume_parser import extract_text_from_latex

RUBRIC_VERSION = "2.1"
SCORE_WEIGHTS = {
    "Impact": 0.20,
    "Alignment": 0.20,
    "Quantification": 0.08,
    "Skills": 0.12,
    "Keywords": 0.06,
    "ATS": 0.09,
    "Projects": 0.08,
    "ActionVerbs": 0.04,
    "Clarity": 0.08,
    "Formatting": 0.05,
}
SCORING_KEYS = list(SCORE_WEIGHTS)
assert abs(sum(SCORE_WEIGHTS.values()) - 1) < 1e-9

_ACTION = re.compile(
    r"^(?:i )?(?:"
    + "|".join(sorted(ACTION_WORDS))
    + r"|built|designed|developed|engineered|created|implemented|ran|maintained|deployed|"
    r"launched|improved|increased|grew|raised|saved|boosted|cut|reduced|decreased|optimized|"
    r"tested|managed|owned|led|oversaw|mentored|trained|taught|provided|supported|published|"
    r"wrote|authored|edited|produced|administered|spearheaded|drove|coordinated|delivered|"
    r"conducted|negotiated|sold|closed|generated|secured|served|recruited|hired|onboarded|"
    r"streamlined|refactored|integrated|migrated|automated|scaled|architected|monitored|"
    r"evaluated|audited|analyzed|analysed|forecast|planned|processed|prepared|reconciled|"
    r"organized|established|resolved|partnered|collaborated|presented|facilitated|configured|"
    r"performed|standardized|used|utilized|applied|programmed|shipped|executed|directed|allocated|interviewed|screened|treated|prototyped|instructed|"
    r"debugged|investigated|diagnosed|coached|scheduled|extracted|modeled|cared for|"
    r"implementing|developing|working (?:as|on|with)|maintaining|developed|designing|building|develop|managing|"
    r"build|design|manage|lead|teach|run|deliver|maintain|support|use|write|create)\b",
    re.I,
)
_WEAK = re.compile(
    r"^(?:i )?(?:responsible for|worked (?:on|with)|helped|assisted|contributed to|"
    r"was responsible for|was involved in|was part of|participated in|duties included|handled|involved in)\b",
    re.I,
)
_OUTCOME = re.compile(
    r"\b(?:reduc\w+|sav(?:ed|ing)|increas\w+|cut(?:ting)?|improv\w+|grew|"
    r"boost\w+|enabl\w+|rais\w+|resolv\w+|prevent\w+|eliminat\w+|accelerat\w+|"
    r"decreas\w+|deliver\w+|launched|shipped|closed|won|result\w+)\b",
    re.I,
)
_NUMBER = r"\b\d[\d,]*(?:\.\d+)?\+?\s*"
_QUANT = re.compile(
    r"(?:[$₹€£]|\b(?:INR|USD|EUR)\s*)\s*\d|"
    + _NUMBER
    + r"(?:%|(?:x|percent|seconds?|minutes?|hours?|days?|ms|gb|tb|mb|rps|qps|"
    r"(?:(?:million|thousand|billion|k|m|b)\s*)?(?:people|students|patients|requests?|"
    r"visits|customers?|clients?|users?|accounts?|queries|teams?|reports?|orders?|pipelines?|"
    r"employees|campaigns?|locations?|projects?|tickets?|transactions?|applications?|sales|hires))\b)",
    re.I,
)
_HEADING = re.compile(
    r"^(?:professional |technical |work |relevant |personal |career |key |employment |core |"
    r"selected |additional |academic )?(experience|history|summary|objective|profile|skills|"
    r"projects|education|employment|certifications?|awards|languages|volunteering|achievements|"
    r"interests|qualifications|competencies|training|internships?|publications|research|tools):?$",
    re.I,
)
_BULLET = re.compile(r"^(?:[-*•●○▪‣–]|[0-9]{1,2}[.)])\s*")
_NEGATIVE = re.compile(
    r"^(?:i )?(?:no |never |without |not |unfamiliar |lack |haven't |have no |do not )", re.I
)


def _extract_resume_bullets(text):
    """Separate work examples from names, skill inventories and section titles."""
    if re.search(r"\\(?:documentclass|resumeItem|item)\b", text):
        text = extract_text_from_latex(text)
    points = []
    section = ""
    may_wrap = False
    # Some PDF exporters collapse paragraphs and bullets into a single line.
    for line in re.split(r"\n|[•●▪‣]|(?<=[.!?])\s+(?=[A-Z])", text):
        continuation, may_wrap = may_wrap, False
        raw = line.strip()
        heading = _HEADING.fullmatch(raw)
        if heading:
            section = heading[1].lower()
            continue
        body = _BULLET.sub("", raw).strip()
        if len(body.split()) < 2 or "@" in body or _NEGATIVE.match(body) or body.endswith(":"):
            continue
        if tool_list(body) or re.match(
            r"^(?:lead|support|design) (?:software |backend |product )?(?:developer|engineer|designer|manager|analyst|specialist)\b",
            body,
            re.I,
        ):
            continue
        if section in {"skills", "tools", "languages", "competencies"} and len(body.split()) < 5:
            continue
        if re.match(
            r"^(?:i )?(?:planned to|aimed to|hoped to|intended to|considered|proposed to|would like to|seeking to|could have|would have|might have|if i|hypothetical)\b",
            body,
            re.I,
        ):
            continue
        if _ACTION.match(body) or _WEAK.match(body):
            points.append(body)
        elif (
            len(body.split()) >= 5
            and not re.search(
                r"\b(?:aspiring|wish|seeking|looking for|wanted|expected|planned|should|would|unfamiliar|never|did not|could not|should have|must|responsibilities include)\b",
                body,
                re.I,
            )
            and re.search(
                r"\b(?:built|implemented|maintained|developed|deployed|automated|designed|delivered|integrated|migrated|analyzed|created|managed|tested|resolved|worked on)\b.{1,100}\b(?:using|with|via|in|on|for|through)\s+\w",
                body,
                re.I,
            )
        ):
            points.append(body)
        elif (
            body != raw
            and section not in {"skills", "tools", "languages", "competencies", "education"}
            and len(body.split()) >= 5
            and not re.search(r"^[^:]{1,32}:|,.*?,", body)
            and re.search(r"\b(?:using|through|for|by|with|across|via)\b", body, re.I)
        ):
            points.append(body)
        elif (
            continuation
            and body == raw
            and not raw.startswith(("http", "www"))
            and (
                raw[:1].islower()
                or re.search(r"\b(?:and|in|on|with|using|by|via|for|to|from|through|across)$", points[-1], re.I)
            )
        ):
            points[-1] += " " + body
        else:
            continue
        may_wrap = not points[-1].endswith((".", "!", "?")) and len(points[-1]) < 600
    return list(dict.fromkeys(points))


def _score(n):
    return round(max(0, min(10, n)), 1)


def compute_weighted_overall(scores, weights=None):
    weights = SCORE_WEIGHTS if weights is None else weights
    return _score(sum(scores.get(k, 0) * w for k, w in weights.items()) / sum(weights.values()))


def _measured(point):
    return any(not denied(point, *m.span()) for m in _QUANT.finditer(point))


def _document_scores(text, layout, points):
    sections = {m[1].lower() for line in text.splitlines() if (m := _HEADING.fullmatch(line.strip()))}
    contact = bool(re.search(r"\S+@\S+\.\w+", text))
    if not contact:
        contact = any(
            10 <= len(re.sub(r"\D", "", m[0])) <= 15
            for m in re.finditer(r"(?<!\w)\+?\d[\d ()-]{8,}\d(?!\w)", text[:700])
        )
    has_work = bool(
        sections
        & {"experience", "employment", "projects", "history", "volunteering", "internship", "internships"}
    )
    damaged = len(re.findall(r"\ufffd|\(cid:\d+\)", text))
    structure = 1.5 * min(len(sections), 3) + 1.5 * contact + 1.5 * has_work + 1.5 * bool(points)
    issues = layout.get("issues", [])
    risks = len(issues)
    ats = _score(structure - min(4, damaged) - risks * 1.3)
    formatting = _score(
        (9 if layout.get("measured") else 7)
        - 2 * risks
        - (0 if has_work else 2)
        - (0 if sections else 2)
        - (0 if points else 1)
    )
    return ats, formatting


def _profile(seniority, tier, has_target):
    weights = SCORE_WEIGHTS.copy()
    level = seniority.casefold()
    if level in {"intern", "entry-level", "junior"}:
        weights["Projects"] += 0.07
        weights["Impact"] -= 0.05
        weights["Quantification"] -= 0.02
    if level in {"senior", "lead", "staff", "principal"}:
        weights["Impact"] += 0.05
        weights["Keywords"] -= 0.03
        weights["ActionVerbs"] -= 0.02
    focus = {"faang": "Quantification", "startup": "Impact", "enterprise": "Alignment"}.get(tier.lower())
    if focus:
        weights[focus] += 0.03
        weights["Skills"] -= 0.03
    if not has_target:
        weights.pop("Keywords")
        weights.pop("Alignment")
    return weights


def evaluate(text, job, role, seniority, tier, layout=None):
    layout = layout or {"source": "text", "measured": False, "issues": []}
    points = _extract_resume_bullets(text)
    targets = match_requirements(text, points, job, role)
    terms = [t for t in targets if t["keyword"]]
    covered = sum(t["mentioned"] for t in terms)
    coverage = round(100 * covered / len(terms)) if terms else 0
    total = sum(1 if t["optional"] else 2 for t in targets)
    verified = [t for t in targets if t["verified"]]
    match = round(100 * sum(1 if t["optional"] else 2 for t in verified) / total) if total else 0
    skills = {k for point in points for k in extract_resume_skills(point)}
    applied = sum(t["verified"] for t in terms)
    n = max(1, len(points))
    measured = [p for p in points if _measured(p)]
    strong = [p for p in points if _ACTION.match(p)]
    measurement_set = set(measured)
    outcomes = [p for p in strong if any(not denied(p, *m.span()) for m in _OUTCOME.finditer(p))]
    level = seniority.casefold()
    senior = level in {"senior", "lead", "staff", "principal"}
    junior = level in {"intern", "entry-level", "junior"}
    depth = min(1, len(points) / (2 if junior else 5 if senior else 3))
    leadership = any(
        re.search(
            r"\b(?:owned|led|managed|mentored|trained|coached|architected|"
            r"negotiated|spearheaded|cross[- ]functional|strategy|directed)\b",
            p,
            re.I,
        )
        for p in strong
    )
    # Scale (e.g. serving 100 users) is useful context, but different from
    # demonstrating that the work improved an outcome for those users.
    scope_only = sum(p in measurement_set for p in strong) - sum(p in measurement_set for p in outcomes)
    impact = (2 * len(strong) + 5 * len(outcomes) + 2.5 * scope_only) / n + 3 * depth
    if senior and not leadership:
        impact *= 0.7
    clarity = sum(1 if 5 <= len(p.split()) <= 32 else 0.5 if len(p.split()) <= 45 else 0.2 for p in points) / n
    ats, formatting = _document_scores(text, layout, points)
    scores = {
        "Impact": _score(impact),
        "Alignment": _score(match / 10),
        "Quantification": _score(10 * len(measured) / n),
        "Skills": _score(10 * applied / len(terms) if terms else min(6, len(skills) * 2) + 4 * depth),
        "Keywords": _score(coverage / 10),
        "ATS": ats,
        "Projects": _score(4 * depth + 4 * len(strong) / n + 2 * len(outcomes) / n),
        "ActionVerbs": _score(10 * len(strong) / n),
        "Clarity": _score(7 * clarity + 3 * depth),
        "Formatting": formatting,
    }
    weights = _profile(seniority, tier, targets)
    if not terms:
        weights.pop("Keywords", None)
    overall = compute_weighted_overall(scores, weights)
    missing = sorted((t for t in targets if not t["verified"]), key=lambda t: t["optional"])
    # A polished but unrelated document should not pass the target role gate.
    ready = (
        overall >= 7
        and (not targets or match >= 65)
        and len(points) >= 2
        and (level not in {"lead", "staff", "principal"} or leadership)
    )
    status = (
        "Interview Ready"
        if ready
        else "Not Ready"
        if overall < 5 or (targets and match < 30)
        else "Needs Improvement"
    )
    scores.update(Overall=overall, Readiness=f"{round(overall * 10)}%", Status=status)
    return dict(
        scores=scores,
        requirements=targets,
        keyword_coverage=coverage,
        job_match_percent=match,
        verified=verified,
        missing=missing,
        points=points,
        measured=measured,
        strong=strong,
        leadership=leadership,
        senior=senior,
        layout=layout,
        weights=weights,
    )


@lru_cache(maxsize=1)
def review_health():
    """Exercise local retrieval once per worker, without user input, models or storage."""
    from .knowledge import VERSION

    job = "Required: Data visualization"
    point = "Built interactive charts for sales reporting."
    positive = evaluate("Experience\n- " + point, job, "Data Analyst", "", "General")
    negative = evaluate("Skills\nData visualization", job, "Data Analyst", "", "General")
    rows = positive["verified"]
    return dict(
        scoring_version=RUBRIC_VERSION,
        knowledge_version=VERSION,
        retrieval_ok=(
            len(rows) == 1
            and rows[0]["evidence"] == point
            and rows[0]["retrieval"].get("guide") == "analytics"
            and positive["job_match_percent"] == 100
            and not negative["verified"]
        ),
    )
