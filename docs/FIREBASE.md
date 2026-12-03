# Baby Shark on Firebase

Production runs entirely in one Firebase project (Google Cloud underneath). Nothing runs on the old VM.

```
Phone app ─HTTPS─► babyshark-api.yalla-v.com ─► Firebase Hosting ─► Cloud Run: babyshark-api (0…4 instances)
Admin site ─────► babyshark-admin.yalla-v.com ─► Firebase Hosting ─► Cloud Run: babyshark-admin                 │
                                                                                                               ▼
Cloud Scheduler (every 15 min) ─► Cloud Run job: babyshark-worker ─► Firebase Cloud Messaging          Firestore
Each deploy ─► Cloud Run job: babyshark-migrate (backend/release.sh: idempotent seed)                  (Frankfurt)
```

- **Database: Firestore.** Each former table is a collection with the same name. A row is a document whose id
  is the row's numeric id, so the app's ids, links and tokens are unchanged. `_counters` hands out new ids,
  `_unique` holds one "claim" document per unique value (e-mail, Google account, offline-save id, push token,
  notification dedupe key). The storage layer is `backend/app/fs.py`; models are dataclasses in `app/models.py`.
- **No migrations.** A new field just appears on the dataclass; old documents read it as its default.
- **Indexes:** `firestore.indexes.json` (two composite indexes, for the calendar). `ops/gcp-setup.sh` creates them.
- **Backups:** Firestore's own daily backup, kept 7 days (Firebase console → Firestore → Disaster recovery).
- **Settings:** the Secret Manager secret `babyshark-env` (`BS_*` values, YAML). The Cloud Run deploy reads it and
  adds the Google client id and the mail settings from the GitHub variable/secrets, as the VM deploy did.
- **Tests:** CI runs every test against the Firestore emulator. Locally:
  `gcloud emulators firestore start --host-port=localhost:8085` and `FIRESTORE_EMULATOR_HOST=localhost:8085 pytest`.

## Moving from the VM (once)

Do the steps in this order. Until step 6 the app keeps using the VM, and parents notice nothing.

1. **Blaze plan.** Firebase console → your project → ⚙ Usage and billing → Modify plan → Blaze. Cloud Run needs
   a billing account. The free quotas still apply. Add a $1 budget alert (Google Cloud console → Billing → Budgets).
2. **Cloud Shell setup.** In the Google Cloud console, open Cloud Shell (the `>_` icon), upload `ops/gcp-setup.sh`
   and run `bash gcp-setup.sh YOUR_PROJECT_ID europe-west3`. It enables the services and creates the Firestore
   database (Frankfurt), the indexes, the daily backup and the two service accounts. It prints a JSON key.
3. **GitHub.** Repository → Settings → Secrets and variables → Actions:
   - secret `GCP_SA_KEY` = the printed JSON key (all of it);
   - variables `GCP_PROJECT_ID` = your project id, `GCP_REGION` = `europe-west3`.
4. **Copy the data (test run).** Actions → **Move to Firebase** → Run workflow → branch `feat/firestore`, leave
   "final" off. It copies the server's settings into Secret Manager and every row into Firestore, then compares
   the counts (shown in the run summary: every line should say `ok`). The VM keeps running.
5. **Merge the pull request** "Move the backend to Firebase". The **Deploy to Cloud Run** workflow then builds and
   starts the API, the worker, the admin site and Firebase Hosting. Its summary shows the new addresses
   (`https://YOUR_PROJECT_ID.web.app` for the API). Check `https://YOUR_PROJECT_ID.web.app/health/ready` says ready.
6. **Final copy and switch** (pick a quiet hour; the app is unavailable for a few minutes):
   1. Actions → **Move to Firebase** → Run workflow → branch `main`, tick **final**. It stops the old API and
      worker on the VM, copies everything again and checks the counts.
   2. Firebase console → Hosting → site `YOUR_PROJECT_ID` → **Add custom domain** → `babyshark-api.yalla-v.com`.
      Firebase shows DNS records. In Cloudflare → yalla-v.com → DNS: first remove the tunnel's public hostname for
      `babyshark-api` (Zero Trust → Networks → Tunnels → your tunnel → Public hostname), then add the records
      Firebase shows, with the proxy **off** (grey cloud). Firebase issues the certificate within about an hour.
   3. The same for the site `YOUR_PROJECT_ID-admin` and `babyshark-admin.yalla-v.com`.
   4. Open the app: it reaches the new backend at the same address, with every parent still signed in.
7. **Afterwards.** Keep the VM for a week as a fallback (its database is untouched). Then stop the stack on the VM
   (`docker compose -p babyshark -f docker-compose.prod.yml down`, without `-v`, so the old data stays on disk).

**Going back** (before step 7): in Cloudflare, put the tunnel hostname back, and start the old stack on the VM
(`docker compose -p babyshark -f docker-compose.prod.yml up -d`). Data written on Firebase in the meantime is not
copied back.

## What it costs

| Part | Free each month | Baby Shark at a few thousand parents |
|---|---|---|
| Firestore | 50,000 reads and 20,000 writes a day, 1 GB | inside, roughly up to 1,000 daily active parents |
| Cloud Run (API, admin, jobs) | 2 million requests, 180,000 vCPU-seconds | inside |
| Firebase Hosting | 10 GB storage, 360 MB/day transfer | inside (JSON is small) |
| Firestore backups | billed per GB stored | cents |
| Secret Manager | 6 secret versions, 10,000 accesses | inside |

The first cost to appear is Firestore reads, as parents grow past the free daily reads. A Today screen reads the
baby, its progress (three small queries) and the cached curriculum. Watch Firebase console → Firestore → Usage.

## Good to know

- **Cold starts:** with no traffic, Cloud Run stops all instances. The first request after a quiet spell takes
  2–4 seconds. Set `--min-instances 1` on babyshark-api in `deploy-cloudrun.yml` to avoid it (about $10/month).
- **Admin statistics** read every parent and subscription document (Firestore has no GROUP BY). That's fine for
  tens of thousands of parents; beyond that, keep running totals in a document that the worker updates.
- **Staging:** the old `staging` branch deployed to the VM. On Firebase, use a second Firebase project with its
  own `GCP_PROJECT_ID` (for example a separate repository variable and workflow), when you need one again.
