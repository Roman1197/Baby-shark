# Knowing when something breaks

Three free tools, so you hear about problems before parents write to you.

| Tool | Watches | Cost | Setup |
|---|---|---|---|
| **Sentry** | server errors (API and push worker), with the exact line of code and the release | free plan: 5,000 errors a month | 5 min, below |
| **Firebase Crashlytics** | app crashes on Android (and iOS once set up) | free, unlimited | on automatically with Firebase |
| **UptimeRobot** | the server is reachable | free: 50 monitors, every 5 min | 3 min, below |

## Sentry (server errors)

1. <https://sentry.io> → sign up (free) → **Create project** → platform **FastAPI** → name `babyshark-api`.
2. Copy the **DSN** (`https://…@o….ingest.sentry.io/…`).
3. On the VM, add it to `~/babyshark/.env` (and to `~/babyshark-staging/.env`, same DSN):
   ```
   BS_SENTRY_DSN=https://...
   ```
4. Deploy (or `docker compose -p babyshark -f docker-compose.prod.yml up -d` in `~/babyshark`).
5. Sentry → **Alerts** → keep the default "new issue → email". Install the Sentry app on your phone for push alerts.

Each error shows the environment (`production` or `staging`), the component (`api` or `worker`) and the release
(git commit), so you can see which deploy introduced it.

**Privacy:** nothing personal is sent. Request bodies (emails, passwords, baby names), query strings, cookies,
credential headers and IP addresses are stripped before sending (`backend/app/observability.py`, tested in CI).
Mention error reporting in the privacy policy anyway.

## Crashlytics (app crashes)

- **Android:** on as soon as the GitHub secret `GOOGLE_SERVICES_JSON` is set (the same switch as push notifications).
  Crashes appear in Firebase console → **Crashlytics** a few minutes after the app restarts.
- **iOS:** in Xcode add the Swift package product **FirebaseCrashlytics** (from `firebase-ios-sdk`, the same package
  as messaging) and the dSYM upload run script from Firebase's guide. `FirebaseApp.configure()` is already called.
- Crashlytics collects no personal data from the app; the app does not set a user id.

## UptimeRobot (is it up?)

1. <https://uptimerobot.com> → free account → **New monitor** → HTTP(s).
2. URL `https://babyshark-api.yalla-v.com/health/ready`, interval 5 minutes.
3. Alert contacts: your email, plus the UptimeRobot phone app.

`/health/ready` fails when the API *or* its database is down, so one monitor covers both.

## Where else to look

| Question | Where |
|---|---|
| Is the server busy? | `docker stats --no-stream | grep babyshark` |
| API errors right now | `docker logs --tail 100 -f babyshark_backend` |
| Did pushes go out? | `docker logs babyshark_worker` ("worker pass: … sent in … s") |
| Slow database queries | `docker logs babyshark_db` (queries over 500 ms are logged) |
| Disk | `df -h /` |
