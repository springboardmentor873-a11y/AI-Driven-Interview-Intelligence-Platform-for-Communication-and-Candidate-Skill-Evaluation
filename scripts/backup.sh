#!/usr/bin/env bash
set -euo pipefail

BACKUP_DIR="${1:-./backups}"
STAMP="$(date +%Y%m%d_%H%M%S)"
mkdir -p "$BACKUP_DIR"

echo "Backing up PostgreSQL database..."
docker compose -f docker-compose.prod.yml exec -T db \
  pg_dump -U "${POSTGRES_USER:-smarthire}" -d "${POSTGRES_DB:-smarthire}" --clean --if-exists \
  > "$BACKUP_DIR/db_${STAMP}.sql"

echo "Backing up /data/media volume..."
docker compose -f docker-compose.prod.yml exec -T api \
  tar czf - -C /data media > "$BACKUP_DIR/media_${STAMP}.tar.gz"

echo "Backup complete: $BACKUP_DIR/db_${STAMP}.sql and $BACKUP_DIR/media_${STAMP}.tar.gz"
