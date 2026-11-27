package com.babyshark.app.push

import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow

/**
 * Holds the route from a tapped notification until the app can show it.
 *
 * Platforms call [onNotificationClicked] (Android: MainActivity onCreate/onNewIntent; iOS:
 * UNUserNotificationCenterDelegate didReceive). The app (App.kt) collects [route], navigates once the
 * user is signed in, then calls [consumeRoute]. A cold launch works the same way: the route waits here.
 * From Swift: `PushNavigationCoordinator.shared.onNotificationClicked(data:)`.
 */
object PushNavigationCoordinator {
    private val _route = MutableStateFlow<AppRoute?>(null)
    val route: StateFlow<AppRoute?> = _route.asStateFlow()

    /** Returns true when the payload was a valid deep link. */
    fun onNotificationClicked(data: Map<String, String>): Boolean {
        val r = PushDeepLinkParser.parse(data) ?: return false
        _route.value = r
        return true
    }

    /** iOS userInfo / Android extras with mixed value types: keeps the string-convertible values. */
    fun onNotificationPayload(payload: Map<Any?, Any?>): Boolean =
        onNotificationClicked(
            payload.entries.mapNotNull { (k, v) -> (k as? String)?.let { key -> v?.toString()?.let { key to it } } }.toMap()
        )

    fun consumeRoute() {
        _route.value = null
    }
}
