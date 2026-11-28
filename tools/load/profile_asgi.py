#!/usr/bin/env python3
"""Profile full requests through the ASGI app in-process (no network, no client library).

Run from backend/ against a seeded database with the API's settings. Prints ms per request for the
signed-in Today / Roadmap / Week mix and a cProfile of where that time goes.
"""

from __future__ import annotations

import asyncio
import cProfile
import io
import json
import pstats
import sys
import time
import uuid
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))

from app.main import app  # noqa: E402


async def call(method: str, path: str, headers: dict[str, str] | None = None, body: dict | None = None):
    raw = json.dumps(body).encode() if body is not None else b""
    hdrs = [(k.lower().encode(), v.encode()) for k, v in (headers or {}).items()]
    if body is not None:
        hdrs += [(b"content-type", b"application/json"), (b"content-length", str(len(raw)).encode())]
    scope = {"type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "method": method, "scheme": "http",
             "path": path, "raw_path": path.encode(), "query_string": b"", "root_path": "", "headers": hdrs,
             "client": ("127.0.0.1", 1234), "server": ("127.0.0.1", 8000)}
    sent = False
    out = {"status": 0, "body": b""}

    async def receive():
        nonlocal sent
        if not sent:
            sent = True
            return {"type": "http.request", "body": raw, "more_body": False}
        await asyncio.sleep(3600)

    async def send(m):
        if m["type"] == "http.response.start":
            out["status"] = m["status"]
        elif m["type"] == "http.response.body":
            out["body"] += m.get("body", b"")

    await app(scope, receive, send)
    return out


async def main() -> None:
    r = await call("POST", "/auth/register", body={"email": f"asgi-{uuid.uuid4().hex[:10]}@example.com", "password": "asgi-pass-12345"})
    token = json.loads(r["body"])["access_token"]
    h = {"Authorization": f"Bearer {token}", "Accept-Language": "he"}
    born = (date.today() - timedelta(days=15)).isoformat()
    baby = json.loads((await call("POST", "/me/babies", h, {"name": "Asgi", "birth_date": born}))["body"])["id"]
    paths = [f"/babies/{baby}/today", f"/babies/{baby}/roadmap", f"/babies/{baby}/weeks/2"]
    for p in paths:
        assert (await call("GET", p, h))["status"] == 200, p

    for p in paths:
        n = 300
        t = time.perf_counter()
        for _ in range(n):
            await call("GET", p, h)
        print(f"{p.split('/')[-1]:8s} {(time.perf_counter() - t) / n * 1000:6.2f} ms/request (full ASGI stack)")

    prof = cProfile.Profile()
    prof.enable()
    for _ in range(100):
        for p in paths:
            await call("GET", p, h)
    prof.disable()
    s = io.StringIO()
    pstats.Stats(prof, stream=s).sort_stats("tottime").print_stats(30)
    print(s.getvalue())


if __name__ == "__main__":
    asyncio.run(main())
