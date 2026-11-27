package com.babyshark.app.push

import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow

/** The device's current FCM registration token. */
data class PushToken(val token: String, val platform: String)

/**
 * Receives FCM tokens from the platform (Android: FirebaseMessagingService.onNewToken and the startup
 * fetch; iOS: MessagingDelegate didReceiveRegistrationToken). The app sends the token to
 * POST /notifications/devices/register whenever it changes, the user signs in, or the language changes.
 * From Swift: `PushTokens.shared.onNewToken(token:platform:)`.
 */
object PushTokens {
    private val _current = MutableStateFlow<PushToken?>(null)
    val current: StateFlow<PushToken?> = _current.asStateFlow()

    fun onNewToken(token: String, platform: String) {
        if (token.isNotBlank() && platform in setOf("android", "ios")) _current.value = PushToken(token, platform)
    }
}
