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
from pathlib import Path


class LatexCompileError(RuntimeError):
    pass


def compile_latex_pdf(source: str, timeout_seconds: int = 30) -> bytes:
    if not source or r"\begin{document}" not in source or r"\end{document}" not in source:
        raise LatexCompileError("The LaTeX source is incomplete.")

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
