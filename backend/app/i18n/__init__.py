"""Localization: supported locales, plural rules and content-translation lookup.

Pure standard library. The Kotlin app mirrors the plural rules in
kmp-app/.../i18n/Plurals.kt; both are tested against the same cases.
"""

from __future__ import annotations

from typing import Any, Literal

LocaleCode = Literal["en", "he", "ar", "ru", "es", "de", "fr", "it", "nl"]
SUPPORTED: tuple[str, ...] = ("en", "he", "ar", "ru", "es", "de", "fr", "it", "nl")
DEFAULT = "en"
RTL = frozenset({"he", "ar"})
NATIVE_NAMES = {
    "en": "English", "he": "עברית", "ar": "العربية", "ru": "Русский", "es": "Español",
    "de": "Deutsch", "fr": "Français", "it": "Italiano", "nl": "Nederlands",
}
_ALIASES = {"iw": "he", "nb": "en"}  # Android still reports Hebrew as "iw" on some devices

PluralCategory = Literal["zero", "one", "two", "few", "many", "other"]


def normalize(code: str | None) -> str | None:
    if not code:
        return None
    base = code.strip().replace("_", "-").split("-")[0].lower()
    base = _ALIASES.get(base, base)
    return base if base in SUPPORTED else None


def resolve_locale(query: str | None = None, accept_language: str | None = None) -> str:
    """Explicit ?lang= wins; otherwise the best Accept-Language match by q-weight; otherwise English."""
    if (q := normalize(query)) is not None:
        return q
    if accept_language:
        weighted: list[tuple[float, int, str]] = []
        for i, part in enumerate(accept_language.split(",")):
            tag, _, params = part.strip().partition(";")
            weight = 1.0
            if params.strip().startswith("q="):
                try:
                    weight = float(params.strip()[2:])
                except ValueError:
                    weight = 0.0
            if (code := normalize(tag)) is not None and weight > 0:
                weighted.append((-weight, i, code))
        if weighted:
            return sorted(weighted)[0][2]
    return DEFAULT


def plural_category(locale: str, n: int) -> PluralCategory:
    """CLDR cardinal rules (integers only) for the supported locales."""
    n = abs(n)
    if locale == "ru":
        if n % 10 == 1 and n % 100 != 11:
            return "one"
        if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
            return "few"
        return "many"
    if locale == "ar":
        if n == 0:
            return "zero"
        if n == 1:
            return "one"
        if n == 2:
            return "two"
        if 3 <= n % 100 <= 10:
            return "few"
        if 11 <= n % 100 <= 99:
            return "many"
        return "other"
    if locale == "he":
        if n == 1:
            return "one"
        if n == 2:
            return "two"
        return "other"
    if locale == "fr":
        return "one" if n in (0, 1) else "other"
    return "one" if n == 1 else "other"


def plural(locale: str, n: int, forms: dict[str, str]) -> str:
    """Pick the form for n ('other' is the required fallback) and fill {n}."""
    cat = plural_category(locale, n)
    template = forms.get(cat) or forms.get("many") or forms["other"]
    return template.format(n=n)


def localized(translations: dict[str, Any] | None, locale: str, field: str, default: Any) -> Any:
    """Field value in the requested locale, falling back to the default (English) value when missing or empty."""
    if locale == DEFAULT or not translations:
        return default
    value = (translations.get(locale) or {}).get(field)
    return default if value in (None, "", []) else value
