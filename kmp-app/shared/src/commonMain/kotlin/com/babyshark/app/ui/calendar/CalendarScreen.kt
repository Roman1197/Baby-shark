package com.babyshark.app.ui.calendar

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.KeyboardArrowLeft
import androidx.compose.material.icons.automirrored.filled.KeyboardArrowRight
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.BabyChangingStation
import androidx.compose.material.icons.filled.Bedtime
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.HealthAndSafety
import androidx.compose.material.icons.filled.Mood
import androidx.compose.material.icons.filled.Restaurant
import androidx.compose.material.icons.filled.Toys
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.babyshark.app.data.dto.CalendarDay
import com.babyshark.app.data.dto.CalendarResponse
import com.babyshark.app.data.dto.CareKind
import com.babyshark.app.data.dto.CareLogOut
import com.babyshark.app.data.repository.AppRepository
import com.babyshark.app.i18n.I18n
import com.babyshark.app.i18n.LocalStrings
import com.babyshark.app.i18n.Strings
import com.babyshark.app.ui.common.*
import kotlinx.coroutines.Job
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.receiveAsFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import kotlinx.datetime.Clock
import kotlinx.datetime.DatePeriod
import kotlinx.datetime.DateTimeUnit
import kotlinx.datetime.Instant
import kotlinx.datetime.LocalDate
import kotlinx.datetime.TimeZone
import kotlinx.datetime.isoDayNumber
import kotlinx.datetime.minus
import kotlinx.datetime.plus
import kotlinx.datetime.toLocalDateTime
import kotlinx.datetime.todayIn

enum class CalendarMode { WEEK, MONTH }

data class CalendarUi(
    val mode: CalendarMode,
    val selected: LocalDate,
    val start: LocalDate,
    val end: LocalDate,
    val data: UiState<CalendarResponse> = UiState.Loading,
)

private fun today() = Clock.System.todayIn(TimeZone.currentSystemDefault())

/** The days the grid shows: the selected day's month, or its Monday-to-Sunday week. */
private fun rangeOf(mode: CalendarMode, day: LocalDate): Pair<LocalDate, LocalDate> = when (mode) {
    CalendarMode.MONTH -> {
        val first = LocalDate(day.year, day.month, 1)
        first to first.plus(1, DateTimeUnit.MONTH).minus(1, DateTimeUnit.DAY)
    }
    CalendarMode.WEEK -> {
        val monday = day.minus(day.dayOfWeek.isoDayNumber - 1, DateTimeUnit.DAY)
        monday to monday.plus(6, DateTimeUnit.DAY)
    }
}

class CalendarViewModel(private val repo: AppRepository, private val babyId: Long) : ViewModel() {
    private val _ui = MutableStateFlow(rangeOf(CalendarMode.MONTH, today()).let { (s, e) ->
        CalendarUi(CalendarMode.MONTH, today(), s, e)
    })
    val ui = _ui.asStateFlow()
    private val _messages = Channel<String>(Channel.BUFFERED)
    val messages = _messages.receiveAsFlow()
    private var loading: Job? = null

    init { refresh() }

    fun refresh(force: Boolean = false) {
        loading?.cancel()
        loading = viewModelScope.launch {
            val u = _ui.value
            if (u.data !is UiState.Ready) _ui.update { it.copy(data = UiState.Loading) }
            val data = try { repo.calendar(babyId, u.start, u.end, force).toUi() } catch (e: Exception) {
                if (e is kotlinx.coroutines.CancellationException) throw e
                e.toBabyUiError()
            }
            _ui.update { if (it.start == u.start && it.end == u.end) it.copy(data = data) else it }
        }
    }

    private fun show(mode: CalendarMode, day: LocalDate) {
        val (s, e) = rangeOf(mode, day)
        val moved = s != _ui.value.start || e != _ui.value.end
        _ui.update { it.copy(mode = mode, selected = day, start = s, end = e, data = if (moved) UiState.Loading else it.data) }
        if (moved) refresh()
    }

    fun select(day: LocalDate) = show(_ui.value.mode, day)
    fun setMode(mode: CalendarMode) = show(mode, _ui.value.selected)
    fun goToday() = show(_ui.value.mode, today())
    fun shift(direction: Int) {
        val u = _ui.value
        show(u.mode, if (u.mode == CalendarMode.MONTH) u.selected.plus(DatePeriod(months = direction)) else u.selected.plus(7 * direction, DateTimeUnit.DAY))
    }

    fun save(draft: CareDraft) = viewModelScope.launch {
        try {
            val sent = if (draft.id == null) repo.saveCareLog(babyId, draft.toCreate())
            else repo.updateCareLog(babyId, draft.id, draft.toUpdate())
            _messages.send(if (sent) I18n.strings.cal.careSaved else I18n.strings.savedWillSync)
        } catch (e: Exception) {
            if (e is kotlinx.coroutines.CancellationException) throw e
            _messages.send(e.userMessage())
        }
        refresh()
    }

