import SwiftUI
import Shared

@main
struct iOSApp: App {
    // Push notifications and notification taps (PushAppDelegate.swift).
    @UIApplicationDelegateAdaptor(PushAppDelegate.self) var pushDelegate

    var body: some Scene {
        WindowGroup {
            ComposeView().ignoresSafeArea(.keyboard)
        }
    }
}

struct ComposeView: UIViewControllerRepresentable {
    func makeUIViewController(context: Context) -> UIViewController {
        // The simulator reaches the host machine via localhost.
        // RevenueCatStoreBridge() returns nil without a RevenueCat API key in Info.plist (RevenueCatAPIKey).
        MainViewControllerKt.MainViewController(apiBaseUrl: "http://localhost:8000", storeBridge: RevenueCatStoreBridge.make())
    }
    func updateUIViewController(_ uiViewController: UIViewController, context: Context) {}
}
