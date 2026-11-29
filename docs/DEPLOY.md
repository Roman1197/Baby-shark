# Deploying the Baby Shark API on the Oracle VM (alternative)

> **Production now runs on Cloud Run + Supabase: see [DEPLOY_CLOUDRUN.md](DEPLOY_CLOUDRUN.md).** This page is for
> running the same stack on the VM instead. Its deploy workflow is manual-only (Actions → Deploy backend (VM, manual)).

The Baby Shark backend runs on the Oracle VM (ARM64) as its own Compose project, `babyshark`, with its own
Postgres, worker and volume. Public traffic goes through the **existing yalla-v Cloudflare tunnel**, which
gets one more hostname. Deploys come from GitHub Actions, through a self-hosted runner on the VM. Nothing
on the sakura site is used or changed.

```
Phone apps / admin portal ── https://babyshark-api.yalla-v.com ── Cloudflare ── yalla-v tunnel (rsvp_tunnel)
                                                                                       │ (wedding-rsvp_default network)
                                                                                       ▼
                                                            babyshark_backend :8000 ── babyshark_db (Postgres 16)
                                                            babyshark_worker (push, reminders)
  Host: 127.0.0.1:8100 only (local checks). Postgres has no host port.
```

Hostname: `babyshark-api.yalla-v.com`. It is temporary. You plan to separate Baby Shark later, so the
hostname and tunnel can move then without changing the app code.

---

## Part 1 — The yalla-v tunnel gets the new hostname

Do this from your computer, once.

- [ ] **1.1 Add the DNS record.** The tunnel is named `yalla-v` (see `yalla-v/DEPLOY.md`):
      ```bash
      cloudflared tunnel route dns yalla-v babyshark-api.yalla-v.com
      ```
      Or in Cloudflare → `yalla-v.com` → DNS → add a CNAME `babyshark-api` pointing to the tunnel.

- [ ] **1.2 Add the ingress rule on the VM.** The tunnel config is a file on the host,
      `~/.cloudflared/config.yml`, which `rsvp_tunnel` mounts. Add the new rule **above** the catch-all.
      Leave the `yalla-v.com` rule as it is:
      ```yaml
      ingress:
        - hostname: yalla-v.com
          service: http://frontend:80
        - hostname: babyshark-api.yalla-v.com
          service: http://babyshark_backend:8000
        - service: http_status:404
      ```

- [ ] **1.3 Reload the tunnel.** This drops yalla-v's connections for a few seconds:
      ```bash
      cd ~/wedding-rsvp && docker compose -p wedding-rsvp -f docker-compose.prod.yml restart tunnel
      ```
      Until the babyshark stack is running (part 4), the new hostname returns a 502. That is expected.

## Part 2 — Server `.env` (once, on the VM)

- [ ] **2.1** `mkdir -p ~/babyshark`
- [ ] **2.2** `nano ~/babyshark/.env`. The repo is private, so paste the content of `.env.prod.example`
      from GitHub instead of downloading it.
- [ ] **2.3** Fill every `CHANGE_ME` value. Generate secrets with `openssl rand -hex 32`:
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
      docker network inspect wedding-rsvp_default > /dev/null && echo "yalla-v network ok"
      ```
      You should see the sakura containers and the yalla-v containers, plus the yalla-v network.

- [ ] **4.2 Run the deploy.** GitHub → **Actions → Deploy backend → Run workflow** → branch `main`.
      Pushes to `main` that touch `backend/`, the compose file or `ops/` also deploy by themselves.
      The job: checks ARM64 → checks `.env` and the yalla-v network → copies the code to `~/babyshark`
      (never `.env`) → `docker compose -p babyshark -f docker-compose.prod.yml up -d --build` → runs
      `seed.py --no-demo` → checks `http://127.0.0.1:8100/health/ready` (the API and Postgres both answer).

- [ ] **4.3 Verify:**
      ```bash
      curl -s http://127.0.0.1:8100/health/ready                # {"status":"ready"}
      curl -s https://babyshark-api.yalla-v.com/health/ready    # through the yalla-v tunnel
      docker logs babyshark_backend 2>&1 | head                 # "Refusing to start in production" = a placeholder left in .env
      docker ps --filter name=babyshark                         # _db, _backend, _worker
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
| "wedding-rsvp_default is missing" | Start the yalla-v stack first (`cd ~/wedding-rsvp && docker compose -p wedding-rsvp -f docker-compose.prod.yml up -d`). |
| "Create ~/babyshark/.env first" | Do part 2. |
| Health check fails | `docker logs --tail 80 babyshark_backend`. Usually a missing or wrong value in `.env`. |
| `https://babyshark-api.yalla-v.com` returns 502 | Check the ingress rule (1.2), then the tunnel restart (1.3). Make sure `babyshark_backend` is up. |
| `uname -m` is not `aarch64` | The job stops on purpose. The runner must be on the ARM64 VM. |

## Notes
- The worker is the only process that sends push notifications. It runs a pass every 5 minutes and logs how long each pass took.
- Production hides `/docs` and `/openapi.json`. Set `BS_EXPOSE_DOCS=true` in `.env` to show them.
- The API refuses to start in production while `.env` still has a placeholder (JWT secret, webhook secret, admin
  password, localhost CORS). The log names each one.
- Capacity, limits and what to watch: [SCALING.md](SCALING.md). What the phone stores: [DATA_STRATEGY.md](DATA_STRATEGY.md).
- Media uploads need the S3-compatible settings in `.env`. Without them uploads fail, but the rest of the API works.
- Without `BS_REVENUECAT_SECRET_KEY`, `POST /me/subscription/sync` returns the stored state without checking the store.
  The RevenueCat webhook still updates it.
