#!/usr/bin/env bash
#
# Nightly backup of the Baby Shark database (its own container, babyshark_db).
# Writes a compressed pg_dump to ~/babyshark-backups and deletes dumps older than KEEP_DAYS.
# Run from cron on the VM. Copy the dumps off the server too; a backup on the same disk is not a backup.
#
#   crontab -e
#   15 3 * * * $HOME/babyshark/ops/backup-db.sh >> $HOME/babyshark-backups/backup.log 2>&1
#
set -euo pipefail

DEST="${BACKUP_DIR:-$HOME/babyshark-backups}"
KEEP_DAYS="${KEEP_DAYS:-14}"
CONTAINER="${BABYSHARK_DB_CONTAINER:-babyshark_db}"

mkdir -p "$DEST"
STAMP="$(date +%Y%m%d_%H%M%S)"
OUT="$DEST/babyshark_$STAMP.dump"

# Write to a temp file first, so a failed dump never leaves a truncated "latest" backup behind.
docker exec "$CONTAINER" pg_dump -U babyshark -Fc babyshark > "$OUT.tmp"
mv "$OUT.tmp" "$OUT"

# Verify the archive is readable before counting it as a backup.
docker exec -i "$CONTAINER" pg_restore --list < "$OUT" > /dev/null

find "$DEST" -name 'babyshark_*.dump' -mtime +"$KEEP_DAYS" -delete
echo "$(date -Is) backup ok: $OUT ($(du -h "$OUT" | cut -f1))"
