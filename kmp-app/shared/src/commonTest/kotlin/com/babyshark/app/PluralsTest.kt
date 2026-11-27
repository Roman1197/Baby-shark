package com.babyshark.app

import com.babyshark.app.i18n.PluralCategory
import com.babyshark.app.i18n.pluralCategory
import kotlin.test.Test
import kotlin.test.assertEquals

/** Same cases as PLURAL_CASES in backend/tests/test_i18n.py, so the app and API agree. */
class PluralsTest {
    private val cases = listOf(
        Triple("en", 1, "one"), Triple("en", 0, "other"), Triple("en", 2, "other"),
        Triple("fr", 0, "one"), Triple("fr", 1, "one"), Triple("fr", 2, "other"),
        Triple("ru", 1, "one"), Triple("ru", 21, "one"), Triple("ru", 11, "many"), Triple("ru", 2, "few"), Triple("ru", 4, "few"),
        Triple("ru", 12, "many"), Triple("ru", 5, "many"), Triple("ru", 0, "many"),
        Triple("he", 1, "one"), Triple("he", 2, "two"), Triple("he", 3, "other"), Triple("he", 0, "other"),
        Triple("ar", 0, "zero"), Triple("ar", 1, "one"), Triple("ar", 2, "two"), Triple("ar", 3, "few"), Triple("ar", 10, "few"),
        Triple("ar", 11, "many"), Triple("ar", 52, "many"), Triple("ar", 100, "other"), Triple("ar", 103, "few"),
    )

    @Test fun matchesBackendRules() {
        cases.forEach { (lang, n, cat) ->
            assertEquals(PluralCategory.valueOf(cat.uppercase()), pluralCategory(lang, n), "$lang $n")
        }
    }
}
