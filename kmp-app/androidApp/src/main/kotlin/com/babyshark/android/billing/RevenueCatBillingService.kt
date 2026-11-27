package com.babyshark.android.billing

import android.app.Activity
import android.app.Application
import com.babyshark.app.billing.BillingService
import com.babyshark.app.billing.Plan
import com.babyshark.app.billing.PurchaseResult
import com.babyshark.app.i18n.I18n
import com.revenuecat.purchases.PackageType
import com.revenuecat.purchases.PurchaseParams
import com.revenuecat.purchases.Purchases
import com.revenuecat.purchases.PurchasesConfiguration
import com.revenuecat.purchases.PurchasesException
import com.revenuecat.purchases.PurchasesTransactionException
import com.revenuecat.purchases.awaitLogIn
import com.revenuecat.purchases.awaitLogOut
import com.revenuecat.purchases.awaitOfferings
import com.revenuecat.purchases.awaitPurchase
import com.revenuecat.purchases.awaitRestore
import com.revenuecat.purchases.models.Period
import java.lang.ref.WeakReference
import java.math.BigDecimal
import java.math.RoundingMode
import java.text.NumberFormat
import java.util.Currency

/** The activity Google Play's purchase sheet attaches to (set by MainActivity). */
object CurrentActivity {
    private var ref: WeakReference<Activity>? = null
    fun set(activity: Activity?) { ref = activity?.let(::WeakReference) }
    fun get(): Activity? = ref?.get()
}

/**
 * Google Play subscriptions through RevenueCat.
 *
 * RevenueCat dashboard setup (docs/MONETIZATION.md): an entitlement "premium", and a current offering
 * with an Annual and a Monthly package pointing at the Play subscription's base plans, each with a
 * free-trial offer. Plan ids here are RevenueCat package identifiers.
 */
class RevenueCatBillingService(
    app: Application,
    apiKey: String,
    private val entitlementId: String = "premium",
) : BillingService {
    init {
        // Anonymous until identify(): PremiumSync logs in with our account id before any purchase.
        Purchases.configure(PurchasesConfiguration.Builder(app, apiKey).build())
    }

    private val purchases get() = Purchases.sharedInstance

    override suspend fun identify(appUserId: String?) {
        try {
            when {
                appUserId != null && purchases.appUserID != appUserId -> purchases.awaitLogIn(appUserId)
                appUserId == null && !purchases.isAnonymous -> purchases.awaitLogOut()
            }
        } catch (_: PurchasesException) {
            // Offline or RevenueCat unreachable: retried before the next purchase.
        }
    }

    override suspend fun plans(): List<Plan> {
        val offering = purchases.awaitOfferings().current ?: return emptyList()
        val s = I18n.strings
        return offering.availablePackages
            .filter { it.packageType == PackageType.ANNUAL || it.packageType == PackageType.MONTHLY }
            .sortedBy { if (it.packageType == PackageType.ANNUAL) 0 else 1 }
            .map { pkg ->
                val product = pkg.product
                val annual = pkg.packageType == PackageType.ANNUAL
                Plan(
                    id = pkg.identifier,
                    title = if (annual) s.planAnnual else s.planMonthly,
                    priceLabel = product.price.formatted,
                    perMonthLabel = if (annual) monthly(product.price.amountMicros, product.price.currencyCode)
                        ?.let { s.f(s.perMonth, "price" to it) } else null,
                    trialDays = product.defaultOption?.freePhase?.billingPeriod?.let(::days) ?: 0,
                    isAnnual = annual,
                )
            }
    }

    override suspend fun purchase(planId: String): PurchaseResult {
        val activity = CurrentActivity.get() ?: return PurchaseResult.Failed(I18n.strings.storeError)
        val pkg = purchases.awaitOfferings().current?.availablePackages?.firstOrNull { it.identifier == planId }
            ?: return PurchaseResult.Failed(I18n.strings.storeError)
        return try {
            val result = purchases.awaitPurchase(PurchaseParams.Builder(activity, pkg).build())
            if (result.customerInfo.entitlements[entitlementId]?.isActive == true) PurchaseResult.Success
            else PurchaseResult.Failed(I18n.strings.storeError)
        } catch (e: PurchasesTransactionException) {
            if (e.userCancelled) PurchaseResult.Cancelled else PurchaseResult.Failed(I18n.strings.storeError)
        } catch (e: PurchasesException) {
            PurchaseResult.Failed(I18n.strings.storeError)
        }
    }

    override suspend fun restore(): PurchaseResult = try {
        val info = purchases.awaitRestore()
        if (info.entitlements[entitlementId]?.isActive == true) PurchaseResult.Success
        else PurchaseResult.Failed(I18n.strings.noPreviousPurchases)
    } catch (e: PurchasesException) {
        PurchaseResult.Failed(I18n.strings.storeError)
    }

    private fun days(p: Period): Int = when (p.unit) {
        Period.Unit.DAY -> p.value
        Period.Unit.WEEK -> p.value * 7
        Period.Unit.MONTH -> p.value * 30
        Period.Unit.YEAR -> p.value * 365
        else -> 0
    }

    /** Annual price / 12 in the store's currency, e.g. "€4.99". */
    private fun monthly(amountMicros: Long, currencyCode: String): String? = runCatching {
        val f = NumberFormat.getCurrencyInstance().apply { currency = Currency.getInstance(currencyCode) }
        f.format(BigDecimal(amountMicros).divide(BigDecimal(12_000_000), 2, RoundingMode.HALF_UP))
    }.getOrNull()
}
