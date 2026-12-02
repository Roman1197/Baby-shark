package com.babyshark.android.auth

import android.app.Application
import androidx.biometric.BiometricManager
import androidx.biometric.BiometricManager.Authenticators.BIOMETRIC_WEAK
import androidx.biometric.BiometricPrompt
import androidx.core.content.ContextCompat
import androidx.credentials.CredentialManager
import androidx.credentials.CustomCredential
import androidx.credentials.GetCredentialRequest
import androidx.credentials.exceptions.GetCredentialCancellationException
import androidx.credentials.exceptions.GetCredentialException
import androidx.fragment.app.FragmentActivity
import com.babyshark.android.billing.CurrentActivity
import com.babyshark.app.auth.BiometricResult
import com.babyshark.app.auth.Biometrics
import com.babyshark.app.auth.GoogleResult
import com.babyshark.app.auth.GoogleSignIn
import com.google.android.libraries.identity.googleid.GetSignInWithGoogleOption
import com.google.android.libraries.identity.googleid.GoogleIdTokenCredential
import com.google.android.libraries.identity.googleid.GoogleIdTokenParsingException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlinx.coroutines.withContext
import kotlin.coroutines.resume

/**
 * Sign in with Google through Android's Credential Manager. [webClientId] is the OAuth "Web application" client id
 * from Google Cloud (the server checks tokens are issued for it); empty = the button is hidden. See docs/GOOGLE_SIGN_IN.md.
 */
class CredentialManagerGoogleSignIn(private val webClientId: String) : GoogleSignIn {
    override val available: Boolean = webClientId.isNotBlank()

    override suspend fun idToken(): GoogleResult = withContext<GoogleResult>(Dispatchers.Main) {
        val activity = CurrentActivity.get() ?: return@withContext GoogleResult.Failed("no screen")
        val request = GetCredentialRequest.Builder()
            .addCredentialOption(GetSignInWithGoogleOption.Builder(webClientId).build())
            .build()
        try {
            val credential = CredentialManager.create(activity).getCredential(activity, request).credential
            if (credential is CustomCredential && credential.type == GoogleIdTokenCredential.TYPE_GOOGLE_ID_TOKEN_CREDENTIAL) {
                GoogleResult.Token(GoogleIdTokenCredential.createFrom(credential.data).idToken)
            } else GoogleResult.Failed("unexpected credential ${credential.type}")
        } catch (e: GetCredentialCancellationException) {
            GoogleResult.Cancelled
        } catch (e: GetCredentialException) {
            GoogleResult.Failed("${e.type.substringAfterLast('.')}: ${e.message ?: ""}".trimEnd(' ', ':'))
        } catch (e: GoogleIdTokenParsingException) {
            GoogleResult.Failed(e.message)
        }
    }
}

/** Fingerprint or face (any biometric Android counts as at least "weak"), via BiometricPrompt. */
class AndroidBiometrics(private val app: Application) : Biometrics {
    override fun available(): Boolean =
        BiometricManager.from(app).canAuthenticate(BIOMETRIC_WEAK) == BiometricManager.BIOMETRIC_SUCCESS

    override suspend fun authenticate(title: String, subtitle: String, cancel: String): BiometricResult =
        withContext<BiometricResult>(Dispatchers.Main) {
            val activity = CurrentActivity.get() as? FragmentActivity ?: return@withContext BiometricResult.Unavailable
            suspendCancellableCoroutine<BiometricResult> { c ->
                val prompt = BiometricPrompt(activity, ContextCompat.getMainExecutor(activity),
                    object : BiometricPrompt.AuthenticationCallback() {
                        override fun onAuthenticationSucceeded(result: BiometricPrompt.AuthenticationResult) {
                            if (c.isActive) c.resume(BiometricResult.Success)
                        }

                        override fun onAuthenticationError(errorCode: Int, errString: CharSequence) {
                            val closed = errorCode == BiometricPrompt.ERROR_NEGATIVE_BUTTON ||
                                errorCode == BiometricPrompt.ERROR_USER_CANCELED || errorCode == BiometricPrompt.ERROR_CANCELED
                            if (c.isActive) c.resume(if (closed) BiometricResult.Cancelled else BiometricResult.Unavailable)
                        }
                        // onAuthenticationFailed: a finger or face that didn't match; the prompt stays open for another try.
                    })
                prompt.authenticate(
                    BiometricPrompt.PromptInfo.Builder()
                        .setTitle(title).setSubtitle(subtitle).setNegativeButtonText(cancel)
                        .setAllowedAuthenticators(BIOMETRIC_WEAK)
                        .build()
                )
                c.invokeOnCancellation { prompt.cancelAuthentication() }
            }
        }
}
