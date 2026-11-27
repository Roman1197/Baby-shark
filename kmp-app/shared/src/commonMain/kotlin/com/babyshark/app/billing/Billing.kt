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
