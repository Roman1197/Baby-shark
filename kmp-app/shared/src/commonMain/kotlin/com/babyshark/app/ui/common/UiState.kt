package com.babyshark.app.ui.common

import com.babyshark.app.data.api.ApiException
import com.babyshark.app.data.repository.Loaded
import com.babyshark.app.i18n.I18n

/** Every screen renders exactly one of these: loading, error, or ready (maybe offline). */
sealed interface UiState<out T> {
    data object Loading : UiState<Nothing>
    data class Error(val message: String, val needsSignIn: Boolean = false) : UiState<Nothing>
    data class Ready<T>(val data: T, val offline: Boolean = false, val savedAtMs: Long? = null) : UiState<T>
}

fun <T> Loaded<T>.toUi(): UiState<T> = UiState.Ready(data, fromCache, savedAtMs)

fun Throwable.toUiError(): UiState.Error = when (this) {
    is ApiException.Offline -> UiState.Error(I18n.strings.errOfflineNothingSaved)
    is ApiException.Unauthorized -> UiState.Error(I18n.strings.errSignInAgain, needsSignIn = true)
    is ApiException -> UiState.Error(message ?: I18n.strings.errGeneric)
    else -> UiState.Error(I18n.strings.errUnexpected)
}

/** For reads of the baby's own screens (Today, Progress): a 404 means the baby is gone, so offer to sign in again. */
fun Throwable.toBabyUiError(): UiState.Error =
    toUiError().let { if (this is ApiException.Http && code == 404) it.copy(needsSignIn = true) else it }

/** One-off messages (snackbar) shown after an action. */
fun Throwable.userMessage(): String = (this as? ApiException)?.message ?: I18n.strings.errGeneric
