# Capacity: is it ready for 100,000 parents?

Short answer: **yes**. Production runs on **your VM** ([DEPLOY.md](DEPLOY.md)) with a budget of **1 CPU,
~2.5 GB of memory**, which handles roughly **100,000–150,000 registered parents**. Storage lasts longer: about
45 KB per parent per year, so 25 GB holds ~400,000. CI re-measures the numbers below on every push (job `load`).

| Stage | Hosting | Cost |
|---|---|---|
| Launch → ~100–150k parents | the VM, 1 CPU / ~2.5 GB for the stack | $0 (your VM) |
| More, or a VM that's needed for other sites | raise the caps in `.env` (more CPU, `API_WORKERS`) | $0 while the VM has room |
| Beyond the VM | Cloud Run + Supabase ([DEPLOY_CLOUDRUN.md](DEPLOY_CLOUDRUN.md), ready to use) | about $25–40/month at 100k |

## 1. How much traffic 100k parents make

Assumptions (deliberately on the high side for a baby app in its first year):

| | Value | Why |
|---|---|---|
| Registered parents | 100,000 | the target |
| Active on a given day | 40% → 40,000 | parents of infants open daily-routine apps often |
| Sessions per active parent per day | 3 | morning plan, a tick or two, a look at progress |
| Server requests per session | 3 | Today, Roadmap or Week, one tick. The phone shows fresh screens itself (`DATA_STRATEGY.md`), so tab switching costs nothing |
| **Daily requests** | **≈ 360,000** | **≈ 4 req/s on average** |

The peak is what matters, and the peak is the **09:00 daily push**:

| | Before | Now |
|---|---|---|
| When the 100k pushes go out | all in the first worker pass after 09:00 | each baby has a fixed minute in **09:00–09:44**, worker passes every 5 min |
| Parents opening within ~5 min of their push (30%) | 30,000 in ~10 min → ~150 req/s | ~670 a minute → **~35 req/s** |
| Plus normal daytime use | ~20 req/s | ~20 req/s |
| **Design peak** | | **~60 req/s**, and the system is sized for **10×** that |

If most parents live in one time zone (an Israeli launch), these are the real numbers. Several time zones
only make the peak smaller.

## 2. What the server can do

Measured in CI on a 4-vCPU GitHub runner that also runs Postgres and the load generator, so a production instance,
which runs neither, does at least as well per vCPU:

| Measurement (CI run of 29 Nov 2026) | Result |
|---|---|
| Full request in-process (auth → ownership → progress → JSON), one process | **2.2–2.5 ms** (Today, Roadmap, Week); before this release 5–6 ms |
| wrk, signed-in mix, 2 API processes, 16 connections | **570 req/s**, p50 35 ms, p90 52 ms, p99 111 ms |
| wrk, same, 128 connections (deliberate overload) | 536 req/s; the tail grows (p99 1.6 s) because requests queue |
| 150 simulated parents (sign-up, Today, ticks, Roadmap, Week) | 247 req/s, p50 17 ms, p95 under 200 ms, **0 errors** |
| `/health` (HTTP stack alone) | ~6,000 req/s |

On the VM the API gets 1 CPU (2 processes) and Postgres another: about **150–250 req/s** for the API, after
allowing for a slower ARM core. That's 2–4× the design peak of ~60 req/s at 100k parents.

What made it that fast (this release):

1. **Curriculum in memory.** Weeks, steps, exercises and milestones were loaded from Postgres on every
   request (Roadmap loaded all 53 weeks). They're now an in-memory snapshot per process (`content_cache.py`,
   60 s TTL, cleared by admin edits). Only per-baby progress is read from Postgres.
2. **Round trips per request cut from ~10 to ~5.** User id from the signed token; one `UNION ALL` for a
   baby's ticks, steps and milestones; no pool ping per request.
3. **Password hashing off the event loop.** scrypt (~50 ms) used to block every other request on that
   process during each login or sign-up.
4. **ETag / 304.** Unchanged responses cost no download.

## 3. Push notifications at 100k

| Step | Before | Now |
|---|---|---|
| Babies per pass | all loaded at once | streamed 2,000 at a time (flat memory) |
| Already-sent events | 3–4 queries each, every pass | skipped with one query per 2,000 |
| Sending | one at a time (100k × ~70 ms ≈ **2 hours**) | 32 in parallel on its own thread pool (≈ 500/s; one 45-minute wave ≈ 2,200 a minute, easily kept up with) |

`BS_WORKER_CONCURRENCY` raises it. FCM allows far more.

## 4. Database

- Postgres 16 in its own container, `max_connections=150`. Connections in use at most: API 2 × (10 + 10) + worker 38 ≈ 80.
- Every per-request query is by primary key or an indexed `baby_id` / `user_id` (unique constraints double as
  indexes). No new indexes were needed.
- Size at 100k parents: users and babies ≈ 50 MB; completions (≈ 3 a day per active parent for a year) ≈ 40M
  rows ≈ 4–5 GB in the first year. **Watch `df -h`**: the disk is shared with the other sites.
- Nightly `pg_dump` backups (`ops/backup-db.sh`, 14 days). Copy them off the VM.

## 5. Protecting the other sites on the VM

Every Baby Shark container has a memory and CPU cap (`API_CPUS`, `API_MEM_LIMIT`, …) and rotating logs (5 × 20 MB
each). Under any load, Baby Shark slows down itself; it cannot starve sakuramma.com or yalla-v.

## 6. What to watch, and when to grow

| Signal | Where | Act when |
|---|---|---|
| `GET /health/ready` | uptime monitor (e.g. UptimeRobot, free) | any failure |
| API CPU | `docker stats babyshark_backend` | steadily above ~70% of `API_CPUS` |
| Slow queries | `docker logs babyshark_db` (logs queries over 500 ms) | any repeat offender |
| Worker pass time | `docker logs babyshark_worker` ("worker pass: … in N s") | approaching 5 minutes |
| Disk | `df -h /` | above 70% |

Growth steps, in order of cost:

1. **Raise the caps** in `~/babyshark/.env` (`API_CPUS`, `API_WORKERS`, `DB_CPUS`, memory) while the VM has room.
2. **Move to Cloud Run + Supabase**: [DEPLOY_CLOUDRUN.md](DEPLOY_CLOUDRUN.md) is built and tested in CI. It takes
   about 45 minutes of setup plus a database restore from a backup.
3. **A bigger database** (Supabase compute size or read replica) when the database becomes the bottleneck.

## 7. Re-measuring

- CI job `load` on every push to `main`: cost per request, wrk throughput and latency, and 150 simulated parents.
- By hand, against any environment that isn't serving real users:
  ```bash
  python tools/load/loadtest.py --base-url https://STAGING-URL --users 100 --duration 60
  python tools/load/wrk_setup.py --base-url https://STAGING-URL > /tmp/mix.lua && wrk -t2 -c32 -d30s --latency -s /tmp/mix.lua https://STAGING-URL
  ```
  Each simulated parent creates a real account, so don't run these against production once real parents are on it.
