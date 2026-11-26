import SwiftUI
import Shared

@main
struct iOSApp: App {
    var body: some Scene {
        WindowGroup {
            ComposeView().ignoresSafeArea(.keyboard)
        }
    }
}

struct ComposeView: UIViewControllerRepresentable {
    func makeUIViewController(context: Context) -> UIViewController {
        // The simulator reaches the host machine via localhost.
        MainViewControllerKt.MainViewController(apiBaseUrl: "http://localhost:8000")
    }
    func updateUIViewController(_ uiViewController: UIViewController, context: Context) {}
}
