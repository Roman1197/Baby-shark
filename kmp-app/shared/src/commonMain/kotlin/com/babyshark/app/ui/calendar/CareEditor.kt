package com.babyshark.app.ui.calendar

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import com.babyshark.app.data.dto.CareKind
import com.babyshark.app.data.dto.CareLogCreate
import com.babyshark.app.data.dto.CareLogOut
import com.babyshark.app.data.dto.CareLogUpdate
import com.babyshark.app.data.dto.CareOptions
import com.babyshark.app.i18n.CalendarStrings
import com.babyshark.app.i18n.LocalStrings
import com.babyshark.app.i18n.Strings
import kotlinx.datetime.Clock
import kotlinx.datetime.DateTimeUnit
import kotlinx.datetime.Instant
import kotlinx.datetime.LocalDate
import kotlinx.datetime.LocalDateTime
import kotlinx.datetime.LocalTime
import kotlinx.datetime.TimeZone
import kotlinx.datetime.plus
import kotlinx.datetime.toInstant
import kotlinx.datetime.toLocalDateTime
import kotlin.time.Duration.Companion.minutes

/** A care entry being written on screen, in the parent's local date and times. */
data class CareDraft(
    val id: Long? = null,
    val kind: CareKind,
    val date: LocalDate,
    val start: LocalTime,
    val end: LocalTime? = null,
    val method: String? = null,
    val side: String? = null,
    val amount: String = "",
    val diaper: String? = null,
    val mood: String? = null,
    val note: String = "",
) {
    private val tz get() = TimeZone.currentSystemDefault()
    private val startAt: Instant get() = LocalDateTime(date, start).toInstant(tz)

    /** An end earlier than the start is the next morning (a night's sleep). */
    private val endAt: Instant?
        get() = end?.takeIf { kind.hasEnd }?.let { e ->
            LocalDateTime(if (e < start) date.plus(1, DateTimeUnit.DAY) else date, e).toInstant(tz)
        }
    private val amountMl: Int? get() = amount.trim().toIntOrNull()
    private val usesAmount get() = kind == CareKind.FEEDING && (method == "bottle" || method == "solids")

    /**
     * Why the server would refuse this entry (same rules as backend/app/domain/care.py), or null when it can be
     * saved. Shown above the buttons, so a greyed-out Save always says why.
     */
    fun problem(s: CalendarStrings): String? {
        val soon = Clock.System.now() + 10.minutes
        val end = endAt
        return when {
            startAt > soon || (end != null && end > soon) -> s.errFutureTime
            end != null && (end - startAt) > (if (kind == CareKind.SLEEP) 16 * 60 else 3 * 60).minutes -> s.errTooLong
            kind == CareKind.FEEDING && method == null -> s.errPickOption
            kind == CareKind.FEEDING && usesAmount && amount.isNotBlank() && (amountMl ?: 0) !in 1..CareOptions.MAX_AMOUNT_ML -> s.errAmount
            kind == CareKind.DIAPER && diaper == null -> s.errPickOption
            kind == CareKind.MOOD && mood == null -> s.errPickOption
            kind == CareKind.HEALTH && note.isBlank() -> s.errNoteNeeded
            else -> null
        }
    }

    fun toCreate(): CareLogCreate = CareLogCreate(
        kind = kind, startedAt = startAt.toString(), endedAt = endAt?.toString(),
        feedingMethod = method.takeIf { kind == CareKind.FEEDING },
        breastSide = side.takeIf { kind == CareKind.FEEDING && method == "breast" },
        amountMl = amountMl.takeIf { usesAmount },
        diaper = diaper.takeIf { kind == CareKind.DIAPER }, mood = mood.takeIf { kind == CareKind.MOOD },
        note = note.trim(),
    )

    fun toUpdate(): CareLogUpdate = toCreate().let {
        CareLogUpdate(it.kind, it.startedAt, it.endedAt, it.feedingMethod, it.breastSide, it.amountMl, it.diaper, it.mood, it.note)
    }

    companion object {
        /** A new entry on [date]: now when it's today, otherwise midday. */
        fun new(date: LocalDate, kind: CareKind = CareKind.FEEDING): CareDraft {
            val now = Clock.System.now().toLocalDateTime(TimeZone.currentSystemDefault())
            val start = if (now.date == date) LocalTime(now.hour, now.minute) else LocalTime(12, 0)
            return CareDraft(kind = kind, date = date, start = start)
        }

        fun from(log: CareLogOut): CareDraft {
            val tz = TimeZone.currentSystemDefault()
            val s = Instant.parse(log.startedAt).toLocalDateTime(tz)
            val e = log.endedAt?.let { Instant.parse(it).toLocalDateTime(tz) }
            return CareDraft(
                id = log.id, kind = log.kind, date = s.date, start = LocalTime(s.hour, s.minute),
                end = e?.let { LocalTime(it.hour, it.minute) }, method = log.feedingMethod, side = log.breastSide,
                amount = log.amountMl?.toString() ?: "", diaper = log.diaper, mood = log.mood, note = log.note,
            )
        }
    }
}

fun hhmm(t: LocalTime) = "${t.hour.toString().padStart(2, '0')}:${t.minute.toString().padStart(2, '0')}"

fun Strings.careKindLabel(k: CareKind) = when (k) {
    CareKind.FEEDING -> cal.careFeeding; CareKind.DIAPER -> cal.careDiaper; CareKind.SLEEP -> cal.careSleep
    CareKind.PLAY -> cal.carePlay; CareKind.MOOD -> cal.careMood; CareKind.HEALTH -> cal.careHealth
}

