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
            e.toUiError()
        }
    }

    fun setMilestone(m: MilestoneItem, status: MilestoneStatus) = viewModelScope.launch {
        val ready = _state.value as? UiState.Ready ?: return@launch
        _state.value = ready.copy(data = ready.data.copy(milestones = ready.data.milestones.map {
            if (it.id == m.id) it.copy(status = status) else it
        }))
        try {
            if (!repo.setMilestone(babyId, m.id, status)) _messages.send("Saved. It will sync when you're back online.")
        } catch (e: Exception) {
            if (e is kotlinx.coroutines.CancellationException) throw e
            _state.value = ready
            _messages.send(e.userMessage())
        }
    }
}

@Composable
fun ProgressScreen(vm: ProgressViewModel, snackbar: SnackbarHostState, onOpenWeek: (Int) -> Unit, onSignIn: () -> Unit) {
    val state by vm.state.collectAsState()
    LaunchedEffect(Unit) { vm.messages.collect { snackbar.showSnackbar(it) } }
    when (val s = state) {
        UiState.Loading -> LoadingView("Loading your first-year path…")
        is UiState.Error -> ErrorView(s.message, onRetry = { vm.refresh() }, onSignIn = if (s.needsSignIn) onSignIn else null)
        is UiState.Ready -> ProgressContent(s.data, s.offline, onOpenWeek, vm::setMilestone)
    }
}

@Composable
private fun ProgressContent(
    r: RoadmapResponse,
    offline: Boolean,
    onOpenWeek: (Int) -> Unit,
    onMilestone: (MilestoneItem, MilestoneStatus) -> Unit,
) {
    LazyColumn(contentPadding = PaddingValues(20.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        item { OfflineBanner(offline) }
        item { Text("Your first-year path", style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.SemiBold) }
        item { Timeline(r, onOpenWeek) }
        item { SummaryCard(r) }

        item { SectionTitle("Week by week") }
        // Current week first, then nearby weeks; the full list follows.
        val ordered = r.weeks.sortedWith(compareBy({ it.status != WeekStatus.CURRENT }, { it.weekNumber }))
        items(ordered, key = { it.weekNumber }) { w -> WeekRow(w) { onOpenWeek(w.weekNumber) } }

        item { SectionTitle("Milestones") }
        item {
            Text("Every baby has their own timing. These are gentle markers, not tests.",
                style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
        val relevant = r.milestones.filter { it.typicalWeekStart <= r.activeWeek + 8 }
        if (relevant.isEmpty()) item { EmptyView("No milestones yet", "Milestones for the coming weeks will appear here.") }
        items(relevant, key = { "m${it.id}" }) { m -> MilestoneRow(m, onMilestone, onOpenWeek) }
    }
}

@Composable
private fun Timeline(r: RoadmapResponse, onOpenWeek: (Int) -> Unit) {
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
                Text("Wk", style = MaterialTheme.typography.labelSmall, color = fg)
                Text("${w.weekNumber}", style = MaterialTheme.typography.titleMedium, color = fg, fontWeight = FontWeight.SemiBold)
                if (w.status == WeekStatus.PAST && w.exercisesDone > 0) Text("✓", color = fg, style = MaterialTheme.typography.labelSmall)
            }
        }
    }
}

@Composable
private fun SummaryCard(r: RoadmapResponse) {
    Card {
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            Text("Week ${r.activeWeek} of 52", fontWeight = FontWeight.SemiBold)
            LinearProgressIndicator(progress = { r.activeWeek / 52f }, modifier = Modifier.fillMaxWidth())
            Text("${r.totalExercisesCompleted} activities completed across ${r.weeksWithActivity} weeks",
                color = MaterialTheme.colorScheme.onSurfaceVariant)
            val max = (r.domainBreakdown.values.maxOrNull() ?: 0).coerceAtLeast(1)
            Domain.entries.forEach { d ->
                val n = r.domainBreakdown[d.name.lowercase()] ?: 0
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text(d.label, Modifier.width(140.dp), style = MaterialTheme.typography.bodySmall)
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
    OutlinedCard(
        Modifier.fillMaxWidth().clickable(enabled = w.isPublished, onClick = onClick),
        border = if (current) BorderStroke(2.dp, MaterialTheme.colorScheme.primary) else CardDefaults.outlinedCardBorder(),
    ) {
        Row(Modifier.padding(14.dp), verticalAlignment = Alignment.CenterVertically) {
            Column(Modifier.weight(1f)) {
                Text(
                    when (w.status) { WeekStatus.CURRENT -> "Current week"; WeekStatus.PAST -> "Week ${w.weekNumber}"; WeekStatus.UPCOMING -> "Coming up · Week ${w.weekNumber}" },
                    style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.primary,
                )
                Text(w.title, fontWeight = FontWeight.Medium)
                Text(
                    if (w.isPublished) "${w.stepsDone}/${w.stepsTotal} steps done · ${w.exercisesDone}/${w.exercisesTotal} exercises completed"
                    else "Coming soon",
                    style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
            if (w.isPublished && w.stepsTotal > 0) {
                CircularProgressIndicator(progress = { w.stepsDone.toFloat() / w.stepsTotal }, modifier = Modifier.size(32.dp), strokeWidth = 3.dp)
            }
        }
    }
}

@Composable
private fun MilestoneRow(m: MilestoneItem, onChange: (MilestoneItem, MilestoneStatus) -> Unit, onOpenWeek: (Int) -> Unit) {
    var expanded by remember { mutableStateOf(false) }
    Card {
        Column(Modifier.padding(14.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Box(Modifier.size(10.dp).background(domainColor(m.domain), CircleShape))
                Spacer(Modifier.width(8.dp))
                Text(m.title, Modifier.weight(1f), fontWeight = FontWeight.Medium)
                Box {
                    AssistChip(onClick = { expanded = true }, label = { Text(m.status.label) })
                    DropdownMenu(expanded = expanded, onDismissRequest = { expanded = false }) {
                        MilestoneStatus.entries.forEach { st ->
                            DropdownMenuItem(text = { Text(st.label) }, onClick = { expanded = false; onChange(m, st) })
                        }
                    }
                }
            }
            Text(m.description, style = MaterialTheme.typography.bodySmall)
            Text("Often around weeks ${m.typicalWeekStart}–${m.typicalWeekEnd}. ${m.supportiveNote}",
                style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            TextButton(onClick = { onOpenWeek(m.typicalWeekStart) }, contentPadding = PaddingValues(0.dp)) {
                Text("See activities for Week ${m.typicalWeekStart}")
            }
        }
    }
}
