
import asyncio
import json
import re
from typing import Optional

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import (
    HTMLResponse,
    JSONResponse,
    PlainTextResponse,
    RedirectResponse,
    Response,
)

from core import *
from services.resume.scoring import clean_scraped_jd
from services.resume.resume_parser import extract_pdf
from services.resume.latex_compile import LatexCompileError, compile_latex_pdf
from services.resume.editor import analyze, editor_context, original_source, printable_pdf

router = APIRouter()


@router.get("/resume/{report_id}/compiled.pdf")
def compiled_resume_pdf(request: Request, report_id: int):
    """Compile the saved LaTeX for the signed-in owner and return the exact PDF."""
    user_email = (request.session.get("user_email") or "").strip().lower()
    if not user_email:
        raise HTTPException(status_code=401, detail="Sign in to preview this resume.")
    report = get_resume_report_by_id_for_user(report_id, user_email)
    if not report:
        raise HTTPException(status_code=404, detail="Resume report not found.")
    revision = request.query_params.get("revision")
    if revision and str(report.get("editor_revision", 0)) != revision:
        raise HTTPException(409, "A newer draft is available. Reload before compiling.")
    return _compiled_response(editor_context(report)["draft"])


def _compiled_response(source):
    try:
        pdf = compile_latex_pdf(source)
    except LatexCompileError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return _pdf_response(pdf, "latex")


def _pdf_response(pdf, engine):
    return Response(content=pdf, media_type="application/pdf", headers={
        "Content-Disposition": 'inline; filename="resume.pdf"',
        "Cache-Control": "private, no-store", "X-Resume-Engine": engine,
    })


def _build_quota_exceeded_response(request: Request, quota: dict, user_email: str) -> HTMLResponse:
    saved_res = get_user_saved_resumes(user_email) if user_email else []
    if not saved_res:
        saved_res = [{
            "id": 1,
            "title": "Sample Candidate - Data Engineer & Python Developer (LaTeX)",
            "resume_type": "latex",
            "raw_content": DEFAULT_SAMPLE_RESUME,
            "target_role": "Data Engineer & Python Developer",
            "created_ts": int(time.time()),
            "is_sample": True,
        }]
    return templates.TemplateResponse(
        request=request,
        name="upload.html",
        context={
            "request": request,
            "user_plan": quota.get("plan", "free"),
            "resume_quota": quota,
            "quota_error": "Resume analysis is unavailable for the rest of today on your current plan.",
            "memory": get_user_memory(user_email),
            "saved_resumes": saved_res,
        },
    )


async def _extract_resume_input(
    source_type: str,
    saved_resume_id: int,
    latex_code: str,
    save_resume: str,
    resume_title: str,
    target_role: str,
    user_email: str,
    file: Optional[UploadFile],
) -> tuple[str, str, str, dict]:
    should_save = save_resume in ("1", "on", "true") and bool(user_email)
    has_file = bool(file and file.filename)

    if source_type == "saved" or (saved_resume_id > 0 and not has_file and not latex_code.strip()):
        saved = get_saved_resume_by_id(saved_resume_id, user_email)
        if not saved:
            raise ValueError("Selected saved resume was not found. Please paste LaTeX code or upload your file.")
        raw_latex = saved.get("raw_content", "") if saved.get("resume_type") == "latex" else ""
        text = extract_text_from_latex(raw_latex) if raw_latex else saved.get("raw_content", "")
        if not target_role.strip() and saved.get("target_role"):
            target_role = saved.get("target_role")
        return text, raw_latex, target_role, saved.get("layout") or {}

    if source_type == "latex" or (latex_code.strip() and not has_file):
        raw_latex = latex_code.strip()
        if not raw_latex:
            raise ValueError("Pasted LaTeX code cannot be empty.")
        text = extract_text_from_latex(raw_latex)
        if len(text.strip()) < 30:
            raise ValueError("Could not extract enough readable text from the pasted LaTeX code.")
        if should_save:
            save_user_resume(user_email, resume_title.strip() or target_role.strip() or "LaTeX Resume", "latex", raw_latex, target_role)
        return text, raw_latex, target_role, {}

    if not has_file:
        raise ValueError("Please select a file to upload, paste your LaTeX code, or select a saved resume.")

    filename = (file.filename or "").lower()
    from core.helpers import read_upload_bounded
    content = await read_upload_bounded(file, MAX_UPLOAD_BYTES)

    if filename.endswith(".tex"):
        raw_latex = content.decode("utf-8", errors="ignore")
        text = extract_text_from_latex(raw_latex)
        if len(text.strip()) < 30:
            raise ValueError("Could not extract enough readable text from this LaTeX file.")
        if should_save:
            save_user_resume(user_email, resume_title.strip() or file.filename or target_role.strip() or "LaTeX Resume", "latex", raw_latex, target_role)
        return text, raw_latex, target_role, {}

    if filename.endswith(".pdf"):
        content_type = (file.content_type or "").lower()
        if content_type and content_type not in ("application/pdf", "application/x-pdf", "binary/octet-stream"):
            raise ValueError("Invalid file type. Please upload a PDF.")
        text, layout = await asyncio.to_thread(extract_pdf, content)
        if not text.strip():
            raise ValueError("No selectable text found. Upload a text-based PDF or paste your LaTeX source.")
        if should_save:
            save_user_resume(user_email, resume_title.strip() or file.filename or target_role.strip() or "PDF Resume", "pdf_text", text, target_role, layout=layout)
        return text, "", target_role, layout

    raise ValueError("Only PDF (.pdf) and LaTeX (.tex) resumes are supported.")


