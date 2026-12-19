# Stage 1: Builder
FROM python:3.12-slim AS builder

ENV PYTHONUNBUFFERED=1

WORKDIR /app/

# Install uv
COPY --from=ghcr.io/astral-sh/uv:0.5.11 /uv /uvx /bin/

# Compile bytecode
ENV UV_COMPILE_BYTECODE=1

# uv Cache
ENV UV_LINK_MODE=copy

# Increase HTTP timeout for large package downloads
ENV UV_HTTP_TIMEOUT=300

# Copy monorepo packages needed by the Worker
COPY backend/pyproject.toml backend/uv.lock* ./backend/
COPY backend/app ./backend/app
COPY backend/alembic.ini ./backend/
COPY worker/pyproject.toml worker/uv.lock* ./worker/
COPY worker/worker_app ./worker/worker_app

# Install production dependencies and local backend package (frozen lockfile)
RUN cd /app/worker && uv sync --frozen --no-dev --no-install-project
RUN cd /app/worker && uv sync --frozen --no-dev

# -------------------------------------------
# Stage 2: Final slim image
FROM python:3.12-slim

# Install PostgreSQL client library (required by psycopg)
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    && rm -rf /var/lib/apt/lists/* \
    && addgroup --system appuser \
    && adduser --system --ingroup appuser --home /app --no-create-home appuser

ENV PYTHONUNBUFFERED=1
ENV PYTHONPATH=/app/backend:/app/worker
ENV PATH="/app/worker/.venv/bin:$PATH"

WORKDIR /app/

COPY --from=builder --chown=appuser:appuser /app/worker/.venv /app/worker/.venv
COPY --from=builder --chown=appuser:appuser /app/backend/app /app/backend/app
COPY --from=builder --chown=appuser:appuser /app/backend/alembic.ini /app/backend/
COPY --from=builder --chown=appuser:appuser /app/worker/worker_app /app/worker/worker_app

RUN mkdir -p /app/logs && chown -R appuser:appuser /app/logs

USER appuser

CMD ["arq", "worker_app.settings.WorkerSettings"]
