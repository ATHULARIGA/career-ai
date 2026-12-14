"""Safe, on-demand LaTeX compilation for the resume preview.

The production worker should provide a Tectonic binary through TECTONIC_BIN.
Compilation is isolated in a temporary directory, runs in untrusted mode, and
is removed immediately after the PDF bytes are read.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import urllib.request
import urllib.error
import json
from urllib.parse import urlparse
from pathlib import Path


class LatexCompileError(RuntimeError):
    pass


def compile_latex_pdf(source: str, timeout_seconds: int = 30) -> bytes:
    if not source or r"\begin{document}" not in source or r"\end{document}" not in source:
        raise LatexCompileError("The LaTeX source is incomplete.")

    # Keep the hosted worker as a safe production default. The environment
    # variable can still override it for staging or a private deployment.
    configured_url = os.environ.get("LATEX_COMPILE_SERVICE_URL", "").strip().rstrip("/")
    # Keep production pointed at the deployed worker even if an old value was
    # saved in the hosting dashboard (for example, with /compile duplicated).
    worker_url = configured_url or "https://resumate-latex-worker.onrender.com"
    if worker_url.endswith("/compile"):
        worker_url = worker_url[: -len("/compile")].rstrip("/")
    if urlparse(worker_url).hostname not in {
        "resumate-latex-worker.onrender.com",
        "localhost",
        "127.0.0.1",
    }:
        worker_url = "https://resumate-latex-worker.onrender.com"
    if worker_url:
        request = urllib.request.Request(
            f"{worker_url}/compile",
            data=json.dumps({"source": source}).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {os.environ.get('LATEX_COMPILE_SERVICE_TOKEN', '')}",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
                if response.status != 200:
                    raise LatexCompileError("The LaTeX compile worker rejected the source.")
                return response.read()
        except (urllib.error.URLError, TimeoutError) as exc:
            raise LatexCompileError("The LaTeX compile worker is unavailable.") from exc

    binary = os.environ.get("TECTONIC_BIN") or shutil.which("tectonic")
    if not binary:
        raise LatexCompileError("LaTeX compilation is not available on this worker.")

    with tempfile.TemporaryDirectory(prefix="resumate-tex-") as temp_dir:
        workdir = Path(temp_dir)
        tex_path = workdir / "resume.tex"
        tex_path.write_text(source, encoding="utf-8")
        try:
            result = subprocess.run(
                [binary, "--untrusted", "--outdir", str(workdir), str(tex_path)],
                cwd=workdir,
                capture_output=True,
                text=True,
                timeout=timeout_seconds,
                check=False,
                env={"PATH": os.environ.get("PATH", ""), "HOME": str(workdir)},
            )
        except subprocess.TimeoutExpired as exc:
            raise LatexCompileError("LaTeX compilation timed out.") from exc
        if result.returncode != 0:
            detail = (result.stderr or result.stdout or "Compilation failed.").strip()
            raise LatexCompileError(detail[-1200:])
        pdf_path = workdir / "resume.pdf"
        if not pdf_path.exists():
            raise LatexCompileError("The compiler did not produce a PDF.")
        return pdf_path.read_bytes()
