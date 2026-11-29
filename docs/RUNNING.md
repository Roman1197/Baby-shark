# Run and verify

Prerequisites: Docker, Python 3.12+, Node 20+, JDK 17, Android Studio (for Android) and Xcode 15+ (for iOS).

## Quick start: the whole backend in Docker

```bash
docker compose up                       # Postgres, MinIO and the API on http://localhost:8000 (reloads on save)
docker compose --profile worker up      # also the push worker
```

The API container migrates and seeds demo data on start. Nothing else to install. Sections 1–2 below run the
backend on your machine instead (faster tests, debugger).

## 1. PostgreSQL (and optional MinIO for media)

```bash
docker compose up -d postgres          # add `minio` to test media uploads
docker compose ps                      # wait for postgres to be healthy
```

To use media uploads locally, create the `babyshark-media` bucket in the MinIO console at http://localhost:9001 (user and password: `minioadmin`).

## 2. Backend (FastAPI)

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env                   # then set BS_JWT_SECRET

alembic upgrade head                   # create the schema
python seed.py                         # Weeks 0–52, exercises, milestones, admin + demo parent
uvicorn app.main:app --reload --port 8000
```

- OpenAPI docs: http://localhost:8000/docs
- Dev admin: `admin@example.com` / `admin12345`
- Demo parent: `parent@example.com` / `parent12345`. Their baby "Noa" is in Week 2.

**Worker** (weekly stage and trial-reminder pushes; logs instead of sending in dev):

```bash
python -m app.worker --once            # single pass; or omit --once to loop hourly
```

**Tests:**

```bash
pytest                                                     # domain + seed tests (no DB needed)
createdb -h localhost -U babyshark babyshark_test          # once
BS_TEST_DATABASE_URL=postgresql+asyncpg://babyshark:babyshark@localhost:5432/babyshark_test pytest
```

**Quick API check:**

```bash
TOKEN=$(curl -s localhost:8000/auth/login -H 'content-type: application/json' \
  -d '{"email":"parent@example.com","password":"parent12345"}' | python -c 'import sys,json;print(json.load(sys.stdin)["access_token"])')
curl -s localhost:8000/me/babies -H "Authorization: Bearer $TOKEN"
curl -s localhost:8000/babies/1/today -H "Authorization: Bearer $TOKEN"
```

## 3. Admin portal (Next.js)

```bash
cd admin-web
cp .env.example .env.local             # NEXT_PUBLIC_API_BASE_URL=http://localhost:8000
npm install
npm run dev                            # http://localhost:3000
npm run typecheck && npm run build     # verification
```

Sign in with the dev admin, then go to **Weeks 0–52**, open a week, and edit the metadata, steps (add, reorder, remove) and assigned exercises.

## 4. Mobile app (Kotlin Multiplatform)

The repo doesn't include the Gradle wrapper binary. Generate it once with a local Gradle 8.9+ install:

```bash
cd kmp-app
gradle wrapper --gradle-version 8.10.2
./gradlew :shared:allTests             # AgeCalculator tests (same cases as the backend)
```

**Android:** open `kmp-app/` in Android Studio and run `androidApp`. Alternatively:

```bash
./gradlew :androidApp:installDebug     # emulator reaches the API at http://10.0.2.2:8000
```

**Android on your phone, demo mode (no server):**

Every push to `main` builds a **demo APK**: an on-device mock backend with the seeded Weeks 0–52 content.
On GitHub, open **Actions → latest ci run → Artifacts → babyshark-debug-apk-N-demo**, unzip it and install the `.apk`. Allow "install unknown apps" when asked.

- Sign in with `parent@example.com` / `parent12345` (baby "Noa" in Week 2), or go through onboarding with any email.
- To try other weeks, change the birth date in **Profile**. Weeks 0–4 have full content and 5–52 show "coming soon".
- The paywall's trial button unlocks premium activities in the demo (no real payment).
- Data persists on the phone. Sign out to start again, or uninstall to reset everything.

**Android on your phone, real backend:**

1. Make the backend reachable from the phone. Use either a deployed URL (`https://…`) or, on the same Wi-Fi, your computer's LAN IP with `uvicorn app.main:app --host 0.0.0.0 --port 8000`, which gives `http://<LAN-IP>:8000`.
2. Open **Actions → ci → Run workflow**, enter that URL in `api_base_url`, and run it. To set it permanently, add a repo variable `API_BASE_URL`. Setting it to `mock` gives demo mode.
3. All builds are signed with the same debug key (`kmp-app/androidApp/debug.keystore`), so a newer APK installs over an older one and keeps your data. Release builds must use a private key stored in CI secrets.

**iOS:** follow [`kmp-app/iosApp/README.md`](../kmp-app/iosApp/README.md) to create the Xcode shell, then run on a simulator. It reaches the API at `http://localhost:8000`.

## 5. Graphify and the contract graph

