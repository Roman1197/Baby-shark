package com.babyshark.app.ui.onboarding

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.babyshark.app.data.dto.BabyCreate
import com.babyshark.app.auth.GoogleResult
import com.babyshark.app.auth.GoogleSignIn
import com.babyshark.app.auth.NoGoogleSignIn
import com.babyshark.app.data.repository.AppRepository
import com.babyshark.app.domain.AgeCalculator
import com.babyshark.app.domain.PasswordPolicy
import com.babyshark.app.i18n.I18n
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

/** Password recovery inside the account step: first the e-mail, then the code and the new password. */
enum class RecoveryStage { EMAIL, CODE }

// Keys are sent to the API; display text comes from Strings (goal(), challenge(), budget()).
val GOAL_KEYS = listOf("daily_play", "fussiness_leaps", "milestones", "rhythm_sleep")
val CHALLENGE_KEYS = listOf("no_game_ideas", "fussy_quickly", "conflicting_advice", "limited_time")
val TIME_BUDGETS = listOf(5, 10, 15)
const val ASSEMBLY_STEP_COUNT = 4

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
    /** Chose "I already have an account" on the first page: straight to sign-in, no baby questions. */
    val returning: Boolean = false,
    val recovery: RecoveryStage? = null,
    val code: String = "",
    val newPassword: String = "",
    val notice: String? = null, // e.g. "password changed" after a recovery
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
            // Sign-in only needs a password; sign-up must pass the same strength rules as the server.
            OnboardingStep.ACCOUNT -> email.contains('@') &&
                (hasAccount && password.isNotEmpty() || PasswordPolicy.acceptable(password, email))
            else -> true
        }
}

sealed interface OnboardingEffect {
    data class Finished(val babyName: String, val week: Int) : OnboardingEffect
}

class OnboardingViewModel(
    private val repo: AppRepository,
    private val google: GoogleSignIn = NoGoogleSignIn,
) : ViewModel() {
    /** Show "Continue with Google" (the build has a Google client id). */
    val googleAvailable: Boolean get() = google.available
    private var googleToken: String? = null
    private var signedIn = false // signed in during this onboarding, still adding the first baby

    private val _state = MutableStateFlow(OnboardingState())
    val state: StateFlow<OnboardingState> = _state.asStateFlow()
    private val _effects = Channel<OnboardingEffect>(Channel.BUFFERED)
    val effects = _effects.receiveAsFlow()

    fun edit(transform: OnboardingState.() -> OnboardingState) = _state.update { it.transform().copy(error = null) }

    /** First page: a parent with an account signs in first; the baby questions come only if the account has none. */
    fun startReturning() = _state.update {
        it.copy(step = OnboardingStep.ACCOUNT, hasAccount = true, returning = true, error = null, notice = null)
    }

    /** On the account step: switch between signing in and creating an account. */
    fun toggleHasAccount() = _state.update {
        // Coming from the first page there are no baby answers yet, so a new account starts with them.
        if (it.returning && it.hasAccount) it.copy(step = OnboardingStep.BABY, hasAccount = false, returning = false, error = null)
        else it.copy(hasAccount = !it.hasAccount, error = null)
    }

    fun next() {
        val s = _state.value
        if (!s.canContinue) return
        var nextStep = OnboardingStep.entries[s.step.ordinal + 1]
        if (nextStep == OnboardingStep.ACCOUNT && signedIn) nextStep = OnboardingStep.ASSEMBLY // already signed in
        _state.update { it.copy(step = nextStep) }
        if (nextStep == OnboardingStep.ASSEMBLY) {
            if (!signedIn) googleToken = null // the e-mail and password form, not an earlier Google try
            assemble()
        }
    }

    fun back() {
        val s = _state.value
        if (s.step.ordinal == 0 || s.busy) return
        if (s.returning && s.step == OnboardingStep.ACCOUNT) {
            _state.update { it.copy(step = OnboardingStep.WELCOME, returning = false, hasAccount = false, error = null) }
            return
        }
        _state.update { it.copy(step = OnboardingStep.entries[s.step.ordinal - 1], error = null) }
    }

    fun retryAssembly() = assemble()

    /** The account step with Google instead of an e-mail and password. */
    fun continueWithGoogle() = viewModelScope.launch {
        if (_state.value.busy) return@launch
        _state.update { it.copy(busy = true, error = null) }
        when (val r = google.idToken()) {
            is GoogleResult.Token -> {
                googleToken = r.idToken
                _state.update { it.copy(busy = false, step = OnboardingStep.ASSEMBLY) }
                assemble()
            }
            GoogleResult.Cancelled -> _state.update { it.copy(busy = false) }
            // Google's own reason helps while the Google Cloud setup is being checked (e.g. a SHA-1 mismatch).
            is GoogleResult.Failed -> _state.update {
                it.copy(busy = false, error = I18n.strings.googleFailed + (r.reason?.takeIf { s -> s.isNotBlank() }?.let { s -> "\n($s)" } ?: ""))
            }
        }
    }

    fun startRecovery() = _state.update { it.copy(recovery = RecoveryStage.EMAIL, error = null, notice = null) }

    fun cancelRecovery() = _state.update {
        it.copy(recovery = null, code = "", newPassword = "", error = null)
    }

    fun requestCode() = viewModelScope.launch {
        _state.update { it.copy(busy = true, error = null) }
        try {
            repo.forgotPassword(_state.value.email.trim())
            _state.update { it.copy(recovery = RecoveryStage.CODE) }
        } catch (e: Exception) {
            if (e is kotlinx.coroutines.CancellationException) throw e
            _state.update { it.copy(error = e.userMessage()) }
        } finally {
            _state.update { it.copy(busy = false) }
        }
    }

    fun resetPassword() = viewModelScope.launch {
        val s = _state.value
        _state.update { it.copy(busy = true, error = null) }
        try {
            repo.resetPassword(s.email.trim(), s.code, s.newPassword)
            // The new password is set; the parent signs in with it on the normal account form.
            _state.update {
                it.copy(recovery = null, code = "", newPassword = "", password = "", hasAccount = true,
                    notice = I18n.strings.passwordChanged)
            }
        } catch (e: Exception) {
            if (e is kotlinx.coroutines.CancellationException) throw e
            _state.update { it.copy(error = e.userMessage()) }
        } finally {
            _state.update { it.copy(busy = false) }
        }
    }

    private fun assemble() = viewModelScope.launch {
        val s = _state.value
        _state.update { it.copy(busy = true, error = null, assemblyProgress = 0) }
        try {
            val viaGoogle = googleToken
            if (!signedIn) {
                when {
                    viaGoogle != null -> repo.googleSignIn(viaGoogle)
                    s.hasAccount -> repo.login(s.email.trim(), s.password)
                    else -> repo.register(s.email.trim(), s.password)
                }
                signedIn = true
            }
            _state.update { it.copy(assemblyProgress = 1) }
            // Returning parent who already has a baby on the account: reuse it, don't duplicate.
            // A Google sign-in may be a returning parent too.
            val existing = if (s.hasAccount || viaGoogle != null) repo.babies().data.firstOrNull() else null
            if (existing == null && s.returning) {
                // Signed in from the first page, but the account has no baby yet: ask about the baby now.
                _state.update {
                    it.copy(step = OnboardingStep.BABY, returning = false, busy = false, notice = I18n.strings.addBabyNotice)
                }
                return@launch
            }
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
            for (i in 2..ASSEMBLY_STEP_COUNT) {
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