def _resolve_job_description(request: Request, job_description: str, job_link: str) -> str:
    if not job_link.strip():
        return job_description

    is_blocked, wait_sec = is_rate_limited(request, "scrape_job_link", max_attempts=10, window_sec=3600)
    if is_blocked:
        if job_description.strip():
            return job_description
        wait_str = f"{wait_sec // 60}m {wait_sec % 60}s" if wait_sec > 60 else f"{wait_sec}s"
        raise ValueError(f"Rate limit exceeded for URL scraping. Please wait {wait_str}, or paste the JD text directly.")

    scrape_res = scrape_job_link(job_link.strip())
    if isinstance(scrape_res, dict) and scrape_res.get("error") and not job_description.strip():
        raise ValueError(scrape_res.get("error"))

    scraped_text = scrape_res.get("text", "") if isinstance(scrape_res, dict) else ""
    if not scraped_text.strip():
        if job_description.strip():
            return job_description
        raise ValueError("Could not extract a readable job description from the provided URL. Please try pasting the text manually instead.")

    if len(scraped_text) > 3000:
        scraped_text = clean_scraped_jd(scraped_text)
    return f"Scraped from {job_link}:\n\n{scraped_text}"


def _record_resume_run_history(request: Request, user_email: str, report: dict, target_role: str) -> list:
    version_history = get_recent_resume_runs_for_user(user_email, limit=10) if user_email else request.session.get("resume_versions", [])
    prev = version_history[-1] if version_history else None
    scores = report.get("scores", {})
    overall = float(scores.get("Overall", 0) or 0)
    ats = float(scores.get("ATS", 0) or 0)
    coverage = float(report.get("keyword_coverage", 0) or 0)

    report["version_diff"] = (
        {
            "overall_delta": round(overall - float(prev.get("overall", 0)), 1),
            "ats_delta": round(ats - float(prev.get("ats", 0)), 1),
            "keyword_coverage_delta": round(coverage - float(prev.get("keyword_coverage", 0)), 1),
        }
        if prev
        else None
    )

    run_entry = {
        "timestamp": int(time.time()),
        "overall": overall,
        "ats": ats,
        "keyword_coverage": coverage,
        "status": scores.get("Status", ""),
        "target_role": target_role or "",
    }
    if user_email:
        try:
            new_report_id = save_resume_report_for_user(user_email, report, target_role=target_role or "")
            version_history = get_recent_resume_runs_for_user(user_email, limit=10)
            if new_report_id:
                report["id"] = new_report_id
            elif version_history:
                report["id"] = max(v["id"] for v in version_history)
            request.session["resume_versions"] = version_history
            return version_history
        except Exception as persist_error:
            logger.warning("resume_report_persist_failed user=%s err=%s", user_email, str(persist_error))

    version_history = (version_history + [run_entry])[-10:]
    request.session["resume_versions"] = version_history
    return version_history


@router.post("/upload", response_class=HTMLResponse)
async def upload(
    request: Request,
    job_description: str = Form(""),
    job_link: str = Form(""),
    target_role: str = Form(""),
    seniority: str = Form(""),
    region: str = Form("US"),
    company_tier: str = Form("General"),
    source_type: str = Form("file"),
    saved_resume_id: int = Form(0),
    latex_code: str = Form(""),
    save_resume: str = Form(""),
    resume_title: str = Form(""),
    file: Optional[UploadFile] = File(None),
):
    if not (request.session.get("user_email") or "").strip():
        return RedirectResponse("/login", status_code=303)
    start = time.time()
    quota = resume_quota_state(request)
    user_email = (request.session.get("user_email") or "").strip().lower()

    if not quota.get("is_premium") and int(quota.get("remaining", 0)) <= 0:
        return _build_quota_exceeded_response(request, quota, user_email)

    try:
        text, raw_latex, target_role, layout = await _extract_resume_input(
            source_type, saved_resume_id, latex_code, save_resume, resume_title, target_role, user_email, file
        )
        if not text.strip():
            raise ValueError("Could not extract readable text from your resume. Please check the content.")

        final_jd = await asyncio.to_thread(_resolve_job_description, request, job_description, job_link)
        saved_source = source_type == "saved" or (saved_resume_id > 0 and not (file and file.filename) and not latex_code.strip())
        review_source_id = f"resume:{saved_resume_id}" if saved_source else "resume:latest"
        if user_email:
            def _index_resume_safe():
                try:
                    from services.rag.ingest import index_user_document

                    index_user_document(
                        user_email=user_email,
                        source_type="resume",
                        source_id=review_source_id,
                        embedding_timeout=6,
                        text=text,
                        metadata={"target_role": target_role or ""},
                    )
                except Exception:
                    pass

            await asyncio.to_thread(_index_resume_safe)

        consume_resume_quota(request)
        report = await asyncio.to_thread(
            score_resume,
            text=text,
            job_description=final_jd,
            target_role=target_role,
            seniority=seniority,
            region=region,
            company_tier=company_tier,
            layout=layout,
            user_email=user_email,
            review_source_id=review_source_id,
        )
        report["resume_text"] = text
        if raw_latex:
            report["latex_code"] = raw_latex
            report["original_latex"] = raw_latex
        report["jd_text"] = final_jd
        report["company_tier"] = company_tier

        if user_email and (target_role or "").strip():
            prior_memory = get_user_memory(user_email)
            save_user_memory(
                user_email,
                target_role=target_role,
                target_company=prior_memory.get("target_company", ""),
                focus_area=prior_memory.get("focus_area", ""),
            )

        version_history = _record_resume_run_history(request, user_email, report, target_role)
        current_scores = report.get("scores", {})
        log_event(
            "resume_review_failed" if report.get("error") else "resume_review_completed",
            "resume_review",
            user_id=str(request.session.get("user_id") or "anonymous"),
            cohort=seniority or "unknown",
            region=region,
            role=target_role or "",
            metadata={"status": current_scores.get("Status", ""), "overall": float(current_scores.get("Overall", 0) or 0)},
        )
        log_model_health(
            "resume_review",
            "multi-model",
            success=not bool(report.get("error")),
            latency_ms=(time.time() - start) * 1000.0,
            fallback_used=report.get("review_mode") == "rules",
        )
    except Exception as e:
        log_event("resume_review_failed", "resume_review", metadata={"error": str(e)})
        log_model_health(
            "resume_review",
            "multi-model",
            success=False,
            latency_ms=(time.time() - start) * 1000.0,
            fallback_used=True,
            error_message=str(e),
        )
        import urllib.parse
        return RedirectResponse(f"/resume?error={urllib.parse.quote(str(e))}", status_code=303)

    return templates.TemplateResponse(request=request, name="dashboard.html", context={
        "request": request,
        "report": report,
        "resume_versions": version_history,
        "user_plan": current_user_plan(request),
        "progress": safe_user_progress_summary(user_email),
        "analysis_inputs": {
            "target_role": target_role,
            "seniority": seniority,
            "region": region,
            "has_job_description": bool(final_jd.strip()),
        },
    })


