#!/usr/bin/env bash
#
# Backup of the Baby Shark database. Writes a compressed pg_dump to ~/babyshark-backups, checks it can be read,
# and deletes dumps older than KEEP_DAYS. Works with the built-in database (container babyshark_db) or, when
# BACKUP_DATABASE_URL is set, any external Postgres (libpq form: postgresql://USER:PASSWORD@HOST:5432/DB).
# Copy the dumps off the server too: a backup on the same disk is not a backup.
#
#   crontab -e
#   15 3 * * * $HOME/babyshark/ops/backup-db.sh >> $HOME/babyshark-backups/backup.log 2>&1
#
set -euo pipefail

DEST="${BACKUP_DIR:-$HOME/${STACK:-babyshark}-backups}"
KEEP_DAYS="${KEEP_DAYS:-14}"
STACK="${STACK:-babyshark}"  # babyshark-staging for the staging copy
CONTAINER="${BABYSHARK_DB_CONTAINER:-${STACK}_db}"
URL="${BACKUP_DATABASE_URL:-}"

mkdir -p "$DEST"
umask 077
STAMP="$(date +%Y%m%d_%H%M%S)"
OUT="$DEST/${STACK}_$STAMP.dump"

# Write to a temp file first, so a failed dump never leaves a truncated "latest" backup behind.
if [ -n "$URL" ]; then
  docker run --rm -e URL="$URL" postgres:17-alpine sh -c 'pg_dump "$URL" --schema=public --no-owner --no-privileges -Fc' > "$OUT.tmp"
  CHECK=(docker run --rm -i postgres:17-alpine pg_restore --list)
else
  docker exec "$CONTAINER" pg_dump -U babyshark -Fc babyshark > "$OUT.tmp"
  CHECK=(docker exec -i "$CONTAINER" pg_restore --list)
fi
mv "$OUT.tmp" "$OUT"

# Verify the archive is readable before counting it as a backup.
"${CHECK[@]}" < "$OUT" > /dev/null

find "$DEST" -name "${STACK}_*.dump" -mtime +"$KEEP_DAYS" -delete
echo "$(date -Is) backup ok: $OUT ($(du -h "$OUT" | cut -f1))"
