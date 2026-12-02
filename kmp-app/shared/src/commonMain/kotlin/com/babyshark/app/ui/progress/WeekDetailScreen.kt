package com.babyshark.app.ui.progress

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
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
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.receiveAsFlow
import kotlinx.coroutines.launch

class WeekDetailViewModel(private val repo: AppRepository, private val babyId: Long, private val week: Int) : ViewModel() {
    private val _state = MutableStateFlow<UiState<WeekDetailResponse>>(UiState.Loading)
    val state = _state.asStateFlow()
    private val _messages = Channel<String>(Channel.BUFFERED)
    val messages = _messages.receiveAsFlow()

    init { refresh() }

    fun refresh() = viewModelScope.launch {
        if (_state.value !is UiState.Ready) _state.value = UiState.Loading
        _state.value = try { repo.week(babyId, week).toUi() } catch (e: Exception) {
            if (e is kotlinx.coroutines.CancellationException) throw e
            e.toUiError()
        }
    }

    /** Activity steps linked to an exercise toggle that exercise; other steps toggle the step itself. */
    fun toggleStep(step: StepProgress) = viewModelScope.launch {
        val ready = _state.value as? UiState.Ready ?: return@launch
        val target = !step.done
        val linked = step.exerciseId?.takeIf { step.stepType == StepType.ACTIVITY }
        val d = ready.data
        val steps = d.steps.map { if (it.id == step.id || (linked != null && it.exerciseId == linked)) it.copy(done = target) else it }
        val exercises = d.exercises.map { if (linked != null && it.id == linked) it.copy(completed = target) else it }
        _state.value = ready.copy(data = d.copy(steps = steps, exercises = exercises,
            stepsDone = steps.count { it.done }, exercisesDone = exercises.count { it.completed }))
        try {
            val sent = if (linked != null) repo.setExerciseDone(babyId, linked, week, target) else repo.setStepDone(babyId, step.id, target)
            if (!sent) _messages.send(I18n.strings.savedWillSync)
        } catch (e: Exception) {
            if (e is kotlinx.coroutines.CancellationException) throw e
            _state.value = ready
            _messages.send(e.userMessage())
        }
    }
}

@Composable
fun WeekDetailScreen(
    vm: WeekDetailViewModel,
    snackbar: SnackbarHostState,
    onOpenExercise: (ExerciseCard, Int) -> Unit,
    onUnlock: () -> Unit,
) {
    val state by vm.state.collectAsState()
    LaunchedEffect(Unit) { vm.messages.collect { snackbar.showSnackbar(it) } }
    val t = LocalStrings.current
    when (val s = state) {
        UiState.Loading -> LoadingView()
        is UiState.Error -> ErrorView(s.message, onRetry = { vm.refresh() })
        is UiState.Ready -> {
            val w = s.data
            val byId = w.exercises.associateBy { it.id }
            LazyColumn(contentPadding = PaddingValues(20.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                item { OfflineBanner(s.offline) }
                item {
                    Text(t.weekTitle(w.weekNumber), style = MaterialTheme.typography.labelLarge, color = MaterialTheme.colorScheme.primary)
                    Text(w.title, style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.SemiBold)
                    if (w.summary.isNotBlank()) Text(w.summary)
                }
                if (w.parentGuidance.isNotBlank()) item { com.babyshark.app.ui.animation.Appear {
                    Card(colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.primaryContainer)) {
                        Column(Modifier.padding(16.dp)) { Text(t.forYou, style = MaterialTheme.typography.labelLarge); Text(w.parentGuidance) }
                    }
                } }
                if (w.leapOrStageNote.isNotBlank()) item {
                    Text(w.leapOrStageNote, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
                if (w.locked) {
                    // The whole week is part of the full plan: no steps or activities to show.
                    item { LockedWeekCard(onUnlock) }
                    item { DisclaimerCard(w.medicalDisclaimer) }
                    return@LazyColumn
                }

                item { SectionTitle(t.f(t.stepByStep, "d" to w.stepsDone, "t" to w.stepsTotal)) }
                if (w.steps.isEmpty()) item { EmptyView(t.noStepsTitle, t.noStepsBody) }
                items(w.steps, key = { "s${it.id}" }) { step ->
                    val ex = step.exerciseId?.let(byId::get)
                    val locked = ex?.locked == true
                    Card {
                        Row(Modifier.padding(12.dp), verticalAlignment = Alignment.CenterVertically) {
                            Checkbox(checked = step.done, onCheckedChange = { if (locked) onUnlock() else vm.toggleStep(step) })
                            Column(Modifier.weight(1f)) {
                                Text("${step.stepOrder}. ${step.title}", fontWeight = FontWeight.Medium)
                                if (step.description.isNotBlank()) Text(step.description, style = MaterialTheme.typography.bodySmall)
                            }
                            if (ex != null) TextButton(onClick = { if (ex.locked) onUnlock() else onOpenExercise(ex, w.weekNumber) }) {
                                Text(if (ex.locked) t.unlock else t.open)
                            }
                        }
                    }
                }

                item { SectionTitle(t.f(t.exercisesDone, "d" to w.exercisesDone, "t" to w.exercisesTotal)) }
                items(w.exercises, key = { "e${it.id}" }) { card ->
                    ExerciseCardView(card, onOpen = { if (card.locked) onUnlock() else onOpenExercise(card, w.weekNumber) },
                        onToggleDone = {
                            w.steps.firstOrNull { it.exerciseId == card.id }?.let(vm::toggleStep)
                                ?: onOpenExercise(card, w.weekNumber)
                        })
                }

                if (w.milestones.isNotEmpty()) {
                    item { SectionTitle(t.milestonesAround) }
                    items(w.milestones, key = { "m${it.id}" }) { m ->
                        Text("• ${m.title}: ${t.milestoneStatus(m.status)}", style = MaterialTheme.typography.bodyMedium)
                    }
                }
                item { DisclaimerCard(w.medicalDisclaimer) }
            }
        }
    }
}
