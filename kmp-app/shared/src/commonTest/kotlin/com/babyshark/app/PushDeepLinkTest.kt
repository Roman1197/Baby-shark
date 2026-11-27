package com.babyshark.app

import com.babyshark.app.data.dto.NotificationPreferencesUpdate
import com.babyshark.app.data.dto.PushDeviceRegister
import com.babyshark.app.data.dto.PushDeviceUnregister
import com.babyshark.app.data.mock.MockApiService
import com.babyshark.app.data.mock.MockStore
import com.babyshark.app.push.AppRoute
import com.babyshark.app.push.PushDeepLinkParser
import com.babyshark.app.push.PushNavigationCoordinator
import kotlinx.coroutines.test.runTest
import kotlin.test.AfterTest
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertNull
import kotlin.test.assertTrue

/** Payloads as built by deep_link_data() in backend/app/domain/notifications.py. */
class PushDeepLinkTest {
    @AfterTest fun reset() = PushNavigationCoordinator.consumeRoute()

    private fun week(baby: String?, week: String?) = buildMap {
        put("route", "week_detail"); put("event_type", "baby_week_advanced"); put("event_id", "evt_1")
        baby?.let { put("baby_id", it) }; week?.let { put("week_number", it) }
    }

    @Test fun parsesRoutes() {
        assertEquals(AppRoute.WeekDetail("104", 8), PushDeepLinkParser.parse(week("104", "8")))
        assertEquals(AppRoute.WeekDetail("1", 0), PushDeepLinkParser.parse(week("1", "0")))
        assertEquals(AppRoute.WeekDetail("1", 52), PushDeepLinkParser.parse(week("1", "52")))
        assertEquals(AppRoute.Today, PushDeepLinkParser.parse(mapOf("route" to "today", "baby_id" to "1")))
        assertEquals(AppRoute.Roadmap, PushDeepLinkParser.parse(mapOf("route" to "roadmap")))
    }

    @Test fun rejectsBadPayloads() {
        listOf(
            week("1", "53"), week("1", "-1"), week("1", "eight"), week("1", null), week(null, "8"), week("abc", "8"),
            mapOf("route" to "settings"), emptyMap(), mapOf("google.message_id" to "0:123"),
        ).forEach { assertNull(PushDeepLinkParser.parse(it), it.toString()) }
    }

    @Test fun coordinatorHoldsRouteUntilConsumed() {
        assertFalse(PushNavigationCoordinator.onNotificationClicked(week("1", "99")))
        assertNull(PushNavigationCoordinator.route.value)
        assertTrue(PushNavigationCoordinator.onNotificationClicked(week("7", "3")))
        assertEquals(AppRoute.WeekDetail("7", 3), PushNavigationCoordinator.route.value) // waits (cold launch)
        PushNavigationCoordinator.consumeRoute()
        assertNull(PushNavigationCoordinator.route.value)
    }

    @Test fun mixedPayloadFromIos() {
        val userInfo: Map<Any?, Any?> = mapOf("route" to "week_detail", "baby_id" to 12, "week_number" to 4, "aps" to mapOf("x" to 1), null to "x")
        assertTrue(PushNavigationCoordinator.onNotificationPayload(userInfo))
        assertEquals(AppRoute.WeekDetail("12", 4), PushNavigationCoordinator.route.value)
    }

    @Test fun demoBackendKeepsPreferencesAndTokens() = runTest {
        val store = object : MockStore {
            var json: String? = null
            override suspend fun load() = json
            override suspend fun save(json: String) { this.json = json }
        }
        val api = MockApiService(store, latencyMs = 0)
        api.login(MockApiService.DEMO_EMAIL, MockApiService.DEMO_PASSWORD)
        assertTrue(api.notificationPreferences().weeklyStageEnabled)
        val p = api.updateNotificationPreferences(NotificationPreferencesUpdate(dailyExercisesEnabled = false, quietHoursStart = "22:15"))
        assertFalse(p.dailyExercisesEnabled)
        assertEquals("22:15", p.quietHoursStart)
        assertTrue(p.weeklyStageEnabled)
        assertTrue(api.registerPushDevice(PushDeviceRegister("android", "token-abcdef-123", "dev1", "he")).isActive)
        api.unregisterPushDevice(PushDeviceUnregister("token-abcdef-123"))
    }
}