    fun delete(id: Long) = viewModelScope.launch {
        try {
            if (!repo.deleteCareLog(babyId, id)) _messages.send(I18n.strings.savedWillSync)
        } catch (e: Exception) {
            if (e is kotlinx.coroutines.CancellationException) throw e
            _messages.send(e.userMessage())
        }
        refresh()
    }
}

@Composable
fun CalendarScreen(vm: CalendarViewModel, snackbar: SnackbarHostState, onSignIn: () -> Unit) {
    val ui by vm.ui.collectAsState()
    LaunchedEffect(Unit) { vm.messages.collect { snackbar.showSnackbar(it) } }
    var editing by remember { mutableStateOf<CareDraft?>(null) }
    val t = LocalStrings.current
    val ready = ui.data as? UiState.Ready
    val days = ready?.data?.days.orEmpty().associateBy { it.date }
    val day = days[ui.selected.toString()]

    Box(Modifier.fillMaxSize()) {
        LazyColumn(contentPadding = PaddingValues(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            item { OfflineBanner(ready?.offline == true) }
            item { Header(ui, vm) }
            item { Grid(ui, days, onSelect = vm::select) }
            item { DayHeader(t, ui.selected, day) }
            when (val s = ui.data) {
                UiState.Loading -> item { LoadingView() }
                is UiState.Error -> item { ErrorView(s.message, onRetry = { vm.refresh(force = true) }, onSignIn = if (s.needsSignIn) onSignIn else null) }
                is UiState.Ready -> {
                    val rows = timeline(day)
                    if (rows.isEmpty()) item { EmptyView(t.cal.noEntriesDay, "") }
                    items(rows, key = { it.key }) { row ->
                        when (row) {
                            is Entry.Activity -> ActivityRow(row)
                            is Entry.Care -> CareRow(row.log, onClick = { if (!row.log.pending) editing = CareDraft.from(row.log) })
                        }
                    }
                }
            }
            item { Spacer(Modifier.height(72.dp)) } // room for the add button
        }
        FloatingActionButton(
            onClick = { editing = CareDraft.new(ui.selected) },
            modifier = Modifier.align(Alignment.BottomEnd).padding(16.dp),
        ) { Icon(Icons.Filled.Add, t.cal.addEntry) }
    }

    editing?.let { draft ->
        CareEditorDialog(
            draft,
            onSave = { vm.save(it); editing = null },
            onDelete = draft.id?.let { id -> { vm.delete(id); editing = null } },
            onDismiss = { editing = null },
        )
    }
}

@Composable
private fun Header(ui: CalendarUi, vm: CalendarViewModel) {
    val t = LocalStrings.current
    Row(verticalAlignment = Alignment.CenterVertically) {
        IconButton(onClick = { vm.shift(-1) }) { Icon(Icons.AutoMirrored.Filled.KeyboardArrowLeft, t.back) }
        Text("${t.monthName(ui.selected.monthNumber)} ${ui.selected.year}", Modifier.weight(1f),
            style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold, textAlign = TextAlign.Center)
        IconButton(onClick = { vm.shift(1) }) { Icon(Icons.AutoMirrored.Filled.KeyboardArrowRight, null) }
    }
    Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
        FilterChip(selected = ui.mode == CalendarMode.WEEK, onClick = { vm.setMode(CalendarMode.WEEK) }, label = { Text(t.cal.weekView) })
        FilterChip(selected = ui.mode == CalendarMode.MONTH, onClick = { vm.setMode(CalendarMode.MONTH) }, label = { Text(t.cal.monthView) })
        Spacer(Modifier.weight(1f))
        TextButton(onClick = vm::goToday) { Text(t.cal.goToday) }
    }
}

