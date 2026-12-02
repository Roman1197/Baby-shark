package com.babyshark.app

import com.babyshark.app.data.api.AppJson
import com.babyshark.app.data.dto.TodayResponse
import com.babyshark.app.data.mock.MockApiService
import com.babyshark.app.data.mock.MockBillingService
import com.babyshark.app.data.mock.MockStore
import com.babyshark.app.i18n.AppLanguage
import com.babyshark.app.i18n.GeneratedMessages
import com.babyshark.app.i18n.I18n
import kotlinx.coroutines.test.runTest
import kotlin.test.AfterTest
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertNotEquals
import kotlin.test.assertTrue

class I18nTest {
    @AfterTest fun reset() = I18n.set(AppLanguage.EN)

    @Test fun everyLanguageHasStringsAndServerMessages() {
        AppLanguage.entries.forEach { l ->
            val s = l.strings
            assertEquals(l.code, s.language)
            assertTrue(GeneratedMessages.all.containsKey(l.code), l.code)
            assertTrue(s.weekDay(6, 3).isNotBlank())
            if (l != AppLanguage.EN) assertNotEquals(AppLanguage.EN.strings.tabToday, s.tabToday, l.code)
        }
    }

    @Test fun ageLabelsMatchBackend() {
        // Same expectations as test_week_day_labels in backend/tests/test_i18n.py.
        assertEquals("1 week, 3 days", AppLanguage.EN.strings.weekDay(1, 3))
        assertEquals("2 недели и 5 дней", AppLanguage.RU.strings.weekDay(2, 5))
        assertEquals("21 неделя и 1 день", AppLanguage.RU.strings.weekDay(21, 1))
        assertEquals("שבועיים ו־יום אחד", AppLanguage.HE.strings.weekDay(2, 1))
        assertEquals("1 Woche und 1 Tag", AppLanguage.DE.strings.weekDay(1, 1))
    }

    @Test fun languageCodes() {
        assertEquals(AppLanguage.HE, AppLanguage.fromCode("iw"))
        assertEquals(AppLanguage.EN, AppLanguage.fromCode("de_AT")) // German is not offered yet
        assertEquals(listOf(AppLanguage.EN, AppLanguage.HE, AppLanguage.RU, AppLanguage.ES), AppLanguage.available)
        assertEquals(AppLanguage.EN, AppLanguage.fromCode("ja"))
        assertTrue(AppLanguage.HE.isRtl && AppLanguage.AR.isRtl && !AppLanguage.RU.isRtl)
    }

    @Test fun demoBackendFollowsAppLanguage() = runTest {
        val store = object : MockStore {
            var json: String? = null
            override suspend fun load() = json
            override suspend fun save(json: String) { this.json = json }
        }
        val api = MockApiService(store, latencyMs = 0)
        api.login(MockApiService.DEMO_EMAIL, MockApiService.DEMO_PASSWORD)
        val id = api.babies().single().id
        MockBillingService(api).purchase("annual") // the demo baby's week has paid activities

        val en = AppJson.decodeFromString(TodayResponse.serializer(), api.todayJson(id))
        I18n.set(AppLanguage.HE)
        val he = AppJson.decodeFromString(TodayResponse.serializer(), api.todayJson(id))

        assertEquals(GeneratedMessages.forLanguage("he").disclaimer, he.medicalDisclaimer)
        assertNotEquals(en.weekTitle, he.weekTitle)
        assertNotEquals(en.exercises.first().title, he.exercises.first().title)
        assertTrue(he.age.chronological.label.isNotBlank())
    }
}
