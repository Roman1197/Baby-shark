"""Firestore storage: a small unit of work with the calls the services already use.

Every model is a dataclass (app/models.py) stored as one document in the collection named by its
``__collection__``, with its integer ``id`` as the document id. Ids come from ``_counters/<collection>``,
so the API keeps its numeric ids. Unique rules are "claim" documents in ``_unique`` that are created in
the same atomic batch as the row: a second claim fails the whole batch with ``IntegrityError``.

    s = FsSession()
    user = await s.get(User, 7)
    babies = await s.find(User.__collection__ ...)  # see find()
    s.add(Baby(...)); await s.commit()
"""

from __future__ import annotations

import dataclasses
import os
from collections.abc import AsyncIterator, Iterable
from datetime import date, datetime, time, timezone
from functools import lru_cache
from typing import Any, TypeVar, get_type_hints

from google.api_core import exceptions as gexc
from google.cloud import firestore
from google.cloud.firestore_v1.base_query import FieldFilter

from app.config import get_settings

T = TypeVar("T")

UNIQUE = "_unique"
COUNTERS = "_counters"
BATCH_LIMIT = 450  # Firestore allows 500 writes per batch; leave room for claims


class IntegrityError(Exception):
    """A unique rule was broken (the same e-mail, offline save, push token or dedupe key twice)."""


@lru_cache
def client() -> firestore.AsyncClient:
    s = get_settings()
    project = s.firestore_project or os.environ.get("GOOGLE_CLOUD_PROJECT")
    if not project and os.environ.get("FIRESTORE_EMULATOR_HOST"):
        project = "demo-babyshark"  # the emulator accepts any project; on Google Cloud None means "this project"
    return firestore.AsyncClient(project=project or None, database=s.firestore_database)


# ---------------------------------------------------------------- dataclass <-> document

def _hints(model: type) -> dict[str, Any]:
    return _HINTS.setdefault(model, get_type_hints(model))


_HINTS: dict[type, dict[str, Any]] = {}


def _kind(hint: Any) -> type | None:
    """date, time or datetime when the field holds one (Optional included), else None."""
    for t in (datetime, date, time):
        if hint is t or t in getattr(hint, "__args__", ()):
            return t
    return None


def to_doc(obj: Any) -> dict[str, Any]:
    hints = _hints(type(obj))
    out: dict[str, Any] = {}
    for f in dataclasses.fields(obj):
        if f.name.startswith("_") or not f.init:
            continue
        v = getattr(obj, f.name)
        kind = _kind(hints[f.name])
        if v is not None and kind is date:
            v = v.isoformat()  # a calendar day, not an instant: stored as text so no zone can shift it
        elif v is not None and kind is time:
            v = v.isoformat()
        elif isinstance(v, datetime) and v.tzinfo is None:
            v = v.replace(tzinfo=timezone.utc)
        out[f.name] = v
    return out


def from_doc(model: type[T], data: dict[str, Any]) -> T:
    hints = _hints(model)
    kw: dict[str, Any] = {}
    for f in dataclasses.fields(model):
        if f.name not in data or not f.init:
            continue
        v = data[f.name]
        kind = _kind(hints[f.name])
        if isinstance(v, str) and kind is date:
            v = date.fromisoformat(v)
        elif isinstance(v, str) and kind is time:
            v = time.fromisoformat(v)
        elif isinstance(v, datetime):
            v = v.astimezone(timezone.utc).replace(tzinfo=timezone.utc)
        kw[f.name] = v
    return model(**kw)


def unique_keys(obj: Any) -> list[str]:
    """Claim document ids for the model's unique rules (``__unique__``: tuples of field names)."""
    keys = []
    for fields in getattr(type(obj), "__unique__", ()):
        values = [getattr(obj, f) for f in fields]
        if any(v is None for v in values):
            continue  # like SQL: a NULL never clashes
        raw = "|".join(str(v) for v in values).replace("/", "%2F")
        keys.append(f"{obj.__collection__}:{'+'.join(fields)}:{raw}"[:1400])
    return keys


# ---------------------------------------------------------------- queries

Filter = tuple[str, str, Any]


def _value(model: type, field: str, v: Any) -> Any:
    kind = _kind(_hints(model).get(field))
    if kind in (date, time) and v is not None and not isinstance(v, str):
        if isinstance(v, (list, tuple, set)):
            return [x.isoformat() for x in v]
        return v.isoformat()
    if isinstance(v, set):
        return list(v)
    return v


def _query(model: type, where: Iterable[Filter], eq: dict[str, Any]) -> Any:
    q: Any = client().collection(model.__collection__)
    for field, value in eq.items():
        q = q.where(filter=FieldFilter(field, "==", _value(model, field, value)))
    for field, op, value in where:
        q = q.where(filter=FieldFilter(field, op, _value(model, field, value)))
    return q


