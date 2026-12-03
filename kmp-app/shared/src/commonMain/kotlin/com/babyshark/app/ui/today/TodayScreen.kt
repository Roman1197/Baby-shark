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
import androidx.lifecycle.compose.LifecycleResumeEffect
import androidx.lifecycle.viewModelScope
import com.babyshark.app.data.dto.ExerciseCard
import com.babyshark.app.data.dto.TodayResponse
import com.babyshark.app.data.dto.Unlock
import com.babyshark.app.data.dto.CareKind
import com.babyshark.app.ui.calendar.careKindLabel
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.BabyChangingStation
import androidx.compose.material.icons.filled.Bedtime
import androidx.compose.material.icons.filled.Restaurant
import com.babyshark.app.data.repository.AppRepository
import com.babyshark.app.i18n.I18n
import com.babyshark.app.i18n.LocalStrings
import com.babyshark.app.ui.common.*
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.receiveAsFlow
import kotlinx.coroutines.launch
import kotlinx.datetime.Clock
import kotlinx.datetime.TimeZone
import kotlinx.datetime.todayIn

class TodayViewModel(private val repo: AppRepository, private val babyId: Long) : ViewModel() {
    private val _state = MutableStateFlow<UiState<TodayResponse>>(UiState.Loading)
    val state = _state.asStateFlow()
    private val _messages = Channel<String>(Channel.BUFFERED)
    val messages = _messages.receiveAsFlow()

    private var loadedDay = localToday()
    private var loadedAtMs = 0L

    init { refresh() }

    /**
     * Loads Today. [quiet] is a background refresh (app resumed, local midnight): it never shows the spinner
     * and never replaces a plan on screen with an error. The repository's cache rules decide whether the
     * network is used at all.
     */
    fun refresh(quiet: Boolean = false) = viewModelScope.launch {
        val shown = _state.value is UiState.Ready
        if (!shown) _state.value = UiState.Loading
        try {
            _state.value = repo.today(babyId).toUi()
            loadedDay = localToday()
            loadedAtMs = Clock.System.now().toEpochMilliseconds()
        } catch (e: Exception) {
            if (e is kotlinx.coroutines.CancellationException) throw e
            if (!(quiet && shown)) _state.value = e.toBabyUiError()
        }
    }

    /** The app came back to the foreground. */
    fun onResumed() {
        if (Clock.System.now().toEpochMilliseconds() - loadedAtMs > 5_000) refresh(quiet = true)
    }

    /** Called about once a minute while Today is on screen: a new local day means a new plan. */
    fun onMinute() {
        if (localToday() != loadedDay) refresh(quiet = true)
    }

    private fun localToday() = Clock.System.todayIn(TimeZone.currentSystemDefault())

