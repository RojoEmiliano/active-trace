# backend/Dockerfile — Multi-stage build for activia-trace API
# Convention: Easypanel deployment (no build tools in runtime layer)
#
# Stages:
#   1. builder  — installs all Python dependencies into a venv
#   2. runtime  — copies the venv and app code; runs uvicorn
#
# Build:
#   docker build -t activia-trace-api:latest .
#
# Run (standalone, not recommended — use docker-compose):
#   docker run --env-file .env -p 8000:8000 activia-trace-api:latest

# ── Stage 1: builder ─────────────────────────────────────────────────────────
FROM python:3.13-slim AS builder

WORKDIR /build

# Install build dependencies (needed for some C extensions, e.g. asyncpg, argon2)
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
       gcc \
       libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Create an isolated virtual environment
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Copy dependency declaration first (layer cache — deps only rebuild if this changes)
COPY pyproject.toml ./

# Install production dependencies only (no dev extras)
RUN pip install --upgrade pip \
    && pip install --no-cache-dir .

# ── Stage 3: test ────────────────────────────────────────────────────────────
FROM builder AS test

COPY pyproject.toml ./
RUN pip install --no-cache-dir ".[dev]"

COPY app/ ./app/
COPY alembic/ ./alembic/
COPY tests/ ./tests/

ENV PYTHONPATH="/build"
ENV PYTHONUNBUFFERED=1

CMD ["python", "-m", "pytest", "tests/", "-v", "--tb=short"]

# ── Stage 2: runtime ─────────────────────────────────────────────────────────
FROM python:3.13-slim AS runtime

# Non-root user for security (Easypanel convention)
RUN groupadd --gid 1001 appgroup \
    && useradd --uid 1001 --gid appgroup --no-create-home appuser

WORKDIR /app

# Copy the virtual environment from the builder stage (no build tools follow)
COPY --from=builder /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Copy application source
COPY app/ ./app/

# Copy Alembic config + migrations (alembic.ini lives inside alembic/)
COPY alembic/ ./alembic/

# Copy entrypoint (runs migrations then starts uvicorn)
COPY entrypoint.sh ./entrypoint.sh
RUN chmod +x ./entrypoint.sh

# Set Python path so imports work correctly
ENV PYTHONPATH="/app"

# Do not buffer stdout/stderr (important for structured logging)
ENV PYTHONUNBUFFERED=1

# Drop to non-root user
USER appuser

EXPOSE 8000

# Health check — verifies the API is responding (used by docker-compose and Easypanel)
HEALTHCHECK --interval=30s --timeout=10s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')" \
    || exit 1

# Start: run migrations then uvicorn
CMD ["./entrypoint.sh"]
