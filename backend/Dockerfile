# ── Stage 1: base ─────────────────────────────────────────────────────────────
FROM python:3.11-slim AS base

# Install system-level dependencies:
#   libmagic1    — required by python-magic (replaces python-magic-bin on Linux)
#   gcc / libpq-dev — needed to compile asyncpg for PostgreSQL
RUN apt-get update && apt-get install -y --no-install-recommends \
        libmagic1 \
        gcc \
        libpq-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Copy requirements first for better caching
COPY requirements.txt .

# 1. Remove Windows-only python-magic-bin from requirements.txt
# 2. Install Linux-compatible dependencies
RUN sed -i '/python-magic-bin/d' requirements.txt \
    && pip install --no-cache-dir -r requirements.txt \
    && pip install --no-cache-dir python-magic

COPY docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh
RUN chmod +x /usr/local/bin/docker-entrypoint.sh

EXPOSE 8000


# ── Stage 2: development ───────────────────────────────────────────────────────
FROM base AS development

# Install dev/test extras
COPY requirements-dev.txt .
RUN sed -i '/python-magic-bin/d' requirements-dev.txt \
    && pip install --no-cache-dir -r requirements-dev.txt

# Source is mounted as a volume at runtime (see docker-compose.yml)
# so we do NOT COPY here — enables hot-reload via uvicorn --reload

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

ENTRYPOINT ["docker-entrypoint.sh"]
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]


# ── Stage 3: production ────────────────────────────────────────────────────────
FROM base AS production

# Copy application source
COPY . .

# Create a dedicated non-root user for security
RUN addgroup --system appgroup \
    && adduser --system --ingroup appgroup appuser \
    # Ensure uploads directory exists and is writable by appuser
    && mkdir -p /app/uploads \
    && chown -R appuser:appgroup /app

USER appuser

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

ENTRYPOINT ["docker-entrypoint.sh"]
# gunicorn manages multiple uvicorn worker processes
CMD ["gunicorn", "app.main:app", \
     "--worker-class", "uvicorn.workers.UvicornWorker", \
     "--workers", "4", \
     "--bind", "0.0.0.0:8000", \
     "--timeout", "120", \
     "--access-logfile", "-", \
     "--error-logfile", "-"]
