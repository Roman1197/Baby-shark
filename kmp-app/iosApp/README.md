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
5. Push (APNs via FCM): add the Push Notifications capability and Firebase iOS SDK, then send the FCM token to `PUT /me/devices`.

Or skip steps 1 to 3 by generating the project with the [Kotlin Multiplatform wizard](https://kmp.jetbrains.com) and copying `iosApp/` from it.
