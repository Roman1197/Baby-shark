package com.babyshark.app.ui.common

import com.babyshark.app.data.api.ApiException
import com.babyshark.app.data.repository.Loaded

/** Every screen renders exactly one of these: loading, error, or ready (maybe offline). */
sealed interface UiState<out T> {
    data object Loading : UiState<Nothing>
    data class Error(val message: String, val needsSignIn: Boolean = false) : UiState<Nothing>
    data class Ready<T>(val data: T, val offline: Boolean = false, val savedAtMs: Long? = null) : UiState<T>
}

fun <T> Loaded<T>.toUi(): UiState<T> = UiState.Ready(data, fromCache, savedAtMs)

fun Throwable.toUiError(): UiState.Error = when (this) {
    is ApiException.Offline -> UiState.Error("You're offline and nothing has been saved yet. Connect and try again.")
    is ApiException.Unauthorized -> UiState.Error(message ?: "Please sign in again.", needsSignIn = true)
    is ApiException -> UiState.Error(message ?: "Something went wrong.")
    else -> UiState.Error("Something unexpected happened. Please try again.")
}

/** One-off messages (snackbar) shown after an action. */
fun Throwable.userMessage(): String = (this as? ApiException)?.message ?: "Something went wrong. Please try again."
