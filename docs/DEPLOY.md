# Deploying the Baby Shark API to production (Oracle VM)

> **Superseded:** production now runs on Firebase (Cloud Run + Firestore). See [FIREBASE.md](FIREBASE.md). This page describes the former PostgreSQL setup.

Production runs on your Oracle VM (ARM64) as its own Compose project, `babyshark`, with its own Postgres,
worker, volume and **its own Cloudflare tunnel**. The public address is a subdomain of yalla-v.com. Deploys come
from GitHub Actions, through a self-hosted runner on the VM. Nothing of the sakura or yalla-v sites is used or changed.

```
Phone apps / admin portal ── https://babyshark-api.yalla-v.com ── Cloudflare ── babyshark_tunnel (outbound only)
                                                                                       │ (babyshark network)
                                                                                       ▼
                                                            babyshark_backend :8000 ── babyshark_db (Postgres 16)
                                                            babyshark_worker (push, reminders)
  Host: 127.0.0.1:8100 only (local checks). Postgres has no host port.
```

Default budget: **1 CPU and about 2.5 GB of memory** for the whole stack, enough for roughly 100,000–150,000
parents ([SCALING.md](SCALING.md)). When the VM is outgrown, [DEPLOY_CLOUDRUN.md](DEPLOY_CLOUDRUN.md) is ready.

---

## Part 1 — Baby Shark's own tunnel under yalla-v.com (Cloudflare dashboard, 5 min)

A separate tunnel, so yalla-v's tunnel and config are never touched or restarted.

- [ ] **1.1** <https://one.dash.cloudflare.com> → the account that has `yalla-v.com` → **Networks → Tunnels →
      Create a tunnel** → **Cloudflared** → name `babyshark`.
- [ ] **1.2** On the "Install connector" page, copy the **token**: the long `eyJ…` value after `--token` in the
      command it shows. It goes in `.env` as `BABYSHARK_TUNNEL_TOKEN` (part 2). Don't run the install command: the
      stack runs the connector itself.
- [ ] **1.3** **Public hostname** → Subdomain `babyshark-api`, Domain `yalla-v.com`, Type `HTTP`,
      URL `babyshark_backend:8000` → **Save**. Cloudflare creates the DNS record for you.

Until the stack is running (part 4), the address shows a Cloudflare error page. That is expected.

## Part 2 — Server `.env` (once, on the VM)

- [ ] **2.1** `mkdir -p ~/babyshark`
- [ ] **2.2** `nano ~/babyshark/.env`. The repo is private, so paste the content of `.env.prod.example`
      from GitHub instead of downloading it.
- [ ] **2.3** Fill every `CHANGE_ME` value. `BABYSHARK_TUNNEL_TOKEN` is the token from 1.2. Keep
      `COMPOSE_PROFILES=db,worker,tunnel` (built-in database, push worker, own tunnel). All server-specific settings,
      including CPU and memory, are in this file: see [MOVING_SERVERS.md](MOVING_SERVERS.md). Generate secrets with `openssl rand -hex 32`:
      `POSTGRES_PASSWORD`, `BS_JWT_SECRET`, `BS_SEED_ADMIN_PASSWORD`, `BS_REVENUECAT_WEBHOOK_SECRET`.
      Set `BS_CORS_ORIGINS` to the admin portal origin as a JSON list.
- [ ] **2.4** `chmod 600 ~/babyshark/.env`

The file lives only on the server. The deploy never overwrites it.

## Part 3 — The GitHub runner for Baby Shark (on the VM)

Same pattern as the sakura runner, but a **separate folder, name and label**. Do not reuse
`~/actions-runner`, which belongs to sakura.

- [ ] **3.1 Open the runner page.** Go to
      <https://github.com/Roman1197/Baby-shark/settings/actions/runners/new>
      (repository → **Settings → Actions → Runners → New self-hosted runner**).
      Choose **Linux** and **ARM64**. Keep the tab open: the token expires in about an hour.

- [ ] **3.2 Download the runner.** On the VM, paste the **Download** commands from that page:
      ```bash
      mkdir -p ~/actions-runner-babyshark && cd ~/actions-runner-babyshark
      # paste the curl / shasum / tar commands from the GitHub page, one at a time
      ```
      The `shasum` check should show `OK`.

- [ ] **3.3 Configure it with the label `babyshark-prod`.** The deploy job only runs on that label. Copy
      only the token from the **Configure** block:
      ```bash
      ./config.sh --url https://github.com/Roman1197/Baby-shark \
        --token PASTE-THE-TOKEN-HERE \
        --name babyshark-vm --labels babyshark-prod --unattended
      ```
      It should show `Settings Saved.` If it reports missing libraries (for example libicu), run
      `sudo ./bin/installdependencies.sh` and repeat this step.

- [ ] **3.4 Run it as a service** so it survives reboots:
      ```bash
      sudo ./svc.sh install $USER
      sudo ./svc.sh start
      sudo ./svc.sh status        # should show: active (running)
      ```

- [ ] **3.5 Check on GitHub.** Settings → Actions → Runners: **babyshark-vm** is **Idle**, with labels
      `self-hosted`, `Linux`, `ARM64`, `babyshark-prod`.

