# Go-live checklist

Everything the code needs for production is in `main`. What's left needs your accounts, keys or access to
the VM. Work top to bottom. Each line links to the detailed steps.

## Done in the code

- [x] Production stack: `docker-compose.prod.yml` (API × 3 processes, worker, Postgres, caps, log rotation)
- [x] Deploy from GitHub on a self-hosted runner: `.github/workflows/deploy-backend.yml`
- [x] Refuses to start with placeholder secrets; API docs hidden in production
- [x] Sized for 100k parents with ~10× headroom at the 09:00 peak: [SCALING.md](SCALING.md)
- [x] Phone shows fresh screens from local storage, server stays the source of truth: [DATA_STRATEGY.md](DATA_STRATEGY.md)
- [x] Login and sign-up rate limits; ETag/304; readiness check `/health/ready`
- [x] Nightly database backup script: `ops/backup-db.sh`
- [x] Load test in CI on every push (job `load`)
- [x] Push notifications (FCM) and store billing (RevenueCat) wired end to end

## Your part — server (once)

- [ ] Tunnel hostname `babyshark-api.yalla-v.com` and its ingress rule: [DEPLOY.md part 1](DEPLOY.md#part-1--the-yalla-v-tunnel-gets-the-new-hostname)
- [ ] `~/babyshark/.env` with real secrets: [DEPLOY.md part 2](DEPLOY.md#part-2--server-env-once-on-the-vm)
- [ ] Runner `babyshark-vm`, label `babyshark-prod`: [DEPLOY.md part 3](DEPLOY.md#part-3--the-github-runner-for-baby-shark-on-the-vm)
- [ ] First deploy and checks: [DEPLOY.md part 4](DEPLOY.md#part-4--first-deploy)
- [ ] Backup cron, and a regular copy off the VM: [DEPLOY.md part 5](DEPLOY.md#part-5--backups-once-on-the-vm)
- [ ] Before the first deploy, check the VM has room: `nproc`, `free -h`, `df -h /`. The caps in `.env`
      (`API_CPUS`, `API_MEM_LIMIT`, `DB_MEM_LIMIT`, …) must fit next to sakura and yalla-v. See the comments in `.env.prod.example`.
- [ ] Uptime monitor on `https://babyshark-api.yalla-v.com/health/ready` (e.g. UptimeRobot, free)

## Your part — accounts and keys

- [ ] Firebase project → `google-services.json` as the GitHub secret `GOOGLE_SERVICES_JSON`; the service account
      as `FIREBASE_CREDENTIALS_JSON` in the server `.env`: [RUNNING.md §7](RUNNING.md)
- [ ] Google Play and App Store subscriptions, RevenueCat `premium` entitlement and webhook; keys in GitHub and
      the server `.env`: [MONETIZATION.md](MONETIZATION.md)
- [ ] Media storage (Cloudflare R2 or S3) for exercise videos and images, in the server `.env` (`BS_S3_*`)

## Your part — the app

- [ ] Point release builds at the server: repository variable `API_BASE_URL = https://babyshark-api.yalla-v.com`
      (Settings → Secrets and variables → Actions → Variables). Without it, CI builds the demo app.
- [ ] Release signing key for Google Play (the CI debug key is for testing only), then an internal-testing track
- [ ] iOS: add the Swift packages and capabilities in Xcode: `kmp-app/iosApp/README.md`. iOS is not built in CI.
- [ ] Curriculum translations: run `tools/i18n/translate_curriculum.py`, then a native-speaker and specialist review
- [ ] Privacy policy and terms URLs for the store listings. The app stores a baby's name and birth date.

## The day you launch

1. Deploy `main` (Actions → Deploy backend → Run workflow) and check `/health/ready`.
2. Install the release build on your phone. Sign up, add a baby, tick an exercise, buy and restore in sandbox,
   and receive a push (admin → test send).
3. Watch for the first day: `docker stats`, `docker logs babyshark_backend`, and the worker's pass times.
