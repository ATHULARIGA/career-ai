"""Ground the review in the current source. Models choose priorities, never facts."""

from __future__ import annotations

import re

from .knowledge import VERSION
from .matching import extract_resume_skills, review_guides
from .rubric import RUBRIC_VERSION, _WEAK, evaluate

TOPICS = {
    "ownership": "Clarify your contribution and distinguish it from the team's work.",
    "scope": "Describe who used the work or which part of the project you handled.",
    "impact": "Describe what changed as a result, using an outcome you can verify.",
    "method": "Explain the approach you used and why you chose it.",
    "clarity": "Lead with the main action and keep the rest focused on that action.",
    "tradeoff": "Explain the constraint you faced and how it shaped your decision.",
}
_HINTS = (
    (
        r"latency|performance|query|queries|api|response time",
        "Check monitoring logs for comparable response times before and after the change.",
    ),
    (
        r"campaign|brand|media|sales|revenue",
        "Check campaign or sales records for changes in conversion, revenue or reach.",
    ),
    (
        r"automat|deploy|releas|report",
        "Compare the time or manual steps per run using records from both periods.",
    ),
    (r"customer|ticket|support", "Check service records for resolution time, volume or satisfaction."),
    (
        r"teaching|students|taught|training",
        "Use attendance records or assessment results to show who benefited.",
    ),
    (r"patient|clinical", "Use only aggregate service measures with no patient details."),
)
# Explicit, sentence-local transformations deliberately preserve agency, tense,
# qualifiers, numbers and objects. No provider-written claims enter the editor.
_PREFIXES = (
    (r"Worked on improving ", "Contributed to improving "),
    (r"Worked as part of a team to ", "Worked with a team to "),
    (r"Was involved in ", "Contributed to "),
    (r"Assisted in the development of ", "Helped develop "),
    (r"Helped to ", "Helped "),
    (r"Helped with ", "Supported "),
    (r"Assisted with ", "Supported "),
    (r"Was responsible for ", "Responsible for "),
    (r"Was part of ", "Participated in "),
    (r"Utilized ", "Used "),
)
_FILLER = ((" in order to ", " to "), (" for the purpose of ", " for "), (" on a daily basis", " daily"))


def rewrite(point):
    if re.search(r"\[(?:x|insert|metric|number|amount)|\bX[%\d]|\b(?:never|without|not|no)\b", point, re.I):
        return ""
    changed = re.sub(r"^I (?=[a-z])", "", point)
    changed = changed[:1].upper() + changed[1:]
    for pattern, replacement in _PREFIXES:
        changed = re.sub("^" + pattern, replacement, changed, flags=re.I)
    for original, simpler in _FILLER:
        changed = changed.replace(original, simpler)
    if changed == point or extract_resume_skills(changed) != extract_resume_skills(point):
        return ""
    return changed


def hint(point):
    for pattern, suggestion in _HINTS:
        if re.search(pattern, point, re.I):
            return suggestion
    return (
        "Check project records for the scope, time saved or results. Leave out figures you cannot substantiate."
    )


def _advice(point, facts, choices):
    if point in choices:
        topic = choices[point]
    elif _WEAK.match(point):
        topic = "ownership"
    elif len(point.split()) > 32:
        topic = "clarity"
    elif point not in facts["measured"]:
        topic = "impact"
    else:
        topic = "method"
    suggestion = TOPICS[topic]
    if topic == "impact" and point not in facts["measured"]:
        suggestion += " " + hint(point)
    return topic, suggestion


def _feedback(facts, choices):
    # Prioritize relevant work and preserve model ranking only for verified quotations.
    measured = set(facts["measured"])
    relevant = {t["evidence"] for t in facts["verified"] if not t["optional"]}
    remaining = (p for p in facts["points"] if p not in choices)
    points = list(choices) + sorted(
        remaining, key=lambda p: (p not in relevant, not bool(_WEAK.match(p)), p in measured)
    )
    evidence, edits, metrics = [], [], []
    for point in points:
        topic, advice = _advice(point, facts, choices)
        if len(evidence) < 8:
            evidence.append(dict(category=topic.title(), snippet=point, issue=advice))
        if len(edits) >= 6 and len(evidence) >= 8 and len(metrics) >= 4:
            break
        after = rewrite(point)
        if after:
            matched = [t["requirement"] for t in facts["verified"] if t["keyword"] and t["evidence"] == point]
            why = (
                "Keep the extent of your contribution clear."
                if _WEAK.match(point)
                else "Remove extra words without changing the facts."
            )
            edits.append(dict(before=point, after=after, matched_keywords=matched, why=why))
            if point not in measured:
                metrics.append(dict(before=point, after=after, metric_hint=hint(point)))
    return evidence, edits[:6], metrics[:4]


def _gaps(facts):
    gaps = []
    total = sum(1 if t["optional"] else 2 for t in facts["requirements"])
    for target in facts["missing"][:7]:
        if not target["keyword"]:
            reason = "Check the dates and relevant experience. Count only time spent doing the requested work."
        elif target["requirement"] in {"Bachelor's degree", "Master's degree", "PhD", "CPA", "PMP"}:
            reason = (
                "State the qualification and completion date if earned. Clearly label any study in progress."
            )
        elif target["mentioned"]:
            reason = (
                "Listed without a work example. If applicable, describe where you used it and what you did."
            )
        else:
            reason = "No supporting example found. Include this only if your own experience supports it."
        weight = 1 if target["optional"] else 2
        # Estimate only the direct effect on alignment, in overall points out of ten.
        gain = 10 * facts["weights"]["Alignment"] * weight / total / sum(facts["weights"].values())
        gaps.append(
            dict(
                keyword=target["requirement"],
                priority="Useful" if target["optional"] else "Critical",
                reason=reason,
                estimated_score_gain=round(gain, 2),
            )
        )
    return gaps


