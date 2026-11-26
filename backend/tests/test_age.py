from datetime import date, timedelta

import pytest

from app.domain.age import AgeInputError, adjusted_age_note, compute_infant_age, effective_due_date

TODAY = date(2026, 11, 26)


def age(days_old: int, **kw):
    return compute_infant_age(birth_date=TODAY - timedelta(days=days_old), today=TODAY, **kw)


def test_newborn_is_week_0_day_0():
    a = age(0)
    assert (a.chronological.weeks, a.chronological.days) == (0, 0)
    assert a.active_week == 0 and a.day_in_week == 0
    assert a.adjusted is None and not a.is_adjusted


@pytest.mark.parametrize("days,week,day", [(6, 0, 6), (7, 1, 0), (17, 2, 3), (364, 52, 0), (370, 52, 6)])
def test_week_and_day_boundaries(days, week, day):
    a = age(days)
    assert (a.active_week, a.day_in_week) == (week, day)
    assert not a.curriculum_complete


def test_after_week_52_is_clamped_and_marked_complete():
    a = age(52 * 7 + 7)  # week 53
    assert a.chronological.weeks == 53
    assert a.active_week == 52
    assert a.curriculum_complete


def test_future_birth_date_rejected():
    with pytest.raises(AgeInputError):
        compute_infant_age(birth_date=TODAY + timedelta(days=1), today=TODAY)


def test_premature_uses_adjusted_age_from_due_date():
    birth = TODAY - timedelta(weeks=10)
    due = birth + timedelta(weeks=6)  # born 6 weeks early
    a = compute_infant_age(birth_date=birth, today=TODAY, is_premature=True, expected_due_date=due)
    assert a.chronological.weeks == 10
    assert a.adjusted is not None and a.adjusted.weeks == 4
    assert a.active_week == 4 and a.is_adjusted
    assert "adjusted age" in (adjusted_age_note(a) or "")


def test_premature_from_gestational_weeks():
    birth = TODAY - timedelta(weeks=8)
    a = compute_infant_age(birth_date=birth, today=TODAY, is_premature=True, gestational_weeks_at_birth=34)
    assert a.adjusted is not None and a.adjusted.weeks == 2  # 8 - (40-34)
    assert a.active_week == 2


def test_premature_before_due_date_starts_at_week_0():
    birth = TODAY - timedelta(weeks=2)
    a = compute_infant_age(birth_date=birth, today=TODAY, is_premature=True, gestational_weeks_at_birth=30)
    assert a.before_due_date
    assert a.active_week == 0 and a.day_in_week == 0
    assert "hasn't reached their due date" in (adjusted_age_note(a) or "")


def test_premature_requires_due_info():
    with pytest.raises(AgeInputError):
        effective_due_date(TODAY, True, None, None)


def test_due_date_must_be_after_birth():
    with pytest.raises(AgeInputError):
        effective_due_date(TODAY, True, TODAY, None)


def test_not_premature_ignores_due_fields():
    assert effective_due_date(TODAY, False, TODAY + timedelta(days=30), 30) is None
