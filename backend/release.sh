#!/bin/sh
# Release step, run once per deploy before the new API version takes traffic (Cloud Run job babyshark-migrate).
# Migrations use BS_MIGRATION_DATABASE_URL (a session connection) when set. The seed is idempotent:
# it adds missing content and the admin account, and never deletes parents' data.
set -e
alembic upgrade head
python seed.py --no-demo
echo "release ok"