def _regional_advice(text, region):
    """Resolve ambiguous notation without using applicant location to score the résumé."""
    tips = []
    if region in {"US", "India", "EU"} and re.search(
        r"\b(?:0?[1-9]|1[012])/(?:0?[1-9]|1[012])/(?:19|20)\d\d\b", text
    ):
        tips.append(f"Spell out the month so readers in {region} can interpret the dates unambiguously.")
    if region in {"US", "EU"} and re.search(r"\b(?:lakhs?|crores?)\b", text, re.I):
        tips.append(
            "For readers unfamiliar with lakhs or crores, write the full amount and keep the original currency."
        )
    if region in {"India", "EU"} and re.search(r"(?<![A-Z])\$\s*\d", text):
        tips.append("Specify which dollar currency the figures refer to. Keep the original amount.")
    return tips


def build_report(text, job, role, level, region, tier, layout=None, choices=None):
    facts = evaluate(text, job, role, level, tier, layout)
    guides = review_guides(job, role, level)
    evidence, edits, metrics = _feedback(facts, choices or {})
    if evidence:
        evidence[0]["issue"] += " " + guides[0]["guidance"]
        if len(evidence) > 1:
            evidence[1]["issue"] += " " + guides[-1]["guidance"]
    gaps = _gaps(facts)
    points, measured, layout = facts["points"], facts["measured"], facts["layout"]
    total, count = len(facts["requirements"]), len(facts["verified"])
    missing = [t["requirement"] for t in facts["missing"] if not t["optional"]]
    basis = "job description" if job.strip() else "role profile"
    summary = (
        f"Found supporting evidence for {count} of {total} requirements identified in the {basis}. "
        "Job match gives required items twice the weight of preferred ones. Keyword coverage includes skills listed without examples."
        if total
        else "No specific requirements identified. Add a job description to measure fit. The overall score excludes match and keyword coverage."
    )
    if layout.get("measured"):
        summary += " PDF readability is an estimate from text extraction and page geometry."
    else:
        summary += " Only text structure could be checked. Visual layout was unavailable."
    strengths, risks, actions = [], [], []
    if count:
        strengths.append(
            "Supported by examples or qualifications: "
            + ", ".join(t["requirement"] for t in facts["verified"][:5])
            + "."
        )
    if measured:
        strengths.append(
            f"{len(measured)} of {len(points)} work or project examples include a measurable scope or result."
        )
    if not points:
        actions.append("Add a work, academic or project example describing your own contribution.")
        risks.append("No clear work or project examples were detected.")
    elif evidence:
        actions.append(evidence[0]["issue"])
    if facts["senior"] and not facts["leadership"]:
        actions.append("For this level, explain a decision you owned or how you guided others, if applicable.")
        risks.append("Limited evidence of ownership or leadership for the selected level.")
    if missing:
        actions.append(
            "Check your experience against " + ", ".join(missing[:3]) + ". Add only examples you can defend."
        )
        risks.append("Required evidence is missing for " + ", ".join(missing[:4]) + ".")
    if len(points) > len(measured):
        prompt = hint(next(p for p in points if p not in measured))
        if not any(prompt in action for action in actions):
            actions.append(prompt)
    if not total:
        actions.append("Supply the job description to assess the role's requirements.")
    actions.extend(layout.get("issues", []))
    risks.extend(layout.get("issues", []))
    if not choices:
        notice = (
            "Rules-based review. AI coaching was unavailable."
            if points
            else "Rules-based review. No work examples available for AI coaching."
        )
        actions[0] = notice + " " + actions[0]
    else:
        notice = ""
    outcome = {
        "Not Ready": "The evidence is insufficient for this target.",
        "Needs Improvement": "Clarify the missing evidence before applying.",
        "Interview Ready": "The résumé shows strong evidence for an initial review.",
    }[facts["scores"]["Status"]]
    if not total:
        outcome = "Role fit cannot be estimated without a specific target."
    questions = [
        f"How did you apply {t['requirement']} and what was your contribution?"
        for t in facts["verified"]
        if t["keyword"] and t["evidence"] in points
    ][:3]
    questions.extend(
        f"What was your role in this example, and how did you assess the result? “{e['snippet']}”"
        for e in evidence[:3]
    )
    return dict(
        error="",
        notice=notice,
        scoring_version=RUBRIC_VERSION,
        retrieval=dict(
            knowledge_version=VERSION,
            guides=guides,
            task_matches=sum(t["retrieval"]["method"] == "task" for t in facts["verified"]),
            dense_context_used=False,
        ),
        review_mode="ai_assisted" if choices else "rules",
        target_role=role,
        seniority=level,
        region=region,
        company_tier=tier,
        scores=facts["scores"],
        weights=facts["weights"],
        layout=layout,
        requirements=facts["requirements"],
        job_match_percent=facts["job_match_percent"],
        keyword_coverage=facts["keyword_coverage"],
        critical_changes_required=actions[:5],
        evidence=evidence,
        keyword_gaps=gaps,
        targeted_rewrites=edits,
        quantification_suggestions=metrics,
        recruiter_simulation=dict(
            first_impression=(notice + " " + summary).strip(),
            strengths=strengths,
            risks=risks,
            likely_outcome=outcome,
        ),
        benchmarking=dict(
            matched_requirements=count if total else None,
            total_requirements=total,
            missing_critical=missing,
            summary=summary,
        ),
        interview_questions=questions,
        region_advice=_regional_advice(text, region),
    )
