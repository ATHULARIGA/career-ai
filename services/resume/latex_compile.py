"""Safe, on-demand LaTeX compilation for the resume preview.

The production worker should provide a Tectonic binary through TECTONIC_BIN.
Compilation is isolated in a temporary directory, runs in untrusted mode, and
is removed immediately after the PDF bytes are read.
"""

from __future__ import annotations

import os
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

    if len(source.encode()) > 512_000:
        raise LatexCompileError("LaTeX source exceeds 512 KB.")

    # Run locally only on explicitly provisioned hosts. Never send a resume
    # to a default URL after an invalid configuration or missing credentials.
    binary = os.environ.get("TECTONIC_BIN")
    if not binary:
        token = os.environ.get("LATEX_COMPILE_SERVICE_TOKEN", "").strip()
        worker = os.environ.get("LATEX_COMPILE_SERVICE_URL", "").strip().rstrip("/")
        worker = worker or "https://resumate-latex-worker.onrender.com"
        parts = urlparse(worker)
        local = parts.hostname in {"localhost", "127.0.0.1"}
        if not token or not (local or (parts.scheme == "https" and parts.hostname == "resumate-latex-worker.onrender.com")):
            raise LatexCompileError("LaTeX worker is not configured.")
        request = urllib.request.Request(
            f"{parts.scheme}://{parts.netloc}/compile",
            data=json.dumps({"source": source}).encode(),
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {token}"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
                pdf = response.read(12_000_001)
                if response.status != 200 or not pdf.startswith(b"%PDF-") or len(pdf) > 12_000_000:
                    raise LatexCompileError("The worker did not produce a valid PDF.")
                return pdf
        except urllib.error.HTTPError as exc:
            if exc.code == 422:
                raise LatexCompileError("LaTeX compilation failed. Check the source and packages.") from exc
            if exc.code in (401, 403):
                raise LatexCompileError("LaTeX worker authentication failed.") from exc
            raise LatexCompileError("The LaTeX worker is unavailable.") from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise LatexCompileError("The LaTeX worker is unavailable.") from exc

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
                env={"PATH": os.environ.get("PATH", ""), "HOME": os.environ.get("TECTONIC_HOME") or str(workdir)},
            )
        except OSError as exc:
            raise LatexCompileError("The configured LaTeX compiler is unavailable.") from exc
        except subprocess.TimeoutExpired as exc:
            raise LatexCompileError("LaTeX compilation timed out.") from exc
        if result.returncode != 0:
            raise LatexCompileError("LaTeX compilation failed. Check the source and packages.")
        pdf_path = workdir / "resume.pdf"
        if not pdf_path.exists():
            raise LatexCompileError("The compiler did not produce a PDF.")
        return pdf_path.read_bytes()
