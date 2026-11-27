package com.babyshark.app.push

/**
 * Turns an FCM data payload into an [AppRoute]. Mirrors the backend contract in
 * backend/app/domain/notifications.py (deep_link_data): every value is a string,
 * `route` is today | roadmap | week_detail, and week_number is always 0..52.
 * Anything unknown or out of range returns null, so a bad payload just opens the app normally.
 */
object PushDeepLinkParser {
    const val MIN_WEEK = 0
    const val MAX_WEEK = 52

    fun parse(data: Map<String, String>): AppRoute? = when (data["route"]?.trim()) {
        "today" -> AppRoute.Today
        "roadmap" -> AppRoute.Roadmap
        "week_detail" -> {
            val baby = data["baby_id"]?.trim()?.takeIf { it.isNotEmpty() && it.all(Char::isDigit) }
            val week = data["week_number"]?.trim()?.toIntOrNull()?.takeIf { it in MIN_WEEK..MAX_WEEK }
            if (baby != null && week != null) AppRoute.WeekDetail(baby, week) else null
        }
        else -> null
    }
}
