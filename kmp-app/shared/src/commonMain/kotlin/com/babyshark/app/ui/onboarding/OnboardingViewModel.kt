package com.babyshark.app.ui.onboarding

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.babyshark.app.data.dto.BabyCreate
import com.babyshark.app.data.repository.AppRepository
import com.babyshark.app.domain.AgeCalculator
import com.babyshark.app.ui.common.userMessage
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.receiveAsFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import kotlinx.datetime.Clock
import kotlinx.datetime.LocalDate
import kotlinx.datetime.TimeZone
import kotlinx.datetime.todayIn

enum class OnboardingStep { WELCOME, BABY, GOAL, CHALLENGE, TIME, TRUST, ACCOUNT, ASSEMBLY }

data class Option(val key: String, val label: String)

val GOALS = listOf(
    Option("daily_play", "Daily play & exercises"),
    Option("fussiness_leaps", "Understanding fussiness & developmental leaps"),
    Option("milestones", "Tracking milestones calmly"),
    Option("rhythm_sleep", "Daily rhythm & sleep"),
)
val CHALLENGES = listOf(
    Option("no_game_ideas", "I don't know what games to play"),
    Option("fussy_quickly", "My baby gets fussy or tired quickly"),
    Option("conflicting_advice", "Conflicting advice online"),
    Option("limited_time", "Limited time"),
)
val TIME_BUDGETS = listOf(5 to "3–5 min", 10 to "5–10 min", 15 to "10–15 min")
val ASSEMBLY_STEPS = listOf(
    "Matching activities to your baby's week",
    "Balancing movement, senses, sounds and connection",
    "Fitting it into your daily time",
    "Preparing your first-year path",
)

data class OnboardingState(
    val step: OnboardingStep = OnboardingStep.WELCOME,
    val babyName: String = "",
    val birthDate: LocalDate? = null,
    val isPremature: Boolean = false,
    val dueDate: LocalDate? = null,
    val goal: String? = null,
    val challenge: String? = null,
    val minutes: Int = 10,
    val email: String = "",
    val password: String = "",
    val hasAccount: Boolean = false,
    val assemblyProgress: Int = 0, // completed ASSEMBLY_STEPS
    val busy: Boolean = false,
    val error: String? = null,
) {
    val today: LocalDate get() = Clock.System.todayIn(TimeZone.currentSystemDefault())

    /** Live age preview. The same rules as the backend, recomputed on every edit. */
    val agePreview: AgeCalculator.Result?
        get() = birthDate?.let { AgeCalculator.compute(it, today, isPremature, dueDate) }

    val canContinue: Boolean
        get() = when (step) {
            OnboardingStep.BABY -> babyName.isNotBlank() && agePreview is AgeCalculator.Result.Ok
            OnboardingStep.GOAL -> goal != null
            OnboardingStep.CHALLENGE -> challenge != null
            OnboardingStep.ACCOUNT -> email.contains('@') && password.length >= 8
            else -> true
        }
}

sealed interface OnboardingEffect {
    data class Finished(val babyName: String, val week: Int) : OnboardingEffect
}

class OnboardingViewModel(private val repo: AppRepository) : ViewModel() {
    private val _state = MutableStateFlow(OnboardingState())
    val state: StateFlow<OnboardingState> = _state.asStateFlow()
    private val _effects = Channel<OnboardingEffect>(Channel.BUFFERED)
    val effects = _effects.receiveAsFlow()

    fun edit(transform: OnboardingState.() -> OnboardingState) = _state.update { it.transform().copy(error = null) }

    fun next() {
        val s = _state.value
        if (!s.canContinue) return
        val nextStep = OnboardingStep.entries[s.step.ordinal + 1]
        _state.update { it.copy(step = nextStep) }
        if (nextStep == OnboardingStep.ASSEMBLY) assemble()
    }

    fun back() {
        val s = _state.value
        if (s.step.ordinal == 0 || s.busy) return
        _state.update { it.copy(step = OnboardingStep.entries[s.step.ordinal - 1], error = null) }
    }

    fun retryAssembly() = assemble()

    private fun assemble() = viewModelScope.launch {
        val s = _state.value
        _state.update { it.copy(busy = true, error = null, assemblyProgress = 0) }
        try {
            if (s.hasAccount) repo.login(s.email.trim(), s.password) else repo.register(s.email.trim(), s.password)
            _state.update { it.copy(assemblyProgress = 1) }
            // Returning parent who already has a baby on the account: reuse it, don't duplicate.
            val existing = if (s.hasAccount) repo.babies().data.firstOrNull() else null
            if (existing != null) repo.tokens.saveBabyId(existing.id)
            val baby = existing ?: repo.createBaby(
                BabyCreate(
                    name = s.babyName.trim(),
                    birthDate = s.birthDate.toString(),
                    isPremature = s.isPremature,
                    expectedDueDate = if (s.isPremature) s.dueDate?.toString() else null,
                    preferredMinutes = s.minutes,
                    primaryGoal = s.goal,
                    currentChallenge = s.challenge,
                )
            )
            // Brief, calm progress steps (the real work is already done).
            for (i in 2..ASSEMBLY_STEPS.size) {
                delay(450)
                _state.update { it.copy(assemblyProgress = i) }
            }
            delay(300)
            _effects.send(OnboardingEffect.Finished(baby.name, baby.age.activeWeek))
        } catch (e: Exception) {
            if (e is kotlinx.coroutines.CancellationException) throw e
            _state.update { it.copy(error = e.userMessage()) }
        } finally {
            _state.update { it.copy(busy = false) }
        }
    }
}