@router.get("/resume/export")
def export_resume_report(request: Request, format: str = "json"):
    if not is_premium_user(request):
        return RedirectResponse("/pricing?status=premium-required", status_code=303)
    user_email = (request.session.get("user_email") or "").strip().lower()
    report = get_latest_resume_report_for_user(user_email) or request.session.get("last_resume_report")
    if not report:
        return PlainTextResponse("No resume report available.", status_code=404)
    fmt = (format or "json").lower()
    if fmt == "txt":
        lines = [
            "ResuMate Resume Review Report",
            f"Generated at: {int(time.time())}",
            "",
            f"Overall: {(report.get('scores') or {}).get('Overall', 0)}",
            f"ATS: {(report.get('scores') or {}).get('ATS', 0)}",
            f"Status: {(report.get('scores') or {}).get('Status', '')}",
            report.get("notice") or "",
            f"Job Match: {report.get('job_match_percent', 0)}%",
            f"Keyword Coverage: {report.get('keyword_coverage', 0)}%",
            "",
            "Top Keyword Gaps:",
        ]
        for gap in (report.get("keyword_gaps") or [])[:8]:
            if isinstance(gap, dict):
                lines.append(f"- {gap.get('keyword', 'N/A')}: {gap.get('reason', '')}")
        content = "\n".join(lines)
        return PlainTextResponse(
            content=content,
            media_type="text/plain",
            headers={"Content-Disposition": "attachment; filename=resume_report.txt"},
        )
    content = json.dumps(report, indent=2)
    return PlainTextResponse(
        content=content,
        media_type="application/json",
        headers={"Content-Disposition": "attachment; filename=resume_report.json"},
    )


@router.post("/resume/{report_id}/cover_letter", response_class=RedirectResponse)
def generate_cover_letter_endpoint(request: Request, report_id: int):
    user_email = (request.session.get("user_email") or "").strip().lower()
    if not user_email:
        return RedirectResponse("/login")

    report = get_resume_report_by_id_for_user(report_id, user_email)
    if not report:
        raise HTTPException(status_code=404, detail="Report not found or access denied.")
        
    resume_text = report.get("resume_text", "")
    jd_text = report.get("jd_text", "")
    
    from services.resume.scoring import generate_cover_letter
    cover_letter = generate_cover_letter(resume_text, jd_text, report, user_email=user_email)
    
    report["cover_letter_text"] = cover_letter
    update_resume_report_json(report_id, user_email, report)
    
    return RedirectResponse(f"/resume/{report_id}/cover_letter", status_code=303)

@router.api_route("/resume/demo/cover-letter", methods=["GET", "HEAD"], response_class=HTMLResponse)
@router.api_route("/resume/cover-letter/demo", methods=["GET", "HEAD"], response_class=HTMLResponse)
def view_cover_letter_demo(request: Request):
    demo_cover_letter = """Dear Hiring Team,

I am writing to express my strong enthusiasm for the Staff Software Engineer position. With over eight years of experience architecting distributed cloud systems and optimizing high-throughput APIs, I have spearheaded mission-critical platforms that reduced latency by 42% and scaled to millions of active users.

My background in Python, distributed database design, and end-to-end cloud infrastructure aligns directly with your technical stack and strategic goals. I welcome the opportunity to discuss how my experience can deliver immediate impact to your engineering initiatives.

Sincerely,
Alex Morgan"""
    return templates.TemplateResponse(request=request, name="cover_letter.html", context={
        "request": request,
        "cover_letter": demo_cover_letter,
        "report_id": 1,
        "warning": "",
        "user_plan": "premium",
    })


@router.get("/resume/{report_id}/cover_letter", response_class=HTMLResponse)
def view_cover_letter_endpoint(request: Request, report_id: int):
    user_email = (request.session.get("user_email") or "").strip().lower()
    if not user_email:
         return RedirectResponse("/?auth=required")
         
    report = get_resume_report_by_id_for_user(report_id, user_email)
    if not report:
         return templates.TemplateResponse(
             request=request,
             name="error.html",
             context={
                 "request": request,
                 "status_code": 404,
                 "requested_path": request.url.path,
                 "message": "Report not found or access denied.",
             },
             status_code=404,
         )
         
    cover_letter = report.get("cover_letter_text", "")
    warning = ""
    # Explicit JD fallback alerts
    if not cover_letter:
        warning = "Cover letter not generated yet. Click generate below to create one."
    elif not report.get("jd_text") or len(report.get("jd_text", "").strip()) < 100:
        warning = "Empty or generic Job Description provided. This cover letter is generalized."
         
    return templates.TemplateResponse(request=request, name="cover_letter.html", context={
         "request": request,
         "cover_letter": cover_letter,
         "report_id": report_id,
         "warning": warning,
         "user_plan": current_user_plan(request)
    })

