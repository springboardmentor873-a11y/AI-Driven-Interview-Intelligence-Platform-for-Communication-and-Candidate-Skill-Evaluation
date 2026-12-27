#!/bin/sh
# Runs before the server starts. Only the web container sets RUN_MIGRATIONS=1, so migrations never run twice at once.
set -e

if [ "${RUN_MIGRATIONS:-0}" = "1" ]; then
  echo "Applying database migrations..."
  python manage.py migrate --noinput
  python manage.py createcachetable
fi

exec "$@"
