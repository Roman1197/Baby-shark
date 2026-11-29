# Go-live checklist

Everything the code needs for production is in `main`. What's left needs your accounts, keys or access to
the VM. Work top to bottom. Each line links to the detailed steps.

## Done in the code

- [x] Production on **your VM**, at `babyshark-api.yalla-v.com` with its own tunnel: `docker-compose.prod.yml`,
      auto-deploy from `main` through a runner on the VM ([DEPLOY.md](DEPLOY.md)). Budget: 1 CPU, ~2.5 GB
- [x] Nightly database backup on the VM: `ops/backup-db.sh` (cron); restore and server moves: `ops/restore-db.sh`,
      [MOVING_SERVERS.md](MOVING_SERVERS.md). The stack is configured only by `.env` (x86 or ARM, built-in or external DB)
- [x] Error reporting: Sentry on the server (off until `BS_SENTRY_DSN`; no personal data), Crashlytics in the Android app ([MONITORING.md](MONITORING.md))
- [x] Staging copy on the same VM, deployed from the `staging` branch with demo data ([STAGING.md](STAGING.md))
- [x] Tested in CI: the production image (job `image`) and the whole production compose stack with backup and restore (job `compose`)
- [x] Ready for later, when the VM is outgrown: Cloud Run + Supabase ([DEPLOY_CLOUDRUN.md](DEPLOY_CLOUDRUN.md)).
      Its workflows do nothing until their secrets exist
- [x] Refuses to start with placeholder secrets; API docs hidden in production
- [x] Sized for 100k parents with ~10× headroom at the 09:00 peak: [SCALING.md](SCALING.md)
- [x] Phone shows fresh screens from local storage, server stays the source of truth: [DATA_STRATEGY.md](DATA_STRATEGY.md)
- [x] Login and sign-up rate limits; ETag/304; readiness check `/health/ready`
- [x] Load test in CI on every push (job `load`)
- [x] Push notifications (FCM) and store billing (RevenueCat) wired end to end

## Your part — server (once, ~30 min)

Follow [DEPLOY.md](DEPLOY.md) parts 1–5:
- [ ] Cloudflare tunnel `babyshark` with the public hostname `babyshark-api.yalla-v.com` → `babyshark_backend:8000`
- [ ] `~/babyshark/.env` with real secrets and the tunnel token
- [ ] Runner `babyshark-vm` with the label `babyshark-prod`, in `~/actions-runner-babyshark`
- [ ] First deploy (Actions → Deploy backend (VM)) and `/health/ready`
- [ ] Backup cron, and a regular copy off the VM
- [ ] Monitoring: Sentry DSN in `.env`, UptimeRobot on `/health/ready` ([MONITORING.md](MONITORING.md))
- [ ] Staging: second tunnel, `~/babyshark-staging/.env`, branch `staging` ([STAGING.md](STAGING.md))

## Your part — accounts and keys

- [ ] Firebase: `google-services.json` as the GitHub secret `GOOGLE_SERVICES_JSON` ([RUNNING.md §7](RUNNING.md)).
      The server's service-account key goes in `~/babyshark/.env` as `FIREBASE_CREDENTIALS_JSON`.
- [ ] Google Play and App Store subscriptions, RevenueCat `premium` entitlement and webhook; keys in GitHub and
      the server `.env`: [MONETIZATION.md](MONETIZATION.md)
- [ ] Media storage (Cloudflare R2 or S3) for exercise videos and images: `BS_S3_*` in `~/babyshark/.env`

## Your part — the app

- [ ] Point release builds at the server: repository variable `API_BASE_URL` = `https://babyshark-api.yalla-v.com`
      (Settings → Secrets and variables → Actions → Variables). Without it, CI builds the demo app.
- [ ] Release signing key for Google Play (the CI debug key is for testing only), then an internal-testing track
- [ ] iOS: add the Swift packages and capabilities in Xcode: `kmp-app/iosApp/README.md`. iOS is not built in CI.
- [ ] Curriculum translations: run `tools/i18n/translate_curriculum.py`, then a native-speaker and specialist review
- [ ] Privacy policy and terms URLs for the store listings. The app stores a baby's name and birth date.

## The day you launch

1. Deploy `main` (Actions → Deploy backend (VM) → Run workflow) and check `/health/ready`.
2. Install the release build on your phone. Sign up, add a baby, tick an exercise, buy and restore in sandbox,
   and receive a push (admin → test send).
3. Watch for the first day: `docker stats --no-stream | grep babyshark`, `docker logs babyshark_backend`, and the worker's pass times.