@Composable
private fun Grid(ui: CalendarUi, days: Map<String, CalendarDay>, onSelect: (LocalDate) -> Unit) {
    val t = LocalStrings.current
    val today = today()
    // Whole Monday-to-Sunday weeks covering the range; days outside the month are blank.
    val first = ui.start.minus(ui.start.dayOfWeek.isoDayNumber - 1, DateTimeUnit.DAY)
    val weeks = ((ui.end.toEpochDays() - first.toEpochDays()) / 7) + 1
    Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
        Row {
            (1..7).forEach { d ->
                Text(t.weekdayShort(d), Modifier.weight(1f), textAlign = TextAlign.Center,
                    style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
        }
        repeat(weeks) { w ->
            Row {
                repeat(7) { i ->
                    val date = first.plus(w * 7 + i, DateTimeUnit.DAY)
                    val inRange = date >= ui.start && date <= ui.end
                    Box(Modifier.weight(1f).aspectRatio(1f).padding(2.dp), contentAlignment = Alignment.Center) {
                        if (inRange) DayCell(date, date == ui.selected, date == today, days[date.toString()].hasEntries(), onSelect)
                    }
                }
            }
        }
    }
}

private fun CalendarDay?.hasEntries() = this != null && (care.isNotEmpty() || exercises.isNotEmpty())

@Composable
private fun DayCell(date: LocalDate, selected: Boolean, isToday: Boolean, dot: Boolean, onSelect: (LocalDate) -> Unit) {
    val scheme = MaterialTheme.colorScheme
    Column(
        Modifier.fillMaxSize()
            .background(if (selected) scheme.primary else scheme.surface, CircleShape)
            .then(if (isToday && !selected) Modifier.border(1.dp, scheme.primary, CircleShape) else Modifier)
            .clickable { onSelect(date) },
        horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.Center,
    ) {
        Text("${date.dayOfMonth}", color = if (selected) scheme.onPrimary else scheme.onSurface, style = MaterialTheme.typography.bodyMedium)
        Box(Modifier.size(5.dp).background(if (dot) (if (selected) scheme.onPrimary else scheme.primary) else scheme.surface.copy(alpha = 0f), CircleShape))
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun DayHeader(t: Strings, date: LocalDate, day: CalendarDay?) {
    Text("${t.weekdayShort(date.dayOfWeek.isoDayNumber)}, ${date.dayOfMonth} ${t.monthName(date.monthNumber)}",
        style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
    if (day != null) FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        listOf(
            t.f(t.cal.sumFeedings, "n" to day.feedings),
            t.f(t.cal.sumDiapers, "n" to day.diapers),
            t.f(t.cal.sumSleep, "h" to day.sleepMinutes / 60, "m" to day.sleepMinutes % 60),
            t.f(t.cal.sumActivities, "n" to day.activities),
        ).forEach { AssistChip(onClick = {}, label = { Text(it) }) }
    }
}

private sealed interface Entry {
    val key: String
    val at: String

    data class Activity(val title: String, val minutes: Int, val domain: com.babyshark.app.data.dto.Domain, override val at: String,
                        override val key: String) : Entry
    data class Care(val log: CareLogOut) : Entry {
        override val key get() = "c${log.id}"
        override val at get() = log.startedAt
    }
}

/** The day's activities done and care entries, in time order. */
private fun timeline(day: CalendarDay?): List<Entry> {
    if (day == null) return emptyList()
    val activities = day.exercises.map { Entry.Activity(it.title, it.durationMinutes, it.domain, it.completedAt, "e${it.exerciseId}-${it.weekNumber}") }
    return (activities + day.care.map { Entry.Care(it) }).sortedBy { runCatching { Instant.parse(it.at) }.getOrNull() }
}

private fun localTime(iso: String?): String = iso?.let {
    runCatching {
        val l = Instant.parse(it).toLocalDateTime(TimeZone.currentSystemDefault())
        hhmm(kotlinx.datetime.LocalTime(l.hour, l.minute))
    }.getOrNull()
} ?: ""

private fun icon(kind: CareKind): ImageVector = when (kind) {
    CareKind.FEEDING -> Icons.Filled.Restaurant
    CareKind.DIAPER -> Icons.Filled.BabyChangingStation
    CareKind.SLEEP -> Icons.Filled.Bedtime
    CareKind.PLAY -> Icons.Filled.Toys
    CareKind.MOOD -> Icons.Filled.Mood
    CareKind.HEALTH -> Icons.Filled.HealthAndSafety
}

@Composable
private fun ActivityRow(row: Entry.Activity) {
    val t = LocalStrings.current
    Card {
        Row(Modifier.fillMaxWidth().padding(12.dp), verticalAlignment = Alignment.CenterVertically) {
            Icon(Icons.Filled.CheckCircle, null, tint = MaterialTheme.colorScheme.primary)
            Spacer(Modifier.width(12.dp))
            Column(Modifier.weight(1f)) {
                Text("${localTime(row.at)} · ${t.cal.activityDone}", style = MaterialTheme.typography.labelMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant)
                Text(row.title, fontWeight = FontWeight.Medium)
            }
            DomainChip(row.domain)
            Spacer(Modifier.width(8.dp))
            Text(t.minutes(row.minutes), style = MaterialTheme.typography.labelMedium)
        }
    }
}

@Composable
private fun CareRow(log: CareLogOut, onClick: () -> Unit) {
    val t = LocalStrings.current
    val details = buildList {
        log.feedingMethod?.let { add(t.careOptionLabel(it, "method")) }
        log.breastSide?.let { add(t.careOptionLabel(it, "side")) }
        log.amountMl?.let { add("$it ml") }
        log.diaper?.let { add(t.careOptionLabel(it, "diaper")) }
        log.mood?.let { add(t.careOptionLabel(it, "mood")) }
    }.joinToString(" · ")
    val time = localTime(log.startedAt) + (log.endedAt?.let { " – " + localTime(it) } ?: "")
    Card(Modifier.fillMaxWidth().clickable(enabled = !log.pending, onClick = onClick)) {
        Row(Modifier.fillMaxWidth().padding(12.dp), verticalAlignment = Alignment.CenterVertically) {
            Icon(icon(log.kind), null, tint = MaterialTheme.colorScheme.primary)
            Spacer(Modifier.width(12.dp))
            Column(Modifier.weight(1f)) {
                Text(time, style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                Text(t.careKindLabel(log.kind) + if (details.isNotEmpty()) " · $details" else "", fontWeight = FontWeight.Medium)
                if (log.note.isNotBlank()) Text(log.note, style = MaterialTheme.typography.bodySmall)
                if (log.pending) Text(t.cal.waitingSync, style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.outline)
            }
        }
    }
}
