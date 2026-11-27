package com.babyshark.app.billing

import kotlinx.coroutines.suspendCancellableCoroutine
import kotlin.coroutines.resume

/**
 * Callback interface a native store SDK implements outside Kotlin (iOS: RevenueCatStoreBridge.swift,
 * on the RevenueCat iOS SDK). Status strings keep the Swift side free of Kotlin boxed types:
 * purchase/restore completion gets "success", "cancelled" or "failed" plus an optional message.
 */
interface StoreBridge {
    fun identify(appUserId: String?, completion: (String?) -> Unit) // error message or null
    fun loadPlans(completion: (List<Plan>?, String?) -> Unit)
    fun purchase(planId: String, completion: (String, String?) -> Unit)
    fun restore(completion: (String, String?) -> Unit)
}

/** Adapts a [StoreBridge] to [BillingService]. */
class BridgedBillingService(private val bridge: StoreBridge) : BillingService {
    override suspend fun plans(): List<Plan> = suspendCancellableCoroutine { c ->
        bridge.loadPlans { plans, error ->
            if (plans != null) c.resume(plans) else c.resumeWith(Result.failure(IllegalStateException(error ?: "store error")))
        }
    }

    override suspend fun purchase(planId: String): PurchaseResult = suspendCancellableCoroutine { c ->
        bridge.purchase(planId) { status, message -> c.resume(result(status, message)) }
    }

    override suspend fun restore(): PurchaseResult = suspendCancellableCoroutine { c ->
        bridge.restore { status, message -> c.resume(result(status, message)) }
    }

    override suspend fun identify(appUserId: String?) = suspendCancellableCoroutine { c ->
        bridge.identify(appUserId) { c.resume(Unit) } // a failed logIn retries on the next purchase
    }

    private fun result(status: String, message: String?) = when (status) {
        "success" -> PurchaseResult.Success
        "cancelled" -> PurchaseResult.Cancelled
        else -> PurchaseResult.Failed(message ?: com.babyshark.app.i18n.I18n.strings.storeError)
    }
}