class FsSession:
    """Unit of work: reads go straight to Firestore, writes wait for commit() and go in one batch per 450."""

    def __init__(self) -> None:
        self._db = client()
        self._new: list[Any] = []
        self._dirty: dict[tuple[str, int], Any] = {}
        self._deleted: dict[tuple[str, int], Any] = {}
        self._loaded_claims: dict[tuple[str, int], list[str]] = {}
        self._snapshots: dict[tuple[str, int], dict[str, Any]] = {}  # as read, so commit skips unchanged rows

    # -- reads
    async def get(self, model: type[T], id_: int | None) -> T | None:
        if id_ is None:
            return None
        key = (model.__collection__, int(id_))
        if key in self._deleted:
            return None
        if key in self._dirty:
            return self._dirty[key]
        snap = await self._db.collection(model.__collection__).document(str(int(id_))).get()
        return self._track(model, snap.to_dict()) if snap.exists else None

    async def find(
        self,
        model: type[T],
        *where: Filter,
        order_by: str | Iterable[str] | None = None,
        limit: int | None = None,
        **eq: Any,
    ) -> list[T]:
        """Rows matching every filter. ``where``: (field, op, value) with Firestore ops ('==', '<', 'in', ...);
        ``eq``: field=value shortcuts. ``order_by``: a field, '-field' for descending, or a list of them."""
        await self._autoflush()
        q = _query(model, where, eq)
        for o in [order_by] if isinstance(order_by, str) else (order_by or []):
            desc = o.startswith("-")
            q = q.order_by(o.lstrip("-"), direction=firestore.Query.DESCENDING if desc else firestore.Query.ASCENDING)
        if limit is not None:
            q = q.limit(limit)
        rows = [self._track(model, d.to_dict()) async for d in q.stream()]
        return [r for r in rows if (r.__collection__, r.id) not in self._deleted]

    async def first(self, model: type[T], *where: Filter, order_by: str | None = None, **eq: Any) -> T | None:
        rows = await self.find(model, *where, order_by=order_by, limit=1, **eq)
        return rows[0] if rows else None

    async def count(self, model: type, *where: Filter, **eq: Any) -> int:
        await self._autoflush()
        res = await _query(model, where, eq).count().get()
        return int(res[0][0].value)

    async def get_many(self, model: type[T], ids: Iterable[int]) -> dict[int, T]:
        ids = sorted({int(i) for i in ids})
        if not ids:
            return {}
        refs = [self._db.collection(model.__collection__).document(str(i)) for i in ids]
        out: dict[int, T] = {}
        async for snap in self._db.get_all(refs):
            if snap.exists:
                row = self._track(model, snap.to_dict())
                out[row.id] = row
        return out

    def _track(self, model: type[T], data: dict[str, Any]) -> T:
        row = from_doc(model, data)
        key = (model.__collection__, row.id)
        if key in self._dirty:
            return self._dirty[key]
        self._dirty[key] = row
        self._loaded_claims[key] = unique_keys(row)
        self._snapshots[key] = to_doc(row)
        return row

    # -- writes
    def add(self, obj: Any) -> None:
        if getattr(obj, "id", None) is None:
            self._new.append(obj)
        else:
            self._dirty[(obj.__collection__, obj.id)] = obj

    def add_all(self, objs: Iterable[Any]) -> None:
        for o in objs:
            self.add(o)

    async def delete(self, obj: Any) -> None:
        if obj in self._new:
            self._new.remove(obj)
            return
        key = (obj.__collection__, obj.id)
        self._dirty.pop(key, None)
        self._deleted[key] = obj

    async def delete_where(self, model: type, *where: Filter, **eq: Any) -> int:
        """Mark every matching row deleted (written on commit). Returns how many."""
        rows = await self.find(model, *where, **eq)
        for r in rows:
            await self.delete(r)
        return len(rows)

    async def _autoflush(self) -> None:
        """Like SQL autoflush: write rows added or deleted in this unit of work before a query, so the query sees
        them. (Firestore has no open transaction to hold them in, so they are saved for good at this point.)"""
        if self._new or self._deleted:
            await self.commit()

    async def flush(self) -> None:
        """Give new rows their ids (so callers can read obj.id before commit, as with SQL)."""
        by_coll: dict[str, list[Any]] = {}
        for obj in self._new:
            if obj.id is None:
                by_coll.setdefault(obj.__collection__, []).append(obj)
        for coll, objs in by_coll.items():
            first = await allocate_ids(coll, len(objs))
            for i, obj in enumerate(objs):
                obj.id = first + i
        for obj in self._new:
            self._dirty[(obj.__collection__, obj.id)] = obj
        self._new = []

    async def commit(self) -> None:
        await self.flush()
        # Order matters inside a batch: freed unique claims are deleted before new ones are created, so two
        # rows can swap a unique value (a step reorder) in one commit.
        free: list[Any] = []
        take: list[tuple[Any, dict[str, Any]]] = []
        rows: list[tuple[str, Any, Any]] = []  # (op, ref, data)
        now = datetime.now(timezone.utc)
        unique = self._db.collection(UNIQUE)
        for key, obj in self._dirty.items():
            data = to_doc(obj)
            if data == self._snapshots.get(key):
                continue  # read but not changed
            if "updated_at" in data and key in self._snapshots:
                obj.updated_at = now  # like SQL onupdate=now()
                data["updated_at"] = now
            ref = self._db.collection(key[0]).document(str(key[1]))
            old_claims = set(self._loaded_claims.get(key, []))
            new_claims = set(unique_keys(obj))
            take += [(unique.document(c), {"ref": ref.path, "at": now}) for c in new_claims - old_claims]
            free += [unique.document(c) for c in old_claims - new_claims]
            rows.append(("set", ref, data))
        for key, obj in self._deleted.items():
            free += [unique.document(c) for c in set(self._loaded_claims.get(key, [])) | set(unique_keys(obj))]
            rows.append(("delete", self._db.collection(key[0]).document(str(key[1])), None))
        writes = [("delete", r, None) for r in free] + [("create", r, d) for r, d in take] + rows
        try:
            for i in range(0, len(writes), BATCH_LIMIT):
                batch = self._db.batch()
                for op, ref, data in writes[i : i + BATCH_LIMIT]:
                    if op == "create":
                        batch.create(ref, data)
                    elif op == "set":
                        batch.set(ref, data)
                    else:
                        batch.delete(ref)
                await batch.commit()
        except gexc.AlreadyExists as exc:
            raise IntegrityError(str(exc)) from exc
        self._loaded_claims = {k: unique_keys(o) for k, o in self._dirty.items()}
        self._snapshots = {k: to_doc(o) for k, o in self._dirty.items()}
        self._deleted = {}

    async def rollback(self) -> None:
        self._new = []
        self._dirty = {}
        self._deleted = {}
        self._loaded_claims = {}
        self._snapshots = {}

    async def refresh(self, obj: Any) -> None:
        return None  # rows are plain objects already up to date

    async def close(self) -> None:
        return None

    async def __aenter__(self) -> FsSession:
        return self

    async def __aexit__(self, *exc: Any) -> None:
        return None


