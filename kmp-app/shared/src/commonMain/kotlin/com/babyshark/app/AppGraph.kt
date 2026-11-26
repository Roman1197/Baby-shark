package com.babyshark.app

import app.cash.sqldelight.db.SqlDriver
import com.babyshark.app.billing.BillingService
import com.babyshark.app.billing.FakeBillingService
import com.babyshark.app.cache.BabySharkDb
import com.babyshark.app.data.api.BabySharkApi
import com.babyshark.app.data.local.TokenStore
import com.babyshark.app.data.local.createDataStore
import com.babyshark.app.data.repository.AppRepository
import io.ktor.client.HttpClient

/** What each platform must provide. See androidMain and iosMain. */
interface PlatformDeps {
    val apiBaseUrl: String
    fun sqlDriver(): SqlDriver
    fun dataStorePath(): String
    fun httpClient(): HttpClient
    fun billing(): BillingService = FakeBillingService()
}

/** Manual dependency graph. It's created once per process by the platform entrypoint. */
class AppGraph(deps: PlatformDeps) {
    val tokens = TokenStore(createDataStore(deps.dataStorePath()))
    private val db = BabySharkDb(deps.sqlDriver())
    private val api = BabySharkApi(deps.apiBaseUrl, deps.httpClient(), tokens)
    val repository = AppRepository(api, db, tokens)
    val billing: BillingService = deps.billing()
}
