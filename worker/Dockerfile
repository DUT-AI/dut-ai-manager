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

# Install dependencies and local backend package
RUN cd /app/worker && uv sync --no-install-project
RUN cd /app/worker && uv sync

# -------------------------------------------
# Stage 2: Final slim image
FROM python:3.12-slim

# Install PostgreSQL client library (required by psycopg)
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    && rm -rf /var/lib/apt/lists/*

ENV PYTHONUNBUFFERED=1
ENV PYTHONPATH=/app/backend:/app/worker
ENV PATH="/app/worker/.venv/bin:$PATH"

WORKDIR /app/

COPY --from=builder /app/worker/.venv /app/worker/.venv
COPY --from=builder /app/backend/app /app/backend/app
COPY --from=builder /app/backend/alembic.ini /app/backend/
COPY --from=builder /app/worker/worker_app /app/worker/worker_app

CMD ["arq", "worker_app.settings.WorkerSettings"]
