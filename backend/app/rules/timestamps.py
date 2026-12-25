"""BR-04 / BR-05 timestamp parsing and billing-period checks."""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta, timezone

# YYYY-MM-DDTHH:MM:SS[.frac][Z|±HH:MM]
_TS_RE = re.compile(
    r"^(?P<y>\d{4})-(?P<m>\d{2})-(?P<d>\d{2})"
    r"T(?P<H>\d{2}):(?P<M>\d{2}):(?P<S>\d{2})"
    r"(?P<frac>\.\d+)?"
    r"(?P<tz>Z|[+-]\d{2}:\d{2})?$"
)


def parse_timestamp(raw: str) -> datetime | None:
    """Return an aware UTC datetime, or None if the value is INVALID_TIMESTAMP."""
    text = raw.strip()
    match = _TS_RE.match(text)
    if not match:
        return None
    try:
        year = int(match.group("y"))
        month = int(match.group("m"))
        day = int(match.group("d"))
        hour = int(match.group("H"))
        minute = int(match.group("M"))
        second = int(match.group("S"))
        frac = match.group("frac")
        micro = 0
        if frac:
            digits = frac[1:]
            micro = int((digits + "000000")[:6])
        naive = datetime(year, month, day, hour, minute, second, micro)
    except ValueError:
        return None

    tz = match.group("tz")
    if tz is None or tz == "Z":
        aware = naive.replace(tzinfo=timezone.utc)
    else:
        sign = 1 if tz[0] == "+" else -1
        off_h = int(tz[1:3])
        off_m = int(tz[4:6])
        if off_h > 23 or off_m > 59:
            return None
        offset = timezone(sign * timedelta(hours=off_h, minutes=off_m))
        aware = naive.replace(tzinfo=offset)
    return aware.astimezone(timezone.utc)


def billing_window(billing_month: str) -> tuple[datetime, datetime]:
    """Inclusive start and exclusive end of the billing month in UTC."""
    year_s, month_s = billing_month.split("-")
    year = int(year_s)
    month = int(month_s)
    start = datetime(year, month, 1, tzinfo=timezone.utc)
    if month == 12:
        end = datetime(year + 1, 1, 1, tzinfo=timezone.utc)
    else:
        end = datetime(year, month + 1, 1, tzinfo=timezone.utc)
    return start, end


def in_billing_period(ts_utc: datetime, billing_month: str) -> bool:
    start, end = billing_window(billing_month)
    return start <= ts_utc < end


def month_dates(billing_month: str, days_in_month: int) -> list[date]:
    year_s, month_s = billing_month.split("-")
    start = date(int(year_s), int(month_s), 1)
    return [start + timedelta(days=i) for i in range(days_in_month)]
