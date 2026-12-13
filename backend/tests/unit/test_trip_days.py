from datetime import date

import pytest

from app.domain.trips import enumerate_days


def test_range_is_inclusive():
    assert enumerate_days(date(2027, 3, 12), date(2027, 3, 15)) == [
        date(2027, 3, 12),
        date(2027, 3, 13),
        date(2027, 3, 14),
        date(2027, 3, 15),
    ]


def test_single_day_range():
    assert enumerate_days(date(2027, 3, 12), date(2027, 3, 12)) == [date(2027, 3, 12)]


def test_reverse_range_is_empty():
    assert enumerate_days(date(2027, 3, 15), date(2027, 3, 12)) == []


@pytest.mark.parametrize(
    ("start", "end"),
    [
        (date(2027, 3, 12), date(2027, 3, 15)),
        (date(2027, 3, 12), date(2027, 3, 12)),
        (date(2027, 1, 1), date(2027, 12, 31)),
    ],
)
def test_count_bounds_and_order(start, end):
    days = enumerate_days(start, end)
    assert len(days) == (end - start).days + 1
    assert days[0] == start
    assert days[-1] == end
    assert days == sorted(days)
    assert len(set(days)) == len(days)
