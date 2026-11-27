package com.babyshark.android.push

import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.app.Notification
import com.babyshark.android.MainActivity
import com.babyshark.android.R
import com.babyshark.app.push.PushTokens
import com.google.firebase.messaging.FirebaseMessagingService
import com.google.firebase.messaging.RemoteMessage

/**
 * FCM entry point.
 * - New tokens go to PushTokens; App.kt sends them to POST /notifications/devices/register.
 * - In the background, Android shows the notification itself and a tap opens MainActivity with the
 *   data payload as intent extras. In the foreground FCM calls onMessageReceived instead, so we show
 *   the notification here with the same extras.
 */
class BabySharkMessagingService : FirebaseMessagingService() {
    override fun onNewToken(token: String) {
        PushTokens.onNewToken(token, "android")
    }

    override fun onMessageReceived(message: RemoteMessage) {
        val n = message.notification ?: return // data-only messages aren't used
        showNotification(
            this, n.title.orEmpty(), n.body.orEmpty(), message.data,
            channelId = n.channelId ?: PushChannels.GENERAL, id = message.messageId?.hashCode() ?: 0,
        )
    }

    companion object {
        fun showNotification(context: Context, title: String, body: String, data: Map<String, String>, channelId: String, id: Int) {
            val intent = Intent(context, MainActivity::class.java)
                .addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP or Intent.FLAG_ACTIVITY_CLEAR_TOP)
                .apply { data.forEach { (k, v) -> putExtra(k, v) } }
            val tap = PendingIntent.getActivity(
                context, id, intent, PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE,
            )
            val notification = Notification.Builder(context, channelId)
                .setSmallIcon(R.drawable.ic_launcher_monochrome)
                .setContentTitle(title)
                .setContentText(body)
                .setStyle(Notification.BigTextStyle().bigText(body))
                .setAutoCancel(true)
                .setContentIntent(tap)
                .build()
            context.getSystemService(NotificationManager::class.java).notify(id, notification)
        }
    }
}
