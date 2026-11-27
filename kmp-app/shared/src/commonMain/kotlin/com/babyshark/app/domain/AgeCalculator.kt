package com.babyshark.app.domain

import kotlinx.datetime.DatePeriod
import kotlinx.datetime.LocalDate
import kotlinx.datetime.daysUntil
import kotlinx.datetime.plus

/**
 * Offline mirror of backend/app/domain/age.py, used for the onboarding live preview
 * and for showing an age while offline. The server's `age` object always wins.
 * Keep the two implementations in sync; the tests in commonTest cover the same cases.
 */
object AgeCalculator {
    const val MIN_WEEK = 0
    const val MAX_WEEK = 52
    private const val FULL_TERM_WEEKS = 40

    /** Labels are produced by Strings.weekDay(weeks, days), so they're localized. */
    data class WeekDay(val weeks: Int, val days: Int) {
        companion object {
            fun fromDays(total: Int): WeekDay = total.coerceAtLeast(0).let { WeekDay(it / 7, it % 7) }
        }
    }

    data class InfantAge(
        val chronological: WeekDay,
        val adjusted: WeekDay?,
        val activeWeek: Int,
        val dayInWeek: Int,
        val curriculumComplete: Boolean,
        val beforeDueDate: Boolean,
    )

    enum class Problem { BIRTH_IN_FUTURE, DUE_BEFORE_BIRTH, GESTATION_OUT_OF_RANGE, DUE_DATE_NEEDED }

    sealed class Result {
        data class Ok(val age: InfantAge) : Result()
        data class Invalid(val reason: Problem) : Result()
    }

    fun compute(
        birthDate: LocalDate,
        today: LocalDate,
        isPremature: Boolean = false,
        expectedDueDate: LocalDate? = null,
        gestationalWeeksAtBirth: Int? = null,
    ): Result {
        if (birthDate > today) return Result.Invalid(Problem.BIRTH_IN_FUTURE)
        val chrono = WeekDay.fromDays(birthDate.daysUntil(today))

        val due: LocalDate? = when {
            !isPremature -> null
            expectedDueDate != null ->
                if (expectedDueDate <= birthDate) return Result.Invalid(Problem.DUE_BEFORE_BIRTH)
                else expectedDueDate
            gestationalWeeksAtBirth != null ->
                if (gestationalWeeksAtBirth !in 22..39) return Result.Invalid(Problem.GESTATION_OUT_OF_RANGE)
                else birthDate.plus(DatePeriod(days = (FULL_TERM_WEEKS - gestationalWeeksAtBirth) * 7))
            else -> return Result.Invalid(Problem.DUE_DATE_NEEDED)
        }

        val adjustedRaw = due?.daysUntil(today)
        val adjusted = adjustedRaw?.let { WeekDay.fromDays(it) }
        val driving = adjusted ?: chrono
        return Result.Ok(
            InfantAge(
                chronological = chrono,
                adjusted = adjusted,
                activeWeek = driving.weeks.coerceIn(MIN_WEEK, MAX_WEEK),
                dayInWeek = if (driving.weeks <= MAX_WEEK) driving.days else 6,
                curriculumComplete = driving.weeks > MAX_WEEK,
                beforeDueDate = adjustedRaw != null && adjustedRaw < 0,
            )
        )
    }
}
