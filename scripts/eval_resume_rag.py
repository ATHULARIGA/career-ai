"""Reproducible, offline evidence retrieval and coaching checks using fictional work samples."""

import argparse
import json

from services.resume.coaching import build_report
from services.resume.knowledge import AMAZON, SWE, ONET

# Expected guide, role, job requirement, supporting sentence. The wrong passage comes first.
CASES = (
    (
        "marketing",
        "Marketing manager",
        "Audience segmentation",
        "Grouped subscribers by weekly purchase frequency.",
    ),
    ("sales", "Account executive", "Prospecting", "Qualified new leads during an industry event."),
    ("recruiting", "Recruiter", "Onboarding", "Oriented new hires during their first week."),
    ("finance", "Accountant", "Reconciliation", "Balanced bank statements against client ledgers."),
    ("support", "Customer support", "Ticketing", "Triaged service tickets during overnight shifts."),
    ("retail", "Retail associate", "Merchandising", "Arranged seasonal window displays for the store."),
    ("nursing", "Registered nurse", "Clinical documentation", "Updated patient charts before shift handoff."),
    ("education", "Teacher", "Lesson planning", "Developed science lessons for two classes."),
    ("design", "UX designer", "User research", "Interviewed end users about the sign-up process."),
    ("writing", "Technical writer", "Writing", "Authored product guides for field technicians."),
    ("product", "Product manager", "Prioritization", "Ranked feature requests by cost and customer impact."),
    ("projects", "Project manager", "Risk management", "Mitigated project risks ahead of the deadline."),
    (
        "analytics",
        "Data analyst",
        "Data visualization",
        "Built interactive charts for monthly sales reporting.",
    ),
    (
        "data-science",
        "Data scientist",
        "Model evaluation",
        "Compared classifiers using a separate holdout set.",
    ),
    ("data-engineering", "Data engineer", "Data quality", "Detected duplicate records during invoice imports."),
    ("infrastructure", "DevOps engineer", "Monitoring", "Configured uptime alerts for critical services."),
    ("web", "Frontend developer", "Accessibility", "Implemented keyboard navigation for checkout forms."),
    ("software", "Software engineer", "Debugging", "Diagnosed memory leaks in the messaging service."),
    ("qa", "QA engineer", "Testing", "Automated regression checks for the login flow."),
)

# Directional paraphrases of examples in the cited articles. No human labels for our scores.
PREFERENCES = (
    (
        AMAZON,
        "Responsible for a new technology rollout.",
        "Led procurement and rollout of a new platform that reduced processing errors by 20%.",
    ),
    (
        SWE,
        "Helped the team with several checkout features.",
        "Migrated a payment ledger from Rails to Go and built a pipeline for billing events.",
    ),
)


def report(role, job, example):
    return build_report(example, job, role, "Senior", "US", "General")


def run():
    failures = []
    found = exact = correct_guide = wrong = controls = ordered = 0
    distractor = "Experience\n- Organized a weekly team meeting for colleagues.\n- "
    for key, role, requirement, example in CASES:
        job = f"Required: {requirement}"
        result = report(role, job, distractor + example)
        guides = result["retrieval"]["guides"]
        if guides[0]["id"] == key:
            correct_guide += 1
        else:
            failures.append(f"{key}/guide")
        rows = result["requirements"]
        row = rows[0] if len(rows) == 1 else {}
        if row.get("verified") and result["job_match_percent"] == 100:
            found += 1
            citation = row["retrieval"]
            if (
                row["evidence"] == example
                and citation.get("method") == "task"
                and citation["guide"] == key
                and citation["source"] == guides[0]["source"]
                and citation["source"].startswith(ONET)
                and citation["rank_score"] > 0
                and citation["anchor"]
                and citation["anchor"] in example
                and not row["mentioned"]
            ):
                exact += 1
            else:
                failures.append(f"{key}/citation")
        else:
            failures.append(f"{key}/missed")
        for kind, text in (
            ("keyword", f"Skills\n{requirement}"),
            ("unrelated", distractor + "Scheduled a team lunch for the holidays."),
            ("denial", distractor + "Never " + example.lower()),
            ("hypothetical", distractor + "Could have " + example.lower()),
        ):
            controls += 1
            if report(role, job, text)["job_match_percent"]:
                wrong += 1
                failures.append(f"{key}/{kind}")
    for url, weak, strong in PREFERENCES:
        before, after = [report("Software engineer", "", "Experience\n- " + point) for point in (weak, strong)]
        if after["scores"]["Overall"] > before["scores"]["Overall"] and url in {
            ref["source"] for ref in after["retrieval"]["guides"]
        }:
            ordered += 1
        else:
            failures.append(f"preference/{url}")
    return dict(
        positives=len(CASES),
        controls=controls,
        false_positives=wrong,
        precision=found / max(1, found + wrong),
        recall=found / len(CASES),
        citation_accuracy=exact / len(CASES),
        guide_top1=correct_guide / len(CASES),
        preference_pairs=len(PREFERENCES),
        ordered_pairs=ordered,
        failures=failures,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    result = run()
    print(json.dumps(result, indent=None if parser.parse_args().json else 2))
    raise SystemExit(int(bool(result["failures"])))
