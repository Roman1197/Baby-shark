# Staging: a test copy on the same VM

> **Superseded:** production now runs on Firebase (Cloud Run + Firestore). See [FIREBASE.md](FIREBASE.md). This page describes the former PostgreSQL setup.

Staging is a second, separate copy of the backend on the same server, with **demo content and demo accounts**.
Every change goes there first; production only gets what you've tried.

| | Production | Staging |
|---|---|---|
| Git branch that deploys it | `main` | `staging` |
| Folder on the VM | `~/babyshark` | `~/babyshark-staging` |
| Compose project / containers | `babyshark` / `babyshark_*` | `babyshark-staging` / `babyshark-staging_*` |
| Database | its own | its own (demo data, safe to wipe) |
| Address | `https://babyshark-api.yalla-v.com` | `https://babyshark-staging-api.yalla-v.com` |
| Local port | 8100 | 8101 |
| APK from CI | `babyshark-debug-apk-N` (uses `API_BASE_URL`) | `babyshark-debug-apk-N-staging` (uses `API_BASE_URL_STAGING`) |

The deploy refuses to run if a folder's `.env` belongs to the other copy, so staging can never overwrite production.

## Set it up (once, ~10 minutes, after production works)

1. **Tunnel:** Cloudflare Zero Trust → Networks → Tunnels → **Create a tunnel** → `babyshark-staging` → copy its token.
   Public hostname: subdomain `babyshark-staging-api`, domain `yalla-v.com`, type HTTP, URL `backend:8000`.
2. **`.env` on the VM:**
   ```bash
   mkdir -p ~/babyshark-staging && cp ~/babyshark/.env ~/babyshark-staging/.env && nano ~/babyshark-staging/.env
   ```
   Change these lines (and keep the rest):
   ```
   STACK=babyshark-staging
   BABYSHARK_ENVIRONMENT=staging
   API_HOST_PORT=8101
   BABYSHARK_TUNNEL_TOKEN=<the staging tunnel's token>
   POSTGRES_PASSWORD=<a different password>
   BS_JWT_SECRET=<a different secret>
   # smaller caps: staging is for you only
   API_CPUS=0.5
   API_WORKERS=1
   DB_CPUS=0.5
   DB_MEM_LIMIT=512m
   PG_SHARED_BUFFERS=128MB
   ```
   Using a different `BS_JWT_SECRET` means a staging login can never be used on production.
3. **GitHub:** create the branch (`git push origin main:staging`), and add the repository variable
   `API_BASE_URL_STAGING = https://babyshark-staging-api.yalla-v.com`.
4. The same runner deploys both. No second runner is needed.

## Everyday flow

```bash
git checkout staging && git merge main     # or work on staging directly
git push                                   # → staging deploys, CI builds a -staging APK
# install the -staging APK, try it with the demo accounts
git checkout main && git merge staging && git push   # → production
```

- Demo sign-in on staging: the demo parent from `backend/seed.py` (see docs/RUNNING.md).
- Load test staging, never production: `python tools/load/loadtest.py --base-url https://babyshark-staging-api.yalla-v.com --users 50 --duration 60`
- Wipe staging's data: `cd ~/babyshark-staging && docker compose -p babyshark-staging -f docker-compose.prod.yml down -v`,
  then deploy again. **Never run that in `~/babyshark`.**
- Both APKs use the same app ID, so installing one replaces the other on a phone. Install the one you're testing.
