package com.babyshark.android.push

import android.app.NotificationChannel
import android.app.NotificationManager
import android.content.Context
import com.babyshark.app.i18n.AppLanguage
import com.babyshark.app.i18n.systemLanguageCode

/** Android notification channels. Ids match EVENT_CHANNEL in backend/app/domain/notifications.py. */
object PushChannels {
    const val WEEKLY = "weekly_stage"
    const val DAILY = "daily_plan"
    const val GENERAL = "general"

    /** Safe to call on every start: Android keeps the user's channel settings and updates the names. */
    fun create(context: Context) {
        val s = AppLanguage.fromCode(systemLanguageCode()).strings // channel names follow the phone's language
        val nm = context.getSystemService(NotificationManager::class.java)
        nm.createNotificationChannels(listOf(
            NotificationChannel(WEEKLY, s.channelWeekly, NotificationManager.IMPORTANCE_DEFAULT),
            NotificationChannel(DAILY, s.channelDaily, NotificationManager.IMPORTANCE_DEFAULT),
            NotificationChannel(GENERAL, s.channelGeneral, NotificationManager.IMPORTANCE_DEFAULT),
        ))
    }
}
