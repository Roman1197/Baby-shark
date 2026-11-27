package com.babyshark.app.i18n

/** CLDR cardinal plural categories (integers). Mirrors plural_category in backend/app/i18n/__init__.py. */
enum class PluralCategory { ZERO, ONE, TWO, FEW, MANY, OTHER }

fun pluralCategory(language: String, count: Int): PluralCategory {
    val n = if (count < 0) -count else count
    return when (language) {
        "ru" -> when {
            n % 10 == 1 && n % 100 != 11 -> PluralCategory.ONE
            n % 10 in 2..4 && n % 100 !in 12..14 -> PluralCategory.FEW
            else -> PluralCategory.MANY
        }
        "ar" -> when {
            n == 0 -> PluralCategory.ZERO
            n == 1 -> PluralCategory.ONE
            n == 2 -> PluralCategory.TWO
            n % 100 in 3..10 -> PluralCategory.FEW
            n % 100 in 11..99 -> PluralCategory.MANY
            else -> PluralCategory.OTHER
        }
        "he" -> when (n) {
            1 -> PluralCategory.ONE
            2 -> PluralCategory.TWO
            else -> PluralCategory.OTHER
        }
        "fr" -> if (n == 0 || n == 1) PluralCategory.ONE else PluralCategory.OTHER
        else -> if (n == 1) PluralCategory.ONE else PluralCategory.OTHER
    }
}

/** Plural forms with {n} placeholders; [other] is required, the rest fall back sensibly. */
data class PluralForms(
    val other: String,
    val one: String? = null,
    val two: String? = null,
    val few: String? = null,
    val many: String? = null,
    val zero: String? = null,
) {
    fun format(language: String, n: Int): String {
        val template = when (pluralCategory(language, n)) {
            PluralCategory.ZERO -> zero
            PluralCategory.ONE -> one
            PluralCategory.TWO -> two
            PluralCategory.FEW -> few
            PluralCategory.MANY -> many
            PluralCategory.OTHER -> null
        } ?: many ?: other
        return template.replace("{n}", n.toString())
    }
}
