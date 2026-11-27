package com.babyshark.app.billing

import kotlinx.coroutines.delay

/**
 * Billing port. The UI depends only on this interface.
 *
 * Production: implement it with RevenueCat (purchases-kmp). Call `Purchases.configure(apiKey, appUserID = <users.id>)`
 * after login, so the backend webhook (/webhooks/revenuecat) can match events to the user.
 * The backend's `GET /me/subscription` is the source of truth for gating content.
 */
interface BillingService {
    suspend fun plans(): List<Plan>
    suspend fun purchase(planId: String): PurchaseResult
    suspend fun restore(): PurchaseResult

    /** Link store purchases to our account (RevenueCat logIn), or null on sign-out (logOut). */
    suspend fun identify(appUserId: String?) {}
}

data class Plan(
    val id: String,
    val title: String,
    val priceLabel: String,
    val perMonthLabel: String?,
    val trialDays: Int,
    val isAnnual: Boolean,
)

sealed class PurchaseResult {
    data object Success : PurchaseResult()
    data object Cancelled : PurchaseResult()
    data class Failed(val message: String) : PurchaseResult()
}

/**
 * Keeps the store and our server in step around purchases.
 * - [prepare]: link the store customer to the signed-in account before buying or restoring.
 * - [confirm]: after the store says yes, ask the server to confirm with RevenueCat
 *   (POST /me/subscription/sync), retrying briefly in case the store is slow to report it.
 */
class PremiumSync(
    private val billing: BillingService,
    private val subscription: suspend () -> com.babyshark.app.data.dto.Subscription,
    private val sync: suspend () -> com.babyshark.app.data.dto.Subscription,
    private val retryDelayMs: Long = 1500,
    private val attempts: Int = 4,
) {
    suspend fun prepare() {
        runCatching { subscription().appUserId }.getOrNull()?.let { billing.identify(it) }
    }

    /** True once the server grants the full plan. */
    suspend fun confirm(): Boolean {
        repeat(attempts) { i ->
            if (runCatching { sync().hasPremium }.getOrDefault(false)) return true
            if (i < attempts - 1) kotlinx.coroutines.delay(retryDelayMs)
        }
        return false
    }

    suspend fun signedOut() = runCatching { billing.identify(null) }
}

/** Dev and preview implementation. Replace it in AppGraph for release builds. */
class FakeBillingService : BillingService {
    override suspend fun plans() = listOf(
        Plan("annual", "Annual", "$59.99 / year", "$5.00 / month", trialDays = 7, isAnnual = true),
        Plan("monthly", "Monthly", "$9.99 / month", null, trialDays = 7, isAnnual = false),
    )

    override suspend fun purchase(planId: String): PurchaseResult {
        delay(600)
        return PurchaseResult.Success
    }

    override suspend fun restore(): PurchaseResult {
        delay(400)
        return PurchaseResult.Failed(com.babyshark.app.i18n.I18n.strings.noPreviousPurchases)
    }
}
