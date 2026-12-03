# Google Play release

The release is a signed **Android App Bundle** (`.aab`) built by the workflow
**Actions → Android release (Google Play) → Run workflow**. CI's everyday APKs are debug builds signed with a public
test key: Google Play doesn't accept those.

## 1. Create the upload key (once, on your computer)

```bash
keytool -genkeypair -v -keystore babyshark-upload.jks -alias upload -keyalg RSA -keysize 2048 -validity 10000
```

Pick a strong password and keep the file and password safe (a password manager and a backup). If the upload key is
lost, Play can reset it, but it takes days.

Turn the file into text for GitHub:

```bash
base64 -w0 babyshark-upload.jks > babyshark-upload.b64     # macOS: base64 -i babyshark-upload.jks -o babyshark-upload.b64
```

## 2. GitHub secrets (Settings → Secrets and variables → Actions → Secrets)

| Secret | Value |
| --- | --- |
| `ANDROID_UPLOAD_KEYSTORE_BASE64` | the contents of `babyshark-upload.b64` |
| `ANDROID_KEYSTORE_PASSWORD` | the keystore password |
| `ANDROID_KEY_ALIAS` | `upload` (the alias you chose) |
| `ANDROID_KEY_PASSWORD` | the key password (often the same as the keystore password) |

The release also uses what the everyday builds use: the variable `API_BASE_URL` (must be the https production address),
and, when set, `GOOGLE_SERVICES_JSON` (push), `REVENUECAT_ANDROID_API_KEY` (purchases), `ADMOB_APP_ID` and
`ADMOB_REWARDED_UNIT_ID` (real ads) and `GOOGLE_WEB_CLIENT_ID` (Google sign-in). The workflow warns about each one
that is missing.

## 3. Build and upload

1. Run the workflow with a version name (e.g. `1.0.0`). The version code is set automatically and always grows.
2. Download the `.aab` from the run's artifacts.
3. Play Console → your app → **Test and release** → a testing track → **Create new release** → upload the `.aab`.
   Use **Play App Signing** (the default): Google keeps the app signing key, you keep the upload key.

## 4. Google sign-in on Play builds

Apps installed from Play are signed with Google's **app signing key**, not your upload key, so Google sign-in needs
an Android OAuth client for that key too:

1. Play Console → **Test and release → App integrity → App signing**: copy the SHA-1 of the **app signing key**
   (and of the **upload key**, for builds you install yourself).
2. Google Cloud Console → **Clients** → **Create client → Android**, package `com.babyshark.android`, that SHA-1.
   One client per SHA-1. Keep the existing one for the test builds.
3. Publish the OAuth consent screen (Audience → **Publish app**), or only listed test users can sign in.

## 5. Store listing items the app already supports

- **Account deletion** (Data safety form): in the app, Profile → Delete account; on the web,
  `https://babyshark-api.yalla-v.com/account/delete` (sends a confirmation link by e-mail, so SMTP must be set up).
- **Target audience:** parents (18+). The app is about babies but is not made for children to use.

## 6. New personal developer accounts

Personal Play developer accounts created after 13 November 2023 must run a **closed test with at least 12 testers,
opted in for 14 days in a row**, before applying for production. Internal and open testing don't count. Start the
closed test as soon as the first `.aab` is uploaded.
