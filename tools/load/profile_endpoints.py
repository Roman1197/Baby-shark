#!/usr/bin/env python3
"""Server-side cost of the parent endpoints, without HTTP or a load generator in the way.

Run from backend/ against a seeded database (alembic upgrade head && python seed.py --no-demo):
    python ../tools/load/profile_endpoints.py
Prints the average milliseconds per call of Today, Roadmap and Week (service function + JSON encoding),
and a cProfile of Roadmap, so a slow path shows up before it reaches production.
"""

from __future__ import annotations

import asyncio
import cProfile
import io
import pstats
import sys
import time
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))

from app.db import SessionLocal  # noqa: E402
from app.models import Baby, User  # noqa: E402
from app.services import parent_flow_service as svc  # noqa: E402

N = 200


async def main() -> None:
    async with SessionLocal() as s:
        user = User(email=f"profile-{time.time_ns()}@example.com", password_hash="x", role="parent")
        s.add(user)
        await s.flush()
        baby = Baby(user_id=user.id, name="Probe", birth_date=date.today() - timedelta(days=15), preferred_minutes=10)
        s.add(baby)
        await s.commit()
        await s.refresh(baby)

        async def bench(name, fn):
            await fn()  # warm the content cache
            t = time.perf_counter()
            for _ in range(N):
                r = await fn()
                r.model_dump_json()
            ms = (time.perf_counter() - t) / N * 1000
            print(f"{name:8s} {ms:7.2f} ms/call  ({1000 / ms:6.0f} calls/s on one process)")

        await bench("today", lambda: svc.today(s, baby, "he"))
        await bench("roadmap", lambda: svc.roadmap(s, baby, "he"))
        await bench("week", lambda: svc.week_detail(s, baby, 2, "he"))

        prof = cProfile.Profile()
        prof.enable()
        for _ in range(50):
            (await svc.roadmap(s, baby, "he")).model_dump_json()
        prof.disable()
        out = io.StringIO()
        pstats.Stats(prof, stream=out).sort_stats("cumulative").print_stats(25)
        print(out.getvalue())


if __name__ == "__main__":
    asyncio.run(main())
