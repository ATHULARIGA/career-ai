"""Owner-scoped resume drafts, comparable estimates and printable review copies."""
from __future__ import annotations

import io
import re
from datetime import datetime, timezone
from xml.sax.saxutils import escape

from .scoring import build_fallback_modern_latex, extract_resume_skills, score_resume_heuristically


def _legacy_header(source, report):
    markers = ("email@example.com", "linkedin.com/in/profile", "github.com/profile", "candidate@example.com")
    uploaded = (report.get("resume_text") or "").lower()
    return bool(uploaded) and any(p in source.lower() and p not in uploaded for p in markers)


def original_source(report):
    original = report.get("original_latex") or ""
    return (("" if _legacy_header(original, report) else original) or
            build_fallback_modern_latex(report.get("resume_text") or "") or
            report.get("latex_code") or "")


def suggestions(report):
    """Keep recommendations separate from real edits, and deduplicate overlapping audit results."""
    result = []
    seen = set()
    for entry in (report.get("diff_changes") or []) + (report.get("targeted_rewrites") or []):
        if not isinstance(entry, dict):
            continue
        old = str(entry.get("original") or entry.get("before") or "").strip()
        new = str(entry.get("tailored") or entry.get("after") or "").strip()
        if not new or new == old or old in seen or new.startswith("Aligned phrasing for target role:"):
            continue
        seen.add(old)
        result.append(dict(section=entry.get("section") or "Experience", original=old,
                           tailored=new, reason=entry.get("reason") or entry.get("why") or "Clarify your impact."))
    return result[:24]


def editor_context(report):
    original = original_source(report)
    draft = report.get("latex_code") or original
    # Some older generated drafts contain the template's placeholder header.
    # Never compile that draft when the editor is showing the recovered upload.
    if _legacy_header(draft, report) and not report.get("editor_revision"):
        draft = original
    return dict(original=original, draft=draft, changes=suggestions(report),
                decisions=report.get("editor_decisions", {}), versions=report.get("editor_versions", []),
                revision=report.get("editor_revision", 0), from_pdf=original != report.get("original_latex"))


def save_draft(report, source, decisions):
    """The immutable upload is available even after older snapshots roll off."""
    if not report.get("original_latex") and not report.get("resume_text"):
        report["original_latex"] = report.get("latex_code") or source
    previous = editor_context(report)["draft"]
    previous_decisions = report.get("editor_decisions", {})
    if previous == source and decisions == previous_decisions:
        return
    versions = report.setdefault("editor_versions", [])
    versions.insert(0, dict(source=previous, decisions=previous_decisions,
                            date=report.get("editor_updated"), revision=report.get("editor_revision", 0)))
    # Keep the report bounded even for large custom templates.
    remaining = 900_000
    for index, version in enumerate(versions):
        remaining -= len(version["source"].encode())
        if index >= 12 or remaining < 0:
            del versions[index:]
            break
    report["latex_code"] = source
    report["editor_decisions"] = decisions
    report["editor_revision"] = report.get("editor_revision", 0) + 1
    report["editor_updated"] = datetime.now(timezone.utc).isoformat()


