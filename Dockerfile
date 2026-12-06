# OSINT//FR — image autonome (amd64 / arm64 : PC, Mac, Raspberry Pi, VPS)
FROM python:3.12-slim AS build
RUN apt-get update && apt-get install -y --no-install-recommends build-essential \
    && rm -rf /var/lib/apt/lists/*
RUN python -m venv /venv
ENV PATH=/venv/bin:$PATH PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
COPY requirements.txt /tmp/requirements.txt
RUN pip install -r /tmp/requirements.txt
# moteur maigret depuis le sous-module (repli PyPI si non initialisé)
COPY vendor/ /tmp/vendor/
RUN if [ -f /tmp/vendor/maigret/pyproject.toml ]; then pip install /tmp/vendor/maigret; else pip install maigret; fi

FROM python:3.12-slim
ENV PATH=/venv/bin:$PATH PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 \
    OSINT_DATA_DIR=/srv/data
COPY --from=build /venv /venv
WORKDIR /srv
COPY app ./app
RUN useradd --create-home --uid 1000 osint && mkdir -p /srv/data && chown osint:osint /srv/data
USER osint
EXPOSE 8000
HEALTHCHECK --interval=60s --timeout=5s CMD python -c "import os,urllib.request;urllib.request.urlopen('http://127.0.0.1:%s/api/status' % (os.getenv('OSINT_PORT') or os.getenv('PORT') or 8000))" || exit 1
CMD ["python", "-m", "app"]
