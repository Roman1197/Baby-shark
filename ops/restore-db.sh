#!/usr/bin/env bash
#
# Restore a Baby Shark backup (made by ops/backup-db.sh) into the database of THIS server's stack.
#
#   ops/restore-db.sh ~/babyshark_20261201_031500.dump
#   RESTORE_DATABASE_URL=postgresql://USER:PASSWORD@HOST:5432/DB ops/restore-db.sh file.dump   # external database
#
# It replaces what is in the database. The API and worker are stopped during the restore and started again
# afterwards (migrations then bring the schema up to date if the backup is older than the code).
set -euo pipefail

FILE="${1:?usage: ops/restore-db.sh BACKUP.dump}"
[ -f "$FILE" ] || { echo "No such file: $FILE"; exit 1; }
DIR="$(cd "$(dirname "$0")/.." && pwd)"
COMPOSE="docker compose -p babyshark -f $DIR/docker-compose.prod.yml --project-directory $DIR"
URL="${RESTORE_DATABASE_URL:-}"

echo "This replaces the Baby Shark database with $FILE."
read -r -p "Type RESTORE to continue: " ok
[ "$ok" = "RESTORE" ] || { echo "Cancelled."; exit 1; }

echo "• stopping the API and worker"
$COMPOSE stop backend worker

echo "• restoring"
if [ -n "$URL" ]; then
  docker run --rm -i -e URL="$URL" postgres:17-alpine sh -c 'pg_restore --clean --if-exists --no-owner --no-privileges -d "$URL"' < "$FILE"
else
  $COMPOSE up -d postgres
  for i in $(seq 1 30); do docker exec babyshark_db pg_isready -U babyshark -d babyshark > /dev/null 2>&1 && break; sleep 1; done
  docker exec -i babyshark_db pg_restore -U babyshark -d babyshark --clean --if-exists --no-owner < "$FILE"
fi

echo "• starting the stack (migrations run on start)"
$COMPOSE up -d
echo "✅ restored $FILE"
