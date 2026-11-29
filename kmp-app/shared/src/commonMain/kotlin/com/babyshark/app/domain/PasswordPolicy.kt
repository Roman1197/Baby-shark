package com.babyshark.app.domain

/**
 * Same rules as backend/app/domain/password.py. The live checklist uses these; the server still decides.
 */
object PasswordPolicy {
    const val MIN_LENGTH = 10

    enum class Rule { LENGTH, LETTER_AND_DIGIT, NOT_GUESSABLE }

    private val commonPasswords = setOf(
        "password", "password1", "password123", "passw0rd", "qwerty123", "letmein123", "iloveyou1",
        "welcome123", "admin12345", "abc123456", "12345678910", "1234567890", "11111111111", "baby12345",
        "babyshark1", "123123123a", "qwertyuiop1", "monkey12345",
    )

    /** The rules the password breaks. Empty means acceptable. */
    fun unmet(password: String, email: String): List<Rule> {
        val out = mutableListOf<Rule>()
        if (password.length < MIN_LENGTH) out += Rule.LENGTH
        if (!(password.any { it.isLetter() } && password.any { it.isDigit() })) out += Rule.LETTER_AND_DIGIT
        val lowered = password.lowercase()
        val localPart = email.substringBefore('@').lowercase()
        if (lowered in commonPasswords || (localPart.length >= 4 && localPart in lowered)) out += Rule.NOT_GUESSABLE
        return out
    }

    fun acceptable(password: String, email: String): Boolean = unmet(password, email).isEmpty()
}
