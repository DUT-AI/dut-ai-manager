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

# Install production dependencies only (frozen lockfile)
COPY pyproject.toml uv.lock* ./
RUN uv sync --frozen --no-dev --no-install-project

# Copy source code
COPY ./app /app/app
COPY ./alembic.ini /app/

# Sync the project without dev dependencies
RUN uv sync --frozen --no-dev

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
ENV PYTHONPATH=/app
ENV PATH="/app/.venv/bin:$PATH"

WORKDIR /app/

# Copy only what we need from the builder
COPY --from=builder --chown=appuser:appuser /app/.venv /app/.venv
COPY --from=builder --chown=appuser:appuser /app/app /app/app
COPY --from=builder --chown=appuser:appuser /app/alembic.ini /app/
COPY --chown=appuser:appuser ./alembic /app/alembic
COPY --chown=appuser:appuser ./entrypoint.sh /app/entrypoint.sh
COPY --chown=appuser:appuser ./scripts /app/scripts

# Fail the build if the migrations directory looks like a Python package:
# /app/alembic on PYTHONPATH would shadow the installed ``alembic`` library.
RUN test ! -f /app/alembic/__init__.py \
    && chmod +x /app/entrypoint.sh \
    && mkdir -p /app/logs \
    && chown -R appuser:appuser /app/logs

USER appuser

EXPOSE 8000

ENTRYPOINT ["/app/entrypoint.sh"]
CMD ["uvicorn", "app.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000", "--workers", "4"]
