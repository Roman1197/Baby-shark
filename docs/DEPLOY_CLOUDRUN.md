# Moving to Cloud Run + Supabase (when the VM is outgrown)

> **Superseded:** production now runs on Firebase (Cloud Run + Firestore). See [FIREBASE.md](FIREBASE.md). This page describes the former PostgreSQL setup.

> Production runs on the VM for now ([DEPLOY.md](DEPLOY.md)). This setup is built and tested in CI. Its
> workflows (`deploy-cloudrun.yml`, `backup-db.yml`) do nothing until their secrets exist. To move, do the
> steps below, restore a VM backup into Supabase (step 6, "Restore"), then point `API_BASE_URL` (or the
> yalla-v subdomain) at Cloud Run.

The backend runs on **Google Cloud Run** (scales by itself, free tier) and the database on **Supabase**
(free Postgres). Pushes go through **Firebase**, in the same Google project.

```
Phone app ─HTTPS─► Cloud Run: babyshark-api (0…4 instances, Frankfurt) ─► Supabase Postgres (Frankfurt, via pooler)
                   Cloud Scheduler (every 15 min) ─► Cloud Run job: babyshark-worker ─► Firebase Cloud Messaging
GitHub: push to main ─► deploy-cloudrun.yml: build image → babyshark-migrate job → deploy API and worker
        every night  ─► backup-db.yml: encrypted pg_dump kept 14 days
```

Everything is in **Frankfurt** (`europe-west3` on Google, `eu-central-1` on Supabase). That keeps the API
next to its database, which matters because each request makes several database round trips. Israel to
Frankfurt is about 50 ms.

Setup takes about 30–45 minutes. Work top to bottom.

---

## Step 1 — Supabase database (5 min)

- [ ] **1.1** <https://supabase.com> → sign in with GitHub → **New project**.
      Name `babyshark`, a **strong database password** (save it), region **Central EU (Frankfurt)**, plan **Free**.
- [ ] **1.2** When it's ready: **Connect** (top bar) → **Connection string** → **URI**. Copy two strings:
      - **Transaction pooler** (port **6543**), for the app
      - **Session pooler** (port **5432**), for migrations and backups

      Both look like `postgresql://postgres.abcd1234:[YOUR-PASSWORD]@aws-0-eu-central-1.pooler.supabase.com:6543/postgres`.
      Put your password in place of `[YOUR-PASSWORD]`. Don't use the "Direct connection": it is IPv6-only on the free plan,
      and Cloud Run can't reach it.

## Step 2 — Google Cloud project with billing and a $1 alert (10 min)

Use the **same project as Firebase**, so pushes work with no key file.

- [ ] **2.1** <https://console.firebase.google.com> → your project (or **Add project** → `babyshark`).
- [ ] **2.2** Firebase → ⚙ → **Usage and billing** → **Modify plan** → **Blaze** (pay as you go). This needs a card,
      but the free quotas still apply and you pay only above them. Cloud Run requires a billing account.
- [ ] **2.3** **Budget alert:** <https://console.cloud.google.com/billing> → **Budgets & alerts** → **Create budget** →
      this project → amount **$1** → alerts at 50%, 90% and 100% → email to you. You get an email before any real cost.
      A budget does not stop spending. What limits it is `CLOUD_RUN_MAX_INSTANCES` (default 4).
- [ ] **2.4** Note the **Project ID** (Firebase ⚙ → Project settings, for example `babyshark-1a2b3`).

## Step 3 — One script in Cloud Shell (5 min)

- [ ] **3.1** <https://console.cloud.google.com> → select the project → the **>_** icon (top right) opens Cloud Shell.
- [ ] **3.2** Upload `ops/gcp-setup.sh` from the repo (⋮ → **Upload**), or paste its content into `nano gcp-setup.sh`.
- [ ] **3.3** Run: `bash gcp-setup.sh YOUR_PROJECT_ID europe-west3`
- [ ] **3.4** It prints a JSON key between two lines. Copy all of it (from `{` to `}`). You need it in step 4.1.
      Then type `clear`.

The script enables the APIs, creates the runtime account `babyshark-run` (it can send pushes and start the
worker) and the deploy account `github-deployer` (it can deploy to Cloud Run). Nothing else in the project changes.

## Step 4 — GitHub secrets and variables (5 min)

<https://github.com/Roman1197/Baby-shark/settings/secrets/actions>

- [ ] **4.1** **Secrets → New repository secret:**
      | Name | Value |
      |---|---|
      | `GCP_SA_KEY` | the JSON key from step 3.4 |
      | `CLOUD_RUN_ENV_YAML` | `ops/cloudrun.env.example.yaml`, filled in (see 4.2) |
- [ ] **4.2** Filling `CLOUD_RUN_ENV_YAML`: copy the template and replace every `CHANGE_ME`:
      - `BS_DATABASE_URL`: the **transaction** pooler string from 1.2, with `postgresql://` changed to `postgresql+asyncpg://`
      - `BS_MIGRATION_DATABASE_URL`: the **session** pooler string, changed the same way
      - `BS_JWT_SECRET`: 64 random characters (Cloud Shell: `openssl rand -hex 32`)
      - `BS_REVENUECAT_WEBHOOK_SECRET`: another random value
      - `BS_SEED_ADMIN_EMAIL` / `BS_SEED_ADMIN_PASSWORD`: your login for the admin portal
      - `BS_CORS_ORIGINS`: where the admin portal will run. Until it is hosted, `'["https://example.com"]'` is fine
