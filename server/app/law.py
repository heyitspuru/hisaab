from datetime import date, datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal

DEMO_TODAY = date(2026, 11, 30)
IST = timezone(timedelta(hours=5, minutes=30))
WAGE_DUE_DAYS = 15
COMPENSATION_FREE_DAYS = 16
COMPENSATION_RATE = Decimal("0.0005")
ENQUIRY_WORKING_DAYS = 7
RESOLUTION_DAYS = 15


def wage_due(closure: date) -> date:
    return closure + timedelta(days=WAGE_DUE_DAYS)


def delay_days(closure: date, until: date) -> int:
    return max(0, (until - closure).days - COMPENSATION_FREE_DAYS)


def compensation(unpaid: float, closure: date, until: date) -> float:
    amount = Decimal(str(unpaid)) * COMPENSATION_RATE * delay_days(closure, until)
    return float(amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def add_working_days(start: date, days: int) -> date:
    current = start
    while days:
        current += timedelta(days=1)
        if current.weekday() != 6:
            days -= 1
    return current


def enquiry_due(filed: date) -> date:
    return add_working_days(filed, ENQUIRY_WORKING_DAYS)


def resolution_due(filed: date) -> date:
    return filed + timedelta(days=RESOLUTION_DAYS)


def demo_now() -> str:
    clock = datetime.now(IST)
    return datetime.combine(DEMO_TODAY, clock.timetz()).isoformat(timespec="milliseconds")
