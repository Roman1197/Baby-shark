package com.babyshark.app

import com.babyshark.app.data.dto.CareKind
import com.babyshark.app.i18n.AppLanguage
import com.babyshark.app.ui.calendar.CareDraft
import kotlinx.datetime.Clock
import kotlinx.datetime.DatePeriod
import kotlinx.datetime.LocalTime
import kotlinx.datetime.TimeZone
import kotlinx.datetime.minus
import kotlinx.datetime.todayIn
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertNull

/** The editor says why Save is off, with the same rules as the server (backend/app/domain/care.py). */
class CareDraftTest {
    private val s = AppLanguage.EN.strings.cal
    private val yesterday = Clock.System.todayIn(TimeZone.currentSystemDefault()).minus(DatePeriod(days = 1))
    private val tomorrow = Clock.System.todayIn(TimeZone.currentSystemDefault()).minus(DatePeriod(days = -1))

    @Test fun aFinishedFeedingYesterdayCanBeSaved() {
        assertNull(CareDraft(kind = CareKind.FEEDING, date = yesterday, start = LocalTime(9, 0), end = LocalTime(9, 20),
            method = "breast").problem(s))
    }

    @Test fun eachReasonIsNamed() {
        assertEquals(s.errFutureTime, CareDraft(kind = CareKind.DIAPER, date = tomorrow, start = LocalTime(9, 0), diaper = "wet").problem(s))
        assertEquals(s.errPickOption, CareDraft(kind = CareKind.FEEDING, date = yesterday, start = LocalTime(9, 0)).problem(s))
        assertEquals(s.errTooLong, CareDraft(kind = CareKind.FEEDING, date = yesterday, start = LocalTime(6, 0),
            end = LocalTime(10, 0), method = "breast").problem(s))
        assertEquals(s.errAmount, CareDraft(kind = CareKind.FEEDING, date = yesterday, start = LocalTime(9, 0),
            method = "bottle", amount = "5000").problem(s))
        assertEquals(s.errNoteNeeded, CareDraft(kind = CareKind.HEALTH, date = yesterday, start = LocalTime(9, 0)).problem(s))
        // A night's sleep: an end before the start is the next morning, which is fine.
        assertNull(CareDraft(kind = CareKind.SLEEP, date = yesterday.minus(DatePeriod(days = 1)), start = LocalTime(22, 0),
            end = LocalTime(6, 0)).problem(s))
    }
}