- [ ] **4.3** **Variables** tab → **New repository variable:**
      | Name | Value |
      |---|---|
      | `GCP_PROJECT_ID` | from 2.4 |
      | `GCP_REGION` | `europe-west3` |

The API refuses to start while a placeholder is left. The logs name it.

## Step 5 — First deploy (5 min)

- [ ] **5.1** GitHub → **Actions → Deploy to Cloud Run → Run workflow** (branch `main`).
      Later, every push to `main` that changes `backend/` deploys by itself.
- [ ] **5.2** When it's green, the run summary shows the API address, for example
      `https://babyshark-api-xxxxx-ey.a.run.app`. Open `…/health/ready` in a browser and you should see `{"status":"ready"}`.
- [ ] **5.3** Point the app at it: **Variables** → `API_BASE_URL` = that address. The next CI build makes an APK that uses
      the real server instead of the demo. Install it, sign up, add a baby, tick an exercise.

## Step 6 — Backups (2 min)

Supabase's free plan has no backups, so GitHub makes one every night.

- [ ] **6.1** Secrets:
      | Name | Value |
      |---|---|
      | `BACKUP_DATABASE_URL` | the **session** pooler string from 1.2, as is (`postgresql://…:5432/postgres`), with `?sslmode=require` added at the end |
      | `BACKUP_PASSPHRASE` | a long passphrase. **Keep a copy somewhere safe**: without it a backup can't be opened |
- [ ] **6.2** Actions → **Backup database → Run workflow** once to check. Each night's backup is an artifact of that run,
      kept 14 days.

Restore (on any computer with Docker):
```bash
gpg --decrypt babyshark_YYYYMMDD_HHMM.dump.gpg > db.dump          # asks for BACKUP_PASSPHRASE
docker run --rm -i postgres:17-alpine pg_restore --clean --if-exists --no-owner \
  -d "postgresql://postgres.REF:PASSWORD@aws-0-eu-central-1.pooler.supabase.com:5432/postgres?sslmode=require" < db.dump
```

## Step 7 — Push notifications (when Firebase is ready)

`BS_FIREBASE_USE_ADC: "true"` is already in the template: Cloud Run sends pushes as `babyshark-run`, with no key.
What's left is the app side: `google-services.json` as the GitHub secret `GOOGLE_SERVICES_JSON` (docs/RUNNING.md §7).

---

## Staying at $0

| Service | Free | You'd pass it at about |
|---|---|---|
| Cloud Run (API) | 2M requests and 180k vCPU-seconds a month | 20,000+ parents active daily |
| Cloud Run jobs + Scheduler (worker, migrations) | inside the same free tier; Scheduler: 3 jobs free | (one scheduler job used) |
| Artifact Registry (images) | 0.5 GB | never: the deploy keeps only the 3 newest images |
| Supabase Postgres | 500 MB database, shared CPU | **~3,000–5,000 active parents: the first limit you'll reach** |
| Firebase Cloud Messaging | free, unlimited | — |
| GitHub Actions (CI, deploy, backups) | 2,000 minutes a month on a private repo | a few hundred pushes a month (CI runs only the changed parts: ~2–8 min per push; load tests weekly) |

**Watch:** Supabase → Reports → Database size (upgrade at ~400 MB), and your billing emails.
**First upgrade:** Supabase Pro (about $25/month, 8 GB). Nothing changes in the code or settings, because the
connection strings stay the same.

The free plan **pauses a project after a week with no activity**. The worker queries the database every
15 minutes, so a live app doesn't pause. If it ever does, click **Restore** in Supabase.

## Good to know

- **Cold starts:** with no traffic, Cloud Run stops all instances (that's why it's free). The first request after a
  quiet period takes 1–3 s. To avoid it, set `--min-instances 1` (about $5–10/month) when you have steady users.
- **Logs:** Cloud Console → Cloud Run → `babyshark-api` → **Logs**. Worker: Cloud Run → Jobs → `babyshark-worker`.
- **Roll back:** Cloud Run → `babyshark-api` → **Revisions** → pick the previous one → **Manage traffic** → 100%.
- **Worker timing:** on Cloud Run it runs every 15 minutes (to stay in the free tier), so the 09:00–09:44 daily
  push goes out in waves at :00, :15 and :30.
- **The VM setup** (`docker-compose.prod.yml`, `docs/DEPLOY.md`) still works. Its deploy workflow is manual-only now.

## Troubleshooting

| What you see | What to do |
|---|---|
| Deploy says "skipped: add GCP_SA_KEY…" | A secret or `GCP_PROJECT_ID` is missing (step 4) |
| `babyshark-migrate` fails | Cloud Run → Jobs → babyshark-migrate → Logs. Usually the session pooler URL or password (4.2) |
| API logs "Refusing to start in production" | A `CHANGE_ME` is left in `CLOUD_RUN_ENV_YAML`. The log names it |
| `permission denied` / `PERMISSION_DENIED` in the deploy | Run `ops/gcp-setup.sh` again; it's safe to repeat |
| Health check fails, logs mention `prepared statement` | `BS_DB_TRANSACTION_POOLER: "true"` is missing |
| Health check fails, logs mention SSL | `BS_DB_SSL: "true"` is missing |
| No pushes | `BS_FIREBASE_USE_ADC: "true"`, and Firebase must be the same project as Cloud Run |
