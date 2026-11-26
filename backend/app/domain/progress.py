"""Roadmap progress rules: week status, step completion and domain breakdown.

Pure functions over plain data, so both the roadmap and the week-detail
endpoints share one definition of "done".
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from typing import Iterable, Literal

WeekStatus = Literal["past", "current", "upcoming"]
DOMAINS = ("motor", "sensory", "language", "social")


@dataclass(frozen=True, slots=True)
class StepInfo:
    step_id: int
    step_type: str  # activity | check_in | milestone_focus
    exercise_id: int | None


def week_status(week_number: int, active_week: int) -> WeekStatus:
    if week_number < active_week:
        return "past"
    if week_number == active_week:
        return "current"
    return "upcoming"


def is_step_done(
    step: StepInfo,
    *,
    week_number: int,
    completed_step_ids: set[int],
    completed_exercises_by_week: set[tuple[int, int]],
) -> bool:
    """A step is done if the parent ticked it. For an activity step it is also done
    when its linked exercise was completed for that same week."""
    if step.step_id in completed_step_ids:
        return True
    if step.step_type == "activity" and step.exercise_id is not None:
        return (week_number, step.exercise_id) in completed_exercises_by_week
    return False


def domain_breakdown(completed_domains: Iterable[str]) -> dict[str, int]:
    counts = Counter(completed_domains)
    return {d: counts.get(d, 0) for d in DOMAINS}