@router.post("/resume/{report_id}/fix", response_class=RedirectResponse)
def fix_resume_endpoint(request: Request, report_id: int, custom_jd: str = Form("")):
    user_email = (request.session.get("user_email") or "").strip().lower()
    if not user_email:
        return RedirectResponse("/login")

    report = get_resume_report_by_id_for_user(report_id, user_email)
    if not report:
        raise HTTPException(status_code=404, detail="Report not found or access denied.")
        
    resume_text = report.get("resume_text", "")
    if not resume_text.strip():
        report["fixed_resume_error"] = "Resume text unavailable for this historical report (pre-update). Please run a 'New Review' or re-upload your PDF below to use this feature."
        update_resume_report_json(report_id, user_email, report)
        return RedirectResponse(f"/resume/{report_id}/fix", status_code=303)

    if custom_jd.strip():
        report["jd_text"] = custom_jd.strip()
        
    from services.resume.scoring import generate_tailored_latex_resume
    result = generate_tailored_latex_resume(resume_text, report, report.get("jd_text", ""), user_email=user_email)
    # Generated changes are proposals. Keep the user's draft until they accept.
    report["latex_code"] = editor_context(report)["draft"]
    report["diff_changes"] = result.get("diff_changes", [])
    report["editor_decisions"] = {}
    report["editor_revision"] = report.get("editor_revision", 0) + 1
    report.pop("fixed_resume_error", None)
    if not update_resume_report_json(report_id, user_email, report):
        raise HTTPException(503, "Unable to store suggestions.")
    return RedirectResponse(f"/resume/{report_id}/fix#review", status_code=303)

@router.post("/resume/{report_id}/fix-upload", response_class=RedirectResponse)
async def fix_resume_with_upload(request: Request, report_id: int, file: UploadFile = File(...)):
    """Allow users with legacy reports (missing resume_text) to re-supply their PDF and get a fix."""
    user_email = (request.session.get("user_email") or "").strip().lower()
    if not user_email:
        return RedirectResponse("/login", status_code=303)

    report = get_resume_report_by_id_for_user(report_id, user_email)
    if not report:
        return RedirectResponse("/resume", status_code=303)

    try:
        filename = (file.filename or "").lower()
        if not filename.endswith(".pdf"):
            report["fixed_resume_error"] = "Only PDF files are supported. Please re-upload your resume as a PDF."
            update_resume_report_json(report_id, user_email, report)
            return RedirectResponse(f"/resume/{report_id}/fix", status_code=303)

        from core.helpers import read_upload_bounded
        content = await read_upload_bounded(file, MAX_UPLOAD_BYTES)
        if not content:
            report["fixed_resume_error"] = "The uploaded file was empty. Please try again."
            update_resume_report_json(report_id, user_email, report)
            return RedirectResponse(f"/resume/{report_id}/fix", status_code=303)

        text, layout = await asyncio.to_thread(extract_pdf, content)
        if not text.strip():
            report["fixed_resume_error"] = "Could not extract text from the uploaded PDF. Make sure it's not a scanned image."
            update_resume_report_json(report_id, user_email, report)
            return RedirectResponse(f"/resume/{report_id}/fix", status_code=303)

        # Save the extracted text so future calls work without re-uploading
        report["resume_text"] = text
        report["layout"] = layout
        report.pop("fixed_resume_error", None)

        from services.resume.scoring import generate_tailored_latex_resume
        for field in ("original_latex", "latex_code", "editor_versions", "editor_decisions", "targeted_rewrites"):
            report.pop(field, None)
        report["latex_code"] = original_source(report)
        report["editor_revision"] = report.get("editor_revision", 0) + 1
        result = await asyncio.to_thread(generate_tailored_latex_resume, text, report, report.get("jd_text", ""), user_email=user_email)
        report["diff_changes"] = result.get("diff_changes", [])
        update_resume_report_json(report_id, user_email, report)

    except Exception as e:
        report["fixed_resume_error"] = f"Failed to process upload: {e!s}"
        update_resume_report_json(report_id, user_email, report)

    return RedirectResponse(f"/resume/{report_id}/fix", status_code=303)

DEMO_LATEX_CODE = r"""\documentclass[letterpaper,11pt]{article}
\usepackage{latexsym}
\usepackage[empty]{fullpage}
\usepackage{titlesec}
\usepackage{marvosym}
\usepackage[usenames,dvipsnames]{color}
\usepackage{verbatim}
\usepackage{enumitem}
\usepackage[hidelinks]{hyperref}
\usepackage{fancyhdr}
\usepackage[english]{babel}
\usepackage{tabularx}

\pagestyle{fancy}
\fancyhf{}
\renewcommand{\headrulewidth}{0pt}
\renewcommand{\footrulewidth}{0pt}

\addtolength{\oddsidemargin}{-0.5in}
\addtolength{\evensidemargin}{-0.5in}
\addtolength{\textwidth}{1in}
\addtolength{\topmargin}{-.5in}
\addtolength{\textheight}{1.0in}

\urlstyle{same}
\raggedbottom
\raggedright
\setlength{\tabcolsep}{0in}

\titleformat{\section}{
  \vspace{-4pt}\scshape\raggedright\large
}{}{0em}{}[\color{black}\titlerule \vspace{-5pt}]

\newcommand{\resumeItem}[1]{
  \item\small{
    {#1 \vspace{-2pt}}
  }
}

\newcommand{\resumeSubheading}[4]{
  \vspace{-2pt}\item
    \begin{tabular*}{0.97\textwidth}[t]{l@{\extracolsep{\fill}}r}
      \textbf{#1} & #2 \\
      \textit{\small#3} & \textit{\small #4} \\
    \end{tabular*}\vspace{-7pt}
}

\begin{document}

\begin{center}
    \textbf{\Huge \scshape Alex Morgan} \\ \vspace{1pt}
    \small 555-123-4567 $|$ \href{mailto:alex.morgan@example.com}{\underline{alex.morgan@example.com}} $|$ 
    \href{https://linkedin.com/in/alex-morgan}{\underline{linkedin.com/in/alex-morgan}} $|$
    \href{https://github.com/alex-morgan}{\underline{github.com/alex-morgan}}
\end{center}

\section{Professional Summary}
Senior Software Engineer with 8+ years of expertise in architecting high-throughput distributed systems, scalable microservices, and asynchronous event-driven pipelines using Python, FastAPI, PostgreSQL, and AWS.

\section{Technical Skills}
 \begin{itemize}[leftmargin=0.15in, label={}]
    \small{\item{
     \textbf{Languages}{: Python, TypeScript, Go, SQL, Bash} \\
     \textbf{Frameworks}{: FastAPI, Django, React, Next.js, Celery} \\
     \textbf{Developer Tools}{: Git, Docker, Kubernetes, Terraform, AWS, GitHub Actions} \\
     \textbf{Databases}{: PostgreSQL, Redis, DynamoDB, Elasticsearch}
    }}
 \end{itemize}

\section{Work Experience}
  \begin{itemize}[leftmargin=0.15in, label={}]
    \resumeSubheading
      {TechNova Systems}{San Francisco, CA}
      {Lead Distributed Systems Engineer}{2021 -- Present}
      \begin{itemize}
        \resumeItem{Architected high-throughput async processing pipeline with FastAPI and Kafka handling 45M daily transactions.}
        \resumeItem{Reduced API p99 latency by 42\% through Redis caching and PostgreSQL database connection pooling.}
        \resumeItem{Spearheaded automated CI/CD deployment pipelines on AWS EKS reducing production release failure rates by 65\%.}
      \end{itemize}
    \resumeSubheading
      {Apex Cloud Innovations}{Austin, TX}
      {Senior Software Engineer}{2018 -- 2021}
      \begin{itemize}
        \resumeItem{Designed and implemented resilient microservices architecture serving 2M+ active enterprise users.}
        \resumeItem{Optimized SQL query performance across distributed relational databases, cutting cloud infrastructure costs by \$180K annually.}
      \end{itemize}
  \end{itemize}

\section{Education}
  \begin{itemize}[leftmargin=0.15in, label={}]
    \resumeSubheading
      {University of California, Berkeley}{Berkeley, CA}
      {Bachelor of Science in Computer Science}{2014 -- 2018}
  \end{itemize}

\end{document}
"""

