package com.babyshark.app

import com.babyshark.app.data.repository.CachePolicy
import kotlinx.datetime.LocalDateTime
import kotlinx.datetime.TimeZone
import kotlinx.datetime.toInstant
import kotlin.test.Test
import kotlin.test.assertFalse
import kotlin.test.assertTrue

class CachePolicyTest {
    private val zone = TimeZone.of("Asia/Jerusalem")
    private fun at(h: Int, m: Int, day: Int = 10) = LocalDateTime(2026, 12, day, h, m).toInstant(zone).toEpochMilliseconds()
    private val min = 60_000L

    @Test
    fun freshWithinWindowOnTheSameDay() {
        assertTrue(CachePolicy.isFresh(at(10, 0), at(10, 9), CachePolicy.TODAY_MS, zone = zone))
        assertFalse(CachePolicy.isFresh(at(10, 0), at(10, 10), CachePolicy.TODAY_MS, zone = zone))
        assertTrue(CachePolicy.isFresh(at(10, 0), at(10, 29), CachePolicy.WEEK_MS, zone = zone))
    }

    @Test
    fun staleAfterLocalMidnight() {
        // 23:55 → 00:01 is six minutes, but the plan and the week can change at midnight.
        assertFalse(CachePolicy.isFresh(at(23, 55), at(0, 1, day = 11), CachePolicy.WEEK_MS, zone = zone))
    }

    @Test
    fun staleAfterAChangeOrWithQueuedWrites() {
        val saved = at(10, 0)
        assertFalse(CachePolicy.isFresh(saved, saved + min, CachePolicy.WEEK_MS, changedAtMs = saved + 1, zone = zone))
        assertTrue(CachePolicy.isFresh(saved, saved + min, CachePolicy.WEEK_MS, changedAtMs = saved - 1, zone = zone))
        assertFalse(CachePolicy.isFresh(saved, saved + min, CachePolicy.WEEK_MS, hasPendingWrites = true, zone = zone))
    }

    @Test
    fun clockGoingBackwardsIsNotFresh() {
        assertFalse(CachePolicy.isFresh(at(10, 0), at(9, 0), CachePolicy.WEEK_MS, zone = zone))
    }
}