fun Strings.careOptionLabel(value: String, group: String) = when (group) {
    "method" -> when (value) { "breast" -> cal.feedBreast; "bottle" -> cal.feedBottle; else -> cal.feedSolids }
    "side" -> when (value) { "left" -> cal.sideLeft; "right" -> cal.sideRight; else -> cal.sideBoth }
    "diaper" -> when (value) { "wet" -> cal.diaperWet; "dirty" -> cal.diaperDirty; else -> cal.diaperBoth }
    else -> when (value) { "happy" -> cal.moodHappy; "calm" -> cal.moodCalm; "fussy" -> cal.moodFussy; else -> cal.moodCrying }
}

fun Strings.monthName(month: Int) = cal.monthNamesCsv.split(",").getOrElse(month - 1) { "$month" }
fun Strings.weekdayShort(isoDay: Int) = cal.weekdaysCsv.split(",").getOrElse(isoDay - 1) { "" }

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun Options(values: List<String>, group: String, selected: String?, onSelect: (String) -> Unit) {
    val t = LocalStrings.current
    FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        values.forEach { v ->
            FilterChip(selected = selected == v, onClick = { onSelect(v) }, label = { Text(t.careOptionLabel(v, group)) })
        }
    }
}

/** Add or edit one care entry. [onDelete] is null for a new entry. */
@OptIn(ExperimentalLayoutApi::class)
@Composable
fun CareEditorDialog(initial: CareDraft, onSave: (CareDraft) -> Unit, onDelete: (() -> Unit)?, onDismiss: () -> Unit) {
    var d by remember(initial) { mutableStateOf(initial) }
    var picking by remember { mutableStateOf<String?>(null) } // "start" or "end"
    val t = LocalStrings.current
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text(if (d.id == null) t.cal.newEntry else t.cal.editEntry) },
        text = {
            Column(Modifier.verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                if (d.id == null) FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    CareKind.entries.forEach { k ->
                        FilterChip(selected = d.kind == k, onClick = { d = d.copy(kind = k) }, label = { Text(t.careKindLabel(k)) })
                    }
                } else Text(t.careKindLabel(d.kind), fontWeight = FontWeight.SemiBold)

                FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    OutlinedButton(onClick = { picking = "start" }) { Text("${t.cal.startLabel} ${hhmm(d.start)}") }
                    if (d.kind.hasEnd) {
                        OutlinedButton(onClick = { picking = "end" }) { Text("${t.cal.endLabel} ${d.end?.let(::hhmm) ?: "–"}") }
                        if (d.end != null) TextButton(onClick = { d = d.copy(end = null) }) { Text(t.cal.noEnd) }
                    }
                }

                when (d.kind) {
                    CareKind.FEEDING -> {
                        Options(CareOptions.feedingMethods, "method", d.method) { d = d.copy(method = it) }
                        if (d.method == "breast") Options(CareOptions.breastSides, "side", d.side) { d = d.copy(side = it) }
                        if (d.method == "bottle" || d.method == "solids") OutlinedTextField(
                            value = d.amount, onValueChange = { v -> d = d.copy(amount = v.filter(Char::isDigit).take(4)) },
                            label = { Text(t.cal.amountMl) }, singleLine = true,
                            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
                        )
                    }
                    CareKind.DIAPER -> Options(CareOptions.diaperTypes, "diaper", d.diaper) { d = d.copy(diaper = it) }
                    CareKind.MOOD -> Options(CareOptions.moods, "mood", d.mood) { d = d.copy(mood = it) }
                    else -> Unit
                }

                d.problem(t.cal)?.let { Text(it, color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall) }
                OutlinedTextField(
                    value = d.note, onValueChange = { v -> d = d.copy(note = v.take(CareOptions.MAX_NOTE)) },
                    label = { Text(if (d.kind == CareKind.HEALTH) t.cal.noteRequired else t.cal.noteLabel) },
                    minLines = 2, maxLines = 5, modifier = Modifier.fillMaxWidth(),
                )
            }
        },
        confirmButton = { TextButton(onClick = { onSave(d) }, enabled = d.problem(t.cal) == null) { Text(t.cal.saveLabel) } },
        dismissButton = {
            Row {
                if (onDelete != null) TextButton(onClick = onDelete) { Text(t.cal.deleteLabel, color = MaterialTheme.colorScheme.error) }
                TextButton(onClick = onDismiss) { Text(t.cancel) }
            }
        },
    )
    picking?.let { which ->
        TimeDialog(if (which == "start") d.start else d.end ?: d.start, onDismiss = { picking = null }) { time ->
            d = if (which == "start") d.copy(start = time) else d.copy(end = time)
            picking = null
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun TimeDialog(initial: LocalTime, onDismiss: () -> Unit, onPick: (LocalTime) -> Unit) {
    val t = LocalStrings.current
    val state = rememberTimePickerState(initial.hour, initial.minute, is24Hour = true)
    AlertDialog(
        onDismissRequest = onDismiss,
        confirmButton = { TextButton(onClick = { onPick(LocalTime(state.hour, state.minute)) }) { Text(t.ok) } },
        dismissButton = { TextButton(onClick = onDismiss) { Text(t.cancel) } },
        text = { TimeInput(state) },
    )
}
