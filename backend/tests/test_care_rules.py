"""Care log and calendar rules (app/domain/care.py), no database."""

from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

from app.domain.care import CareEntry, CareInputError, check_entry, check_range, day_summary, local_day, range_bounds

NOW = datetime(2026, 12, 3, 12, 0, tzinfo=timezone.utc)
BIRTH = date(2026, 11, 1)


def ok(**kw) -> CareEntry:
    return check_entry(CareEntry(**{"started_at": NOW - timedelta(hours=1), **kw}), birth_date=BIRTH, now=NOW)


def bad(**kw) -> str:
    with pytest.raises(CareInputError) as e:
        ok(**kw)
    return str(e.value)


def test_feeding_keeps_only_the_fields_its_method_uses():
    breast = ok(kind="feeding", feeding_method="breast", breast_side="left", amount_ml=90, ended_at=NOW)
    assert (breast.breast_side, breast.amount_ml, breast.minutes) == ("left", None, 60)
    bottle = ok(kind="feeding", feeding_method="bottle", breast_side="left", amount_ml=120)
    assert (bottle.breast_side, bottle.amount_ml) == (None, 120)
    assert "feeding_method" in bad(kind="feeding")
    assert "amount_ml" in bad(kind="feeding", feeding_method="bottle", amount_ml=5000)


def test_each_kind_needs_its_own_field_and_drops_the_others():
    assert ok(kind="diaper", diaper="wet", mood="happy", ended_at=NOW).mood is None
    assert ok(kind="diaper", diaper="wet", ended_at=NOW).ended_at is None  # a diaper has no length
    assert "diaper" in bad(kind="diaper")
    assert "mood" in bad(kind="mood", mood="angry")
    assert "note" in bad(kind="health", note="   ")
    assert ok(kind="health", note="  slight fever, called the nurse ").note == "slight fever, called the nurse"
    assert "kind" in bad(kind="bath")


def test_times_must_be_real_and_lengths_sensible():
    assert "future" in bad(kind="diaper", diaper="wet", started_at=NOW + timedelta(hours=1))
    assert ok(kind="diaper", diaper="wet", started_at=NOW + timedelta(minutes=5))  # phone clock a bit ahead
    assert "born" in bad(kind="diaper", diaper="wet", started_at=datetime(2026, 10, 1, tzinfo=timezone.utc))
    assert "after" in bad(kind="sleep", ended_at=NOW - timedelta(hours=2))
    assert "16 hours" in bad(kind="sleep", started_at=NOW - timedelta(hours=20), ended_at=NOW)
    assert "time zone" in bad(kind="play", started_at=datetime(2026, 12, 3, 10, 0))
    assert "500" in bad(kind="play", note="x" * 501)


def test_days_are_cut_at_the_parents_local_midnight():
    tz = ZoneInfo("Asia/Jerusalem")  # UTC+2 in December
    lo, hi = range_bounds(date(2026, 12, 3), date(2026, 12, 3), tz)
    assert lo == datetime(2026, 12, 2, 22, 0, tzinfo=timezone.utc) and hi - lo == timedelta(days=1)
    assert local_day(datetime(2026, 12, 2, 23, 30, tzinfo=timezone.utc), tz) == date(2026, 12, 3)


def test_calendar_ranges_are_ordered_and_at_most_62_days():
    check_range(date(2026, 12, 1), date(2027, 1, 31))
    with pytest.raises(CareInputError):
        check_range(date(2026, 12, 2), date(2026, 12, 1))
    with pytest.raises(CareInputError):
        check_range(date(2026, 12, 1), date(2027, 2, 1))


def test_day_totals_count_feedings_diapers_sleep_and_activities():
    entries = [
        ok(kind="feeding", feeding_method="breast"),
        ok(kind="feeding", feeding_method="bottle", amount_ml=100),
        ok(kind="diaper", diaper="dirty"),
        ok(kind="sleep", started_at=NOW - timedelta(minutes=95), ended_at=NOW - timedelta(minutes=5)),
        ok(kind="sleep"),  # still asleep: no length yet
    ]
    s = day_summary(entries, activities=2)
    assert (s.feedings, s.diapers, s.sleep_minutes, s.activities) == (2, 1, 90, 2)
