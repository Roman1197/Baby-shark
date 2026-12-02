package com.babyshark.app.ui.progress

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.CalendarMonth
import androidx.compose.material.icons.filled.Lock
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.babyshark.app.data.dto.*
import com.babyshark.app.data.repository.AppRepository
import com.babyshark.app.i18n.I18n
import com.babyshark.app.i18n.LocalStrings
import com.babyshark.app.ui.common.*
import com.babyshark.app.ui.theme.domainColor
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.receiveAsFlow
import kotlinx.coroutines.launch

class ProgressViewModel(private val repo: AppRepository, private val babyId: Long) : ViewModel() {
    private val _state = MutableStateFlow<UiState<RoadmapResponse>>(UiState.Loading)
    val state = _state.asStateFlow()
    private val _messages = Channel<String>(Channel.BUFFERED)
    val messages = _messages.receiveAsFlow()

    init { refresh() }

    fun refresh() = viewModelScope.launch {
        if (_state.value !is UiState.Ready) _state.value = UiState.Loading
        _state.value = try { repo.roadmap(babyId).toUi() } catch (e: Exception) {
            if (e is kotlinx.coroutines.CancellationException) throw e
            e.toBabyUiError()
        }
    }

    fun setMilestone(m: MilestoneItem, status: MilestoneStatus) = viewModelScope.launch {
        val ready = _state.value as? UiState.Ready ?: return@launch
        _state.value = ready.copy(data = ready.data.copy(milestones = ready.data.milestones.map {
            if (it.id == m.id) it.copy(status = status) else it
        }))
        try {
            if (!repo.setMilestone(babyId, m.id, status)) _messages.send(I18n.strings.savedWillSync)
        } catch (e: Exception) {
            if (e is kotlinx.coroutines.CancellationException) throw e
            _state.value = ready
            _messages.send(e.userMessage())
        }
    }
}

@Composable
fun ProgressScreen(
    vm: ProgressViewModel, snackbar: SnackbarHostState, onOpenWeek: (Int) -> Unit, onSignIn: () -> Unit,
    onOpenCalendar: () -> Unit = {},
) {
    val state by vm.state.collectAsState()
    LaunchedEffect(Unit) { vm.messages.collect { snackbar.showSnackbar(it) } }
    when (val s = state) {
        UiState.Loading -> LoadingView(LocalStrings.current.loadingPath)
        is UiState.Error -> ErrorView(s.message, onRetry = { vm.refresh() }, onSignIn = if (s.needsSignIn) onSignIn else null)
        is UiState.Ready -> ProgressContent(s.data, s.offline, onOpenWeek, vm::setMilestone, onOpenCalendar)
    }
}

