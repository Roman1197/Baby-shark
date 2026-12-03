#!/bin/sh
# Release step, run once per deploy before the new API version takes traffic (Cloud Run job babyshark-migrate).
# Firestore needs no schema migrations. The seed is idempotent: it adds missing content and the admin account,
# and never deletes parents' data.
set -e
python seed.py --no-demo --publish-curriculum --translate-curriculum
echo "release ok"
