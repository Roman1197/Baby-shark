# iOS app shell

The shared Compose UI is exported as the static `Shared` framework from `:shared`.

1. In Xcode, create an **App** project named `iosApp` in this folder (SwiftUI, Swift), then replace the generated app file with `iosApp/iOSApp.swift`.
2. Add a **Run Script** build phase *before* "Compile Sources":
   ```sh
   cd "$SRCROOT/.."
   ./gradlew :shared:embedAndSignAppleFrameworkForXcode
   ```
3. Build Settings:
   - **Framework Search Paths**: `$(SRCROOT)/../shared/build/xcode-frameworks/$(CONFIGURATION)/$(SDK_NAME)`
   - **Other Linker Flags**: `-framework Shared`
   - **User Script Sandboxing**: `No`
4. Info.plist: for the local dev API, add `NSAppTransportSecurity > NSAllowsLocalNetworking = YES`.
5. Push notifications (APNs via FCM):
   - In the Firebase console, add an iOS app with this bundle id, upload your APNs auth key (.p8), and download `GoogleService-Info.plist` into `iosApp/iosApp/` (don't commit it).
   - Add the Swift package `https://github.com/firebase/firebase-ios-sdk` with the **FirebaseMessaging** product.
   - Signing & Capabilities: add **Push Notifications** and **Background Modes → Remote notifications**.
   - Add `iosApp/PushAppDelegate.swift` to the target. `iOSApp.swift` already installs it with `@UIApplicationDelegateAdaptor`. It asks for permission, forwards the APNs token to Firebase, sends the FCM token to the shared code (which calls `POST /notifications/devices/register`), and passes notification taps to `PushNavigationCoordinator.shared.onNotificationClicked(data:)`.
   - Without `GoogleService-Info.plist` the app runs with push turned off.

Or skip steps 1 to 3 by generating the project with the [Kotlin Multiplatform wizard](https://kmp.jetbrains.com) and copying `iosApp/` from it.

6. Subscriptions (App Store via RevenueCat):
   - Add the Swift package `https://github.com/RevenueCat/purchases-ios-spm` with the **RevenueCat** product, and add `iosApp/RevenueCatStoreBridge.swift` to the target.
   - Add the **In-App Purchase** capability.
   - In Info.plist, add `RevenueCatAPIKey` (String) with the public App Store SDK key from RevenueCat (starts with `appl_`). Without it the app runs without the App Store.
   - Products, entitlement and offering setup: [`docs/MONETIZATION.md`](../../docs/MONETIZATION.md).

## 7. Crash reports (Crashlytics)

1. In the same `firebase-ios-sdk` package, also add the product **FirebaseCrashlytics** to the `iosApp` target.
2. Build Phases → **+** → New Run Script Phase: `"${BUILD_DIR%/Build/*}/SourcePackages/checkouts/firebase-ios-sdk/Crashlytics/run"`,
   with the input files Firebase's Crashlytics guide lists (dSYM upload, so crashes show readable stack traces).
3. `FirebaseApp.configure()` is already called in `PushAppDelegate`. See docs/MONITORING.md.