- [ ] **3.6 Let the runner use Docker.** `docker ps` must work without sudo. If it says permission denied:
      `sudo usermod -aG docker $USER`, then log out and back in.

**Security:** the runner can control Docker on this VM, so anyone who can push to `main` of
`Roman1197/Baby-shark` can run commands here. Keep the repo private and protect `main`. To remove the
runner later: `cd ~/actions-runner-babyshark && sudo ./svc.sh stop && sudo ./svc.sh uninstall`, then remove
it in GitHub under Settings → Actions → Runners.

## Part 4 — First deploy

- [ ] **4.1 Pre-flight** on the VM:
      ```bash
      nproc && free -h && df -h / && docker ps --format '{{.Names}}'
      uname -m                                   # aarch64
      cat ~/babyshark/.env | grep -c CHANGE_ME                   # should print 0
      ```
      The stack needs about 1 CPU and 2.5 GB free (`free -h`, "available"). If the VM has less, lower the caps in `.env`.

- [ ] **4.2 Run the deploy.** GitHub → **Actions → Deploy backend → Run workflow** → branch `main`.
      Pushes to `main` that touch `backend/`, the compose file or `ops/` also deploy by themselves.
      The job: checks ARM64 → checks `.env` → copies the code to `~/babyshark`
      (never `.env`) → `docker compose -p babyshark -f docker-compose.prod.yml up -d --build` → runs
      `seed.py --no-demo` → checks `http://127.0.0.1:8100/health/ready` (the API and Postgres both answer).

- [ ] **4.3 Verify:**
      ```bash
      curl -s http://127.0.0.1:8100/health/ready                # {"status":"ready"}
      curl -s https://babyshark-api.yalla-v.com/health/ready    # through the babyshark tunnel
      docker logs babyshark_backend 2>&1 | head                 # "Refusing to start in production" = a placeholder left in .env
      docker ps --filter name=babyshark                         # _db, _backend, _worker, _tunnel
      ```

## Part 5 — Backups (once, on the VM)

- [ ] **5.1** `chmod +x ~/babyshark/ops/backup-db.sh && ~/babyshark/ops/backup-db.sh` (test once)
- [ ] **5.2** `crontab -e`, add:
      ```
      15 3 * * * $HOME/babyshark/ops/backup-db.sh >> $HOME/babyshark-backups/backup.log 2>&1
      ```
Dumps go to `~/babyshark-backups`, compressed (`pg_dump -Fc`), and are checked with `pg_restore --list`.
They are kept 14 days. **Copy them off the VM regularly.** A backup on the same disk does not protect you if
the VM is lost. Restore with:
```bash
docker exec -i babyshark_db pg_restore -U babyshark -d babyshark --clean --if-exists < babyshark_<stamp>.dump
```

---

## Everyday use
- **Deploy:** Actions → Deploy backend → Run workflow (branch `main`), or push to `main`.
- **Logs:** `docker logs --tail 100 -f babyshark_backend` (and `babyshark_worker`).
- **Status:** `cd ~/babyshark && docker compose -p babyshark -f docker-compose.prod.yml ps`
- **Rollback:** revert the commit on `main` and deploy again. Migrations do not reverse automatically, so
  check any migration before rolling back code that depends on it.

## Troubleshooting
| What you see | What to do |
|---|---|
| Job waits forever ("Waiting for a runner") | The runner is not Idle. On the VM: `cd ~/actions-runner-babyshark && sudo ./svc.sh status`, then `sudo ./svc.sh start` if stopped. |
| "Create ~/babyshark/.env first" | Do part 2. |
| Health check fails | `docker logs --tail 80 babyshark_backend`. Usually a missing or wrong value in `.env`. |
| `https://babyshark-api.yalla-v.com` shows a Cloudflare error | `docker logs babyshark_tunnel`: a wrong token (1.2), or the public hostname's URL isn't `babyshark_backend:8000` (1.3). Make sure `babyshark_backend` is up. |
| `uname -m` is not `aarch64` | The job stops on purpose. The runner must be on the ARM64 VM. |

## Notes
- **Moving servers or growing:** [MOVING_SERVERS.md](MOVING_SERVERS.md). The stack is plain Docker Compose,
  configured only by `.env`; the tunnel token works on any server, so a move needs no DNS change.
- The worker is the only process that sends push notifications. It runs a pass every 5 minutes and logs how long each pass took.
- Production hides `/docs` and `/openapi.json`. Set `BS_EXPOSE_DOCS=true` in `.env` to show them.
- The API refuses to start in production while `.env` still has a placeholder (JWT secret, webhook secret, admin
  password, localhost CORS). The log names each one.
- Capacity, limits and what to watch: [SCALING.md](SCALING.md). What the phone stores: [DATA_STRATEGY.md](DATA_STRATEGY.md).
- Media uploads need the S3-compatible settings in `.env`. Without them uploads fail, but the rest of the API works.
- Without `BS_REVENUECAT_SECRET_KEY`, `POST /me/subscription/sync` returns the stored state without checking the store.
  The RevenueCat webhook still updates it.
