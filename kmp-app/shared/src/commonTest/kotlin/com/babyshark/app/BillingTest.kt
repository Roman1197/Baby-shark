package com.babyshark.app

import com.babyshark.app.billing.BillingService
import com.babyshark.app.billing.BridgedBillingService
import com.babyshark.app.billing.Plan
import com.babyshark.app.billing.PremiumSync
import com.babyshark.app.billing.PurchaseResult
import com.babyshark.app.billing.StoreBridge
import com.babyshark.app.data.dto.Subscription
import kotlinx.coroutines.test.runTest
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertTrue

class BillingTest {
    private class RecordingBilling : BillingService {
        val identified = mutableListOf<String?>()
        override suspend fun plans() = emptyList<Plan>()
        override suspend fun purchase(planId: String) = PurchaseResult.Success
        override suspend fun restore() = PurchaseResult.Success
        override suspend fun identify(appUserId: String?) { identified += appUserId }
    }

    private fun sub(premium: Boolean) = Subscription(status = if (premium) "trial" else "none", hasPremium = premium, appUserId = "42")

    @Test fun linksAccountAndWaitsForServer() = runTest {
        val billing = RecordingBilling()
        var calls = 0
        val sync = PremiumSync(billing, { sub(false) }, { calls++; sub(calls >= 3) }, retryDelayMs = 1)
        sync.prepare()
        assertEquals(listOf<String?>("42"), billing.identified)
        assertTrue(sync.confirm()) // premium on the third sync
        assertEquals(3, calls)
        sync.signedOut()
        assertEquals(listOf<String?>("42", null), billing.identified)
    }

    @Test fun givesUpWhenServerNeverConfirms() = runTest {
        var calls = 0
        val sync = PremiumSync(RecordingBilling(), { sub(false) }, { calls++; sub(false) }, retryDelayMs = 1, attempts = 3)
        assertFalse(sync.confirm())
        assertEquals(3, calls)
    }

    @Test fun bridgeResults() = runTest {
        val bridge = object : StoreBridge {
            var next = "success"
            override fun identify(appUserId: String?, completion: (String?) -> Unit) = completion(null)
            override fun loadPlans(completion: (List<Plan>?, String?) -> Unit) =
                completion(listOf(Plan("annual", "Annual", "$59.99", "$5.00", 7, true)), null)
            override fun purchase(planId: String, completion: (String, String?) -> Unit) = completion(next, "nope")
            override fun restore(completion: (String, String?) -> Unit) = completion(next, null)
        }
        val b = BridgedBillingService(bridge)
        assertEquals("annual", b.plans().single().id)
        assertEquals(PurchaseResult.Success, b.purchase("annual"))
        bridge.next = "cancelled"
        assertEquals(PurchaseResult.Cancelled, b.purchase("annual"))
        bridge.next = "failed"
        assertEquals(PurchaseResult.Failed("nope"), b.purchase("annual"))
        b.identify("42")
    }
}
