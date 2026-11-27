import FirebaseCore
import FirebaseMessaging
import Shared
import UIKit
import UserNotifications

/// Push notifications for iOS: Firebase setup, permission, APNs -> FCM token, and notification taps.
/// Needs the FirebaseMessaging Swift package, GoogleService-Info.plist and the Push Notifications
/// capability (see kmp-app/iosApp/README.md).
final class PushAppDelegate: NSObject, UIApplicationDelegate, UNUserNotificationCenterDelegate, MessagingDelegate {
    func application(
        _ application: UIApplication,
        didFinishLaunchingWithOptions launchOptions: [UIApplication.LaunchOptionsKey: Any]? = nil
    ) -> Bool {
        guard Bundle.main.path(forResource: "GoogleService-Info", ofType: "plist") != nil else {
            print("GoogleService-Info.plist missing: push notifications are off")
            return true
        }
        FirebaseApp.configure()
        Messaging.messaging().delegate = self
        UNUserNotificationCenter.current().delegate = self
        UNUserNotificationCenter.current().requestAuthorization(options: [.alert, .badge, .sound]) { _, _ in }
        application.registerForRemoteNotifications()
        return true
    }

    // APNs token -> Firebase, which maps it to an FCM registration token.
    func application(_ application: UIApplication, didRegisterForRemoteNotificationsWithDeviceToken deviceToken: Data) {
        Messaging.messaging().apnsToken = deviceToken
    }

    func application(_ application: UIApplication, didFailToRegisterForRemoteNotificationsWithError error: Error) {
        print("APNs registration failed: \(error.localizedDescription)")
    }

    // FCM token (new or refreshed) -> shared code, which registers it with the backend.
    func messaging(_ messaging: Messaging, didReceiveRegistrationToken fcmToken: String?) {
        guard let token = fcmToken else { return }
        PushTokens.shared.onNewToken(token: token, platform: "ios")
    }

    // Show notifications while the app is open too.
    func userNotificationCenter(
        _ center: UNUserNotificationCenter, willPresent notification: UNNotification,
        withCompletionHandler completionHandler: @escaping (UNNotificationPresentationOptions) -> Void
    ) {
        completionHandler([.banner, .list, .sound])
    }

    // Tap: hand the data payload to the shared coordinator (cold and warm launches).
    func userNotificationCenter(
        _ center: UNUserNotificationCenter, didReceive response: UNNotificationResponse,
        withCompletionHandler completionHandler: @escaping () -> Void
    ) {
        let userInfo = response.notification.request.content.userInfo
        var data: [String: String] = [:]
        for (key, value) in userInfo {
            if let k = key as? String { data[k] = "\(value)" }
        }
        _ = PushNavigationCoordinator.shared.onNotificationClicked(data: data)
        completionHandler()
    }
}
