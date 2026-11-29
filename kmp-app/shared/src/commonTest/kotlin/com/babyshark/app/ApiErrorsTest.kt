package com.babyshark.app

import com.babyshark.app.data.api.ApiException
import kotlin.test.Test
import kotlin.test.assertFalse
import kotlin.test.assertTrue

/** Which failures keep an offline tick for later (and never sign the parent out), and which are rejections. */
class ApiErrorsTest {
    @Test
    fun temporaryFailuresAreRetried() {
        assertTrue(ApiException.Offline().isTemporary)
        assertTrue(ApiException.Unauthorized().isTemporary)
        listOf(500, 502, 503, 504, 408, 429).forEach { assertTrue(ApiException.Http(it, "x").isTemporary, "code $it") }
    }

    @Test
    fun wrongCredentialsAndCodesAreRejectionsNotRetried() {
        listOf(ApiException.WrongCredentials(), ApiException.EmailTaken(), ApiException.WeakPassword(), ApiException.InvalidCode())
            .forEach { assertFalse(it.isTemporary, it::class.simpleName) }
    }

    @Test
    fun rejectionsAreNot() {
        assertFalse(ApiException.PaymentRequired("locked").isTemporary)
        listOf(400, 403, 404, 409, 422).forEach { assertFalse(ApiException.Http(it, "x").isTemporary, "code $it") }
    }
}
