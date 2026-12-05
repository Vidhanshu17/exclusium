#!/usr/bin/env bash
set -euo pipefail

if [[ "${DATABASE_URL:-}" == *"[YOUR-PASSWORD]"* ]]; then
  echo "[ERROR] Replace [YOUR-PASSWORD] in Render's DATABASE_URL with your actual Supabase DB password."
  exit 1
fi

export DATABASE_URL="$(python3 - <<'PY'
import os
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

raw = os.environ.get("DATABASE_URL", "").strip().strip("'\"")
if raw:
    if raw.startswith("postgres://"):
        raw = "postgresql+asyncpg://" + raw[len("postgres://"):]
    elif raw.startswith("postgresql://"):
        raw = "postgresql+asyncpg://" + raw[len("postgresql://"):]

    parts = urlsplit(raw)
    params = dict(parse_qsl(parts.query, keep_blank_values=True))
    for unsupported in ("sslmode", "channel_binding", "pgbouncer"):
        params.pop(unsupported, None)

    host = (parts.hostname or "").lower()
    if host and host not in {"localhost", "127.0.0.1", "db", "postgres"}:
        params.setdefault("ssl", "require")

    raw = urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(params), parts.fragment))
print(raw)
PY
)"

echo "[BOOT] Running Alembic migrations..."
alembic upgrade head

echo "[BOOT] Seeding initial data & Exclusium catalog..."
python -m scripts.seed || true
python -m scripts.seed_exclusium
python -m scripts.fetch_posters

echo "[BOOT] Starting Uvicorn on port ${PORT:-8000}..."
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}"