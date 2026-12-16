#!/bin/sh
set -e
# Run database migrations once, before workers start
python -m alembic upgrade head
export RUN_MIGRATIONS=false
exec gunicorn app.main:app -c gunicorn.conf.py
