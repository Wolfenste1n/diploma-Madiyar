#!/usr/bin/env bash
# Daily backup of the database (lead cards, dialogues). Keeps 14 days.
# crontab -e:   15 3 * * * /home/USER/leadagent-prototype/deploy/backup.sh >> /home/USER/leadagent-backups/backup.log 2>&1
set -euo pipefail
cd "$(dirname "$0")/.."
DEST="${BACKUP_DIR:-$HOME/leadagent-backups}"
mkdir -p "$DEST"
STAMP=$(date +%Y%m%d_%H%M)
docker compose exec -T postgres pg_dump -U leadagent -d leadagent --format=custom > "$DEST/leadagent_$STAMP.dump"
find "$DEST" -name 'leadagent_*.dump' -mtime +14 -delete
echo "$(date -Is) backup ok: $DEST/leadagent_$STAMP.dump"
# Restore: docker compose exec -T postgres pg_restore -U leadagent -d leadagent --clean < FILE.dump
