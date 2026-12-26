#!/bin/sh
set -eu

if [ -n "${DB_HOST:-}" ]; then
  echo "Waiting for PostgreSQL at ${DB_HOST}:${DB_PORT:-5432}..."
  python - <<'PY'
import os, sys, time
import psycopg

host = os.environ.get("DB_HOST", "db")
port = int(os.environ.get("DB_PORT", "5432"))
dbname = os.environ.get("DB_NAME", "")
user = os.environ.get("DB_USER", "")
password = os.environ.get("DB_PASSWORD", "")

for attempt in range(30):
    try:
        with psycopg.connect(host=host, port=port, dbname=dbname, user=user, password=password, connect_timeout=3) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1")
        print("PostgreSQL is ready.")
        sys.exit(0)
    except Exception as exc:
        print(f"PostgreSQL not ready ({attempt + 1}/30): {exc}")
        time.sleep(2)

print("PostgreSQL did not become ready in time.", file=sys.stderr)
sys.exit(1)
PY
fi

if [ "${RUN_MIGRATIONS:-false}" = "true" ]; then
  echo "Applying Django database migrations..."
  python manage.py migrate --noinput
fi

exec "$@"
