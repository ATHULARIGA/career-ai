
import asyncio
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
from services.resume.latex_compile import LatexCompileError, compile_latex_pdf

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
    # Prefer the tailored source, but never let an invalid generated rewrite
    # prevent the user from seeing their complete uploaded resume. This also
    # protects legacy reports whose generated LaTeX predates the compiler.
    sources = []
    for candidate in (report.get("latex_code"), report.get("original_latex")):
        candidate = (candidate or "").strip()
        if candidate and candidate not in sources:
            sources.append(candidate)
    if not sources:
        raise HTTPException(status_code=422, detail="The saved resume has no LaTeX source.")
    last_error = None
    for source in sources:
        try:
            pdf = compile_latex_pdf(source)
            break
        except LatexCompileError as exc:
            last_error = exc
    else:
        raise HTTPException(status_code=503, detail=str(last_error)) from last_error
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": "inline; filename=resume-preview.pdf", "Cache-Control": "private, no-store"},
    )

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
) -> tuple[str, str, str]:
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
        return text, raw_latex, target_role

    if source_type == "latex" or (latex_code.strip() and not has_file):
        raw_latex = latex_code.strip()
        if not raw_latex:
            raise ValueError("Pasted LaTeX code cannot be empty.")
        text = extract_text_from_latex(raw_latex)
        if len(text.strip()) < 30:
            raise ValueError("Could not extract enough readable text from the pasted LaTeX code.")
        if should_save:
            save_user_resume(user_email, resume_title.strip() or target_role.strip() or "LaTeX Resume", "latex", raw_latex, target_role)
        return text, raw_latex, target_role

    if not has_file:
        raise ValueError("Please select a file to upload, paste your LaTeX code, or select a saved resume.")

    filename = (file.filename or "").lower()
    from core.helpers import read_upload_bounded
    content = await read_upload_bounded(file, MAX_UPLOAD_BYTES)

    if filename.endswith(".tex"):
        raw_latex = content.decode("utf-8", errors="ignore")
        text = extract_text_from_latex(raw_latex)
        if should_save:
            save_user_resume(user_email, resume_title.strip() or file.filename or target_role.strip() or "LaTeX Resume", "latex", raw_latex, target_role)
        return text, raw_latex, target_role

    if filename.endswith(".pdf"):
        content_type = (file.content_type or "").lower()
        if content_type and content_type not in ("application/pdf", "application/x-pdf", "binary/octet-stream"):
            raise ValueError("Invalid file type. Please upload a PDF.")
        text = extract_text(file.filename, content)
        if should_save:
            save_user_resume(user_email, resume_title.strip() or file.filename or target_role.strip() or "PDF Resume", "pdf_text", text, target_role)
        return text, "", target_role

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
        text, raw_latex, target_role = await _extract_resume_input(
            source_type, saved_resume_id, latex_code, save_resume, resume_title, target_role, user_email, file
        )
        if not text.strip():
            raise ValueError("Could not extract readable text from your resume. Please check the content.")

        final_jd = await asyncio.to_thread(_resolve_job_description, request, job_description, job_link)
        if user_email:
            def _index_resume_safe():
                try:
                    from services.rag.ingest import index_user_document

                    index_user_document(
                        user_email=user_email,
                        source_type="resume",
                        source_id=f"resume:{saved_resume_id or 'latest'}",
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
            user_email=user_email,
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
            fallback_used=False,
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
            "has_job_description": bool(job_description.strip()),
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
         return templates.TemplateResponse(request=request, name="error.html", context={"request": request, "message": "Report not found or access denied."}, status_code=404)
         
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
        
    from services.resume.scoring import (
        generate_resume_rewrite,
        generate_tailored_latex_resume,
    )
    jd_text = report.get("jd_text", "")
    tailored_result = generate_tailored_latex_resume(resume_text, report, jd_text, user_email=user_email)
    fixed_md = generate_resume_rewrite(resume_text, report)
    
    report["latex_code"] = tailored_result.get("latex_code", "")
    report["diff_changes"] = tailored_result.get("diff_changes", [])
    report["changes_summary"] = tailored_result.get("changes_summary", "")
    report["fixed_resume_md"] = fixed_md
    report.pop("fixed_resume_error", None)
    update_resume_report_json(report_id, user_email, report)
    
    return RedirectResponse(f"/resume/{report_id}/fix", status_code=303)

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

        text = await asyncio.to_thread(extract_text, file.filename, content)
        if not text.strip():
            report["fixed_resume_error"] = "Could not extract text from the uploaded PDF. Make sure it's not a scanned image."
            update_resume_report_json(report_id, user_email, report)
            return RedirectResponse(f"/resume/{report_id}/fix", status_code=303)

        # Save the extracted text so future calls work without re-uploading
        report["resume_text"] = text
        report.pop("fixed_resume_error", None)

        from services.resume.scoring import (
            generate_resume_rewrite,
            generate_tailored_latex_resume,
        )
        jd_text = report.get("jd_text", "")
        tailored_result = await asyncio.to_thread(generate_tailored_latex_resume, text, report, jd_text, user_email=user_email)
        fixed_md = await asyncio.to_thread(generate_resume_rewrite, text, report)

        report["latex_code"] = tailored_result.get("latex_code", "")
        report["diff_changes"] = tailored_result.get("diff_changes", [])
        report["changes_summary"] = tailored_result.get("changes_summary", "")
        report["fixed_resume_md"] = fixed_md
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

DEMO_DIFF_CHANGES = [
    {
        "section": "Professional Experience",
        "original": "Worked on backend microservices and improved performance of data pipelines.",
        "tailored": "Architected high-throughput async processing pipeline with FastAPI and Kafka handling 45M daily transactions, reducing p99 latency by 42%.",
        "reason": "Quantified scale (45M transactions) and measured impact (42% latency reduction) aligning with Staff Engineer requirements."
    },
    {
        "section": "Infrastructure & Operations",
        "original": "Helped manage AWS deployments and set up CI/CD workflows for the team.",
        "tailored": "Spearheaded automated CI/CD deployment pipelines on AWS EKS with Kubernetes and Terraform, reducing production release failure rates by 65%.",
        "reason": "Incorporated essential JD keywords (AWS EKS, Kubernetes, Terraform) and quantified production stability metrics."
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
        return templates.TemplateResponse(request=request, name="resume_fix.html", context={
            "request": request,
            "report_id": 1,
            "is_demo": True,
            "fixed_md": "# Alex Morgan\nStaff Software Engineer",
            "latex_code": DEMO_LATEX_CODE,
            "diff_changes": DEMO_DIFF_CHANGES,
            "changes_summary": "Surgically aligned bullet points with Staff Software Engineer specifications while preserving verified employment history.",
            "target_role": "Staff Software Engineer",
            "jd_text": "Sample Job Description for Staff Software Engineer requiring distributed systems, FastAPI, and Kubernetes.",
            "warning": "",
            "error": "",
            "user_plan": "premium"
        })

    try:
        numeric_id = int(report_id)
    except ValueError:
        return templates.TemplateResponse(request=request, name="error.html", context={"request": request, "message": "Invalid report ID."}, status_code=400)

    report = get_resume_report_by_id_for_user(numeric_id, user_email)
    if not report:
         return templates.TemplateResponse(request=request, name="error.html", context={"request": request, "message": "Report not found or access denied."}, status_code=404)
         
    fixed_md = report.get("fixed_resume_md", "")
    latex_code = report.get("latex_code", "")
    diff_changes = report.get("diff_changes", [])
    changes_summary = report.get("changes_summary", "")
    target_role = report.get("target_role", "")
    jd_text = report.get("jd_text", "")
    error = report.get("fixed_resume_error", "")
    showing_original = False
    blocked_placeholder = False

    # No tailoring changes means there is nothing to synthesize: show the exact
    # original LaTeX the user uploaded instead of a rewritten approximation.
    original_latex = (report.get("original_latex") or "").strip()
    if not diff_changes and original_latex:
        try:
            from services.resume.scoring import latex_preserves_resume_identity
            if report.get("resume_text") and not latex_preserves_resume_identity(original_latex, report.get("resume_text", "")):
                original_latex = ""
        except Exception:
            pass
    if not diff_changes and original_latex:
        latex_code = original_latex
        showing_original = True

    # Never display a known demo/placeholder resume as if it belonged to the user.
    if any(marker in latex_code.lower() for marker in ("email@example.com", "linkedin.com/in/profile", "github.com/profile")):
        latex_code = ""
        fixed_md = ""
        blocked_placeholder = True
        error = "The saved resume output contains placeholder content. Re-upload your actual PDF resume to rebuild it from your own data."

    # Regenerate when the stored output is missing, legacy, or does not preserve the
    # candidate identity from the uploaded resume. Never treat generated LaTeX as the
    # user's original source.
    if report.get("resume_text") and "placeholder content" not in error:
        try:
            from services.resume.scoring import (
                generate_resume_rewrite,
                generate_tailored_latex_resume,
                latex_preserves_resume_identity,
            )
            resume_text = report.get("resume_text", "")
            needs_generation = (
                not latex_code
                or not latex_preserves_resume_identity(latex_code, resume_text)
            )
            tailored_result = (
                generate_tailored_latex_resume(resume_text, report, jd_text, user_email=user_email)
                if needs_generation
                else {"latex_code": latex_code, "diff_changes": diff_changes, "changes_summary": changes_summary}
            )
            fixed_md = generate_resume_rewrite(resume_text, report)

            report["latex_code"] = tailored_result.get("latex_code", "")
            report["diff_changes"] = tailored_result.get("diff_changes", [])
            report["changes_summary"] = tailored_result.get("changes_summary", "")
            report["fixed_resume_md"] = fixed_md
            update_resume_report_json(numeric_id, user_email, report)

            latex_code = report["latex_code"]
            diff_changes = report["diff_changes"]
            changes_summary = report["changes_summary"]
            fixed_md = report["fixed_resume_md"]
        except Exception as gen_err:
            logger.warning("Auto tailoring in view_fixed_resume failed: %s", gen_err)

    warning = ""
    if not fixed_md and not latex_code and not error:
        warning = "Resume optimization not generated yet. Click Generate Tailored LaTeX Resume to create your tailored ATS resume."
         
    return templates.TemplateResponse(request=request, name="resume_fix.html", context={
         "request": request,
         "report_id": numeric_id,
         "fixed_md": fixed_md,
         "resume_text": report.get("resume_text", ""),
         "latex_code": latex_code,
         "diff_changes": diff_changes,
         "changes_summary": changes_summary,
         "target_role": target_role,
         "jd_text": jd_text,
         "warning": warning,
         "error": error,
         "showing_original": showing_original,
         "blocked_placeholder": blocked_placeholder,
         "user_plan": current_user_plan(request)
    })

@router.post("/resume/{report_id}/save-latex")
async def save_latex_endpoint(request: Request, report_id: int):
    user_email = (request.session.get("user_email") or "").strip().lower()
    if not user_email:
        return JSONResponse({"status": "error", "message": "Not authenticated"}, status_code=401)
    report = get_resume_report_by_id_for_user(report_id, user_email)
    if not report:
        return JSONResponse({"status": "error", "message": "Report not found"}, status_code=404)
    form = await request.form()
    latex_code = str(form.get("latex_code", ""))
    if not latex_code.strip():
        return JSONResponse({"status": "error", "message": "LaTeX code cannot be empty"}, status_code=400)
    report["latex_code"] = latex_code
    update_resume_report_json(report_id, user_email, report)
    return JSONResponse({"status": "success", "message": "LaTeX changes saved successfully"})

@router.get("/resume/{report_id}/download-latex")
def download_latex_endpoint(request: Request, report_id: int):
    user_email = (request.session.get("user_email") or "").strip().lower()
    if not user_email:
        return RedirectResponse("/login")
    report = get_resume_report_by_id_for_user(report_id, user_email)
    if not report or not report.get("latex_code"):
        return RedirectResponse(f"/resume/{report_id}/fix")
    latex_code = report.get("latex_code", "")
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
        return templates.TemplateResponse(request=request, name="error.html", context={"request": request, "message": "Missing comparison IDs."}, status_code=400)

    try:
        if int(current_id) == int(previous_id):
            return templates.TemplateResponse(request=request, name="error.html", context={"request": request, "message": "Cannot compare a report with itself."}, status_code=400)
    except ValueError:
        return templates.TemplateResponse(request=request, name="error.html", context={"request": request, "message": "Invalid IDs provided."}, status_code=400)

    current_report = get_resume_report_by_id_for_user(current_id, user_email)
    previous_report = get_resume_report_by_id_for_user(previous_id, user_email)

    if not current_report or not previous_report:
        return templates.TemplateResponse(request=request, name="error.html", context={"request": request, "message": "One or both reports not found or access denied."}, status_code=404)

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
        "jd_text": "Sample Job Description for Staff Software Engineer role requiring distributed architecture, Python, and cloud services.",
        "scores": {
            "Overall": 8.7,
            "ATS": 9.2,
            "Status": "Strong Candidate",
        },
        "keyword_coverage": 88,
        "job_match_percent": 91,
        "critical_changes_required": [
            "Quantify revenue and latency metrics in your recent technical leadership projects.",
            "Consolidate legacy tech stack into modern cloud-native frameworks.",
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
            {
                "category": "Impact",
                "snippet": "Architected low-latency caching tier serving 50M requests/day.",
                "issue": "Add specific p99 latency reduction percentage to highlight performance gain.",
            },
            {
                "category": "Brevity",
                "snippet": "Responsible for managing and organizing quarterly technical sprint planning.",
                "issue": "Replace passive phrasing with active ownership: 'Led quarterly roadmap planning for 14 engineers.'",
            },
        ],
        "keyword_gaps": [
            {
                "keyword": "Kubernetes",
                "reason": "Crucial container orchestration keyword listed in target job requirements.",
                "priority": "High",
                "estimated_score_gain": 0.4,
            },
            {
                "keyword": "gRPC",
                "reason": "Primary inter-service communication protocol mentioned in the role description.",
                "priority": "Medium",
                "estimated_score_gain": 0.3,
            },
        ],
        "targeted_rewrites": [
            {
                "before": "Helped improve data processing speed across internal analytics pipelines.",
                "after": "Engineered distributed streaming pipeline with Apache Kafka, accelerating ETL throughput by 3.4x.",
                "why": "Demonstrates specific technologies, scale, and measurable performance enhancement.",
                "matched_keywords": ["Apache Kafka", "Streaming", "ETL"],
            },
        ],
        "quantification_suggestions": [
            {
                "before": "Reduced server infrastructure costs through cloud optimization.",
                "after": "Reduced annualized AWS expenditure by $180,000 via auto-scaling and spot instances.",
                "metric_hint": "Financial ROI / Dollar savings",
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


@router.get("/resume/{report_id}", response_class=HTMLResponse)
def view_dashboard_by_id(request: Request, report_id: int):
    user_email = (request.session.get("user_email") or "").strip().lower()
    report = get_resume_report_by_id_for_user(report_id, user_email)
    if not report:
         return templates.TemplateResponse(request=request, name="error.html", context={"request": request, "message": "Report not found or access denied."}, status_code=404)
         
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
    result = score_resume_lightweight(resume_text, jd_text, target_role, company_tier)
    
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