DEMO_JOB_DESCRIPTION = (
    "Staff Software Engineer working on distributed services with Python, FastAPI, Kafka, "
    "PostgreSQL, Docker and AWS. Experience with Kubernetes and gRPC preferred."
)
DEMO_DIFF_CHANGES = [
    {
        "section": "Professional Experience",
        "original": "Worked on backend microservices and improved performance of data pipelines.",
        "tailored": "Architected high-throughput async processing pipeline with FastAPI and Kafka handling 45M daily transactions.",
        "reason": "Name the tools and the transaction volume. Confirm this figure before exporting."
    },
    {
        "section": "Infrastructure & Operations",
        "original": "Helped manage AWS deployments and set up CI/CD workflows for the team.",
        "tailored": "Spearheaded automated CI/CD deployment pipelines on AWS EKS reducing production release failure rates by 65%.",
        "reason": "Describe your role in the release process and check the failure rate against your records."
    }
]

@router.api_route("/resume/demo/fix", methods=["GET", "HEAD"], response_class=HTMLResponse)
@router.api_route("/resume/fix/demo", methods=["GET", "HEAD"], response_class=HTMLResponse)
@router.api_route("/resume/{report_id}/fix", methods=["GET", "HEAD"], response_class=HTMLResponse)
def view_fixed_resume_endpoint(request: Request, report_id: str = "1"):
    user_email = (request.session.get("user_email") or "").strip().lower()
    is_demo = (
        request.url.path.endswith("/demo/fix")
        or request.url.path.endswith("/fix/demo")
        or str(report_id).lower() in ("demo", "audit")
        or request.query_params.get("demo") in ("true", "1", "audit")
        or (str(report_id) == "1" and not user_email)
    )

    if is_demo:
        report = _demo_editor()
        numeric_id = "demo"
    else:
        if not report_id.isdecimal():
            raise HTTPException(400, "Invalid report ID.")
        numeric_id = int(report_id)
        report = get_resume_report_by_id_for_user(numeric_id, user_email)
        if not report:
            raise HTTPException(404, "Report not found.")

    # Opening the workspace is read-only, including for legacy reports.
    context = editor_context(report)
    error = report.get("fixed_resume_error", "")
    if not context["draft"] and not error:
        error = "No source is available for this historical report. Please upload your PDF."
    return templates.TemplateResponse(request=request, name="resume_fix.html", context={
        "request": request, "report_id": numeric_id, "is_demo": is_demo,
        "latex_code": context["draft"], "editor_data": context,
        "target_role": report.get("target_role"), "jd_text": report.get("jd_text") or "",
        "error": error, "user_plan": "premium" if is_demo else current_user_plan(request),
    }, headers={"Cache-Control": "private, no-store"})


def _demo_editor():
    original = DEMO_LATEX_CODE
    for change in DEMO_DIFF_CHANGES:
        original = original.replace(change["tailored"].replace("%", r"\%"), change["original"])
    return {"target_role": "Staff Software Engineer", "original_latex": original,
            "jd_text": DEMO_JOB_DESCRIPTION,
            "diff_changes": DEMO_DIFF_CHANGES}


@router.post("/resume/{report_id}/editor/{action}")
def review_draft(request: Request, report_id: str, action: str, payload: dict):
    if report_id == "demo":
        report = _demo_editor()
    else:
        email = (request.session.get("user_email") or "").strip().lower()
        if not email:
            raise HTTPException(401, "Sign in to review this draft.")
        report = get_resume_report_by_id_for_user(int(report_id), email) if report_id.isdecimal() else None
        if not report:
            raise HTTPException(404, "Report not found.")
    if action == "analyze":
        before, after = payload.get("before"), payload.get("after")
        if not all(isinstance(t, str) and len(t) <= 512000 for t in (before, after)):
            raise HTTPException(422, "Invalid review text.")
        return analyze(report, before, after)
    if action == "pdf":
        rows = payload.get("rows")
        if not isinstance(rows, list) or len(rows) > 3000 or not all(
            isinstance(row, list) and len(row) == 2 and all(isinstance(x, str) for x in row) for row in rows
        ) or sum(len(row[1]) for row in rows) > 512000:
            raise HTTPException(422, "Invalid resume document.")
        try:
            return _pdf_response(printable_pdf(rows), "standard")
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
    raise HTTPException(404, "Unknown editor action.")


