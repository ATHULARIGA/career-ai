FROM python:3.12-slim

ARG TECTONIC_VERSION=0.17.0

RUN apt-get update \
    && apt-get install -y --no-install-recommends curl ca-certificates libfontconfig1 libharfbuzz0b \
    && curl -fsSL "https://github.com/tectonic-typesetting/tectonic/releases/download/tectonic%40${TECTONIC_VERSION}/tectonic-${TECTONIC_VERSION}-x86_64-unknown-linux-gnu.tar.gz" \
       | tar -xz -C /usr/local/bin \
    && chmod +x /usr/local/bin/tectonic \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
ENV TECTONIC_HOME=/opt/tex-cache
# Prime the package and format cache at build time. Each request still gets
# a separate, disposable directory for the source, log and resulting PDF.
RUN useradd --system --create-home compiler && mkdir -p /opt/tex-cache && chown compiler /opt/tex-cache
COPY latex_worker/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY latex_worker/app.py ./app.py
USER compiler
RUN cd /tmp && printf '%s\n' '\documentclass{article}' \
    '\usepackage{geometry,enumitem,titlesec,helvet,hyperref,fancyhdr,tabularx,babel,latexsym,fullpage,marvosym}' \
    '\begin{document}Resume\end{document}' > warmup.tex && HOME=$TECTONIC_HOME tectonic --untrusted warmup.tex

ENV PYTHONUNBUFFERED=1
EXPOSE 8000
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]
