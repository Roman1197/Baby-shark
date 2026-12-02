package com.babyshark.app

import app.cash.sqldelight.db.SqlDriver
import com.babyshark.app.billing.BillingService
import com.babyshark.app.billing.FakeBillingService
import com.babyshark.app.cache.BabySharkDb
import com.babyshark.app.data.api.ApiService
import com.babyshark.app.data.api.BabySharkApi
import com.babyshark.app.data.local.TokenStore
import com.babyshark.app.data.local.createDataStore
import com.babyshark.app.data.mock.DataStoreMockStore
import com.babyshark.app.data.mock.MockApiService
import com.babyshark.app.data.mock.MockBillingService
import com.babyshark.app.data.repository.AppRepository
import io.ktor.client.HttpClient

/** Base URL value that switches the app to the on-device demo backend (no server needed). */
const val MOCK_API_BASE_URL = "mock"

/** What each platform must provide. See androidMain and iosMain. */
interface PlatformDeps {
    val apiBaseUrl: String
    fun sqlDriver(): SqlDriver
    fun dataStorePath(): String
    fun httpClient(): HttpClient
    fun billing(): BillingService = FakeBillingService()
    /** Rewarded ads that open free content. Android shows Google AdMob ads; elsewhere there are none. */
    fun ads(): com.babyshark.app.ads.RewardedAds = com.babyshark.app.ads.NoAds
    /** Sign in with Google (Android Credential Manager). None by default. */
    fun googleSignIn(): com.babyshark.app.auth.GoogleSignIn = com.babyshark.app.auth.NoGoogleSignIn
    /** Fingerprint or face unlock (Android BiometricPrompt). None by default. */
    fun biometrics(): com.babyshark.app.auth.Biometrics = com.babyshark.app.auth.NoBiometrics
}

/** Manual dependency graph. It's created once per process by the platform entrypoint. */
class AppGraph(deps: PlatformDeps) {
    val isDemo: Boolean = deps.apiBaseUrl.trim().equals(MOCK_API_BASE_URL, ignoreCase = true)

    val tokens = TokenStore(createDataStore(deps.dataStorePath()))
    private val db = BabySharkDb(deps.sqlDriver())

    private val mock: MockApiService? =
        if (isDemo) MockApiService(DataStoreMockStore(deps.dataStorePath().replace(".preferences_pb", ".mock.preferences_pb")))
        else null

    private val api: ApiService = mock ?: BabySharkApi(deps.apiBaseUrl, deps.httpClient(), tokens)
    val repository = AppRepository(api, db, tokens)
    val billing: BillingService = mock?.let { MockBillingService(it) } ?: deps.billing()
    val ads = deps.ads()
    val googleSignIn = deps.googleSignIn()
    val biometrics = deps.biometrics()
    val premium = com.babyshark.app.billing.PremiumSync(billing, repository::subscription, repository::syncSubscription)
}
