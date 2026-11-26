package com.babyshark.app.ui.today

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.babyshark.app.data.dto.ExerciseCard
import com.babyshark.app.data.dto.TodayResponse
import com.babyshark.app.data.repository.AppRepository
import com.babyshark.app.ui.common.*
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.receiveAsFlow
import kotlinx.coroutines.launch

class TodayViewModel(private val repo: AppRepository, private val babyId: Long) : ViewModel() {
    private val _state = MutableStateFlow<UiState<TodayResponse>>(UiState.Loading)
    val state = _state.asStateFlow()
    private val _messages = Channel<String>(Channel.BUFFERED)
    val messages = _messages.receiveAsFlow()

    init { refresh() }

    fun refresh() = viewModelScope.launch {
        if (_state.value !is UiState.Ready) _state.value = UiState.Loading
        _state.value = try { repo.today(babyId).toUi() } catch (e: Exception) {
            if (e is kotlinx.coroutines.CancellationException) throw e
            e.toUiError()
        }
    }

    /** Optimistic toggle. The tick updates immediately, and the call is queued if offline. */
    fun toggle(card: ExerciseCard) = viewModelScope.launch {
        val current = (_state.value as? UiState.Ready)?.data ?: return@launch
        val newDone = !card.completed
        _state.value = UiState.Ready(current.copy(exercises = current.exercises.map { if (it.id == card.id) it.copy(completed = newDone) else it }),
            offline = (_state.value as UiState.Ready).offline)
        try {
            val sent = repo.setExerciseDone(babyId, card.id, current.weekNumber, newDone)
            if (!sent) _messages.send("Saved. It will sync when you're back online.")
            else if (newDone) _messages.send("Lovely. ${card.title} done.")
        } catch (e: Exception) {
            if (e is kotlinx.coroutines.CancellationException) throw e
            _state.value = UiState.Ready(current) // roll back
            _messages.send(e.userMessage())
        }
    }
}

@Composable
fun TodayScreen(
    vm: TodayViewModel,
    snackbar: SnackbarHostState,
    onOpenExercise: (ExerciseCard, Int) -> Unit,
    onUnlock: (babyName: String, week: Int) -> Unit,
    onSignIn: () -> Unit,
) {
    val state by vm.state.collectAsState()
    LaunchedEffect(Unit) { vm.messages.collect { snackbar.showSnackbar(it) } }

    when (val s = state) {
        UiState.Loading -> LoadingView("Preparing today's activities…")
        is UiState.Error -> ErrorView(s.message, onRetry = { vm.refresh() }, onSignIn = if (s.needsSignIn) onSignIn else null)
        is UiState.Ready -> TodayContent(s, onOpen = { onOpenExercise(it, s.data.weekNumber) }, onToggle = vm::toggle,
            onUnlock = { onUnlock(s.data.babyName, s.data.weekNumber) })
    }
}

@Composable
private fun TodayContent(
    s: UiState.Ready<TodayResponse>,
    onOpen: (ExerciseCard) -> Unit,
    onToggle: (ExerciseCard) -> Unit,
    onUnlock: () -> Unit,
) {
    val t = s.data
    LazyColumn(contentPadding = PaddingValues(20.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        item { OfflineBanner(s.offline) }
        item {
            Text("Week ${t.weekNumber} · Day ${t.age.dayInWeek + 1}", style = MaterialTheme.typography.labelLarge,
                color = MaterialTheme.colorScheme.primary)
            Text(t.weekTitle ?: "Today with ${t.babyName}", style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.SemiBold)
            Text("${t.babyName} is ${t.age.chronological.label} old", color = MaterialTheme.colorScheme.onSurfaceVariant)
            t.age.adjustedNote?.let {
                Spacer(Modifier.height(4.dp))
                Text(it, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
        }
        t.leapOrStageNote?.let { note ->
            item { com.babyshark.app.ui.animation.Appear {
                Card(colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.secondaryContainer)) {
                    Column(Modifier.padding(16.dp)) {
                        Text("This stage", style = MaterialTheme.typography.labelLarge)
                        Text(note)
                    }
                }
            } }
        }
        if (t.age.curriculumComplete) {
            item { EmptyView("What a first year!", "${t.babyName} has completed the 0–12 month path. You can still revisit any week in Progress.") }
        }
        item { SectionTitle("Today's activities · ${t.budgetLabel}") }
        if (!t.weekPublished || t.exercises.isEmpty()) {
            item { EmptyView("Activities are on their way", "This week's plan is still being prepared by our specialists. Simple cuddles, talking and face time are always perfect.") }
        } else {
            items(t.exercises, key = { it.id }) { card ->
                ExerciseCardView(card, onOpen = { if (card.locked) onUnlock() else onOpen(card) }, onToggleDone = { onToggle(card) })
            }
            if (!t.hasPremium && t.exercises.any { it.locked }) {
                item { OutlinedButton(onClick = onUnlock, modifier = Modifier.fillMaxWidth()) { Text("Unlock the full plan") } }
            }
        }
        item { DisclaimerCard(t.medicalDisclaimer) }
    }
}
