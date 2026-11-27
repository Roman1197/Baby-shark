package com.babyshark.app.push

/**
 * iOS helpers for push, callable from Swift as an alternative to the shared objects
 * (PushAppDelegate.swift uses PushTokens.shared / PushNavigationCoordinator.shared directly):
 *   IosPushKt.iosOnFcmToken(token:)               MessagingDelegate didReceiveRegistrationToken
 *   IosPushKt.iosOnNotificationTapped(userInfo:)  UNUserNotificationCenterDelegate didReceive, raw userInfo
 * FCM puts the data keys at the top level of userInfo; non-string values are converted to strings.
 */
fun iosOnFcmToken(token: String) = PushTokens.onNewToken(token, "ios")

fun iosOnNotificationTapped(userInfo: Map<Any?, *>): Boolean =
    PushNavigationCoordinator.onNotificationPayload(userInfo.mapValues { it.value })
