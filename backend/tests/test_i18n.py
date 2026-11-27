import pytest

from app.i18n import SUPPORTED, localized, plural_category, resolve_locale
from app.i18n.messages import MESSAGES, budget_label, msg, week_day_label

# Same cases as kmp-app/shared/src/commonTest/.../PluralsTest.kt
PLURAL_CASES = [
    ("en", 1, "one"), ("en", 0, "other"), ("en", 2, "other"),
    ("fr", 0, "one"), ("fr", 1, "one"), ("fr", 2, "other"),
    ("ru", 1, "one"), ("ru", 21, "one"), ("ru", 11, "many"), ("ru", 2, "few"), ("ru", 4, "few"),
    ("ru", 12, "many"), ("ru", 5, "many"), ("ru", 0, "many"),
    ("he", 1, "one"), ("he", 2, "two"), ("he", 3, "other"), ("he", 0, "other"),
    ("ar", 0, "zero"), ("ar", 1, "one"), ("ar", 2, "two"), ("ar", 3, "few"), ("ar", 10, "few"),
    ("ar", 11, "many"), ("ar", 52, "many"), ("ar", 100, "other"), ("ar", 103, "few"),
]


@pytest.mark.parametrize("locale,n,cat", PLURAL_CASES)
def test_plural_rules(locale, n, cat):
    assert plural_category(locale, n) == cat


def test_resolve_locale():
    assert resolve_locale("he") == "he"
    assert resolve_locale(None, "de-DE,de;q=0.9,en;q=0.8") == "de"
    assert resolve_locale(None, "pt-BR,fr;q=0.5") == "fr"  # unsupported first choice is skipped
    assert resolve_locale(None, "en;q=0.4,ru;q=0.9") == "ru"  # highest q wins
    assert resolve_locale(None, "iw-IL") == "he"  # legacy Android code
    assert resolve_locale("xx", "ja") == "en"
    assert resolve_locale(None, None) == "en"


def test_every_locale_has_every_message():
    keys = set(MESSAGES["en"])
    for loc in SUPPORTED:
        assert set(MESSAGES[loc]) == keys, loc
        assert set(MESSAGES[loc]["budget"]) == {5, 10, 15}, loc
        for forms in ("weeks", "days"):
            assert "other" in MESSAGES[loc][forms], (loc, forms)


@pytest.mark.parametrize("loc", SUPPORTED)
def test_templates_format_without_errors(loc):
    week_day_label(loc, 6, 3)
    msg(loc, "adjusted_after", chrono="x", adjusted="y")
    msg(loc, "adjusted_before", chrono="x")
    msg(loc, "push_week_title", name="Noa", n=3)
    msg(loc, "push_week_body", title="t")
    assert budget_label(loc, 10)


def test_week_day_labels():
    assert week_day_label("en", 1, 3) == "1 week, 3 days"
    assert week_day_label("ru", 2, 5) == "2 недели и 5 дней"
    assert week_day_label("ru", 21, 1) == "21 неделя и 1 день"
    assert week_day_label("he", 2, 1) == "שבועיים ו־יום אחד"
    assert week_day_label("ar", 2, 3) == "أسبوعان و3 أيام"
    assert week_day_label("de", 1, 1) == "1 Woche und 1 Tag"


def test_localized_falls_back_to_english():
    t = {"he": {"title": "כותרת", "materials": []}}
    assert localized(t, "he", "title", "Title") == "כותרת"
    assert localized(t, "he", "materials", ["Blanket"]) == ["Blanket"]  # empty list counts as missing
    assert localized(t, "ru", "title", "Title") == "Title"
    assert localized(None, "he", "title", "Title") == "Title"
    assert localized(t, "en", "title", "Title") == "Title"
