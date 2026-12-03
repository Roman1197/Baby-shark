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
        // Week 2 is in weeks 0–10: open, with each card free or opened by an ad.
        val today = AppJson.decodeFromString(TodayResponse.serializer(), api.todayJson(baby.id))
        assertTrue(today.weekPublished && !today.weekLocked)
        assertTrue(today.exercises.size in 2..3, "got ${today.exercises.size} cards")
        assertTrue(today.exercises.all { it.unlock == Unlock.OPEN || it.unlock == Unlock.AD })
    }

    @Test fun demoGoogleSignInUsesTheTokensEmail() = runTest {
        val api = MockApiService(MemoryStore(), latencyMs = 0)
        // header.payload.signature, with {"email":"Mom@Gmail.com"} as the payload (base64url, no padding)
        api.googleSignIn("eyJhbGciOiJSUzI1NiJ9.eyJlbWFpbCI6Ik1vbUBHbWFpbC5jb20ifQ.sig")
        val baby = api.createBaby(BabyCreate(name = "Ari", birthDate = daysAgo(8)))
        api.googleSignIn("eyJhbGciOiJSUzI1NiJ9.eyJlbWFpbCI6Ik1vbUBHbWFpbC5jb20ifQ.sig") // signing in again: same account
        assertEquals(listOf(baby.id), api.babies().map { it.id })
        assertFailsWith<ApiException.Http> { api.googleSignIn("not-a-token") }
    }

    @Test fun calendarShowsCareLogsAndTickedActivitiesOnTheirDay() = runTest {
        val api = MockApiService(MemoryStore(), latencyMs = 0)
        api.register("cal@example.com", "Sunshine2026")
        val baby = api.createBaby(BabyCreate(name = "Mia", birthDate = daysAgo(3)))
        val now = Clock.System.now()
        val feed = api.createCareLog(baby.id, CareLogCreate(CareKind.FEEDING, now.toString(),
            feedingMethod = "bottle", amountMl = 90, breastSide = "left", clientId = "client-0001"))
        assertEquals(null, feed.breastSide) // a bottle has no side
        assertEquals(feed.id, api.createCareLog(baby.id, CareLogCreate(CareKind.FEEDING, now.toString(),
            feedingMethod = "bottle", clientId = "client-0001")).id) // sent twice, kept once
        assertFailsWith<ApiException.Http> { api.createCareLog(baby.id, CareLogCreate(CareKind.DIAPER, now.toString())) }
        val week0 = AppJson.decodeFromString(WeekDetailResponse.serializer(), api.weekJson(baby.id, 0))
        api.setExerciseDone(baby.id, week0.exercises[0].id, 0, true)

        val today = Clock.System.todayIn(TimeZone.currentSystemDefault()).toString()
        val cal = AppJson.decodeFromString(CalendarResponse.serializer(), api.calendarJson(baby.id, today, today))
        val day = cal.days.single()
        assertEquals(listOf(1, 1), listOf(day.feedings, day.activities))
        assertEquals(week0.exercises[0].title, day.exercises.single().title)

        api.deleteCareLog(baby.id, feed.id)
        val after = AppJson.decodeFromString(CalendarResponse.serializer(), api.calendarJson(baby.id, today, today))
        assertTrue(after.days.single().care.isEmpty())
    }

    @Test fun deletingTheAccountRemovesItAndItsBabies() = runTest {
        val api = MockApiService(MemoryStore(), latencyMs = 0)
        api.register("bye@example.com", "Sunshine2026")
        api.createBaby(BabyCreate(name = "Ben", birthDate = daysAgo(3)))
        api.deleteAccount()
        assertFailsWith<ApiException.WrongCredentials> { api.login("bye@example.com", "Sunshine2026") }
        api.register("bye@example.com", "Sunshine2026") // the e-mail is free again
        assertTrue(api.babies().isEmpty())
    }

    @Test fun fullFlowWithPaywallAndPersistence() = runTest {
        val store = MemoryStore()
        val api = MockApiService(store, latencyMs = 0)
        api.register("new@example.com", "Sunshine2026")
        val baby = api.createBaby(BabyCreate(name = "Ari", birthDate = daysAgo(8), preferredMinutes = 15))
        assertEquals(1, baby.age.activeWeek)

        // Weeks 0–10: the first activity is free, the second opens with an ad (sent in full only by that call).
        val week = AppJson.decodeFromString(WeekDetailResponse.serializer(), api.weekJson(baby.id, 1))
        assertFalse(week.locked)
        assertEquals(Unlock.OPEN, week.exercises[0].unlock)
        val second = week.exercises[1]
        assertTrue(second.locked && second.unlock == Unlock.AD && second.instructions == null)
        assertTrue(api.exerciseOpenedByAd(baby.id, second.id, 1).instructions!!.isNotEmpty())

        // Weeks 11–25: locked until an ad opens them; then two activities open and the third is paid only.
        val week11 = AppJson.decodeFromString(WeekDetailResponse.serializer(), api.weekJson(baby.id, 11))
        assertTrue(week11.locked && week11.unlock == Unlock.AD && week11.exercises.isEmpty())
        val opened = api.weekOpenedByAd(baby.id, 11)
        assertEquals(listOf(Unlock.OPEN, Unlock.OPEN), opened.exercises.take(2).map { it.unlock })
        val third = opened.exercises.getOrNull(2)
        if (third != null) {
            assertEquals(Unlock.PAID, third.unlock)
            assertFailsWith<ApiException.PaymentRequired> { api.setExerciseDone(baby.id, third.id, 11, true) }
        }

        // Weeks 26–52: two ads open the week, then each activity opens with one more ad.
        val week26 = AppJson.decodeFromString(WeekDetailResponse.serializer(), api.weekJson(baby.id, 26))
        assertTrue(week26.locked && week26.unlock == Unlock.AD && week26.unlockAds == 2)
        assertTrue(week26.exercises.isEmpty() && week26.exercisesTotal > 0)
        val opened26 = api.weekOpenedByAd(baby.id, 26)
        assertTrue(!opened26.locked && opened26.exercises.all { it.unlock == Unlock.AD && it.instructions == null })
        val one = api.exerciseOpenedByAd(baby.id, opened26.exercises.first().id, 26)
        assertTrue(!one.locked && !one.instructions.isNullOrEmpty())

        MockBillingService(api).purchase("annual")
        assertTrue(api.subscription().hasPremium)
        val open26 = AppJson.decodeFromString(WeekDetailResponse.serializer(), api.weekJson(baby.id, 26))
        assertFalse(open26.locked)
        api.setExerciseDone(baby.id, open26.exercises.last().id, 26, true)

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