async def allocate_ids(collection: str, n: int = 1) -> int:
    """Reserve n consecutive ids for a collection; returns the first."""
    db = client()
    ref = db.collection(COUNTERS).document(collection)

    @firestore.async_transactional
    async def bump(tx: Any) -> int:
        snap = await ref.get(transaction=tx)
        last = int(snap.get("last")) if snap.exists else 0
        tx.set(ref, {"last": last + n})
        return last + 1

    return await bump(db.transaction())


async def ensure_ids_above(collection: str, value: int) -> None:
    """Make the counter at least ``value`` (used when rows are written with fixed ids, e.g. seeds and imports)."""
    db = client()
    ref = db.collection(COUNTERS).document(collection)

    @firestore.async_transactional
    async def bump(tx: Any) -> None:
        snap = await ref.get(transaction=tx)
        if not snap.exists or int(snap.get("last")) < value:
            tx.set(ref, {"last": value})

    await bump(db.transaction())


async def claim(model: type[T], id_: int, can_take: Any, take: Any) -> T | None:
    """Read-check-write one row in a transaction: ``take(row)`` is applied only if ``can_take(row)``.
    Returns the updated row, or None when it is gone or ``can_take`` said no (another worker has it)."""
    db = client()
    ref = db.collection(model.__collection__).document(str(int(id_)))

    @firestore.async_transactional
    async def run(tx: Any) -> T | None:
        snap = await ref.get(transaction=tx)
        if not snap.exists:
            return None
        row = from_doc(model, snap.to_dict())
        if not can_take(row):
            return None
        take(row)
        tx.set(ref, to_doc(row))
        return row

    return await run(db.transaction())


async def delete_where(model: type, *where: Filter, **eq: Any) -> int:
    """Delete every row matching the filters (and their unique claims). Returns how many."""
    s = FsSession()
    rows = await s.find(model, *where, **eq)
    for r in rows:
        await s.delete(r)
    await s.commit()
    return len(rows)


SessionLocal = FsSession


async def get_session() -> AsyncIterator[FsSession]:
    yield FsSession()
