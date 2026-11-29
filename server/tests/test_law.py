from datetime import date

import pytest

from app.law import compensation, enquiry_due, resolution_due


@pytest.mark.parametrize(
    ("unpaid", "closure", "until", "expected"),
    [
        (3600, date(2026, 10, 21), date(2026, 11, 30), 43.20),
        (3600, date(2026, 10, 21), date(2026, 11, 6), 0.0),
        (3600, date(2026, 10, 21), date(2026, 11, 7), 1.80),
        (1800, date(2026, 11, 7), date(2026, 11, 17), 0.0),
        (2700, date(2026, 10, 24), date(2026, 11, 30), 28.35),
        (3333, date(2026, 10, 1), date(2026, 10, 18), 1.67),
        (4200, date(2026, 10, 17), date(2026, 11, 30), 58.80),
        (0, date(2026, 10, 1), date(2026, 11, 30), 0.0),
    ],
)
def test_compensation_counts_each_day_after_day_16_at_005_percent(unpaid, closure, until, expected):
    assert compensation(unpaid, closure, until) == expected


def test_compensation_is_never_negative_when_paid_early():
    assert compensation(3600, date(2026, 11, 20), date(2026, 11, 22)) == 0.0


@pytest.mark.parametrize(
    ("filed", "enquiry", "resolution"),
    [
        (date(2026, 11, 30), date(2026, 12, 8), date(2026, 12, 15)),
        (date(2026, 11, 28), date(2026, 12, 7), date(2026, 12, 13)),
        (date(2026, 11, 10), date(2026, 11, 18), date(2026, 11, 25)),
    ],
)
def test_enquiry_skips_sundays_and_resolution_counts_calendar_days(filed, enquiry, resolution):
    assert enquiry_due(filed) == enquiry
    assert resolution_due(filed) == resolution
