"""Daily plan selection: choose 2-3 exercise cards for 'Today'.

Pure, deterministic and framework-free. For a given (week, day, budget) the same
cards come back, so the Today screen is stable through the day and changes from
day to day.
"""

from __future__ import annotations

from dataclasses import dataclass

MIN_CARDS = 2
MAX_CARDS = 3

# Parent-facing time budgets, keyed by the stored upper bound in minutes.
TIME_BUDGETS: dict[int, str] = {5: "3–5 min", 10: "5–10 min", 15: "10–15 min"}
DEFAULT_BUDGET = 10


@dataclass(frozen=True, slots=True)
class Candidate:
    exercise_id: int
    duration_minutes: int
    domain: str
    sort_order: int = 0


def normalize_budget(preferred_minutes: int | None) -> int:
    if preferred_minutes in TIME_BUDGETS:
        return preferred_minutes  # type: ignore[return-value]
    if preferred_minutes is None:
        return DEFAULT_BUDGET
    # Snap any other value to the nearest supported budget.
    return min(TIME_BUDGETS, key=lambda b: abs(b - preferred_minutes))


def _rotate(items: list[Candidate], offset: int) -> list[Candidate]:
    if not items:
        return items
    k = offset % len(items)
    return items[k:] + items[:k]


def select_daily_exercises(
    candidates: list[Candidate],
    *,
    budget_minutes: int,
    day_in_week: int,
) -> list[Candidate]:
    """Pick up to 3 cards that fit the time budget, favouring different domains.

    * Candidates are ordered by ``sort_order`` and then rotated by the day, so each day
      starts somewhere different in the week's list.
    * Greedy pass 1 takes one card per new domain while it fits the budget.
      Pass 2 fills remaining slots with anything that still fits.
    * If fewer than 2 fit, the shortest remaining cards top the list up to 2.
      A calm plan of 2 slightly-long cards beats an empty screen.
    """
    if not candidates:
        return []

    ordered = _rotate(sorted(candidates, key=lambda c: (c.sort_order, c.exercise_id)), day_in_week)
    budget = normalize_budget(budget_minutes)
    picked: list[Candidate] = []
    used = 0
    domains: set[str] = set()

    for c in ordered:  # pass 1: one card per new domain
        if len(picked) >= MAX_CARDS:
            break
        if c.domain not in domains and used + c.duration_minutes <= budget:
            picked.append(c)
            used += c.duration_minutes
            domains.add(c.domain)

    for c in ordered:  # pass 2: fill with whatever still fits
        if len(picked) >= MAX_CARDS:
            break
        if c not in picked and used + c.duration_minutes <= budget:
            picked.append(c)
            used += c.duration_minutes

    if len(picked) < MIN_CARDS:  # pass 3: guarantee a minimum of two
        for c in sorted((c for c in ordered if c not in picked), key=lambda c: c.duration_minutes):
            if len(picked) >= MIN_CARDS:
                break
            picked.append(c)

    return picked