    /** Optimistic toggle. The tick updates immediately, and the call is queued if offline. */
    fun toggle(card: ExerciseCard) = viewModelScope.launch {
        val ready = _state.value as? UiState.Ready ?: return@launch
        val current = ready.data
        val newDone = !card.completed
        _state.value = ready.copy(data = current.copy(exercises = current.exercises.map { if (it.id == card.id) it.copy(completed = newDone) else it }))
        try {
            val sent = repo.setExerciseDone(babyId, card.id, current.weekNumber, newDone)
            if (!sent) _messages.send(I18n.strings.savedWillSync)
            else if (newDone) _messages.send(I18n.strings.f(I18n.strings.lovelyDone, "title" to card.title))
        } catch (e: Exception) {
            if (e is kotlinx.coroutines.CancellationException) throw e
            _state.value = ready // roll back, keeping the offline banner as it was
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
    onOpenWeekWithAd: (week: Int) -> Unit = {},
    onQuickLog: (CareKind) -> Unit = {},
) {
    val state by vm.state.collectAsState()
    LaunchedEffect(Unit) { vm.messages.collect { snackbar.showSnackbar(it) } }
    // Fresh plan after the app was in the background, and after local midnight while it stays open.
    val scope = rememberCoroutineScope()
    LifecycleResumeEffect(vm) {
        vm.onResumed()
        val minuteTicker = scope.launch {
            while (true) {
                delay(60_000)
                vm.onMinute()
            }
        }
        onPauseOrDispose { minuteTicker.cancel() }
    }

    when (val s = state) {
        UiState.Loading -> LoadingView(LocalStrings.current.preparingToday)
        is UiState.Error -> ErrorView(s.message, onRetry = { vm.refresh() }, onSignIn = if (s.needsSignIn) onSignIn else null)
        is UiState.Ready -> TodayContent(s, onOpen = { onOpenExercise(it, s.data.weekNumber) }, onToggle = vm::toggle,
            onUnlock = { onUnlock(s.data.babyName, s.data.weekNumber) }, onWatchAd = { onOpenWeekWithAd(s.data.weekNumber) },
            onQuickLog = onQuickLog)
    }
}

@Composable
private fun TodayContent(
    s: UiState.Ready<TodayResponse>,
    onOpen: (ExerciseCard) -> Unit,
    onToggle: (ExerciseCard) -> Unit,
    onUnlock: () -> Unit,
    onWatchAd: () -> Unit,
    onQuickLog: (CareKind) -> Unit,
) {
    val t = s.data
    val str = LocalStrings.current
    LazyColumn(contentPadding = PaddingValues(20.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        item { OfflineBanner(s.offline) }
        item {
            Text(str.f(str.weekDayHeader, "w" to t.weekNumber, "d" to t.age.dayInWeek + 1), style = MaterialTheme.typography.labelLarge,
                color = MaterialTheme.colorScheme.primary)
            Text(t.weekTitle ?: str.f(str.todayWith, "name" to t.babyName), style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.SemiBold)
            Text(str.f(str.babyIsOld, "name" to t.babyName, "age" to t.age.chronological.label), color = MaterialTheme.colorScheme.onSurfaceVariant)
            t.age.adjustedNote?.let {
                Spacer(Modifier.height(4.dp))
                Text(it, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
        }
        item {
            // Quick log: one tap opens the entry form at the current time (the Calendar tab shows them all).
            Text(str.cal.quickLog, style = MaterialTheme.typography.labelLarge)
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                listOf(
                    CareKind.FEEDING to Icons.Filled.Restaurant,
                    CareKind.DIAPER to Icons.Filled.BabyChangingStation,
                    CareKind.SLEEP to Icons.Filled.Bedtime,
                ).forEach { (kind, icon) ->
                    AssistChip(onClick = { onQuickLog(kind) }, label = { Text(str.careKindLabel(kind)) },
                        leadingIcon = { Icon(icon, null, Modifier.size(18.dp)) })
                }
            }
        }
        t.leapOrStageNote?.let { note ->
            item { com.babyshark.app.ui.animation.Appear {
                Card(colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.secondaryContainer)) {
                    Column(Modifier.padding(16.dp)) {
                        Text(str.thisStage, style = MaterialTheme.typography.labelLarge)
                        Text(note)
                    }
                }
            } }
        }
        if (t.age.curriculumComplete) {
            item { EmptyView(str.firstYearTitle, str.f(str.firstYearBody, "name" to t.babyName)) }
        }
        item { SectionTitle(str.f(str.todaysActivities, "budget" to t.budgetLabel)) }
        if (t.weekLocked) {
            item { LockedWeekCard(t.weekUnlock, onUnlock, onWatchAd, ads = t.weekUnlockAds) }
        } else if (!t.weekPublished || t.exercises.isEmpty()) {
            item { EmptyView(str.comingTitle, str.comingBody) }
        } else {
            items(t.exercises, key = { it.id }) { card ->
                ExerciseCardView(card, onOpen = { if (card.locked && card.unlock != Unlock.AD) onUnlock() else onOpen(card) },
                    onToggleDone = { onToggle(card) })
            }
            if (!t.hasPremium && t.exercises.any { it.locked }) {
                item { OutlinedButton(onClick = onUnlock, modifier = Modifier.fillMaxWidth()) { Text(str.unlockFullPlan) } }
            }
        }
        item { DisclaimerCard(t.medicalDisclaimer) }
    }
}
