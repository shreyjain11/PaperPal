"""Natural language time parser — no external dependencies."""

import calendar
import re
from datetime import datetime, timedelta

_RELATIVE_RE = re.compile(
    r"^(?P<n>\d+)\s*(?P<u>m|min|mins|minutes?|h|hr|hrs|hours?|d|days?|w|weeks?)$",
    re.IGNORECASE,
)

_UNIT: dict[str, str] = {}
for _k, _v in {
    "minutes": ("m", "min", "mins", "minute", "minutes"),
    "hours": ("h", "hr", "hrs", "hour", "hours"),
    "days": ("d", "day", "days"),
    "weeks": ("w", "week", "weeks"),
}.items():
    for _alias in _v:
        _UNIT[_alias] = _k

_DAYS = {d.lower(): i for i, d in enumerate(calendar.day_name)}

_TIME_FMTS = ("%I%p", "%I:%M%p", "%I %p", "%I:%M %p", "%H:%M")


def _parse_clock(s: str) -> tuple[int, int] | None:
    for fmt in _TIME_FMTS:
        try:
            t = datetime.strptime(s.strip(), fmt)
            return t.hour, t.minute
        except ValueError:
            continue
    return None


def parse_time(text: str) -> datetime | None:
    """Parse a natural-language time string into an absolute datetime."""
    text = text.strip().lower()

    m = _RELATIVE_RE.match(text)
    if m:
        unit = _UNIT.get(m.group("u").lower())
        if unit:
            return datetime.now() + timedelta(**{unit: int(m.group("n"))})

    if text.startswith("tomorrow"):
        rest = text[len("tomorrow"):].strip()
        base = datetime.now() + timedelta(days=1)
        clock = _parse_clock(rest) if rest else None
        h, mi = clock if clock else (9, 0)
        return base.replace(hour=h, minute=mi, second=0, microsecond=0)

    if text.startswith("today"):
        rest = text[len("today"):].strip()
        base = datetime.now()
        clock = _parse_clock(rest) if rest else None
        if clock:
            h, mi = clock
            target = base.replace(hour=h, minute=mi, second=0, microsecond=0)
            return target if target > datetime.now() else target + timedelta(days=1)
        return base.replace(hour=23, minute=59, second=0, microsecond=0)

    for day_name, day_idx in _DAYS.items():
        if text.startswith(day_name):
            rest = text[len(day_name):].strip()
            now = datetime.now()
            days_ahead = (day_idx - now.weekday()) % 7 or 7
            base = now + timedelta(days=days_ahead)
            clock = _parse_clock(rest) if rest else None
            h, mi = clock if clock else (9, 0)
            return base.replace(hour=h, minute=mi, second=0, microsecond=0)

    clock = _parse_clock(text)
    if clock:
        h, mi = clock
        target = datetime.now().replace(hour=h, minute=mi, second=0, microsecond=0)
        return target if target > datetime.now() else target + timedelta(days=1)

    return None
