"""Infant age and active-week rules. This module is the single source of truth.

Pure standard-library code with no framework imports, so it is trivially unit-testable.
Every endpoint and worker that needs an age or an active week must call this module.
Never re-implement the arithmetic elsewhere.

Definitions
-----------
* chronological age: days since ``birth_date``.
* adjusted (corrected) age, premature babies only: days since the expected due
  date. If only ``gestational_weeks_at_birth`` is known, the due date is derived
  as ``birth_date + (40 - gestational_weeks) weeks``.
* active week: the curriculum week (0..52) that drives the daily plan. It uses
  adjusted age for premature babies and chronological age otherwise, clamped to
  ``0..MAX_WEEK``.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

MIN_WEEK = 0
MAX_WEEK = 52
FULL_TERM_WEEKS = 40
# Plausible gestational age range at birth for adjustment purposes.
MIN_GESTATIONAL_WEEKS = 22
MAX_GESTATIONAL_WEEKS = 41


class AgeInputError(ValueError):
    """Raised when profile data cannot produce a valid age."""


@dataclass(frozen=True, slots=True)
class WeekDay:
    weeks: int
    days: int  # 0..6

    @property
    def total_days(self) -> int:
        return self.weeks * 7 + self.days

    @classmethod
    def from_days(cls, total_days: int) -> "WeekDay":
        total_days = max(total_days, 0)
        return cls(weeks=total_days // 7, days=total_days % 7)


@dataclass(frozen=True, slots=True)
class InfantAge:
    chronological: WeekDay
    adjusted: WeekDay | None  # None when not premature
    active_week: int  # clamped 0..52
    day_in_week: int  # 0..6, day within the active week
    is_adjusted: bool  # True when active_week is based on adjusted age
    curriculum_complete: bool  # True once the driving age passes Week 52
    before_due_date: bool  # premature baby who hasn't reached the due date yet


def effective_due_date(
    birth_date: date,
    is_premature: bool,
    expected_due_date: date | None,
    gestational_weeks_at_birth: int | None,
) -> date | None:
    """Return the due date used for adjustment, or None when no adjustment applies."""
    if not is_premature:
        return None
    if expected_due_date is not None:
        if expected_due_date <= birth_date:
            raise AgeInputError("expected_due_date must be after birth_date for a premature baby")
        return expected_due_date
    if gestational_weeks_at_birth is not None:
        if not MIN_GESTATIONAL_WEEKS <= gestational_weeks_at_birth < FULL_TERM_WEEKS:
            raise AgeInputError(
                f"gestational_weeks_at_birth must be between {MIN_GESTATIONAL_WEEKS} and {FULL_TERM_WEEKS - 1}"
            )
        return birth_date + timedelta(weeks=FULL_TERM_WEEKS - gestational_weeks_at_birth)
    raise AgeInputError("premature babies need expected_due_date or gestational_weeks_at_birth")


def clamp_week(week: int) -> int:
    return max(MIN_WEEK, min(MAX_WEEK, week))


def compute_infant_age(
    *,
    birth_date: date,
    today: date,
    is_premature: bool = False,
    expected_due_date: date | None = None,
    gestational_weeks_at_birth: int | None = None,
) -> InfantAge:
    if birth_date > today:
        raise AgeInputError("birth_date cannot be in the future")

    chrono = WeekDay.from_days((today - birth_date).days)
    due = effective_due_date(birth_date, is_premature, expected_due_date, gestational_weeks_at_birth)

    if due is None:
        driving = chrono
        adjusted = None
        before_due = False
    else:
        raw_adjusted_days = (today - due).days
        before_due = raw_adjusted_days < 0
        adjusted = WeekDay.from_days(raw_adjusted_days)  # clamps negatives to Week 0, Day 0
        driving = adjusted

    return InfantAge(
        chronological=chrono,
        adjusted=adjusted,
        active_week=clamp_week(driving.weeks),
        day_in_week=driving.days if driving.weeks <= MAX_WEEK else 6,
        is_adjusted=adjusted is not None,
        curriculum_complete=driving.weeks > MAX_WEEK,
        before_due_date=before_due,
    )


def format_week_day(wd: WeekDay) -> str:
    """Short calm label, e.g. '6 weeks, 3 days'."""
    w = f"{wd.weeks} week" + ("" if wd.weeks == 1 else "s")
    d = f"{wd.days} day" + ("" if wd.days == 1 else "s")
    return f"{w}, {d}"


def adjusted_age_note(age: InfantAge) -> str | None:
    """Reassuring one-liner shown on the Today screen for premature babies."""
    if age.adjusted is None:
        return None
    if age.before_due_date:
        return (
            f"Your baby is {format_week_day(age.chronological)} old and hasn't reached their due date yet. "
            "We'll start from Week 0 activities, using adjusted age."
        )
    return (
        f"Born {format_week_day(age.chronological)} ago. Activities follow adjusted age: "
        f"{format_week_day(age.adjusted)}."
    )
