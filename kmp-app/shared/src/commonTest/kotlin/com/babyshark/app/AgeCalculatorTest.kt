package com.babyshark.app

import com.babyshark.app.domain.AgeCalculator
import com.babyshark.app.domain.AgeCalculator.Result
import kotlinx.datetime.DatePeriod
import kotlinx.datetime.LocalDate
import kotlinx.datetime.minus
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertIs
import kotlin.test.assertNull
import kotlin.test.assertTrue

/** Same cases as backend/tests/test_age.py. Keep them in sync. */
class AgeCalculatorTest {
    private val today = LocalDate(2026, 11, 26)
    private fun daysAgo(n: Int) = today.minus(DatePeriod(days = n))
    private fun ok(r: Result) = assertIs<Result.Ok>(r).age

    @Test fun newbornIsWeek0() {
        val a = ok(AgeCalculator.compute(today, today))
        assertEquals(0, a.activeWeek); assertEquals(0, a.dayInWeek); assertNull(a.adjusted)
    }

    @Test fun boundaries() {
        listOf(6 to (0 to 6), 7 to (1 to 0), 17 to (2 to 3), 364 to (52 to 0), 370 to (52 to 6)).forEach { (days, exp) ->
            val a = ok(AgeCalculator.compute(daysAgo(days), today))
            assertEquals(exp, a.activeWeek to a.dayInWeek, "days=$days")
        }
    }

    @Test fun clampedAfterWeek52() {
        val a = ok(AgeCalculator.compute(daysAgo(52 * 7 + 7), today))
        assertEquals(52, a.activeWeek); assertTrue(a.curriculumComplete)
    }

    @Test fun futureBirthInvalid() {
        assertIs<Result.Invalid>(AgeCalculator.compute(today.minus(DatePeriod(days = -1)), today))
    }

    @Test fun prematureUsesDueDate() {
        val birth = daysAgo(70)
        val due = birth.minus(DatePeriod(days = -42))
        val a = ok(AgeCalculator.compute(birth, today, isPremature = true, expectedDueDate = due))
        assertEquals(10, a.chronological.weeks); assertEquals(4, a.activeWeek)
    }

    @Test fun prematureFromGestationalWeeks() {
        val a = ok(AgeCalculator.compute(daysAgo(56), today, isPremature = true, gestationalWeeksAtBirth = 34))
        assertEquals(2, a.activeWeek)
    }

    @Test fun beforeDueDateStartsAtWeek0() {
        val a = ok(AgeCalculator.compute(daysAgo(14), today, isPremature = true, gestationalWeeksAtBirth = 30))
        assertTrue(a.beforeDueDate); assertEquals(0, a.activeWeek)
    }

    @Test fun prematureNeedsDueInfo() {
        assertIs<Result.Invalid>(AgeCalculator.compute(daysAgo(10), today, isPremature = true))
    }
}
