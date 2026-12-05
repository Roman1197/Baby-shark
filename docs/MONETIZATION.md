# Monetization setup: Google Play, App Store and RevenueCat

The code is done. The steps below are account and console setup that only you can do. Until they're done, the demo APK keeps its pretend store and nothing is charged.

## How it fits together

1. The paywall loads plans and prices from the store through RevenueCat (`BillingService`).
2. Before buying, the app links the store customer to the parent's account. The RevenueCat app user id is our `users.id`, from `GET /me/subscription` → `app_user_id`.
3. After the store confirms, the app calls `POST /me/subscription/sync`. The backend asks RevenueCat directly and unlocks the full plan right away.
4. Renewals, cancellations, billing problems and expiry arrive later through the webhook `POST /webhooks/revenuecat`.
5. Access is always decided by the server (`subscription_states`), never by the phone.

Plans: **annual** and **monthly**, both with a **7-day free trial**. Change prices in the stores; the app shows whatever the store returns, in the buyer's currency.

## What free parents get (ads)

The rules live in `backend/app/domain/access.py`; the demo backend mirrors them.

| Weeks | Free parent | Paid parent |
| --- | --- | --- |
| 0–10 | The week is open. Its first activity is free; every other activity opens with a rewarded ad, each time. | Everything, no ads |
| 11–25 | The week is locked. A rewarded ad opens it (each visit) with its first two activities; the third is paid only. | Everything, no ads |
| 26–52 | Locked. Two rewarded ads in a row open the week for that visit; then each activity opens with one more ad, each time. | Everything, no ads |

**Ad level** (admin site → Overview → "Ads for free parents", applies within a minute, no app update):
*normal* is the table above; *strict* makes the first activity of weeks 0–10 need an ad too, so no activity is
free. Even on *normal*, ads cover the Firebase bill many times over (docs/FIREBASE.md); *strict* is a safety switch
for when AdMob income would fall below it.

Locked activities send only their title, length and domain: no summary, steps or instructions. Ticking an activity
done is allowed unless it is paid only. Nothing opened by an ad is stored or cached.

**Ads setup (Android, Google AdMob).** Builds use Google's public test ids until you set the repo variables
`ADMOB_APP_ID` (`ca-app-pub-…~…`) and `ADMOB_REWARDED_UNIT_ID` (`ca-app-pub-…/…`) under Settings → Secrets and
variables → Actions → Variables. Test ads earn nothing. iOS shows no ads yet (free parents can still subscribe).

**Not verified yet:** the server trusts the app that an ad was watched. To stop someone calling the API directly,
turn on AdMob server-side verification for the rewarded unit and have the unlock endpoints require it.

## Checklist

### 1. Google Play Console (Android)

- [ ] Create the app with package name `com.babyshark.android`, and upload a signed release build to the **internal testing** track (Play only shows products for an app it has seen).
- [ ] Monetize → Products → **Subscriptions** → create one subscription, e.g. `babyshark_premium`, with two base plans:
  - `annual`: auto-renewing, 1 year
  - `monthly`: auto-renewing, 1 month
- [ ] On each base plan, add an **offer** with a **free trial phase of 7 days** (eligibility: new customers).
- [ ] Settings → **License testing**: add your Google account, so test purchases aren't charged.
- [ ] Create a **service account** for RevenueCat (Google Cloud → IAM) and grant it access in Play Console → Users and permissions (view financial data, manage orders and subscriptions). RevenueCat's guide: *Creating Play Service Credentials*.

### 2. App Store Connect (iOS)

- [ ] Agreements, Tax and Banking: accept the **Paid Apps** agreement.
- [ ] Create the app, then a **subscription group** (e.g. "Baby Shark Full Plan") with two auto-renewable subscriptions: `babyshark_annual` (1 year) and `babyshark_monthly` (1 month).
- [ ] On each, add an **introductory offer**: free, 1 week.
- [ ] Users and Access → Integrations → **In-App Purchase key**: generate one for RevenueCat.
- [ ] Create a **Sandbox tester** for test purchases.

### 3. RevenueCat dashboard

- [ ] Create a project with two apps: **Google Play** (upload the service-account JSON) and **App Store** (upload the In-App Purchase key).
- [ ] Product catalog → **Entitlements**: create `premium`. The app and backend look for exactly this id.
- [ ] Products: import `babyshark_premium:annual`, `babyshark_premium:monthly`, `babyshark_annual` and `babyshark_monthly`, and attach all four to `premium`.
- [ ] **Offerings**: make one offering **Current**, with packages **Annual** (`$rc_annual` → the two annual products) and **Monthly** (`$rc_monthly` → the two monthly products).
- [ ] **Integrations → Webhooks**: URL `https://<your-api>/webhooks/revenuecat`, Authorization header = the value of `BS_REVENUECAT_WEBHOOK_SECRET`.
- [ ] Project settings → **API keys**: copy the public Google Play key (`goog_…`), the public App Store key (`appl_…`) and a **secret** key (`sk_…`, server only).

### 4. Keys and secrets

| Where | Name | Value |
|---|---|---|
| GitHub → Settings → Secrets → Actions | `REVENUECAT_ANDROID_API_KEY` | public `goog_…` key (CI builds the APK with it) |
| Local Android build (optional) | `-PrevenuecatAndroidKey=goog_…` | same |
| iOS `Info.plist` | `RevenueCatAPIKey` | public `appl_…` key |
| Backend environment | `BS_REVENUECAT_SECRET_KEY` | secret `sk_…` key. **Never in the app or the repo** |
| Backend environment | `BS_REVENUECAT_WEBHOOK_SECRET` | a long random string, also entered in the RevenueCat webhook |
| Backend environment (optional) | `BS_REVENUECAT_ENTITLEMENT` | defaults to `premium` |

The public keys are safe to ship in the app; the secret key is not.

### 5. iOS project

Follow step 6 in [`kmp-app/iosApp/README.md`](../kmp-app/iosApp/README.md): add the RevenueCat Swift package, the In-App Purchase capability and `RevenueCatStoreBridge.swift`.

## Testing

Real purchases need a build that points at your backend (not the demo), carries the RevenueCat key, and is installed from Play's internal testing track.

1. Build: run the **CI** workflow manually with `api_base_url` set to your server, or set the repo variable `API_BASE_URL`. Upload the APK or bundle to internal testing, and install it from the Play Store link as a license tester.
2. Onboard, then on the paywall check the real prices, the per-month price under Annual, and "7-day free trial".
3. Start the trial. Google's test sheet says you won't be charged. Activities unlock within a few seconds.
4. Check the server:
   ```bash
   curl -s https://<your-api>/me/subscription -H "Authorization: Bearer <token>"   # has_premium: true, status: trial
   ```
5. In RevenueCat → Customers, look up the `app_user_id` and confirm the trial is attached to that id, not an anonymous one.
6. Restore: reinstall the app, sign in, Profile → Restore purchases.
7. Lapse: test subscriptions renew every few minutes and stop after a few renewals. After the last one, the webhook marks the subscription expired and activities lock again.

## What's not included

- **Price experiments** and RevenueCat's own paywall UI: the app keeps its own paywall.
- **Other storefronts** (web checkout, Amazon).
- **Refund handling** beyond what RevenueCat reports as expiration.
