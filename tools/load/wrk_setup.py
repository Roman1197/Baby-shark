#!/usr/bin/env python3
"""Create a load-test parent with a baby and print a wrk Lua script that cycles Today, Roadmap and Week.

    python ../tools/load/wrk_setup.py --base-url http://127.0.0.1:8000 > /tmp/mix.lua
    wrk -t4 -c128 -d30s --latency -s /tmp/mix.lua http://127.0.0.1:8000

Every request carries the parent's token and Accept-Language: he, so it runs the full path: auth, the
baby ownership check, the subscription check, the per-baby Postgres reads and localisation. No
If-None-Match is sent, so every response is a full 200.
"""

from __future__ import annotations

import argparse
import uuid
from datetime import date, timedelta

import httpx

ap = argparse.ArgumentParser()
ap.add_argument("--base-url", default="http://127.0.0.1:8000")
a = ap.parse_args()

with httpx.Client(base_url=a.base_url, timeout=30) as c:
    r = c.post("/auth/register", json={"email": f"wrk-{uuid.uuid4().hex[:12]}@example.com", "password": "wrk-load-pass-123"})
    r.raise_for_status()
    token = r.json()["access_token"]
    h = {"Authorization": f"Bearer {token}"}
    born = (date.today() - timedelta(days=15)).isoformat()
    baby = c.post("/me/babies", headers=h, json={"name": "Wrk", "birth_date": born}).json()["id"]
    week = c.get(f"/babies/{baby}/today", headers=h).json()["week_number"]

print(f'''local paths = {{"/babies/{baby}/today", "/babies/{baby}/roadmap", "/babies/{baby}/weeks/{week}"}}
local i = 0
request = function()
  i = i + 1
  return wrk.format("GET", paths[(i % 3) + 1], {{["Authorization"] = "Bearer {token}", ["Accept-Language"] = "he"}})
end
response = function(status, headers, body)
  if status ~= 200 then print("unexpected status " .. status) end
end''')
