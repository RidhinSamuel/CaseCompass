# ---- Build stage: resolve and install dependencies with uv ----
FROM python:3.11-slim AS builder

COPY --from=ghcr.io/astral-sh/uv:0.5.11 /uv /uvx /bin/

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never

WORKDIR /app

# Install dependencies first (cached layer), excluding the project itself.
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --no-install-project

# Bake the embedding model into the image so containers never download it at startup. The
# download helper is the same code the app uses (app/services/onnx_models.py, which imports
# nothing from the app), so the files land in the cache layout the app looks for.
COPY app/services/onnx_models.py /tmp/onnx_models.py
ARG EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2
# Downloads retry (bounded) so a transient Hugging Face failure does not fail the build.
RUN for i in 1 2 3 4 5; do \
      /app/.venv/bin/python -c "import sys; sys.path.insert(0, '/tmp'); from onnx_models import download_model; download_model('${EMBEDDING_MODEL}', '/app/models')" && exit 0; \
      echo "embedding model download failed (attempt $i/5), retrying" >&2; sleep $((i * 10)); \
    done; exit 1
# Same for the cross-encoder re-ranker (must match RERANK_MODEL).
ARG RERANK_MODEL=Xenova/ms-marco-MiniLM-L-6-v2
RUN for i in 1 2 3 4 5; do \
      /app/.venv/bin/python -c "import sys; sys.path.insert(0, '/tmp'); from onnx_models import download_model; download_model('${RERANK_MODEL}', '/app/models')" && exit 0; \
      echo "re-ranker download failed (attempt $i/5), retrying" >&2; sleep $((i * 10)); \
    done; exit 1

COPY app ./app
COPY alembic ./alembic
COPY alembic.ini ./

# ---- Runtime stage: slim image, non-root user ----
FROM python:3.11-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/app/.venv/bin:$PATH" \
    HF_HOME=/home/app/.cache/huggingface \
    EMBEDDING_CACHE_DIR=/app/models \
    FORWARDED_ALLOW_IPS=127.0.0.1

RUN groupadd --system app && useradd --system --gid app --create-home app

WORKDIR /app
COPY --from=builder --chown=app:app /app /app

USER app

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3)" || exit 1

# Workers per container are set with WEB_CONCURRENCY; scale further with more containers.
# FORWARDED_ALLOW_IPS lists the only peers whose X-Forwarded-For / X-Forwarded-Proto uvicorn
# believes (addresses or networks, comma separated; T-A3-12). The default trusts nobody but
# loopback; docker-compose.yml sets it to the frontend (nginx) container's fixed address. Never
# use '*' unless every connection to the API comes through a proxy that replaces the header.
# --no-access-log: uvicorn's own access log prints the query string and has no request id; the app
# writes its own `app.access` line (method, path without query, status, ms, request id; CC-104).
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers ${WEB_CONCURRENCY:-2} --proxy-headers --no-access-log --forwarded-allow-ips=\"$FORWARDED_ALLOW_IPS\""]
