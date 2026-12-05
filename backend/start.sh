#!/usr/bin/env bash
set -euo pipefail

echo "[BOOT] Running Alembic migrations..."
alembic upgrade head

echo "[BOOT] Seeding initial data & Exclusium catalog..."
python -m scripts.seed || true
python -m scripts.seed_exclusium
python -m scripts.fetch_posters

echo "[BOOT] Starting Uvicorn on port ${PORT:-8000}..."
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}"