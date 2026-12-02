"""Translated curriculum text: the summary rule and reading the translation files (no database needed)."""

import json
from pathlib import Path


def test_trim_summary_keeps_short_text_and_cuts_long_text():
    from app.services.curriculum_import import trim_summary

    assert trim_summary("  Короткий текст.  ") == "Короткий текст."
    long = "а" * 500
    out = trim_summary(long)
    assert len(out) == 300 and out.endswith("…")


def test_load_translations_reads_each_locale_folder(tmp_path: Path):
    from app.services.curriculum_import import load_translations

    folder = tmp_path / "ru"
    folder.mkdir()
    (folder / "part1.json").write_text(json.dumps({"weeks": [{"week_number": 5, "week_title": "Неделя 5"}]}),
                                       encoding="utf-8")
    loaded = load_translations(tmp_path)
    assert loaded == {"ru": {5: {"week_number": 5, "week_title": "Неделя 5"}}}


def test_shipped_russian_translations_cover_weeks_5_to_52():
    from app.services.curriculum_import import DATA_DIR, load_translations

    weeks = load_translations(DATA_DIR / "i18n")["ru"]
    assert sorted(weeks) == list(range(5, 53))
    assert set(range(5, 13)) <= set(load_translations(DATA_DIR / "i18n")["he"])