@router.post("/resume/{report_id}/save-latex")
async def save_latex_endpoint(request: Request, report_id: int):
    user_email = (request.session.get("user_email") or "").strip().lower()
    if not user_email:
        raise HTTPException(401, "Sign in to save changes.")
    form = await request.form()
    code = str(form.get("latex_code", ""))
    if not code.strip() or len(code.encode()) > 512000:
        raise HTTPException(422, "Enter a non-empty resume up to 512 KB.")
    try:
        decisions = json.loads(str(form.get("decisions", "{}")))
        if not isinstance(decisions, dict) or len(decisions) > 24 or not all(
            key.isdecimal() and len(key) <= 2 and value in ("accepted", "skipped") for key, value in decisions.items()
        ):
            raise ValueError()
    except ValueError:
        raise HTTPException(422, "Invalid review decisions.")
    from core.database import update_resume_draft
    return await asyncio.to_thread(update_resume_draft, report_id, user_email, code, decisions, form.get("revision"))

@router.get("/resume/{report_id}/download-latex")
def download_latex_endpoint(request: Request, report_id: int):
    user_email = (request.session.get("user_email") or "").strip().lower()
    if not user_email:
        return RedirectResponse("/login")
    report = get_resume_report_by_id_for_user(report_id, user_email)
    if not report or not editor_context(report)["draft"]:
        return RedirectResponse(f"/resume/{report_id}/fix")
    latex_code = editor_context(report)["draft"]
    raw_role = re.sub(r"[^a-zA-Z0-9_.-]+", "_", (report.get("target_role") or "resume").lower()).strip("_") or "resume"
    filename = f"{raw_role[:60]}_tailored.tex"
    return Response(
        content=latex_code,
        media_type="application/x-tex",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'}
    )

@router.api_route("/resume/compare", methods=["GET", "HEAD"], response_class=HTMLResponse)
@router.api_route("/resume/compare/demo", methods=["GET", "HEAD"], response_class=HTMLResponse)
def compare_resumes(request: Request, current_id: Optional[int] = None, previous_id: Optional[int] = None):
    log_event("page_view", "resume_compare", metadata={"current": current_id, "previous": previous_id})
    user_email = (request.session.get("user_email") or "").strip().lower()
    is_demo = request.url.path.endswith("/demo") or request.query_params.get("demo") in ("true", "1", "audit")
    
    if is_demo:
        current_report = {
            "id": 2,
            "target_role": "Staff Software Engineer",
            "company_tier": "Tier 1 Tech",
            "critical_changes_required": [],
            "scores": {
                "impact": 9.2,
                "brevity": 8.8,
                "style": 9.0,
                "skills": 9.5,
                "structure": 9.1,
            }
        }
        previous_report = {
            "id": 1,
            "target_role": "Staff Software Engineer",
            "company_tier": "Tier 1 Tech",
            "critical_changes_required": [
                "Quantify revenue and latency metrics in work experience.",
                "Consolidate legacy tech stack into relevant cloud technologies.",
            ],
            "scores": {
                "impact": 7.4,
                "brevity": 8.0,
                "style": 8.2,
                "skills": 8.5,
                "structure": 8.6,
            }
        }
        curr_scores = current_report["scores"]
        prev_scores = previous_report["scores"]
        deltas = {k: round(curr_scores[k] - prev_scores[k], 1) for k in curr_scores}
        return templates.TemplateResponse(
            request=request,
            name="resume_compare.html",
            context={
                "request": request,
                "current": current_report,
                "previous": previous_report,
                "curr_scores": curr_scores,
                "prev_scores": prev_scores,
                "deltas": deltas,
                "all_zero": False,
                "warning": "",
                "current_id": 2,
                "previous_id": 1,
            },
        )

    if not user_email:
        return RedirectResponse(url="/login")

    if not current_id or not previous_id:
        return templates.TemplateResponse(request=request, name="error.html", context={"request": request, "status_code": 400, "message": "Missing comparison IDs."}, status_code=400)

    try:
        if int(current_id) == int(previous_id):
            return templates.TemplateResponse(request=request, name="error.html", context={"request": request, "status_code": 400, "message": "Cannot compare a report with itself."}, status_code=400)
    except ValueError:
        return templates.TemplateResponse(request=request, name="error.html", context={"request": request, "status_code": 400, "message": "Invalid IDs provided."}, status_code=400)

    current_report = get_resume_report_by_id_for_user(current_id, user_email)
    previous_report = get_resume_report_by_id_for_user(previous_id, user_email)

    if not current_report or not previous_report:
        return templates.TemplateResponse(
            request=request,
            name="error.html",
            context={
                "request": request,
                "status_code": 404,
                "requested_path": request.url.path,
                "message": "One or both reports not found or access denied.",
            },
            status_code=404,
        )

    curr_scores = current_report.get("scores", {}) or current_report.get("score", {})
    prev_scores = previous_report.get("scores", {}) or previous_report.get("score", {})

    deltas = {}
    for k in curr_scores.keys():
        if k in prev_scores:
            try:
                deltas[k] = round(float(curr_scores[k] or 0) - float(prev_scores[k] or 0), 1)
            except Exception:
                deltas[k] = 0.0

    warning = ""
    if current_report.get("target_role") != previous_report.get("target_role"):
        warning = "Roles differ ({} vs {}). Evaluation weights might not be comparable.".format(
            current_report.get("target_role") or "Generic", previous_report.get("target_role") or "Generic"
        )
    
    tier_a = current_report.get("company_tier", "General") or "General"
    tier_b = previous_report.get("company_tier", "General") or "General"
    if tier_a != tier_b:
        tier_warning = f"Company Tiers differ ({tier_a} vs {tier_b}). Evaluation weights are calibrated to different bars."
        warning = (warning + " " + tier_warning) if warning else tier_warning

    return templates.TemplateResponse(
        request=request,
        name="resume_compare.html",
        context={
            "request": request,
            "current": current_report,
            "previous": previous_report,
            "curr_scores": curr_scores,
            "prev_scores": prev_scores,
            "deltas": deltas,
            "warning": warning,
            "all_zero": all(d == 0.0 for d in deltas.values()) if deltas else False,
            "user_plan": current_user_plan(request),
        }
    )


