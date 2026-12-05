"""One summary document per baby with all of its progress, so a screen costs one read instead of one per tick.

``baby_progress/<baby_id>``: ``ex`` = ["<week>:<exercise_id>", ...], ``steps`` = [step_id, ...],
``ms`` = {"<milestone_id>": status}. The tick rows (baby_exercise_completions, ...) stay the source of truth (the
calendar and the statistics read them); this document mirrors them with atomic updates, so two taps at once
can't overwrite each other. A missing document is rebuilt from the rows on the next read.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from google.api_core import exceptions as gexc
from google.cloud import firestore

from app.fs import FsSession, client
from app.models import BabyExerciseCompletion, BabyMilestoneStatus, BabyStepCompletion

COLLECTION = "baby_progress"
log = logging.getLogger("babyshark.progress")


def _ref(baby_id: int) -> Any:
    return client().collection(COLLECTION).document(str(baby_id))


def _key(week: int, exercise_id: int) -> str:
    return f"{week}:{exercise_id}"


async def load(session: FsSession, baby_id: int) -> tuple[set[tuple[int, int]], set[int], dict[int, str]]:
    """(completed (week, exercise_id) pairs, ticked step ids, milestone statuses)."""
    snap = await _ref(baby_id).get()
    if snap.exists:
        d = snap.to_dict()
        pairs = {tuple(int(x) for x in k.split(":")) for k in d.get("ex", [])}
        return pairs, {int(s) for s in d.get("steps", [])}, {int(k): v for k, v in (d.get("ms") or {}).items()}  # type: ignore[misc]
    ex, st, ms = await asyncio.gather(
        session.find(BabyExerciseCompletion, baby_id=baby_id),
        session.find(BabyStepCompletion, baby_id=baby_id),
        session.find(BabyMilestoneStatus, baby_id=baby_id),
    )
    pairs = {(r.week_number, r.exercise_id) for r in ex}
    steps = {r.step_id for r in st}
    statuses = {r.milestone_id: r.status for r in ms}
    await _ref(baby_id).set({"ex": sorted(_key(w, e) for w, e in pairs), "steps": sorted(steps),
                             "ms": {str(k): v for k, v in statuses.items()}})
    return pairs, steps, statuses


async def _update(baby_id: int, changes: dict[str, Any]) -> None:
    try:
        await _ref(baby_id).update(changes)
    except gexc.NotFound:
        pass  # not built yet: the next read builds it from the rows, which already have this change
    except Exception:  # never leave a stale summary behind: drop it, the next read rebuilds it
        log.exception("progress summary update failed for baby %s; rebuilding on next read", baby_id)
        await _ref(baby_id).delete()


async def exercise(baby_id: int, week: int, exercise_id: int, done: bool) -> None:
    op = firestore.ArrayUnion if done else firestore.ArrayRemove
    await _update(baby_id, {"ex": op([_key(week, exercise_id)])})


async def steps(baby_id: int, step_ids: list[int], done: bool) -> None:
    if step_ids:
        op = firestore.ArrayUnion if done else firestore.ArrayRemove
        await _update(baby_id, {"steps": op(step_ids)})


async def milestone(baby_id: int, milestone_id: int, status: str) -> None:
    await _update(baby_id, {f"ms.`{milestone_id}`": status})


async def forget(baby_id: int) -> None:
    await _ref(baby_id).delete()
