# Sign in with Google and fingerprint or face unlock

## Sign in with Google

The app asks Android's Credential Manager for a Google ID token and sends it to `POST /auth/google`. The server
checks Google's signature, that the token was issued for our **Web** client id, and that the e-mail is verified.
An existing account with the same e-mail is linked to the Google account, so one parent never has two accounts.
Accounts made with Google have no password until the parent sets one with "Forgot password".

The "Continue with Google" button appears only in builds that have a Web client id.

### Setup (Google Cloud Console, once)

1. Open <https://console.cloud.google.com/>, create or pick a project for Baby Shark.
2. **APIs & Services → OAuth consent screen**: app name "Baby Shark", your support e-mail, audience *External*.
   While it is in *Testing*, add the Google accounts that may sign in under *Test users*; publish it for everyone.
3. **APIs & Services → Credentials → Create credentials → OAuth client ID**, twice:
   - **Android**: package name `com.babyshark.android`, SHA-1
     `18:E6:03:7E:59:B9:8A:AA:BF:CF:D2:B2:10:84:4A:69:B0:A0:03:64` (the APK signing key in
     `kmp-app/androidApp/debug.keystore`; a release key needs its own Android client).
   - **Web application**: any name, no redirect URIs. Copy its client id (`….apps.googleusercontent.com`).
4. In GitHub: **Settings → Secrets and variables → Actions → Variables → New repository variable**
   `GOOGLE_WEB_CLIENT_ID` = the **Web** client id from step 3.

The next APK build shows the button, and the next production deploy turns the server side on
(`BS_GOOGLE_CLIENT_IDS` in the server `.env`). Both need the same Web client id.

## Fingerprint or face unlock

Profile → "Unlock with fingerprint or face". Turning it on asks for a fingerprint or face once. Then the app asks
again when it opens and when it comes back after a minute or more in the background. "Sign out" on the lock screen
is the way out if it can't be unlocked. The switch is hidden on phones without a fingerprint or face set up, and
signing out turns it off. It stays on the phone: nothing about it is sent to the server.
