#!/usr/bin/env bash
set -euo pipefail

if [ "$#" -lt 1 ]; then
  echo "Usage: $0 <db_backup.sql> [media_backup.tar.gz]"
  exit 1
fi

DB_SQL="$1"
MEDIA_TGZ="${2:-}"

echo "Restoring PostgreSQL from $DB_SQL..."
docker compose -f docker-compose.prod.yml exec -T db \
  psql -U "${POSTGRES_USER:-smarthire}" -d "${POSTGRES_DB:-smarthire}" < "$DB_SQL"

if [ -n "$MEDIA_TGZ" ]; then
  echo "Restoring /data/media from $MEDIA_TGZ..."
  docker compose -f docker-compose.prod.yml exec -T api \
    tar xzf - -C /data < "$MEDIA_TGZ"
fi

echo "Restore complete."
