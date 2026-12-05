from datetime import datetime, timedelta, timezone

from app.domain.access import exercise_access, has_premium, week_access, week_ads_required
from app.domain.plan import Candidate, normalize_budget, select_daily_exercises
from app.domain.progress import StepInfo, domain_breakdown, is_step_done, week_status

C = [
    Candidate(1, 3, "motor", 0),
    Candidate(2, 3, "sensory", 1),
    Candidate(3, 3, "language", 2),
    Candidate(4, 2, "motor", 3),
]


def test_selects_two_to_three_cards_within_budget():
    for day in range(7):
        picks = select_daily_exercises(C, budget_minutes=10, day_in_week=day)
        assert 2 <= len(picks) <= 3
        assert sum(p.duration_minutes for p in picks) <= 10


def test_prefers_domain_variety():
    picks = select_daily_exercises(C, budget_minutes=10, day_in_week=0)
    assert len({p.domain for p in picks}) == 3


def test_rotates_by_day():
    first = [p.exercise_id for p in select_daily_exercises(C, budget_minutes=5, day_in_week=0)]
    second = [p.exercise_id for p in select_daily_exercises(C, budget_minutes=5, day_in_week=1)]
    assert first != second


def test_tight_budget_still_returns_two():
    picks = select_daily_exercises(C, budget_minutes=5, day_in_week=0)
    assert len(picks) == 2


def test_deterministic():
    a = select_daily_exercises(C, budget_minutes=10, day_in_week=3)
    b = select_daily_exercises(list(reversed(C)), budget_minutes=10, day_in_week=3)
    assert a == b


def test_empty_and_single():
    assert select_daily_exercises([], budget_minutes=10, day_in_week=0) == []
    assert len(select_daily_exercises(C[:1], budget_minutes=10, day_in_week=0)) == 1


def test_normalize_budget():
    assert normalize_budget(None) == 10
    assert normalize_budget(15) == 15
    assert normalize_budget(4) == 5


def test_week_status():
    assert week_status(1, 3) == "past"
    assert week_status(3, 3) == "current"
    assert week_status(4, 3) == "upcoming"


def test_step_done_rules():
    activity = StepInfo(10, "activity", 5)
    check_in = StepInfo(11, "check_in", None)
    assert is_step_done(activity, week_number=2, completed_step_ids=set(), completed_exercises_by_week={(2, 5)})
    # completing the same exercise in another week doesn't tick this week's step
    assert not is_step_done(activity, week_number=2, completed_step_ids=set(), completed_exercises_by_week={(3, 5)})
    assert not is_step_done(check_in, week_number=2, completed_step_ids=set(), completed_exercises_by_week={(2, 5)})
    assert is_step_done(check_in, week_number=2, completed_step_ids={11}, completed_exercises_by_week=set())


def test_domain_breakdown_has_all_domains():
    assert domain_breakdown(["motor", "motor", "social"]) == {"motor": 2, "sensory": 0, "language": 0, "social": 1}


def test_premium_rules():
    now = datetime(2026, 11, 26, tzinfo=timezone.utc)
    assert has_premium("active", None, now)
    assert has_premium("trial", now + timedelta(days=1), now)
    assert not has_premium("trial", now - timedelta(seconds=1), now)
    assert not has_premium("expired", None, now)
    assert not has_premium(None, None, now)


def test_weeks_0_to_10_are_open_with_the_first_activity_free_and_the_rest_by_ad():
    for week in (0, 10):
        assert week_access(week, premium=False) == "open"
        assert exercise_access(week, 1, premium=False) == "open"
        assert exercise_access(week, 2, premium=False) == "ad"
        assert exercise_access(week, 3, premium=False) == "ad"


def test_weeks_11_to_25_open_by_ad_with_two_activities_and_the_third_paid():
    for week in (11, 25):
        assert week_access(week, premium=False) == "ad"
        assert exercise_access(week, 1, premium=False) == "ad"
        assert exercise_access(week, 2, premium=False, week_opened_by_ad=True) == "open"
        assert exercise_access(week, 3, premium=False, week_opened_by_ad=True) == "paid"


def test_weeks_26_to_52_open_with_two_ads_then_one_per_activity_and_premium_opens_everything():
    for week in (26, 40, 52):
        assert week_access(week, premium=False) == "ad" and week_ads_required(week, premium=False) == 2
        assert exercise_access(week, 1, premium=False) == "ad"
        assert exercise_access(week, 3, premium=False, week_opened_by_ad=True) == "ad"
    assert week_ads_required(11, premium=False) == 1 and week_ads_required(25, premium=False) == 1
    assert week_ads_required(10, premium=False) == 0 and week_ads_required(40, premium=True) == 0
    assert week_access(40, premium=True) == "open"
    assert exercise_access(40, 3, premium=True) == "open"


def test_strict_ad_level_leaves_no_free_activity():
    assert exercise_access(3, 1, premium=False) == "open"
    assert exercise_access(3, 1, premium=False, strict=True) == "ad"
    assert exercise_access(3, 1, premium=True, strict=True) == "open"
    assert exercise_access(15, 1, premium=False, week_opened_by_ad=True, strict=True) == "open"  # behind the week's ad
    assert exercise_access(15, 3, premium=False, week_opened_by_ad=True, strict=True) == "paid"

