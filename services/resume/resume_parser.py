"""Extract text once and retain only compact, measurable layout signals."""

from __future__ import annotations

import io
import math
import re
from collections import Counter


def _measure_page(page):
    try:
        from reportlab.pdfbase.pdfmetrics import stringWidth
    except ImportError:
        # Text-only installations still have the PDF coordinates.
        def stringWidth(text, family, size):
            return len(text) * size * 0.5

    box = page.cropbox
    width, height = float(box.width), float(box.height)
    runs = []
    sizes = Counter()

    def visit(text, cm, tm, font, size):
        if not text.strip() or not font or len(runs) >= 16000:
            return
        # Transform text space into page space, including scaled PDF canvases.
        a, b, c, d, e, f = cm
        x = tm[4] * a + tm[5] * c + e - float(box.left)
        y = tm[4] * b + tm[5] * d + f - float(box.bottom)
        pt = abs(size) * math.hypot(tm[2] * a + tm[3] * c, tm[2] * b + tm[3] * d)
        if not (0 < pt < 200 and 0 <= x <= width and 0 <= y <= height):
            return
        sizes[round(pt, 1)] += len(text.strip())
        # Widths for embedded subset fonts are estimates. Use conservative
        # thresholds and report risks, never a guaranteed rendering defect.
        base = str(font.get("/BaseFont", ""))
        family = "Courier" if "Courier" in base else "Times-Roman" if "Times" in base else "Helvetica"
        right = x + stringWidth(text.splitlines()[0][:500], family, pt)
        runs.append((y, x, right, pt, len(text.strip())))

    text = page.extract_text(visitor_text=visit) or ""
    if not runs:
        return text, sizes, {}
    left = min(x for _, x, *_ in runs)
    margin = min(left, min(y for y, *_ in runs), height - max(y + pt for y, _, _, pt, _ in runs))
    rows = sorted((r for r in runs if r[4] >= 6), reverse=True)
    columns = set()
    overlap = False
    for i, (y, x, right, pt, n) in enumerate(rows):
        for y2, x2, right2, pt2, n2 in rows[i + 1 : i + 9]:
            if y - y2 > min(pt, pt2) * 0.7:
                break
            if (
                min(x, x2) < 0.4 * width
                and max(x, x2) >= 0.45 * width
                and min(n, n2) >= 12
                and abs(y - y2) < pt * 0.45
            ):
                columns.add(round(y / 5))
            if min(right, right2) - max(x, x2) > 2 * max(pt, pt2) and abs(x - x2) < min(pt, pt2):
                overlap = True
    return (
        text,
        sizes,
        {
            "tight_margin": margin < 16 or any(r[2] > width + 14 for r in runs),
            "columns": len(columns) >= 3,
            "overlap": overlap,
            "utilization": round(
                (max(y + pt for y, _, _, pt, _ in runs) - min(y for y, *_ in runs)) / max(height, 1), 2
            ),
        },
    )


def extract_pdf(content):
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(content))
    pages, links, sizes, metrics = [], [], Counter(), []
    for page in reader.pages:
        try:
            text, fonts, flags = _measure_page(page)
        except (ValueError, KeyError, TypeError, ArithmeticError, IndexError, AttributeError):
            # Unsupported text transforms should not prevent plain text review.
            text, fonts, flags = page.extract_text() or "", {}, {}
        pages.append(text)
        metrics.append(flags)
        sizes.update(fonts)
        for annot_ref in page.get("/Annots") or []:
            try:
                action = annot_ref.get_object().get("/A")
                if action:
                    uri = str(action.get_object().get("/URI") or "").strip()
                    if uri.startswith(("http://", "https://")) and uri not in links:
                        links.append(uri)
            except (ValueError, TypeError, KeyError, AttributeError):
                continue
    text = "\n".join(pages).strip()
    if text:
        text = "\n".join([text] + [link for link in links if link not in text])
    issues = []
    if any(not p.strip() for p in pages):
        issues.append("A PDF page has no selectable text. Check for scanned content or a blank page.")
    if sum(count for size, count in sizes.items() if size < 8.5) > 0.15 * sum(sizes.values()):
        issues.append("A substantial part of the text is below 8.5 pt. Increase the body font size.")
    if any(m.get("columns") for m in metrics):
        issues.append("Parallel columns may change reading order. Check the extracted text.")
    if any(m.get("tight_margin") for m in metrics):
        issues.append("Some text appears close to a page edge. Check the margins for clipping.")
    if any(m.get("overlap") for m in metrics):
        issues.append("Text positions suggest overlapping lines. Check the line spacing.")
    if len(metrics) > 1 and metrics[-1].get("utilization", 1) < 0.2:
        issues.append("The last page has little content. Check for an unnecessary page break.")
    layout = dict(
        source="pdf",
        measured=bool(sizes),
        page_count=len(pages),
        body_font_pt=sizes.most_common(1)[0][0] if sizes else None,
        issues=issues,
        pages=metrics,
    )
    return text, layout


def extract_text(filename, content):
    filename = (filename or "").lower()
    if filename.endswith(".pdf"):
        return extract_pdf(content)[0]
    if filename.endswith(".docx"):
        raise ValueError("DOCX support is temporarily disabled. Please upload a PDF.")
    raise ValueError("Unsupported file type. Please upload a PDF.")


def extract_text_from_latex(code):
    """Keep visible content, list boundaries, links and escaped literal characters."""
    code = (code or "").split(r"\begin{document}", 1)[-1].split(r"\end{document}", 1)[0]
    code = re.sub(r"(?<!\\)%[^\n]*", "", code)
    code = re.sub(r"\\(?:begin|end)\{[^{}]*\}(?:\[[^\]]*\])?", "\n", code)
    code = re.sub(
        r"\\(?:vspace|hspace|fontsize|setlength|addtolength|color)\*?\{[^{}]*\}(?:\{[^{}]*\})?", " ", code
    )
    code = re.sub(r"\\(?:resumeItem|item)\b(?:\[[^\]]*\])?\s*", "\n- ", code)
    code = re.sub(r"\\\\(?:\[[^\]]*\])?", "\n", code)

    def link(m):
        url, label = (v.strip() for v in m.groups())
        return label if url.startswith("mailto:") else f"{label} ({url})"

    code = re.sub(r"\\href\{([^{}]*)\}\{([^{}]*)\}", link, code)
    code = re.sub(r"\\([%$#_&])", lambda m: "\x00" if m[1] == "&" else m[1], code)
    code = re.sub(r"\\(?:par|newline|linebreak)\b", "\n", code)
    code = re.sub(r"\\[a-zA-Z]+\*?(?:\[[^\]]*\])?", " ", code)
    code = code.replace("&", " ").replace("\x00", "&").replace("~", " ")
    code = re.sub(r"[{}\\]", " ", code)
    code = re.sub(r"(\d)[ \t]+%", r"\1%", code)
    return "\n".join(" ".join(line.split()) for line in code.splitlines() if line.strip())
