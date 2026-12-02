package com.babyshark.app

import com.babyshark.app.data.api.ApiException
import com.babyshark.app.data.api.AppJson
import com.babyshark.app.data.dto.*
import com.babyshark.app.data.mock.MockApiService
import com.babyshark.app.data.mock.MockBillingService
import com.babyshark.app.data.mock.MockContent
import com.babyshark.app.data.mock.MockStore
import kotlinx.coroutines.test.runTest
import kotlinx.datetime.Clock
import kotlinx.datetime.DatePeriod
import kotlinx.datetime.TimeZone
import kotlinx.datetime.minus
import kotlinx.datetime.todayIn
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertFalse
import kotlin.test.assertTrue

class MockApiServiceTest {
    private class MemoryStore : MockStore {
        var json: String? = null
        override suspend fun load() = json
        override suspend fun save(json: String) { this.json = json }
    }

    private fun daysAgo(n: Int) = Clock.System.todayIn(TimeZone.currentSystemDefault()).minus(DatePeriod(days = n)).toString()

    @Test fun demoParentCanLogInAndSeeWeek2() = runTest {
        val api = MockApiService(MemoryStore(), latencyMs = 0)
        api.login(MockApiService.DEMO_EMAIL, MockApiService.DEMO_PASSWORD)
        val baby = api.babies().single()
        assertEquals(2, baby.age.activeWeek)
        val locked = AppJson.decodeFromString(TodayResponse.serializer(), api.todayJson(baby.id))
        assertTrue(locked.weekPublished && locked.weekLocked && locked.exercises.isEmpty())

        MockBillingService(api).purchase("annual")
        val today = AppJson.decodeFromString(TodayResponse.serializer(), api.todayJson(baby.id))
        assertFalse(today.weekLocked)
        assertTrue(today.exercises.size in 2..3, "got ${today.exercises.size} cards")
    }

    @Test fun fullFlowWithPaywallAndPersistence() = runTest {
        val store = MemoryStore()
        val api = MockApiService(store, latencyMs = 0)
        api.register("new@example.com", "Sunshine2026")
        val baby = api.createBaby(BabyCreate(name = "Ari", birthDate = daysAgo(8), preferredMinutes = 15))
        assertEquals(1, baby.age.activeWeek)

        // Week 1 has paid activities, so the whole week is locked: no steps or activities are shown.
        val week = AppJson.decodeFromString(WeekDetailResponse.serializer(), api.weekJson(baby.id, 1))
        assertTrue(week.locked && week.steps.isEmpty() && week.exercises.isEmpty() && week.stepsTotal > 0)
        val paid = MockContent.weeks[1].exerciseIds.first { id -> MockContent.exercises.first { it.id == id }.free.not() }
        assertFailsWith<ApiException.PaymentRequired> { api.setExerciseDone(baby.id, paid, 1, true) }

        MockBillingService(api).purchase("annual")
        assertTrue(api.subscription().hasPremium)
        val open = AppJson.decodeFromString(WeekDetailResponse.serializer(), api.weekJson(baby.id, 1))
        assertFalse(open.locked)
        api.setExerciseDone(baby.id, paid, 1, true)

        // A new instance over the same store sees the same data (survives app restarts).
        val reopened = MockApiService(store, latencyMs = 0)
        reopened.login("new@example.com", "Sunshine2026")
        val roadmap = AppJson.decodeFromString(RoadmapResponse.serializer(), reopened.roadmapJson(baby.id))
        assertEquals(53, roadmap.weeks.size)
        assertEquals(1, roadmap.totalExercisesCompleted)
        assertEquals(WeekStatus.CURRENT, roadmap.weeks[1].status)
    }

    @Test fun unknownWeekIs404() = runTest {
        val api = MockApiService(MemoryStore(), latencyMs = 0)
        api.login(MockApiService.DEMO_EMAIL, MockApiService.DEMO_PASSWORD)
        val e = assertFailsWith<ApiException.Http> { api.weekJson(1, 99) }
        assertEquals(404, e.code)
    }
}