@router.api_route("/resume/demo", methods=["GET", "HEAD"], response_class=HTMLResponse)
def view_dashboard_demo(request: Request):
    demo_report = {
        "id": 1,
        "target_role": "Staff Software Engineer",
        "company_tier": "Tier 1 Tech",
        "region": "US",
        "jd_text": DEMO_JOB_DESCRIPTION,
        "scores": {
            "Overall": 8.7,
            "ATS": 9.2,
            "Status": "Strong Candidate",
        },
        "keyword_coverage": 88,
        "job_match_percent": 91,
        "critical_changes_required": [
            "Show the transaction volume of the processing pipeline and explain which part you designed.",
            "Describe how the release workflow changed and check the failure rate before and after deployment.",
        ],
        "recruiter_simulation": {
            "first_impression": "Highly qualified technical lead with demonstrated architectural ownership and team leadership.",
            "likely_outcome": "Fast-track to technical screening and onsite system design interview.",
            "strengths": [
                "Proven track record scaling microservices and distributed database systems.",
                "Demonstrated mentorship and cross-functional leadership.",
            ],
            "risks": [
                "Detailed infrastructure cost optimization metrics could be highlighted more prominently.",
            ],
        },
        "benchmarking": {
            "matched_requirements": 9,
            "total_requirements": 10,
            "percentile": 92,
            "summary": "Exceeds the 90th percentile bar for Tier 1 engineering candidates.",
            "missing_critical": [],
        },
        "link_validation": [
            {
                "url": "https://github.com/alex-morgan",
                "status": "valid (200 OK)",
                "note": "Verified active open source profile",
            },
            {
                "url": "https://linkedin.com/in/alex-morgan",
                "status": "valid (200 OK)",
                "note": "Professional profile verified",
            },
        ],
        "evidence": [
            {"category": change["section"], "snippet": change["original"], "issue": change["reason"]}
            for change in DEMO_DIFF_CHANGES
        ],
        "keyword_gaps": [
            {
                "keyword": "Kubernetes",
                "reason": "The role mentions Kubernetes. If you managed workloads on Amazon EKS, describe the Kubernetes tasks you performed.",
                "priority": "High",
                "estimated_score_gain": 0.4,
            },
            {
                "keyword": "gRPC",
                "reason": "The role prefers gRPC experience. Include it only if you used it in a service you can discuss.",
                "priority": "Medium",
                "estimated_score_gain": 0.3,
            },
        ],
        "targeted_rewrites": [
            {
                "before": change["original"],
                "after": change["tailored"],
                "why": change["reason"],
                "matched_keywords": [
                    tool for tool in ("FastAPI", "Kafka", "AWS", "EKS", "CI/CD") if tool in change["tailored"]
                ],
            }
            for change in DEMO_DIFF_CHANGES
        ],
        "quantification_suggestions": [
            {
                "before": DEMO_DIFF_CHANGES[1]["original"],
                "after": DEMO_DIFF_CHANGES[1]["tailored"],
                "metric_hint": "Compare failed releases divided by total releases over two comparable periods.",
            },
        ],
        "interview_questions": [
            "How did you design your high-throughput caching tier to prevent cache stampedes under peak traffic?",
            "Can you walk through a time you resolved a major production incident involving distributed state reconciliation?",
        ],
        "region_advice": [
            "Format dates consistently in MM/YYYY format for US ATS systems.",
            "Keep length strictly to 1 or 2 pages based on years of relevant experience.",
        ],
        "alternative_fits": [
            {
                "role": "Principal Systems Architect",
                "tier": "Tier 1 Tech",
                "score": 8.4,
                "match": 86,
                "summary": "Strong systems design alignment; emphasize multi-year infrastructure strategy.",
            },
        ],
        "latex_code": "% Tailored resume...",
        "resume_text": "Alex Morgan\nStaff Software Engineer...",
    }
    
    version_history = [
        {
            "id": 1,
            "target_role": "Staff Software Engineer",
            "overall": 8.7,
            "ats": 9.2,
            "keyword_coverage": 88,
            "status": "Reviewed",
            "timestamp": "Today",
        }
    ]
    
    return templates.TemplateResponse(request=request, name="dashboard.html", context={
        "request": request,
        "report": demo_report,
        "is_sample_report": True,
        "resume_versions": version_history,
        "progress": {
            "resume_runs_7d": 4,
            "resume_avg_7d": 8.7,
            "coding_submissions_7d": 12,
            "coding_accept_rate_7d": 83.3,
            "active_days_7d": 5,
            "current_streak_days": 3,
            "next_action": "Complete technical mock interview (15 min).",
        },
        "analysis_inputs": {
            "target_role": "Staff Software Engineer",
            "seniority": "Senior / Staff",
            "region": "US",
            "has_job_description": True,
        },
    }, headers={"Cache-Control": "public, s-maxage=60, stale-while-revalidate=300"} if not request.session.get("user_email") else None)


@router.api_route("/resume/ats-resume-format", methods=["GET", "HEAD"], response_class=HTMLResponse)
def ats_format_guide(request: Request):
    return templates.TemplateResponse(request=request, name="ats_format.html", context={"request": request})


@router.api_route("/resume/tailor-resume-to-job-description", methods=["GET", "HEAD"], response_class=HTMLResponse)
def tailor_resume_guide(request: Request):
    return templates.TemplateResponse(request=request, name="tailor_resume.html", context={"request": request})


@router.api_route("/resume/project-description-examples", methods=["GET", "HEAD"], response_class=HTMLResponse)
def project_bullets_guide(request: Request):
    return templates.TemplateResponse(request=request, name="project_bullets.html", context={"request": request})


