"""Calendar arithmetic for handlers, computed here and not by a model: weekdays, ISO weeks, local days in a time
zone, weekly cutoffs. Models get these wrong (a check expecting the week of 2026-01-20 as W03; an app sending W05),
so handlers call these instead of counting days themselves.

Every function takes aware datetimes (a naive one is taken as UTC) and returns dates in the given time zone.
"""
from __future__ import annotations

import re
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

WEEKDAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


def weekday(day) -> int:
    """0 for Monday ... 6 for Sunday, from 0-6, "tue", "Tuesday" or "TUE"."""
    if isinstance(day, int) and 0 <= day <= 6:
        return day
    s = str(day).strip().lower()[:3]
    if s not in WEEKDAYS:
        raise ValueError(f"not a weekday: {day!r}")
    return WEEKDAYS.index(s)


def _zone(tz) -> ZoneInfo | timezone:
    return tz if isinstance(tz, (ZoneInfo, timezone)) else (timezone.utc if tz in (None, "", "UTC", "Z") else ZoneInfo(str(tz)))


def _aware(dt: datetime | str) -> datetime:
    if isinstance(dt, str):
        dt = datetime.fromisoformat(dt.replace("Z", "+00:00"))
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def local(dt: datetime | str, tz="UTC") -> datetime:
    """The same moment on the clock of time zone `tz` (e.g. "Europe/Dublin")."""
    return _aware(dt).astimezone(_zone(tz))


def local_date(dt: datetime | str, tz="UTC") -> date:
    """The calendar date at that moment in time zone `tz`."""
    return local(dt, tz).date()


def iso_week(d: date | datetime | str, tz="UTC") -> str:
    """ISO 8601 week, e.g. "2026-W04" (weeks start on Monday; week 1 holds the year's first Thursday)."""
    if isinstance(d, (datetime, str)) and not (isinstance(d, str) and len(d) == 10):
        d = local_date(d, tz)
    elif isinstance(d, str):
        d = date.fromisoformat(d)
    y, w, _ = d.isocalendar()
    return f"{y}-W{w:02d}"


def week_start(week: str, tz=None) -> date:
    """The Monday of an ISO week such as "2026-W04". (`tz` is accepted and not needed: a week names dates, not moments.)"""
    y, w = re.fullmatch(r"(\d{4})-W(\d{1,2})", week.strip()).groups()
    return date.fromisocalendar(int(y), int(w), 1)


def add_weeks(week: str, n: int) -> str:
    """The ISO week n weeks after (or before, n < 0) `week`."""
    return iso_week(week_start(week) + timedelta(weeks=n))


def next_weekday(day, after: datetime | str | date, tz="UTC", today_counts: bool = True) -> date:
    """The next date that falls on `day` ("tue"), from the local date of `after`; that date itself counts if it is
    that weekday and today_counts is True."""
    start = after if isinstance(after, date) and not isinstance(after, datetime) else local_date(after, tz)
    ahead = (weekday(day) - start.weekday()) % 7
    if ahead == 0 and not today_counts:
        ahead = 7
    return start + timedelta(days=ahead)


def at(d: date, hhmm: str = "00:00", tz="UTC") -> datetime:
    """The moment `hhmm` local time on date `d` in `tz`, as an aware datetime."""
    h, m = (int(x) for x in hhmm.strip().split(":")[:2])
    return datetime.combine(d, time(h, m), tzinfo=_zone(tz))


def cutoff_for(delivery: date, cutoff, tz="UTC") -> datetime:
    """When changes to the delivery on `delivery` close. `cutoff` is "sun 18:00" (the last Sunday on or before the
    delivery date, at 18:00 local), "18:00" (on the delivery date itself), or a timedelta before the delivery date's
    start (e.g. timedelta(hours=48))."""
    if isinstance(cutoff, timedelta):
        return at(delivery, "00:00", tz) - cutoff
    parts = str(cutoff).strip().split()
    if len(parts) == 1:
        return at(delivery, parts[0], tz)
    back = (delivery.weekday() - weekday(parts[0])) % 7
    return at(delivery - timedelta(days=back), parts[1], tz)


def first_open(now: datetime | str, day, cutoff, tz="UTC") -> date:
    """The first delivery date on weekday `day` whose cutoff has not passed at `now` (a change made at `now` applies
    to it). At the cutoff moment itself the delivery is closed."""
    now = _aware(now)
    d = next_weekday(day, now, tz)
    while cutoff_for(d, cutoff, tz) <= now:
        d += timedelta(days=7)
    return d


def days_between(earlier: datetime | str | date, later: datetime | str | date, tz="UTC") -> int:
    """Calendar days from the local date of `earlier` to that of `later` (same day: 0)."""
    a = earlier if isinstance(earlier, date) and not isinstance(earlier, datetime) else local_date(earlier, tz)
    b = later if isinstance(later, date) and not isinstance(later, datetime) else local_date(later, tz)
    return (b - a).days


def calendar_lines(start: date, weeks: int = 10) -> str:
    """A plain calendar, one ISO week per line, for prompts: models read weekdays and weeks from it."""
    monday = start - timedelta(days=start.weekday())
    out = []
    for i in range(weeks):
        m = monday + timedelta(weeks=i)
        out.append(f"{iso_week(m)}: " + ", ".join(f"{WEEKDAYS[k].capitalize()} {m + timedelta(days=k)}" for k in range(7)))
    return "\n".join(out)
