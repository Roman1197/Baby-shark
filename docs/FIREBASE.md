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

Built to stay inside the free quotas as long as possible:

- A screen costs about 3–5 Firestore reads: the baby, one progress summary per baby (`baby_progress`,
  `app/services/progress_store.py`) and the subscription. The curriculum is kept in memory; one small version
  document says when to reload it (`_meta/content`).
- The push worker reads only the babies whose `push_due_at` has come (about once a day each), never all of them.
- "Last active" is written at most twice a day per parent. Responses are gzip-compressed (Hosting transfer).
- Nothing runs when nobody uses the app (Cloud Run scales to zero; no minimum instances).

| Daily active parents (≈ 3× registered) | Firestore | Cloud Run | Hosting | About per month |
|---|---|---|---|---|
| up to ~500 | free | free | free | **$0** |
| 1,000 | < $1 | $0–2 | free | **~$2** |
| 10,000 | ~$13 | ~$30 | ~$1 | **~$45** |
| 100,000 | ~$135 | ~$250 | ~$25 | **~$400** |

Rough guesses: per active parent a day about 90 reads, 20 writes and 30 API calls (daily pushes count for every
registered baby). Firebase console → Usage and billing shows the real numbers; set budget alerts at $1 and $10.
Firestore backups (daily, 7 days) cost cents; turn them off in the Firebase console if you want exactly $0.

## Good to know

- **Cold starts:** with no traffic, Cloud Run stops all instances. The first request after a quiet spell takes
  2–4 seconds. Set `--min-instances 1` on babyshark-api in `deploy-cloudrun.yml` to avoid it (about $10/month).
- **Admin statistics** read every parent and subscription document (Firestore has no GROUP BY). That's fine for
  tens of thousands of parents; beyond that, keep running totals in a document that the worker updates.
- **Staging:** the old `staging` branch deployed to the VM. On Firebase, use a second Firebase project with its
  own `GCP_PROJECT_ID` (for example a separate repository variable and workflow), when you need one again.
