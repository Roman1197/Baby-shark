# Deploying the Baby Shark API to production

The Baby Shark backend runs on the Oracle Cloud VM (Ampere A1, **ARM64**) as its own Compose project,
`babyshark`. It has its own Postgres, worker, Cloudflare tunnel, network and volume. It shares nothing with
the sakura site, and nothing on that site is touched.

```
Phone apps / admin portal ── https://<api-hostname> ── Cloudflare ── babyshark_tunnel (outbound only)
                                                                         │ (babyshark default network)
                                                                         ▼
                                              babyshark_backend :8000 ── babyshark_db (Postgres 16)
                                              babyshark_worker (push, reminders)
  Host: 127.0.0.1:8100 only (local checks). Postgres has no host port.
```

Deploys run from GitHub Actions on a runner that lives on the VM (`.github/workflows/deploy-backend.yml`).
Every image is built on the VM itself, so it is ARM64 with no cross-building.

---

## 0. Access rules for the agent
- Create a separate SSH key for any agent: `ssh-keygen -t ed25519 -f babyshark_agent`. Add only the `.pub`
  to `~/.ssh/authorized_keys`, or better, to a separate Linux user. Keep your own key to yourself.
- Adding a user to the `docker` group gives full control of every container, including sakura's.
  Remove the key, or delete the user, when the work is done.
- Never run `docker system prune --volumes`, `docker volume prune`, or `docker compose down` in
  `~/sakura-mma`. Do not restart the Docker service.

## 1. Check the VM (run once, on the VM)
```bash
nproc && free -h && df -h / && docker ps
uname -m                  # must print aarch64
```

## 2. Create the Baby Shark tunnel (Cloudflare Zero Trust)
1. Zero Trust → **Networks → Tunnels → Create a tunnel** → type *Cloudflared* → name `babyshark`.
2. Copy the token (`eyJ…`). It goes in `.env` as `BABYSHARK_TUNNEL_TOKEN`.
3. Under **Public hostname**, add the API hostname (for example `babyshark-api.<your-domain>`) with
   service `HTTP` and URL `babyshark_backend:8000`. The tunnel runs in the same Compose network, so this
   name resolves. Do not edit the sakura tunnel.

## 3. Create the server `.env` (on the VM, once)
```bash
mkdir -p ~/babyshark
# The repo is private, so paste the template instead of downloading it. Its content is .env.prod.example
# in the repo. Then fill it in:
nano ~/babyshark/.env && chmod 600 ~/babyshark/.env
```
Fill every `CHANGE_ME` value. Generate secrets with `openssl rand -hex 32`:
- `BABYSHARK_TUNNEL_TOKEN` (from step 2)
- `POSTGRES_PASSWORD`, `BS_JWT_SECRET`, `BS_SEED_ADMIN_PASSWORD`, `BS_REVENUECAT_WEBHOOK_SECRET`
- `BS_CORS_ORIGINS`: the admin portal origin as a JSON list

The file is untracked and lives only on the server. The deploy never overwrites it.

## 4. Register the GitHub runner for this repo (on the VM)
Use a **separate folder**, not `~/actions-runner` (that belongs to sakura).
1. In GitHub: repo `Roman1197/Baby-shark` → **Settings → Actions → Runners → New self-hosted runner**
   → Linux, ARM64. Copy the download and token commands it shows.
2. On the VM:
   ```bash
   mkdir -p ~/actions-runner-babyshark && cd ~/actions-runner-babyshark
   # run the download + extract commands from GitHub, then:
   ./config.sh --url https://github.com/Roman1197/Baby-shark --token <TOKEN> \
     --name babyshark-vm --labels babyshark --unattended
   sudo ./svc.sh install ubuntu && sudo ./svc.sh start
   ```
3. The runner must be able to run `docker` without sudo. It already can, because `ubuntu` is in the
   `docker` group.

Only `main` deploys, through the workflow. Anyone who can push to `main` can run code on this VM, so keep
branch protection on.

## 5. Deploy
Push to `main` (or run the *Deploy backend* workflow by hand). The job:
1. Checks it is on ARM64.
2. Copies the committed code to `~/babyshark` (never `.env`).
3. Runs `docker compose -p babyshark -f docker-compose.prod.yml up -d --build`.
4. Runs `seed.py --no-demo` (idempotent) and checks `http://127.0.0.1:8100/health`.

The API container runs `alembic upgrade head` on every start.

First-time check from the VM:
```bash
curl -s http://127.0.0.1:8100/health                  # {"status":"ok"}
curl -s https://<api-hostname>/health                 # through the tunnel
docker ps --filter name=babyshark                     # babyshark_db, _backend, _worker, _tunnel
```

## 6. Backups
```bash
chmod +x ~/babyshark/ops/backup-db.sh
~/babyshark/ops/backup-db.sh                          # test once
crontab -e
# add:
15 3 * * * $HOME/babyshark/ops/backup-db.sh >> $HOME/babyshark-backups/backup.log 2>&1
```
Dumps go to `~/babyshark-backups` and are kept for 14 days. They are compressed `pg_dump -Fc` files, and
each one is verified with `pg_restore --list` before it counts. **Copy the dumps off the VM** (for example to
your computer or to object storage) regularly. A backup on the same disk does not protect against losing the VM.

To restore:
```bash
docker exec -i babyshark_db pg_restore -U babyshark -d babyshark --clean --if-exists < babyshark_<stamp>.dump
```

## Day-to-day
```bash
docker logs --tail 100 -f babyshark_backend
docker logs --tail 100 -f babyshark_worker
cd ~/babyshark && docker compose -p babyshark -f docker-compose.prod.yml ps
```

Rolling back means reverting the commit on `main`, which redeploys automatically. Migrations are not
reversed automatically, so check any migration before you roll back code that depends on it.

## Notes
- The worker is the only process that sends push notifications. The API never sends them directly.
- Media uploads need the S3-compatible settings in `.env`. Until those are set, uploads fail, but the rest
  of the API works.
- Without `BS_REVENUECAT_SECRET_KEY`, `POST /me/subscription/sync` returns the stored subscription state
  without checking the store. The RevenueCat webhook still updates it.
