import os
import secrets
import subprocess
import tempfile
import logging
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel

app = FastAPI(title="ResuMate LaTeX Compile Worker")
logger = logging.getLogger("uvicorn.error")


class CompileRequest(BaseModel):
    source: str


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/compile")
def compile_resume(payload: CompileRequest, authorization: str | None = Header(default=None)):
    expected = os.environ.get("LATEX_COMPILE_WORKER_TOKEN", "")
    if not expected or not authorization or not secrets.compare_digest(authorization, f"Bearer {expected}"):
        raise HTTPException(status_code=401, detail="Unauthorized")
    source = payload.source
    if len(source.encode("utf-8")) > 512_000 or r"\begin{document}" not in source or r"\end{document}" not in source:
        raise HTTPException(status_code=400, detail="Invalid LaTeX source")
    binary = os.environ.get("TECTONIC_BIN", "tectonic")
    with tempfile.TemporaryDirectory(prefix="resumate-worker-") as folder:
        root = Path(folder)
        tex = root / "resume.tex"
        tex.write_text(source, encoding="utf-8")
        try:
            result = subprocess.run(
                [binary, "--untrusted", "--outdir", str(root), str(tex)],
                cwd=root,
                capture_output=True,
                text=True,
                timeout=30,
                check=False,
                env={"PATH": os.environ.get("PATH", ""), "HOME": str(root)},
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise HTTPException(status_code=503, detail="LaTeX compiler unavailable or timed out") from exc
        if result.returncode != 0 or not (root / "resume.pdf").exists():
            detail = (result.stderr or result.stdout or "Compilation failed").strip()
            logger.error("LaTeX compilation failed (exit %s): %s", result.returncode, detail[-2000:])
            raise HTTPException(status_code=422, detail=detail[-1200:])
        return Response((root / "resume.pdf").read_bytes(), media_type="application/pdf")
