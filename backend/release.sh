#!/bin/sh
# Release step, run once per deploy before the new API version takes traffic (Cloud Run job babyshark-migrate).
# Firestore needs no schema migrations. The seed is idempotent: it adds missing content and the admin account,
# and never deletes parents' data.
set -e
# Seeding an empty Firestore before the data copy would give the curriculum new ids that clash with the copied
# ones. So the copy must come first (the "Move to Firebase" workflow), unless BS_FRESH_START=true.
if ! python -c "import asyncio, sys
from app.fs import client
sys.exit(0 if asyncio.run(client().collection('_meta').document('migration').get()).exists else 1)"; then
  if [ "$BS_FRESH_START" != "true" ]; then
    echo "Firestore has no copied data yet: run the 'Move to Firebase' workflow first (docs/FIREBASE.md)."
    exit 1
  fi
  echo "BS_FRESH_START=true: starting with an empty database."
fi
python seed.py --no-demo --publish-curriculum --translate-curriculum
echo "release ok"
