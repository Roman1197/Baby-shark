#!/usr/bin/env python3
"""Load test for the Baby Shark API: simulated parents using the app the way the phone does.

Each virtual parent signs up, adds a baby (born 0–30 days ago, so the published weeks are used), and then
loops until the end: open Today → maybe tick an exercise → open Roadmap → open a Week → pause. Revisits
send If-None-Match like the app does, so 304s are part of the mix.

    python tools/load/loadtest.py --base-url http://127.0.0.1:8000 --users 200 --duration 60
    python tools/load/loadtest.py --base-url https://babyshark-api.yalla-v.com --users 50 --duration 30 --think 2

Prints requests/s, latency percentiles and errors per endpoint, and exits 1 if the error rate is above
--max-error-rate. Needs only httpx (already a backend dependency). Do not point it at production with
real users on it; every virtual parent creates a real account.
"""

from __future__ import annotations

import argparse
import asyncio
import random
import statistics
import sys
import time
import uuid
from collections import defaultdict
from datetime import date, timedelta

import httpx


class Stats:
    def __init__(self) -> None:
        self.lat: dict[str, list[float]] = defaultdict(list)
        self.codes: dict[str, dict[int, int]] = defaultdict(lambda: defaultdict(int))
        self.errors: dict[str, int] = defaultdict(int)

    def add(self, name: str, seconds: float, code: int) -> None:
        self.lat[name].append(seconds)
        self.codes[name][code] += 1
        if code >= 500 or code == 0 or code == 429:
            self.errors[name] += 1


async def timed(stats: Stats, name: str, coro):
    t = time.perf_counter()
    try:
        r = await coro
        code = r.status_code
    except (httpx.HTTPError, asyncio.TimeoutError):
        r, code = None, 0
    stats.add(name, time.perf_counter() - t, code)
    return r


async def parent(client: httpx.AsyncClient, stats: Stats, deadline: float, think: float, lang: str) -> None:
    email = f"load-{uuid.uuid4().hex[:16]}@example.com"
    r = await timed(stats, "POST /auth/register", client.post("/auth/register", json={"email": email, "password": "load-test-pass-123"}))
    if r is None or r.status_code != 201:
        return
    h = {"Authorization": f"Bearer {r.json()['access_token']}", "Accept-Language": lang}
    born = date.today() - timedelta(days=random.randint(0, 30))
    r = await timed(stats, "POST /me/babies", client.post("/me/babies", headers=h, json={"name": "Load", "birth_date": born.isoformat()}))
    if r is None or r.status_code != 201:
        return
    baby = r.json()["id"]
    etags: dict[str, str] = {}

    async def get(name: str, url: str):
        hh = dict(h)
        if url in etags:
            hh["If-None-Match"] = etags[url]
        resp = await timed(stats, name, client.get(url, headers=hh))
        if resp is not None and resp.status_code == 200 and "etag" in resp.headers:
            etags[url] = resp.headers["etag"]
        return resp

    while time.monotonic() < deadline:
        today = await get("GET today", f"/babies/{baby}/today")
        if today is not None and today.status_code == 200 and random.random() < 0.5:
            free = [c for c in today.json()["exercises"] if not c["locked"]]
            if free:
                ex = random.choice(free)["id"]
                await timed(stats, "POST complete", client.post(f"/babies/{baby}/exercises/{ex}/complete", headers=h))
        await asyncio.sleep(random.uniform(0, think))
        await get("GET roadmap", f"/babies/{baby}/roadmap")
        await asyncio.sleep(random.uniform(0, think))
        week = today.json()["week_number"] if today is not None and today.status_code == 200 else 0
        await get("GET week", f"/babies/{baby}/weeks/{week}")
        await asyncio.sleep(random.uniform(0, think))


def pct(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    s = sorted(values)
    return s[min(len(s) - 1, int(round(p / 100 * (len(s) - 1))))]


async def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base-url", default="http://127.0.0.1:8000")
    ap.add_argument("--users", type=int, default=100, help="concurrent virtual parents")
    ap.add_argument("--duration", type=float, default=60, help="seconds of steady load after ramp-up")
    ap.add_argument("--ramp", type=float, default=10, help="seconds to start all users")
    ap.add_argument("--think", type=float, default=1.0, help="max pause between screens, seconds")
    ap.add_argument("--max-error-rate", type=float, default=0.01)
    ap.add_argument("--markdown", help="also write the report as Markdown to this file")
    a = ap.parse_args()

    stats = Stats()
    limits = httpx.Limits(max_connections=a.users, max_keepalive_connections=a.users)
    start = time.monotonic()
    deadline = start + a.ramp + a.duration
    langs = ["en", "he", "ru", "ar", "es", "de", "fr", "it", "nl"]
    async with httpx.AsyncClient(base_url=a.base_url, timeout=30, limits=limits) as client:
        async def delayed(i: int):
            await asyncio.sleep(a.ramp * i / max(1, a.users))
            await parent(client, stats, deadline, a.think, random.choice(langs))
        await asyncio.gather(*(delayed(i) for i in range(a.users)))
    elapsed = time.monotonic() - start

    total = sum(len(v) for v in stats.lat.values())
    errors = sum(stats.errors.values())
    rows = []
    for name in sorted(stats.lat):
        v = stats.lat[name]
        codes = ", ".join(f"{c}×{n}" for c, n in sorted(stats.codes[name].items()))
        rows.append((name, len(v), len(v) / elapsed, statistics.median(v) * 1000, pct(v, 95) * 1000, pct(v, 99) * 1000, codes))
    lines = [
        f"**{a.users} parents, {elapsed:.0f}s, {total} requests, {total / elapsed:.0f} req/s, errors {errors} ({errors / max(1, total):.2%})**",
        "",
        "| endpoint | requests | req/s | p50 ms | p95 ms | p99 ms | status codes |",
        "|---|---:|---:|---:|---:|---:|---|",
        *[f"| {n} | {c} | {r:.1f} | {p50:.0f} | {p95:.0f} | {p99:.0f} | {codes} |" for n, c, r, p50, p95, p99, codes in rows],
    ]
    report = "\n".join(lines)
    print(report)
    if a.markdown:
        with open(a.markdown, "a", encoding="utf-8") as f:
            f.write(report + "\n")
    rate = errors / max(1, total)
    if rate > a.max_error_rate:
        print(f"FAIL: error rate {rate:.2%} is above {a.max_error_rate:.2%}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
