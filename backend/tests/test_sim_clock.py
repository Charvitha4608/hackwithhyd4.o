"""SimClock (docs/CONTRACTS.md 12, AGENTS.md 5.9): pure, fixed IST offset, Day 12 = Sun 6 Dec."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from app.config import IST, SimClock

START = date(2026, 11, 25)
PLUS_0530 = timezone(timedelta(hours=5, minutes=30))


@pytest.fixture
def clock() -> SimClock:
    return SimClock(START)


def test_day_1_is_25_nov_2026_at_18_ist(clock: SimClock) -> None:
    day1 = clock.at_day(1)
    assert day1 == datetime(2026, 11, 25, 18, 0, tzinfo=PLUS_0530)
    assert day1.isoformat() == "2026-11-25T18:00:00+05:30"
    assert day1.utcoffset() == timedelta(hours=5, minutes=30)


def test_day_12_is_sunday_6_dec(clock: SimClock) -> None:
    day12 = clock.at_day(12)
    assert day12.date() == date(2026, 12, 6)
    assert day12.weekday() == 6  # Sunday
    assert (day12.hour, day12.minute) == (18, 0)


@pytest.mark.parametrize(
    ("n", "expected"),
    [(5, date(2026, 11, 29)), (21, date(2026, 12, 15)), (40, date(2027, 1, 3))],
)
def test_documented_days(clock: SimClock, n: int, expected: date) -> None:
    assert clock.at_day(n).date() == expected


def test_day_of_round_trips(clock: SimClock) -> None:
    for n in range(1, 61):
        assert clock.day_of(clock.at_day(n)) == n


def test_day_of_uses_the_ist_calendar_date(clock: SimClock) -> None:
    # 20:00 UTC on 25 Nov is 01:30 IST on 26 Nov = Day 2
    assert clock.day_of(datetime(2026, 11, 25, 20, 0, tzinfo=timezone.utc)) == 2
    assert clock.day_of(datetime(2026, 11, 25, 0, 0, tzinfo=IST)) == 1


@pytest.mark.parametrize("n", [0, -1])
def test_day_must_be_at_least_1(clock: SimClock, n: int) -> None:
    with pytest.raises(ValueError):
        clock.at_day(n)


def test_bad_inputs_are_rejected(clock: SimClock) -> None:
    with pytest.raises(TypeError):
        clock.at_day(1.5)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        clock.day_of(datetime(2026, 11, 25, 18, 0))  # naive
    with pytest.raises(ValueError):
        clock.day_of(datetime(2026, 11, 24, 18, 0, tzinfo=IST))  # before Day 1
    with pytest.raises(TypeError):
        SimClock(datetime(2026, 11, 25, 18, 0))  # type: ignore[arg-type]