```bash
# Contract graph (no dependencies)
python tools/graph/build_contract_graph.py --check   # fails on drift between code and tools/graph/contracts.json
python tools/graph/build_contract_graph.py           # regenerates docs/architecture/

# Graphify code graph (whole repo, including docs/architecture)
uv tool install graphifyy        # or: pipx install graphifyy
graphify install                 # registers the /graphify skill with your AI assistant
# then, in your assistant:  /graphify .
# results: graphify-out/graph.json, GRAPH_REPORT.md, graph.html. Commit them.
```

Once a graph exists, ask it before you edit, for example `graphify query "what depends on week_steps?"`. Run it again after each change set (see `CONTRIBUTING.md`).

## 6. Languages

The app follows the phone's language; **Profile → Language** overrides it (Hebrew and Arabic switch to right-to-left). The API localizes by `Accept-Language`, for example `curl -H 'Accept-Language: he' .../babies/1/today`. Translate content in the admin portal's **Translations** panel on any week, exercise or milestone.

Draft translations of the 52-week curriculum (needs `ANTHROPIC_API_KEY`; uses the Message Batches API):

```bash
python tools/i18n/translate_curriculum.py --sync --locales he --weeks 0-1   # try a little first
python tools/i18n/translate_curriculum.py                                   # everything, as one batch
python tools/i18n/translate_curriculum.py --check                           # validate the overlays
```

Overlays go to `content/curriculum/i18n/<locale>/`. They're machine drafts: have a native speaker and a qualified specialist review them before parents see them.

## 7. Push notifications (Firebase Cloud Messaging)

Without Firebase everything still runs: the worker logs notifications instead of sending them, and the app builds with push off.

**One-time setup**

1. Create a project at [console.firebase.google.com](https://console.firebase.google.com).
2. **Android:** add an Android app with package `com.babyshark.android` and download `google-services.json`.
   - Local builds: put it in `kmp-app/androidApp/` (it's git-ignored).
   - CI builds: paste its contents into a repo secret named `GOOGLE_SERVICES_JSON` (Settings → Secrets and variables → Actions).
3. **iOS:** add an iOS app, upload your APNs auth key (.p8) under Project settings → Cloud Messaging, then follow step 5 of [`kmp-app/iosApp/README.md`](../kmp-app/iosApp/README.md).
4. **Backend:** Project settings → Service accounts → Generate new private key. Give the backend and worker the JSON through **one** of:
   ```bash
   export FIREBASE_CREDENTIALS_PATH=/secure/path/firebase-service-account.json
   export FIREBASE_CREDENTIALS_JSON="$(cat firebase-service-account.json)"
   ```
   Never commit the key.
5. Run the migration and the worker:
   ```bash
   cd backend && alembic upgrade head
   python -m app.worker            # every 60 minutes; or --once from cron
   ```

**Verify end to end**

1. Build a push-enabled APK (point it at your backend, not `mock`), install it, sign in and allow notifications.
2. Check the device registered:
   ```sql
   SELECT platform, is_active, locale, last_seen_at FROM device_push_tokens ORDER BY id DESC LIMIT 5;
   ```
3. Send a test push as admin (find the parent's `user_id` and `baby_id` in the database):
   ```bash
   ADMIN=$(curl -s localhost:8000/auth/login -H 'content-type: application/json' \
     -d '{"email":"admin@example.com","password":"admin12345"}' | jq -r .access_token)
   curl -s localhost:8000/admin/notifications/test-send -H "Authorization: Bearer $ADMIN" \
     -H 'content-type: application/json' \
     -d '{"user_id": 2, "route": "week_detail", "baby_id": 1, "week_number": 2}' | jq
   ```
   The response shows `"status": "sent"` and an `fcm_message_id`.
4. Tap the notification with the app **closed** (cold launch), then again with it **in the background** (warm launch). Both open Week 2's detail screen. `"route": "today"` opens Today and `"roadmap"` opens Progress.
5. Profile → Notifications: change quiet hours and toggles; `GET /notifications/preferences` reflects them, with your phone's time zone.
6. Worker events: run `python -m app.worker --once` and check
   ```sql
   SELECT dedup_key, status, error_code, sent_at FROM notification_deliveries ORDER BY id DESC LIMIT 10;
   ```
   A baby's `baby_week_advanced:{id}:week_{n}` row appears once. Running again doesn't send it twice. During quiet hours it shows `skipped_quiet_hours`, then `sent` after they end.
7. Uninstall the app and send another test push: the response shows `tokens_deactivated: 1` and the token's `is_active` turns false.

## Checklist for "it works end-to-end"

1. `GET /health` returns `{"status":"ok"}`.
2. Admin portal: Week 2 shows 4 steps and 4 assigned exercises. Reordering steps and saving keeps their ids.
3. Mobile, new parent: complete onboarding with a birth date about 2 weeks ago. The paywall names the baby and their week, and closing it opens Today with 2–3 cards.
4. Tick a card while offline (airplane mode). A "will sync" message appears. Reconnect and pull Progress, and the tick is on the server.
5. Profile → Language → עברית: the app turns right-to-left and Today's activities come back in Hebrew.
6. Progress shows 53 weeks (0–52), with the current week highlighted and Weeks 5+ marked "Coming soon".