@Composable
private fun ProgressContent(
    r: RoadmapResponse,
    offline: Boolean,
    onOpenWeek: (Int) -> Unit,
    onMilestone: (MilestoneItem, MilestoneStatus) -> Unit,
    onOpenCalendar: () -> Unit,
) {
    val t = LocalStrings.current
    LazyColumn(contentPadding = PaddingValues(20.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        item { OfflineBanner(offline) }
        item { Text(t.yourPath, style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.SemiBold) }
        item { Timeline(r, onOpenWeek) }
        item { SummaryCard(r) }
        item {
            // Days in a calendar: activities done and the daily care log.
            OutlinedButton(onClick = onOpenCalendar, modifier = Modifier.fillMaxWidth()) {
                Icon(Icons.Filled.CalendarMonth, null); Spacer(Modifier.width(8.dp)); Text(t.cal.openCalendar)
            }
        }

        item { SectionTitle(t.weekByWeek) }
        // Current week first, then nearby weeks; the full list follows.
        val ordered = r.weeks.sortedWith(compareBy({ it.status != WeekStatus.CURRENT }, { it.weekNumber }))
        items(ordered, key = { it.weekNumber }) { w -> WeekRow(w) { onOpenWeek(w.weekNumber) } }

        item { SectionTitle(t.milestonesTitle) }
        item {
            Text(t.milestonesNote,
                style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
        val relevant = r.milestones.filter { it.typicalWeekStart <= r.activeWeek + 8 }
        if (relevant.isEmpty()) item { EmptyView(t.noMilestonesTitle, t.noMilestonesBody) }
        items(relevant, key = { "m${it.id}" }) { m -> MilestoneRow(m, onMilestone, onOpenWeek) }
    }
}

@Composable
private fun Timeline(r: RoadmapResponse, onOpenWeek: (Int) -> Unit) {
    val t = LocalStrings.current
    val listState = rememberLazyListState(initialFirstVisibleItemIndex = (r.activeWeek - 2).coerceAtLeast(0))
    LazyRow(state = listState, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        items(r.weeks, key = { it.weekNumber }) { w ->
            val (bg, fg) = when (w.status) {
                WeekStatus.CURRENT -> MaterialTheme.colorScheme.primary to MaterialTheme.colorScheme.onPrimary
                WeekStatus.PAST -> MaterialTheme.colorScheme.primaryContainer to MaterialTheme.colorScheme.onPrimaryContainer
                WeekStatus.UPCOMING -> MaterialTheme.colorScheme.surfaceVariant to MaterialTheme.colorScheme.onSurfaceVariant
            }
            Column(
                Modifier.size(width = 56.dp, height = 64.dp).background(bg, RoundedCornerShape(14.dp))
                    .clickable(enabled = w.isPublished) { onOpenWeek(w.weekNumber) },
                horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.Center,
            ) {
                Text(t.wkShort, style = MaterialTheme.typography.labelSmall, color = fg)
                Text("${w.weekNumber}", style = MaterialTheme.typography.titleMedium, color = fg, fontWeight = FontWeight.SemiBold)
                if (w.status == WeekStatus.PAST && w.exercisesDone > 0) Text("✓", color = fg, style = MaterialTheme.typography.labelSmall)
                else if (w.locked) Icon(Icons.Filled.Lock, null, Modifier.size(12.dp), tint = fg)
            }
        }
    }
}

@Composable
private fun SummaryCard(r: RoadmapResponse) {
    val t = LocalStrings.current
    Card {
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            Text(t.f(t.weekOf52, "n" to r.activeWeek), fontWeight = FontWeight.SemiBold)
            LinearProgressIndicator(progress = { r.activeWeek / 52f }, modifier = Modifier.fillMaxWidth())
            Text(t.activitiesSummary(r.totalExercisesCompleted, r.weeksWithActivity),
                color = MaterialTheme.colorScheme.onSurfaceVariant)
            val max = (r.domainBreakdown.values.maxOrNull() ?: 0).coerceAtLeast(1)
            Domain.entries.forEach { d ->
                val n = r.domainBreakdown[d.name.lowercase()] ?: 0
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text(t.domain(d), Modifier.width(140.dp), style = MaterialTheme.typography.bodySmall)
                    LinearProgressIndicator(
                        progress = { n.toFloat() / max }, color = domainColor(d),
                        modifier = Modifier.weight(1f).height(8.dp),
                    )
                    Text("$n", Modifier.width(32.dp).padding(start = 8.dp), style = MaterialTheme.typography.bodySmall)
                }
            }
        }
    }
}

@Composable
private fun WeekRow(w: WeekSummary, onClick: () -> Unit) {
    val current = w.status == WeekStatus.CURRENT
    val t = LocalStrings.current
    OutlinedCard(
        Modifier.fillMaxWidth().clickable(enabled = w.isPublished, onClick = onClick),
        border = if (current) BorderStroke(2.dp, MaterialTheme.colorScheme.primary) else CardDefaults.outlinedCardBorder(),
    ) {
        Row(Modifier.padding(14.dp), verticalAlignment = Alignment.CenterVertically) {
            Column(Modifier.weight(1f)) {
                Text(
                    when (w.status) { WeekStatus.CURRENT -> t.currentWeek; WeekStatus.PAST -> t.weekTitle(w.weekNumber); WeekStatus.UPCOMING -> t.f(t.comingUp, "n" to w.weekNumber) },
                    style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.primary,
                )
                Text(w.title, fontWeight = FontWeight.Medium)
                Text(
                    if (w.isPublished) t.f(t.weekProgress, "sd" to w.stepsDone, "st" to w.stepsTotal, "ed" to w.exercisesDone, "et" to w.exercisesTotal)
                    else t.comingSoon,
                    style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
            if (w.locked) {
                Icon(Icons.Filled.Lock, null, tint = MaterialTheme.colorScheme.onSurfaceVariant)
            } else if (w.isPublished && w.stepsTotal > 0) {
                CircularProgressIndicator(progress = { w.stepsDone.toFloat() / w.stepsTotal }, modifier = Modifier.size(32.dp), strokeWidth = 3.dp)
            }
        }
    }
}

@Composable
private fun MilestoneRow(m: MilestoneItem, onChange: (MilestoneItem, MilestoneStatus) -> Unit, onOpenWeek: (Int) -> Unit) {
    var expanded by remember { mutableStateOf(false) }
    val t = LocalStrings.current
    Card {
        Column(Modifier.padding(14.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Box(Modifier.size(10.dp).background(domainColor(m.domain), CircleShape))
                Spacer(Modifier.width(8.dp))
                Text(m.title, Modifier.weight(1f), fontWeight = FontWeight.Medium)
                Box {
                    AssistChip(onClick = { expanded = true }, label = { Text(t.milestoneStatus(m.status)) })
                    DropdownMenu(expanded = expanded, onDismissRequest = { expanded = false }) {
                        MilestoneStatus.entries.forEach { st ->
                            DropdownMenuItem(text = { Text(t.milestoneStatus(st)) }, onClick = { expanded = false; onChange(m, st) })
                        }
                    }
                }
            }
            Text(m.description, style = MaterialTheme.typography.bodySmall)
            Text(t.f(t.oftenAround, "a" to m.typicalWeekStart, "b" to m.typicalWeekEnd) + " " + m.supportiveNote,
                style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            TextButton(onClick = { onOpenWeek(m.typicalWeekStart) }, contentPadding = PaddingValues(0.dp)) {
                Text(t.f(t.seeActivities, "n" to m.typicalWeekStart))
            }
        }
    }
}
