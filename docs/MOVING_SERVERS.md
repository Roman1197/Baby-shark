# Moving Baby Shark to another server (or growing on the same one)

> **Superseded:** production now runs on Firebase (Cloud Run + Firestore). See [FIREBASE.md](FIREBASE.md). This page describes the former PostgreSQL setup.

The backend runs entirely in Docker Compose (`docker-compose.prod.yml`). Nothing in the code or the image knows which
server it's on. Everything that differs between servers lives in that server's `.env`:

| What | Setting in `.env` | Default |
|---|---|---|
| CPU and memory per container | `API_CPUS`, `API_MEM_LIMIT`, `DB_CPUS`, `DB_MEM_LIMIT`, `WORKER_CPUS`, `WORKER_MEM_LIMIT` | 1 CPU, ~2.5 GB in total |
| API processes | `API_WORKERS` | 2 |
| Postgres memory | `PG_SHARED_BUFFERS`, `PG_EFFECTIVE_CACHE_SIZE` | 256 MB / 768 MB |
| Built-in database or an external one | `COMPOSE_PROFILES` (with or without `db`), `BS_DATABASE_URL` | built-in |
| Push worker on this server | `COMPOSE_PROFILES` (with or without `worker`) | yes |
| Public access | `COMPOSE_PROFILES` (with or without `tunnel`), `BABYSHARK_TUNNEL_TOKEN` | own Cloudflare tunnel |
| Local port | `API_BIND`, `API_HOST_PORT` | 127.0.0.1:8100 |
| App folder on the server (GitHub variable) | `BABYSHARK_APP_DIR` | `~/babyshark` |

It runs on x86 and ARM alike: the image is built on the server itself.

## Grow on the same server

Edit `~/babyshark/.env`, for example `API_CPUS=2`, `API_WORKERS=3`, `DB_MEM_LIMIT=2g`, `PG_SHARED_BUFFERS=512MB`, then:
```bash
cd ~/babyshark && docker compose -p babyshark -f docker-compose.prod.yml up -d
```
Only containers whose settings changed restart, which takes a few seconds. Keep
`API_WORKERS × (BS_DB_POOL_SIZE + BS_DB_MAX_OVERFLOW) + 40` under 150 database connections.

## Move to a new server (about 20 minutes, a few minutes of downtime)

The public address doesn't change: the Cloudflare tunnel token works on any server, so the new server takes over
the same `babyshark-api.yalla-v.com` as soon as its stack starts.

On the **new server** (any Linux with Docker and Docker Compose):
1. `mkdir -p ~/babyshark` and copy the old server's `.env` into it (`scp`). Adjust the CPU and memory caps to the new machine.
2. Register a GitHub runner with the label `babyshark-prod` ([DEPLOY.md part 3](DEPLOY.md#part-3--the-github-runner-for-baby-shark-on-the-vm)).
   Pick Linux and the new machine's architecture (x64 or ARM64).
3. Run **Actions → Deploy backend (VM)**. It copies the code, builds and starts the stack, with an empty database for now.

Then the switch:

4. **Old server:** stop the app and take a final backup:
   ```bash
   cd ~/babyshark && docker compose -p babyshark -f docker-compose.prod.yml stop backend worker tunnel
   ~/babyshark/ops/backup-db.sh
   ```
5. Copy the newest `~/babyshark-backups/babyshark_*.dump` to the new server.
6. **New server:** `~/babyshark/ops/restore-db.sh ~/babyshark_YYYYMMDD_HHMMSS.dump` (type `RESTORE`). It restores and
   starts the stack. The tunnel connects and traffic moves to the new server.
7. Check `https://babyshark-api.yalla-v.com/health/ready`, sign in on the app, and look at a baby's progress.
8. **Old server:** remove the old runner (`cd ~/actions-runner-babyshark && sudo ./svc.sh stop && sudo ./svc.sh uninstall`,
   then delete it in GitHub → Settings → Actions → Runners), and once you're sure, remove the old stack:
   `cd ~/babyshark && docker compose -p babyshark -f docker-compose.prod.yml down`. Add `-v` only when you also
   want to delete the old database for good.
9. Set up the backup cron on the new server ([DEPLOY.md part 5](DEPLOY.md#part-5--backups-once-on-the-vm)).

## Use an external or managed database

For example a bigger database server, or a managed Postgres (Supabase, Neon, AWS RDS, Google Cloud SQL):
1. Back up (`ops/backup-db.sh`) and restore into the new database:
   `RESTORE_DATABASE_URL=postgresql://USER:PASSWORD@HOST:5432/DB ~/babyshark/ops/restore-db.sh file.dump`
2. In `.env`: `COMPOSE_PROFILES=worker,tunnel` (no `db`), `BS_DATABASE_URL=postgresql+asyncpg://USER:PASSWORD@HOST:5432/DB`,
   and usually `BS_DB_SSL=true`. Behind PgBouncer or Supabase port 6543, also `BS_DB_TRANSACTION_POOLER=true`.
3. For backups: `BACKUP_DATABASE_URL=postgresql://…` in the cron line, before `ops/backup-db.sh`.
4. Deploy. The API and worker now use the external database, and the built-in one is no longer started.

## Several servers behind one address

The API keeps no state of its own: sessions are signed tokens, and the content cache and rate limits are in memory
and rebuilt on demand. So several servers can run the API against one external database. Use the same tunnel
token on each, and Cloudflare spreads traffic across them. One server has `COMPOSE_PROFILES=worker,tunnel`, the
others `COMPOSE_PROFILES=tunnel`. A second worker would be safe (each push is claimed once), but it only adds load.

## Fully managed instead

When you'd rather not run servers at all: [DEPLOY_CLOUDRUN.md](DEPLOY_CLOUDRUN.md) (Cloud Run + Supabase) uses the same image.