def analyze(report, before, after):
    """Re-score both versions with the same local rubric, without calling the LLM."""
    jd = report.get("jd_text") or ""
    role = report.get("target_role") or ""

    def estimate(text):
        return score_resume_heuristically(text, jd, role, company_tier=report.get("company_tier") or "General")["scores"]["Overall"]

    def contains(text, word):
        return bool(re.search(r"(?<!\w)" + re.escape(word) + r"(?!\w)", text, re.I))

    expected = list(extract_resume_skills(jd))
    for gap in report.get("keyword_gaps") or []:
        word = str(gap.get("keyword", "") if isinstance(gap, dict) else gap).strip()
        if 1 < len(word) < 60 and (not jd or contains(jd, word)) and word.lower() not in expected:
            expected.append(word.lower())
    groups = {"matched": [], "missing": [], "confirm": []}
    for word in expected:
        if not contains(after, word):
            groups["missing"].append(word)
        elif contains(before, word):
            groups["matched"].append(word)
        else:
            groups["confirm"].append(word)
    issues = []
    contact = r"[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}"
    emails = set(re.findall(contact, after))
    if not emails:
        issues.append("No contact email found.")
    elif emails != set(re.findall(contact, before)):
        issues.append("Contact email differs from the original.")
    phone = r"(?<!\d)\+?\d[\d ().-]{7,}\d"

    def numbers(text):
        return {re.sub(r"\D", "", n) for n in re.findall(phone, text[:450]) if len(re.sub(r"\D", "", n)) >= 10}

    if numbers(before) != numbers(after):
        issues.append("Phone number differs from the original.")
    metric = r"(?<!\w)(?:[$₹€£])?\d+(?:[.,]\d+)*(?:%|\+|[kKmMxX])?"
    added = sorted(set(re.findall(metric, after)) - set(re.findall(metric, before)))
    if added:
        issues.append("Verify new figures or dates — " + ", ".join(added[:12]))
    if len(after.split()) < .78 * len(before.split()):
        issues.append("More than a fifth of the original words are missing. Check for a cut-off section.")
    if re.search(r"\[(?:metric|number|insert|x%|your|amount|company)|\bX%|@example\.com|Candidate Name", after, re.I):
        issues.append("Replace placeholders or example contact details.")
    if re.search(r"\b(?:and|with|across|for|using|to|by|via|of)\s*$", after, re.I | re.M):
        issues.append("Check for a sentence ending mid-thought.")
    introduced = set(extract_resume_skills(after)) - set(extract_resume_skills(before))
    if introduced:
        issues.append("Verify newly listed skills — " + ", ".join(sorted(introduced)))
    # Flag substantially new accomplishments even when they contain no metrics.
    vocabulary = set(re.findall(r"\w+", before.casefold()))
    for line in after.splitlines():
        words = set(re.findall(r"\w+", line.casefold()))
        if (len(words) >= 6 and len(words - vocabulary) > len(words) / 2
                and re.match(r"\W*(built|led|created|managed|increased|reduced|designed|delivered|launched|developed|achieved)\b", line, re.I)):
            issues.append("Confirm this new claim against your experience — " + line[:120])
            break
    return dict(before=estimate(before), after=estimate(after), keywords=groups, issues=issues, job=bool(jd))


def printable_pdf(rows, *, layout=None):
    """Render a multipage, selectable-text PDF from the same visible document blocks."""
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import Paragraph, SimpleDocTemplate

    # Vera ships with ReportLab. Reject unsupported text instead of exporting blank glyphs.
    for face, filename in (("ResumeRegular", "Vera.ttf"), ("ResumeBold", "VeraBd.ttf")):
        if face not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont(face, filename))
    out = io.BytesIO()
    compact = layout in ("fit", "compact")
    margin = 28 if layout == "fit" else 36
    document = SimpleDocTemplate(out, pagesize=A4, topMargin=32, bottomMargin=32,
                                 leftMargin=margin, rightMargin=margin, title="Resume")
    parts = []
    for kind, text in rows:
        if not text.strip():
            continue
        heading = kind in ("name", "heading", "role")
        size = {"name": 17, "heading": 11, "contact": 9}.get(kind, 9.5)
        face = "ResumeBold" if heading else "ResumeRegular"
        if any(not c.isspace() and ord(c) not in pdfmetrics.getFont(face).face.charWidths for c in text):
            raise ValueError("This PDF font cannot display all characters. Use LaTeX or Print to PDF.")
        gap = 7 if heading else 1
        if compact:
            gap = 5 if heading else 0
        elif layout == "aligned":
            gap = 12 if kind == "heading" else 5 if kind == "role" else 2
        style = ParagraphStyle("line", fontName=face, fontSize=size, leading=size * (1.2 if compact else 1.32),
                               spaceBefore=gap, spaceAfter=1 if compact else 2,
                               alignment=1 if kind in ("name", "contact") else 0,
                               keepWithNext=kind == "heading", leftIndent=12 if kind == "bullet" else 0,
                               bulletFontName=face, bulletFontSize=9)
        parts.append(Paragraph(escape(text), style, bulletText="•" if kind == "bullet" else None))
    if not parts:
        raise ValueError("The resume is empty.")
    document.build(parts)
    return out.getvalue()
