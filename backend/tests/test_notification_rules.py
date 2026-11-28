"""Push notification rules (pure): quiet hours, gating, dedup keys and the deep-link data contract."""

from datetime import datetime, time, timezone

import pytest

from app.domain import notifications as r


@pytest.mark.parametrize(
    "local,start,end,quiet",
    [
        (time(23, 0), time(21, 30), time(8, 30), True),   # wraps midnight
        (time(3, 0), time(21, 30), time(8, 30), True),
        (time(8, 29), time(21, 30), time(8, 30), True),
        (time(8, 30), time(21, 30), time(8, 30), False),  # end is exclusive
        (time(21, 30), time(21, 30), time(8, 30), True),  # start is inclusive
        (time(12, 0), time(21, 30), time(8, 30), False),
        (time(13, 0), time(12, 0), time(14, 0), True),    # same-day window
        (time(14, 0), time(12, 0), time(14, 0), False),
        (time(3, 0), time(0, 0), time(0, 0), False),      # start == end: no quiet hours
    ],
)
def test_quiet_hours(local, start, end, quiet):
    assert r.in_quiet_hours(local, start, end) is quiet


def test_gate_order():
    q = dict(local=time(23), quiet_start=time(21, 30), quiet_end=time(8, 30))
    assert r.gate(enabled=False, **q).status == r.SKIPPED_DISABLED
    assert r.gate(enabled=True, **q).status == r.SKIPPED_QUIET_HOURS
    assert r.gate(enabled=True, respect_quiet_hours=False, **q).send
    assert r.gate(enabled=True, local=time(12), quiet_start=time(21, 30), quiet_end=time(8, 30)).send


def test_local_time_uses_parent_time_zone():
    now = datetime(2026, 11, 27, 6, 45, tzinfo=timezone.utc)
    assert r.local_now(now, "Asia/Jerusalem").hour == 8
    assert r.local_now(now, "America/New_York").date().isoformat() == "2026-11-27"
    assert r.local_now(now, "Not/AZone").hour == 6  # unknown zone falls back to UTC
    assert r.is_valid_timezone("Europe/Berlin") and not r.is_valid_timezone("Not/AZone")


def test_dedup_keys_and_week_scope():
    assert r.week_advanced_key(104, 8) == "baby_week_advanced:104:week_8"
    assert r.week_advanced_key(1, 0).endswith("week_0") and r.week_advanced_key(1, 52).endswith("week_52")
    for bad in (-1, 53):
        with pytest.raises(ValueError):
            r.week_advanced_key(1, bad)
    assert r.daily_plan_key(7, "2026-11-27") == "daily_plan_ready:7:2026-11-27"


def test_deep_link_data_contract():
    d = r.deep_link_data(route="week_detail", event_type=r.BABY_WEEK_ADVANCED, event_id="evt_1", baby_id=104, week_number=8)
    assert d == {"route": "week_detail", "event_type": "baby_week_advanced", "event_id": "evt_1",
                 "baby_id": "104", "week_number": "8"}
    assert all(isinstance(v, str) for v in d.values())  # FCM data values must be strings
    assert "week_number" not in r.deep_link_data(route="today", event_type="x", event_id="e")
    with pytest.raises(ValueError):
        r.deep_link_data(route="week_detail", event_type="x", event_id="e", baby_id=1, week_number=53)
    with pytest.raises(ValueError):
        r.deep_link_data(route="week_detail", event_type="x", event_id="e")
    with pytest.raises(ValueError):
        r.deep_link_data(route="settings", event_type="x", event_id="e")


def test_daily_plan_is_spread_over_45_minutes():
    from datetime import time

    assert not r.daily_plan_due(time(8, 59), baby_id=0)
    assert r.daily_plan_due(time(9, 0), baby_id=0)
    assert not r.daily_plan_due(time(9, 10), baby_id=11)  # slot 09:11
    assert r.daily_plan_due(time(9, 11), baby_id=11)
    assert r.daily_plan_due(time(9, 44), baby_id=44) and not r.daily_plan_due(time(9, 43), baby_id=44)
    assert r.daily_plan_due(time(9, 0), baby_id=45)  # wraps around
    slots = {next(m for m in range(60) if r.daily_plan_due(time(9, m), b)) for b in range(1000)}
    assert slots == set(range(45))
