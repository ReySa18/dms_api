#!/bin/sh
set -e

# Ensure the app package is importable (needed when source is mounted as a volume)
export PYTHONPATH=/app

echo "Running database migrations..."
alembic upgrade head

# Seed only if SEED_DB=true (e.g. first deploy)
if [ "${SEED_DB:-false}" = "true" ]; then
    echo "Seeding database..."
    python scripts/seed.py
fi

echo "Starting application..."
exec "$@"
