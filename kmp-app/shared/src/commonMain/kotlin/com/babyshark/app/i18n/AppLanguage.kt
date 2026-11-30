package com.babyshark.app.i18n

import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow

/** Supported app languages. Mirrors SUPPORTED in backend/app/i18n/__init__.py. */
enum class AppLanguage(val code: String, val nativeName: String, val isRtl: Boolean) {
    EN("en", "English", false),
    HE("he", "עברית", true),
    AR("ar", "العربية", true),
    RU("ru", "Русский", false),
    ES("es", "Español", false),
    DE("de", "Deutsch", false),
    FR("fr", "Français", false),
    IT("it", "Italiano", false),
    NL("nl", "Nederlands", false);

    val strings: Strings
        get() = when (this) {
            EN -> StringsEn
            HE -> StringsHe
            AR -> StringsAr
            RU -> StringsRu
            ES -> StringsEs
            DE -> StringsDe
            FR -> StringsFr
            IT -> StringsIt
            NL -> StringsNl
        }

    companion object {
        /** The languages a parent can choose. The others stay in the enum but are not offered yet. */
        val available: List<AppLanguage> = listOf(EN, HE, RU, ES)

        /** "he-IL", "iw", "pt-BR"… → an available language, falling back to English. */
        fun fromCode(code: String?): AppLanguage {
            val base = code?.trim()?.replace('_', '-')?.substringBefore('-')?.lowercase() ?: return EN
            val normalized = if (base == "iw") "he" else base // older Android devices report Hebrew as "iw"
            return available.firstOrNull { it.code == normalized } ?: EN
        }
    }
}

/** Platform's preferred language code (Android Locale / iOS NSLocale). */
expect fun systemLanguageCode(): String

/**
 * Current language for code that runs outside Compose (view models, repository, API client).
 * Composables read [LocalStrings] instead; App keeps both in sync.
 */
object I18n {
    private val _language = MutableStateFlow(AppLanguage.EN)
    val language: StateFlow<AppLanguage> = _language.asStateFlow()
    val strings: Strings get() = _language.value.strings
    val code: String get() = _language.value.code

    fun set(language: AppLanguage) {
        _language.value = language
    }
}
