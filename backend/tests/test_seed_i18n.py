"""Every locale translates every seed item, with the same structure as English."""

import pytest

from app.i18n import DEFAULT, SUPPORTED
from app.seed_content import EXERCISES, MILESTONES, STAGE_BANDS, WEEKS
from app.seed_i18n import LOCALES, exercise_translations, milestone_translations, step_translations, week_translations

LOCS = [c for c in SUPPORTED if c != DEFAULT]


def test_every_non_english_locale_has_a_module():
    assert sorted(LOCALES) == sorted(LOCS)


@pytest.mark.parametrize("loc", LOCS)
def test_structure_matches_english(loc):
    m = LOCALES[loc]
    assert set(m.EXERCISES) == set(EXERCISES)
    for key, en in EXERCISES.items():
        title, summary, steps, watch, materials = m.EXERCISES[key]
        assert title and summary and watch, (loc, key)
        assert len(steps) == len(en["instructions_json"]), (loc, key, "steps")
        assert len(materials) == len(en["materials"]), (loc, key, "materials")
        assert all(s.strip() for s in steps)
    assert set(m.WEEKS) == set(WEEKS)
    for n, en in WEEKS.items():
        title, summary, guidance, note, steps = m.WEEKS[n]
        assert all((title, summary, guidance, note)), (loc, n)
        assert len(steps) == len(en["steps"]), (loc, n, "steps")
    assert len(m.MILESTONES) == len(MILESTONES)
    assert len(m.STAGES) == len(STAGE_BANDS)
    assert "{n}" in m.PLACEHOLDER[0] and "{stage}" in m.PLACEHOLDER[0]
    assert m.SAFETY and m.SUPPORTIVE


@pytest.mark.parametrize("loc", LOCS)
def test_translations_differ_from_english(loc):
    # Guards against copy-paste of English into a locale file.
    m = LOCALES[loc]
    same = [k for k, en in EXERCISES.items() if m.EXERCISES[k][0] == en["title"]]
    assert len(same) <= 1, (loc, same)


def test_tummy_time_translations_include_safety_note():
    for key in ("chest_tummy", "floor_tummy", "face_to_face_tummy"):
        for loc, t in exercise_translations(key).items():
            assert t["what_to_watch_for"].endswith(LOCALES[loc].SAFETY), (loc, key)


def test_loader_shapes():
    assert set(week_translations(2)["he"]) == {"title", "summary", "parent_guidance", "leap_or_stage_note"}
    assert set(step_translations(2, 0)["ru"]) == {"title", "description"}
    assert set(milestone_translations(0)["ar"]) == {"title", "description", "supportive_note"}
