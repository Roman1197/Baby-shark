package com.babyshark.app.auth

/** What happened when the parent was asked to pick a Google account. */
sealed interface GoogleResult {
    /** A Google ID token for our Web client id; the server checks it (POST /auth/google). */
    data class Token(val idToken: String) : GoogleResult
    data object Cancelled : GoogleResult
    data class Failed(val reason: String?) : GoogleResult
}

/** Sign in with Google. [available] is false when the build has no Google client id or the platform has none. */
interface GoogleSignIn {
    val available: Boolean
    suspend fun idToken(): GoogleResult
}

object NoGoogleSignIn : GoogleSignIn {
    override val available = false
    override suspend fun idToken(): GoogleResult = GoogleResult.Failed(null)
}

sealed interface BiometricResult {
    data object Success : BiometricResult
    /** The parent closed the prompt. */
    data object Cancelled : BiometricResult
    /** No fingerprint or face set up, or too many tries. */
    data object Unavailable : BiometricResult
}

/** Fingerprint or face unlock for opening the app (a Profile setting). */
interface Biometrics {
    fun available(): Boolean
    suspend fun authenticate(title: String, subtitle: String, cancel: String): BiometricResult
}

object NoBiometrics : Biometrics {
    override fun available() = false
    override suspend fun authenticate(title: String, subtitle: String, cancel: String): BiometricResult =
        BiometricResult.Unavailable
}
