#!/usr/bin/env bash
# Daily backup of the database (lead cards, dialogues). Keeps 14 days.
#   bash deploy/backup.sh            the stack with .env next to docker-compose.yml
#   bash deploy/backup.sh <client>   a stack made by new_client.sh
# crontab -e:   15 3 * * * /home/USER/leadagent-prototype/deploy/backup.sh <client> >> /home/USER/leadagent-backups/backup.log 2>&1
# The knowledge base is not copied: it is loaded again from kb/ with `leadagent ingest`.
set -euo pipefail
cd "$(dirname "$0")/.."
CLIENT="${1:-}"
DEST="${BACKUP_DIR:-$HOME/leadagent-backups}"
mkdir -p "$DEST"
STAMP=$(date +%Y%m%d_%H%M)
FILE="$DEST/leadagent_${CLIENT:+${CLIENT}_}$STAMP.dump"
compose() { if [ -n "$CLIENT" ]; then bash deploy/client.sh "$CLIENT" "$@"; else docker compose "$@"; fi; }
compose exec -T postgres pg_dump -U leadagent -d leadagent --format=custom > "$FILE.part"
[ -s "$FILE.part" ] || { echo "backup is empty"; exit 1; }
mv "$FILE.part" "$FILE"
find "$DEST" -name 'leadagent_*.dump' -mtime +14 -delete
echo "$(date -Is) backup ok: $FILE"
# Restore: docker compose exec -T postgres pg_restore -U leadagent -d leadagent --clean --if-exists < FILE.dump
