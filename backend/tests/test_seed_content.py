"""Static checks on seed content, so bad seed data fails in CI rather than at a DB constraint."""

from app.seed_content import EXERCISES, MILESTONES, WEEKS, placeholder_title

DOMAINS = {"motor", "sensory", "language", "social"}


def test_weeks_0_to_4_are_rich():
    assert set(WEEKS) == {0, 1, 2, 3, 4}
    for n, w in WEEKS.items():
        assert w["title"] and w["summary"] and w["parent_guidance"], n
        assert len(w["steps"]) >= 3, n
        assert len(w["exercises"]) >= 3, n


def test_step_and_week_exercise_references_exist():
    for w in WEEKS.values():
        for key in w["exercises"]:
            assert key in EXERCISES
        for stype, _title, _desc, ex_key in w["steps"]:
            assert stype in {"activity", "check_in", "milestone_focus"}
            if ex_key is not None:
                assert stype == "activity"
                assert ex_key in EXERCISES


def test_exercises_valid():
    titles = [e["title"] for e in EXERCISES.values()]
    assert len(titles) == len(set(titles)), "seed upserts by title, so titles must be unique"
    for e in EXERCISES.values():
        assert e["domain"] in DOMAINS
        assert 1 <= e["duration_minutes"] <= 15
        assert e["instructions_json"]


def test_tummy_time_exercises_carry_safety_note():
    for e in EXERCISES.values():
        if "tummy" in e["title"].lower():
            assert "awake" in e["what_to_watch_for"].lower()


def test_milestones_within_0_52():
    for m in MILESTONES:
        assert m["domain"] in DOMAINS
        assert 0 <= m["typical_week_start"] <= m["typical_week_end"] <= 52
        assert m["supportive_note"]


def test_placeholder_titles_cover_5_to_52():
    for n in range(5, 53):
        assert placeholder_title(n) != f"Week {n}", n


def test_every_seed_exercise_has_a_valid_animation():
    from typing import get_args

    from app.schemas.common import AnimationKey

    valid = set(get_args(AnimationKey))
    for key, e in EXERCISES.items():
        assert e.get("animation_key") in valid, key
