package com.babyshark.app.data.repository

import kotlinx.datetime.Instant
import kotlinx.datetime.TimeZone
import kotlinx.datetime.toLocalDateTime

/**
 * What lives on the phone and what is asked from the server each time (docs/DATA_STRATEGY.md).
 *
 * Today, Roadmap and Week detail are shown straight from the local cache while they are fresh:
 * saved on the same local day, within [maxAgeMs] of now, after the last change to that baby, and with no
 * offline changes waiting to be sent. Otherwise the app asks the server (and still falls back to the cache
 * when offline). Auth, subscription, notification settings and every write always go to the server.
 */
object CachePolicy {
    const val TODAY_MS = 10 * 60_000L      // the plan rotates daily; 10 minutes covers tab switching
    const val ROADMAP_MS = 15 * 60_000L    // 53 weeks of progress, the heaviest response
    const val WEEK_MS = 30 * 60_000L       // a week's content changes only when an admin edits it

    /** True when a response saved at [savedAtMs] can be shown without asking the server. */
    fun isFresh(
        savedAtMs: Long,
        nowMs: Long,
        maxAgeMs: Long,
        changedAtMs: Long = 0,
        hasPendingWrites: Boolean = false,
        zone: TimeZone = TimeZone.currentSystemDefault(),
    ): Boolean {
        if (hasPendingWrites) return false          // send them first, then read the server's truth
        if (savedAtMs <= changedAtMs) return false  // this baby changed since it was saved
        val age = nowMs - savedAtMs
        if (age < 0 || age >= maxAgeMs) return false
        return localDate(savedAtMs, zone) == localDate(nowMs, zone) // day and week roll over at local midnight
    }

    private fun localDate(ms: Long, zone: TimeZone) = Instant.fromEpochMilliseconds(ms).toLocalDateTime(zone).date
}
