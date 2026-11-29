package com.babyshark.app

import com.babyshark.app.domain.PasswordPolicy
import com.babyshark.app.domain.PasswordPolicy.Rule
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue

/** Mirrors backend/tests/test_password_recovery.py: the app's checklist must agree with the server. */
class PasswordPolicyTest {
    @Test
    fun strongPasswordIsAccepted() {
        assertTrue(PasswordPolicy.acceptable("Sunshine2026", "ana@example.com"))
    }

    @Test
    fun shortPasswordFailsLengthOnly() {
        assertEquals(listOf(Rule.LENGTH), PasswordPolicy.unmet("abc12345", "ana@example.com"))
    }

    @Test
    fun lettersOnlyOrDigitsOnlyFailTheMixRule() {
        assertEquals(listOf(Rule.LETTER_AND_DIGIT), PasswordPolicy.unmet("onlylettersxx", "a@example.com"))
        assertEquals(listOf(Rule.LETTER_AND_DIGIT), PasswordPolicy.unmet("1234567890123", "a@example.com"))
    }

    @Test
    fun commonPasswordIsRefusedEvenWhenLongEnough() {
        assertEquals(listOf(Rule.NOT_GUESSABLE), PasswordPolicy.unmet("Password123", "a@example.com"))
    }

    @Test
    fun passwordContainingTheEmailNameIsRefused() {
        assertEquals(listOf(Rule.NOT_GUESSABLE), PasswordPolicy.unmet("noa.levy2026x", "noa.levy@example.com"))
    }

    @Test
    fun reportsEveryBrokenRule() {
        assertEquals(listOf(Rule.LENGTH, Rule.LETTER_AND_DIGIT), PasswordPolicy.unmet("abc", "a@example.com"))
    }
}
