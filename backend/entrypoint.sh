#!/usr/bin/env sh
set -eu

PORT="${PORT:-8000}"
WORKERS="${WEB_CONCURRENCY:-2}"

echo "[SmartHire AI] Running Alembic database migrations..."
if alembic upgrade head; then
  echo "[SmartHire AI] Alembic migrations applied successfully."
else
  echo "[SmartHire AI] Warning: Alembic migration step exited non-zero; startup init_db() will verify tables."
fi

echo "[SmartHire AI] Starting production server on 0.0.0.0:${PORT} (${WORKERS} workers)..."
exec gunicorn app.main:app \
  --worker-class uvicorn.workers.UvicornWorker \
  --workers "${WORKERS}" \
  --bind "0.0.0.0:${PORT}" \
  --timeout 120 \
  --access-logfile - \
  --error-logfile -