@router.api_route("/resume/summary-for-freshers", methods=["GET", "HEAD"], response_class=HTMLResponse)
def fresher_summary_guide(request: Request):
    return templates.TemplateResponse(request=request, name="fresher_summary.html", context={"request": request})


@router.api_route("/resume/sql-project", methods=["GET", "HEAD"], response_class=HTMLResponse)
def sql_project_guide(request: Request):
    return templates.TemplateResponse(request=request, name="sql_project.html", context={"request": request})


@router.api_route("/resume/for-freshers", methods=["GET", "HEAD"], response_class=HTMLResponse)
def fresher_resume_guide(request: Request):
    return templates.TemplateResponse(request=request, name="resume_freshers.html", context={"request": request})


@router.get("/resume/{report_id}", response_class=HTMLResponse)
def view_dashboard_by_id(request: Request, report_id: int):
    user_email = (request.session.get("user_email") or "").strip().lower()
    report = get_resume_report_by_id_for_user(report_id, user_email)
    if not report:
         return templates.TemplateResponse(
             request=request,
             name="error.html",
             context={
                 "request": request,
                 "status_code": 404,
                 "requested_path": request.url.path,
                 "message": "Report not found or access denied.",
             },
             status_code=404,
         )
         
    report["id"] = report_id
         
    # Mimic dashboard variables setup from /upload
    version_history = []
    try:
        version_history = get_recent_resume_runs_for_user(user_email, limit=10)
    except Exception:
        version_history = request.session.get("resume_versions", [])

    return templates.TemplateResponse(request=request, name="dashboard.html", context={
        "request": request,
        "report": report,
        "resume_versions": version_history,
        "user_plan": current_user_plan(request),
        "progress": safe_user_progress_summary(user_email),
        "analysis_inputs": {
            "target_role": report.get("target_role"),
            "seniority": report.get("seniority", ""),
            "region": report.get("region", "US"),
            "has_job_description": bool(report.get("jd_text", "").strip()),
        },
    })

@router.post("/resume/{report_id}/test_fit", response_class=RedirectResponse)
def test_fit_endpoint(
    request: Request,
    report_id: int,
    target_role: str = Form(...),
    company_tier: str = Form("General"),
    jd_text: str = Form("")
):
    user_email = (request.session.get("user_email") or "").strip().lower()
    if not user_email:
        return RedirectResponse("/login")
        
    report = get_resume_report_by_id_for_user(report_id, user_email)
    if not report:
        raise HTTPException(status_code=404, detail="Report not found or access denied.")
        
    fits = report.get("alternative_fits", [])
    if len(fits) >= 5:
        report["multi_fit_error"] = "Maximum 5 role comparisons per report. Remove one to add another."
        update_resume_report_json(report_id, user_email, report)
        return RedirectResponse(f"/resume/{report_id}#tab-multirole", status_code=303)
        
    existing = [f.get("role", "").lower() for f in fits]
    if target_role.lower() in existing:
        report["multi_fit_error"] = "This role is already in your comparison list."
        update_resume_report_json(report_id, user_email, report)
        return RedirectResponse(f"/resume/{report_id}#tab-multirole", status_code=303)

    resume_text = report.get("resume_text", "")
    if not resume_text:
        report["multi_fit_error"] = "Resume text unavailable. Re-upload required."
        update_resume_report_json(report_id, user_email, report)
        return RedirectResponse(f"/resume/{report_id}#tab-multirole", status_code=303)

    from services.resume.scoring import score_resume_lightweight
    result = score_resume_lightweight(
        resume_text, jd_text, target_role, company_tier,
        seniority=report.get("seniority", ""), region=report.get("region", "US"), layout=report.get("layout"),
    )
    
    fit_entry = {
        "role": target_role,
        "tier": company_tier,
        "score": result.get("score", 0.0),
        "match": result.get("match_percent", 0),
        "summary": result.get("summary", ""),
        "timestamp": int(time.time())
    }
    fits.append(fit_entry)
    report["alternative_fits"] = fits
    report.pop("multi_fit_error", None)
    update_resume_report_json(report_id, user_email, report)
    
    return RedirectResponse(f"/resume/{report_id}", status_code=303)

@router.post("/resume/{report_id}/test_fit/remove/{index}", response_class=RedirectResponse)
def remove_fit_endpoint(request: Request, report_id: int, index: int):
    user_email = (request.session.get("user_email") or "").strip().lower()
    if not user_email:
        return RedirectResponse("/login")

    report = get_resume_report_by_id_for_user(report_id, user_email)
    if not report:
        raise HTTPException(status_code=404, detail="Report not found or access denied.")
        
    fits = report.get("alternative_fits", [])
    if 0 <= index < len(fits):
        fits.pop(index)
        report["alternative_fits"] = fits
        update_resume_report_json(report_id, user_email, report)
        
    return RedirectResponse(f"/resume/{report_id}", status_code=303)


@router.post("/resume/saved/{resume_id}/delete")
def delete_saved_resume_endpoint(request: Request, resume_id: int):
    user_email = (request.session.get("user_email") or "").strip().lower()
    if not user_email:
        return RedirectResponse("/login")
    delete_user_saved_resume(resume_id, user_email)
    try:
        from db.repositories.vectors import delete_document_chunks

        delete_document_chunks("resume", f"resume:{resume_id}", user_email=user_email)
    except Exception:
        pass
    accept = request.headers.get("accept", "")
    if "application/json" in accept:
        return JSONResponse({"status": "success", "message": "Saved resume deleted successfully."})
    return RedirectResponse("/resume", status_code=303)


@router.get("/resume/saved/{resume_id}")
def get_saved_resume_endpoint(request: Request, resume_id: int):
    user_email = (request.session.get("user_email") or "").strip().lower()
    if not user_email:
        return JSONResponse({"status": "error", "message": "Not authenticated"}, status_code=401)
    saved = get_saved_resume_by_id(resume_id, user_email)
    if not saved:
        return JSONResponse({"status": "error", "message": "Saved resume not found"}, status_code=404)
    return JSONResponse({"status": "success", "resume": saved})


# INTERVIEW PAGE
