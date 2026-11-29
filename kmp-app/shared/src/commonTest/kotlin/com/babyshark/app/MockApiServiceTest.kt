package com.babyshark.app

import com.babyshark.app.data.api.ApiException
import com.babyshark.app.data.api.AppJson
import com.babyshark.app.data.dto.*
import com.babyshark.app.data.mock.MockApiService
import com.babyshark.app.data.mock.MockBillingService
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
        val today = AppJson.decodeFromString(TodayResponse.serializer(), api.todayJson(baby.id))
        assertTrue(today.weekPublished)
        assertTrue(today.exercises.size in 2..3, "got ${today.exercises.size} cards")
    }

    @Test fun fullFlowWithPaywallAndPersistence() = runTest {
        val store = MemoryStore()
        val api = MockApiService(store, latencyMs = 0)
        api.register("new@example.com", "Sunshine2026")
        val baby = api.createBaby(BabyCreate(name = "Ari", birthDate = daysAgo(8), preferredMinutes = 15))
        assertEquals(1, baby.age.activeWeek)

        val week = AppJson.decodeFromString(WeekDetailResponse.serializer(), api.weekJson(baby.id, 1))
        val locked = week.exercises.first { it.locked }
        assertFailsWith<ApiException.PaymentRequired> { api.setExerciseDone(baby.id, locked.id, 1, true) }

        MockBillingService(api).purchase("annual")
        assertTrue(api.subscription().hasPremium)
        api.setExerciseDone(baby.id, locked.id, 1, true)

        // A new instance over the same store sees the same data (survives app restarts).
        val reopened = MockApiService(store, latencyMs = 0)
        reopened.login("new@example.com", "Sunshine2026")
        val roadmap = AppJson.decodeFromString(RoadmapResponse.serializer(), reopened.roadmapJson(baby.id))
        assertEquals(53, roadmap.weeks.size)
        assertEquals(1, roadmap.totalExercisesCompleted)
        assertEquals(WeekStatus.CURRENT, roadmap.weeks[1].status)
    }

    @Test fun unpublishedWeekIs404() = runTest {
        val api = MockApiService(MemoryStore(), latencyMs = 0)
        api.login(MockApiService.DEMO_EMAIL, MockApiService.DEMO_PASSWORD)
        val e = assertFailsWith<ApiException.Http> { api.weekJson(1, 30) }
        assertEquals(404, e.code)
    }
}
