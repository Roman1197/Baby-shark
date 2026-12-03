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
import com.babyshark.app.ads.AdResult
import com.babyshark.app.ads.RewardedAds
import com.babyshark.app.data.repository.AppRepository
import com.babyshark.app.i18n.I18n
import com.babyshark.app.i18n.LocalStrings
import com.babyshark.app.ui.common.*
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.receiveAsFlow
import kotlinx.coroutines.launch

/** One visit to a week's screen. A week opened by an ad stays open for this visit only; the next visit needs a new ad. */
class WeekDetailViewModel(
    private val repo: AppRepository,
    private val babyId: Long,
    private val week: Int,
    private val ads: RewardedAds,
) : ViewModel() {
    private val _state = MutableStateFlow<UiState<WeekDetailResponse>>(UiState.Loading)
    val state = _state.asStateFlow()
    private val _messages = Channel<String>(Channel.BUFFERED)
    val messages = _messages.receiveAsFlow()
    private val _adBusy = MutableStateFlow(false)
    val adBusy = _adBusy.asStateFlow()
    private var openedByAd = false

    init { refresh() }

    fun refresh() = viewModelScope.launch {
        if (_state.value !is UiState.Ready) _state.value = UiState.Loading
        _state.value = try {
            if (openedByAd) UiState.Ready(repo.weekOpenedByAd(babyId, week)) else repo.week(babyId, week).toUi()
        } catch (e: Exception) {
            if (e is kotlinx.coroutines.CancellationException) throw e
            e.toUiError()
        }
    }

    /** Rewarded ads in a row open the week for this visit: one in weeks 11–25, two in weeks 26–52.
     *  Closing an ad early stops; the parent starts again from the first. */
    fun openWithAd(count: Int = 1) = viewModelScope.launch {
        if (_adBusy.value) return@launch
        _adBusy.value = true
        try {
            var watched = 0
            while (watched < count.coerceAtLeast(1)) {
                when (ads.show()) {
                    AdResult.Rewarded -> watched++
                    AdResult.Dismissed -> return@launch
                    AdResult.Unavailable -> { _messages.send(I18n.strings.adUnavailable); return@launch }
                }
            }
            _state.value = UiState.Ready(repo.weekOpenedByAd(babyId, week))
            openedByAd = true
        } catch (e: Exception) {
            if (e is kotlinx.coroutines.CancellationException) throw e
            _messages.send(e.userMessage())
        } finally {
            _adBusy.value = false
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
    openWithAdNow: Boolean = false,
) {
    val state by vm.state.collectAsState()
    val adBusy by vm.adBusy.collectAsState()
    // Opened from Today's "watch an ad to open this week": show the ad as soon as the locked week is loaded.
    var autoAdDone by remember { mutableStateOf(!openWithAdNow) }
    LaunchedEffect(state) {
        val s = state
        if (!autoAdDone && s is UiState.Ready) {
            autoAdDone = true
            if (s.data.locked && s.data.unlock == Unlock.AD) vm.openWithAd(s.data.unlockAds)
        }
    }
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
                    // The week isn't open to this parent: no steps or activities to show.
                    item { LockedWeekCard(w.unlock, onUnlock, onWatchAd = { vm.openWithAd(w.unlockAds) }, busy = adBusy, ads = w.unlockAds) }
                    item { DisclaimerCard(w.medicalDisclaimer) }
                    return@LazyColumn
                }

                item { SectionTitle(t.f(t.stepByStep, "d" to w.stepsDone, "t" to w.stepsTotal)) }
                if (w.steps.isEmpty()) item { EmptyView(t.noStepsTitle, t.noStepsBody) }
                items(w.steps, key = { "s${it.id}" }) { step ->
                    val ex = step.exerciseId?.let(byId::get)
                    // Paid-only activities send the parent to the plans; ad ones can be ticked and opened with an ad.
                    val locked = ex?.locked == true && ex.unlock != Unlock.AD
                    Card {
                        Row(Modifier.padding(12.dp), verticalAlignment = Alignment.CenterVertically) {
                            Checkbox(checked = step.done, onCheckedChange = { if (locked) onUnlock() else vm.toggleStep(step) })
                            Column(Modifier.weight(1f)) {
                                Text("${step.stepOrder}. ${step.title}", fontWeight = FontWeight.Medium)
                                if (step.description.isNotBlank()) Text(step.description, style = MaterialTheme.typography.bodySmall)
                            }
                            if (ex != null) TextButton(onClick = { if (locked) onUnlock() else onOpenExercise(ex, w.weekNumber) }) {
                                Text(if (locked) t.unlock else t.open)
                            }
                        }
                    }
                }

                item { SectionTitle(t.f(t.exercisesDone, "d" to w.exercisesDone, "t" to w.exercisesTotal)) }
                items(w.exercises, key = { "e${it.id}" }) { card ->
                    ExerciseCardView(card, onOpen = {
                        if (card.locked && card.unlock != Unlock.AD) onUnlock() else onOpenExercise(card, w.weekNumber)
                    },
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
