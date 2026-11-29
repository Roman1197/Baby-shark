# Go-live checklist

Everything the code needs for production is in `main`. What's left needs your accounts, keys or access to
the VM. Work top to bottom. Each line links to the detailed steps.

## Done in the code

- [x] Production on **Cloud Run + Supabase**, $0 at launch: `.github/workflows/deploy-cloudrun.yml` ([DEPLOY_CLOUDRUN.md](DEPLOY_CLOUDRUN.md))
- [x] Nightly encrypted database backup: `.github/workflows/backup-db.yml`
- [x] Tested in CI through a transaction pooler (job `pooler`) and as the production image (job `image`)
- [x] VM alternative kept: `docker-compose.prod.yml`, manual workflow ([DEPLOY.md](DEPLOY.md))
- [x] Refuses to start with placeholder secrets; API docs hidden in production
- [x] Sized for 100k parents with ~10× headroom at the 09:00 peak: [SCALING.md](SCALING.md)
- [x] Phone shows fresh screens from local storage, server stays the source of truth: [DATA_STRATEGY.md](DATA_STRATEGY.md)
- [x] Login and sign-up rate limits; ETag/304; readiness check `/health/ready`
- [x] Load test in CI on every push (job `load`)
- [x] Push notifications (FCM) and store billing (RevenueCat) wired end to end

## Your part — hosting (once, ~45 min)

Follow [DEPLOY_CLOUDRUN.md](DEPLOY_CLOUDRUN.md) steps 1–6:
- [ ] Supabase project in Frankfurt, two connection strings
- [ ] Firebase/Google project on the Blaze plan, with a **$1 budget alert**
- [ ] `ops/gcp-setup.sh` in Cloud Shell, which gives you the deploy key
- [ ] GitHub secrets `GCP_SA_KEY`, `CLOUD_RUN_ENV_YAML`, `BACKUP_DATABASE_URL`, `BACKUP_PASSPHRASE`; variables `GCP_PROJECT_ID`, `GCP_REGION`
- [ ] Run **Deploy to Cloud Run**, then set the variable `API_BASE_URL` to the address it prints
- [ ] Uptime monitor on `…/health/ready` (e.g. UptimeRobot, free)

## Your part — accounts and keys

- [ ] Firebase: `google-services.json` as the GitHub secret `GOOGLE_SERVICES_JSON` ([RUNNING.md §7](RUNNING.md)).
      The server needs no key on Cloud Run (`BS_FIREBASE_USE_ADC`).
- [ ] Google Play and App Store subscriptions, RevenueCat `premium` entitlement and webhook; keys in GitHub and
      the server `.env`: [MONETIZATION.md](MONETIZATION.md)
- [ ] Media storage (Cloudflare R2 or S3) for exercise videos and images: `BS_S3_*` in `CLOUD_RUN_ENV_YAML`

## Your part — the app

- [ ] Point release builds at the server: repository variable `API_BASE_URL` = the Cloud Run address
      (Settings → Secrets and variables → Actions → Variables). Without it, CI builds the demo app.
- [ ] Release signing key for Google Play (the CI debug key is for testing only), then an internal-testing track
- [ ] iOS: add the Swift packages and capabilities in Xcode: `kmp-app/iosApp/README.md`. iOS is not built in CI.
- [ ] Curriculum translations: run `tools/i18n/translate_curriculum.py`, then a native-speaker and specialist review
- [ ] Privacy policy and terms URLs for the store listings. The app stores a baby's name and birth date.

## The day you launch

1. Deploy `main` (Actions → Deploy to Cloud Run → Run workflow) and check `/health/ready`.
2. Install the release build on your phone. Sign up, add a baby, tick an exercise, buy and restore in sandbox,
   and receive a push (admin → test send).
3. Watch for the first day: Cloud Run → babyshark-api → Metrics and Logs; Supabase → Reports.
