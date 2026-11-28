# Deploying the Baby Shark API to production

The production backend runs on the same Oracle VM as yalla-v (see `yalla-v/DEPLOY.md`) as a separate
Compose project, `babyshark`. It has its own Postgres and its own worker. Public traffic goes through
the **existing yalla-v Cloudflare Tunnel**, which gets one new hostname. Nothing is exposed directly, and
Postgres has no host port.

```
Phone apps ─┐
            ├─ https://babyshark-api.yalla-v.com ── Cloudflare ── yalla-v tunnel container
Admin portal┘                                                       │ (shared Docker network)
                                                                    ▼
                                             babyshark_backend (FastAPI :8000) ── babyshark_db (Postgres)
                                             babyshark_worker  (push + reminders)
```

Hostname used below: `babyshark-api.yalla-v.com`. You can use another one under your domain. Change
it in the DNS step, the tunnel rule, and `BABYSHARK_API_URL` (the deploy script's health check).

---

## 0. Prerequisites
- The yalla-v stack is running on the VM. Its Compose network, `wedding-rsvp_default`, must exist.
  Check with `docker network ls`.
- Your SSH key works: `ssh -i ~/.ssh/yallav_oracle ubuntu@151.145.83.254`.
- The repo is pushed to `origin/main`.

## 1. DNS: add the hostname to the tunnel (on your computer)
```bash
cloudflared tunnel route dns yalla-v babyshark-api.yalla-v.com
```
This creates a proxied CNAME in Cloudflare for the existing `yalla-v` tunnel.

## 2. Route the hostname to the backend (on the VM)
The tunnel config is a file on the host, `~/.cloudflared/config.yml`. Add the rule **above** the
catch-all rule. Keep `yalla-v.com` as it is:

```yaml
ingress:
  - hostname: yalla-v.com
    service: http://frontend:80
  - hostname: babyshark-api.yalla-v.com        # new
    service: http://babyshark_backend:8000      # new
  - service: http_status:404                    # catch-all, must stay last
```

Then restart only the tunnel so it reloads the config. This is a few seconds of downtime for yalla-v:
```bash
cd ~/wedding-rsvp && docker compose -p wedding-rsvp -f docker-compose.prod.yml restart tunnel
```

## 3. Server `.env` (on the VM, first time only)
Create the directory and the `.env` from the template in the repo. The deploy script never overwrites
this file, and it refuses to run without it:
```bash
ssh -i ~/.ssh/yallav_oracle ubuntu@151.145.83.254 'mkdir -p ~/baby-shark && cat > ~/baby-shark/.env' < <(git show origin/main:.env.prod.example)
ssh -i ~/.ssh/yallav_oracle ubuntu@151.145.83.254
nano ~/baby-shark/.env
```
Fill in every `CHANGE_ME` value. Generate secrets with `openssl rand -hex 32`:
- `POSTGRES_PASSWORD`
- `BS_JWT_SECRET`
- `BS_SEED_ADMIN_PASSWORD` (used to sign in to the admin portal)
- `BS_REVENUECAT_WEBHOOK_SECRET`
- `BS_CORS_ORIGINS`: the admin portal origin, as a JSON list, for example `["https://admin.yalla-v.com"]`

Set `BS_REVENUECAT_SECRET_KEY` (server only) when you set up billing. Set the Firebase and S3 values when
you set up push and media. See `docs/MONETIZATION.md`.

## 4. Deploy (from your computer)
```bash
git push                      # publish first; the script ships origin/<branch>
./deploy-babyshark.sh         # builds the image, runs migrations and the seed, checks /health
```
The script does the following:
1. Copies the committed tree to `/home/ubuntu/baby-shark` (the `.env` is backed up first).
2. Runs `docker compose -p babyshark -f docker-compose.prod.yml up -d --build backend worker`.
3. Runs `seed.py --no-demo` to load the content and create the admin. It is idempotent.
4. Checks `https://babyshark-api.yalla-v.com/health`.

The backend container runs `alembic upgrade head` on every start, so schema migrations apply
automatically.

## 5. Verify
```bash
curl -s https://babyshark-api.yalla-v.com/health            # {"status":"ok"}
curl -s -o /dev/null -w '%{http_code}\n' https://babyshark-api.yalla-v.com/docs
```
Then point a build at the production API. CI passes the URL like this:
`-PapiBaseUrl=https://babyshark-api.yalla-v.com`. Sign in to the admin portal with `BS_SEED_ADMIN_EMAIL`
and `BS_SEED_ADMIN_PASSWORD`.

---

## Day-to-day
```bash
# logs
ssh ubuntu@151.145.83.254 'docker logs --tail 100 -f babyshark_backend'
ssh ubuntu@151.145.83.254 'docker logs --tail 100 -f babyshark_worker'

# status
ssh ubuntu@151.145.83.254 'cd ~/baby-shark && docker compose -p babyshark -f docker-compose.prod.yml ps'

# backup the database (keep the dump off the server)
ssh ubuntu@151.145.83.254 'docker exec babyshark_db pg_dump -U babyshark -Fc babyshark' > babyshark_$(date +%F).dump
```

Updating is `git push` followed by `./deploy-babyshark.sh`. Rolling back means `git push` of a
reverted commit, then running the deploy script again. Migrations are not reversed automatically, so
review any migration before you roll back code that depends on it.

## Notes
- The worker runs `python -m app.worker`, which loops hourly. It is the only process that sends push
  notifications. The API never sends them directly.
- Media uploads need the S3-compatible settings in `.env`. Until those are set, uploads fail, but the
  rest of the API works.
- Without `BS_REVENUECAT_SECRET_KEY`, `POST /me/subscription/sync` returns the stored subscription state
  without checking the store. The RevenueCat webhook still updates it.
