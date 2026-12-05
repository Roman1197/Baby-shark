"""One-time copy of the PostgreSQL data into Firestore (the move to Firebase, docs/FIREBASE.md).

    PG_URL=postgresql://babyshark:...@postgres:5432/babyshark python migrate_from_postgres.py [--check]

Every row keeps its id (the document id), so the app's ids, tokens and links stay valid. Unique claims are
written too, and each id counter is moved past the highest id. Safe to run again: documents are overwritten,
never duplicated. --check only compares row counts with document counts.
"""

from __future__ import annotations

import argparse
import asyncio
import dataclasses
import json
import os
import sys
from datetime import datetime, timezone
from typing import Any

import asyncpg

from app import fs, models

MODELS = [
    models.User, models.PasswordResetCode, models.Baby, models.DevelopmentWeek, models.Exercise, models.WeekStep,
    models.WeekExercise, models.Milestone, models.BabyExerciseCompletion, models.CareLog, models.BabyStepCompletion,
    models.BabyMilestoneStatus, models.SubscriptionState, models.DeviceToken, models.NotificationLog,
    models.DevicePushToken, models.NotificationPreference, models.NotificationDelivery,
]
BATCH = 400


def _row_to_model(model: type, row: asyncpg.Record) -> Any:
    hints = fs._hints(model)
    kw = {}
    for f in dataclasses.fields(model):
        if not f.init or f.name not in row.keys():
            continue
        v = row[f.name]
        if isinstance(v, str) and ("dict" in str(hints[f.name]) or "list" in str(hints[f.name])):
            v = json.loads(v)  # json columns come back as text
        if isinstance(v, datetime) and v.tzinfo is None:
            v = v.replace(tzinfo=timezone.utc)
        kw[f.name] = v
    return model(**kw)


async def copy_table(pg: asyncpg.Connection, model: type) -> tuple[int, int]:
    db = fs.client()
    coll = model.__collection__
    rows = await pg.fetch(f'SELECT * FROM "{coll}" ORDER BY id')  # noqa: S608 (fixed table names)
    writes: list[tuple[Any, dict[str, Any]]] = []
    now = datetime.now(timezone.utc)
    for r in rows:
        obj = _row_to_model(model, r)
        ref = db.collection(coll).document(str(obj.id))
        writes.append((ref, fs.to_doc(obj)))
        for key in fs.unique_keys(obj):
            writes.append((db.collection(fs.UNIQUE).document(key), {"ref": ref.path, "at": now}))
    # Rows deleted in PostgreSQL since an earlier run (an account deleted in between) go away here too.
    keep = {str(r["id"]) for r in rows}
    gone: list[Any] = []
    async for snap in db.collection(coll).stream():
        if snap.id not in keep:
            gone.append(snap.reference)
            gone += [db.collection(fs.UNIQUE).document(k) for k in fs.unique_keys(fs.from_doc(model, snap.to_dict()))]
    ops = [("delete", ref, None) for ref in gone] + [("set", ref, data) for ref, data in writes]
    for i in range(0, len(ops), BATCH):
        batch = db.batch()
        for op, ref, data in ops[i:i + BATCH]:
            batch.set(ref, data) if op == "set" else batch.delete(ref)
        await batch.commit()
    top = max((r["id"] for r in rows), default=0)
    if top:
        await fs.ensure_ids_above(coll, top)
    return len(rows), top


async def check(pg: asyncpg.Connection) -> bool:
    ok = True
    for model in MODELS:
        rows = await pg.fetchval(f'SELECT count(*) FROM "{model.__collection__}"')  # noqa: S608
        docs = await fs.FsSession().count(model)
        mark = "ok" if rows == docs else "DIFFERENT"
        ok &= rows == docs
        print(f"{model.__collection__:28} postgres {rows:>8}  firestore {docs:>8}  {mark}")
    return ok


async def main(only_check: bool) -> int:
    url = os.environ["PG_URL"].replace("postgresql+asyncpg://", "postgresql://")
    pg = await asyncpg.connect(url)
    try:
        if not only_check:
            for model in MODELS:
                n, top = await copy_table(pg, model)
                print(f"copied {model.__collection__:28} {n:>8} rows (ids up to {top})")
            # Admin settings (text keys, not numeric ids): app_settings/<key>.
            for row in await pg.fetch("SELECT key, value, updated_at FROM app_settings"):
                await fs.client().collection("app_settings").document(row["key"]).set(dict(row))
                print(f"copied setting {row['key']} = {row['value']}")
            # The Cloud Run release step seeds only once this marker exists (backend/release.sh).
            await fs.client().collection("_meta").document("migration").set(
                {"from": "postgres", "at": datetime.now(timezone.utc)})
        return 0 if await check(pg) else 1
    finally:
        await pg.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true", help="only compare counts")
    sys.exit(asyncio.run(main(ap.parse_args().check)))
