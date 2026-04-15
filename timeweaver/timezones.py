from __future__ import annotations

from datetime import UTC, datetime, timedelta, tzinfo
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

ZERO = timedelta(0)
HOUR = timedelta(hours=1)

US_ZONE_OFFSETS = {
    "America/New_York": -5,
    "US/Eastern": -5,
    "America/Chicago": -6,
    "US/Central": -6,
    "America/Denver": -7,
    "US/Mountain": -7,
    "America/Los_Angeles": -8,
    "US/Pacific": -8,
}


def load_timezone(name: str) -> tzinfo:
    if name.upper() == "UTC":
        return UTC

    try:
        return ZoneInfo(name)
    except ZoneInfoNotFoundError:
        if name in US_ZONE_OFFSETS:
            return USTimeZone(name, US_ZONE_OFFSETS[name])
        raise


class USTimeZone(tzinfo):
    """Small US DST fallback for Windows installs without tzdata."""

    def __init__(self, name: str, standard_offset_hours: int) -> None:
        self.name = name
        self.standard_offset = timedelta(hours=standard_offset_hours)

    def tzname(self, dt: datetime | None) -> str:
        return self.name

    def utcoffset(self, dt: datetime | None) -> timedelta:
        return self.standard_offset + self.dst(dt)

    def dst(self, dt: datetime | None) -> timedelta:
        if dt is None:
            return ZERO

        start, end = _us_dst_range(dt.year)
        naive = dt.replace(tzinfo=None)

        if start + HOUR <= naive < end - HOUR:
            return HOUR
        if end - HOUR <= naive < end:
            return ZERO if getattr(dt, "fold", 0) else HOUR
        if start <= naive < start + HOUR:
            return HOUR if getattr(dt, "fold", 0) else ZERO
        return ZERO


def _us_dst_range(year: int) -> tuple[datetime, datetime]:
    start = _first_sunday_on_or_after(datetime(year, 3, 8, 2))
    end = _first_sunday_on_or_after(datetime(year, 11, 1, 2))
    return start, end


def _first_sunday_on_or_after(dt: datetime) -> datetime:
    days_to_go = 6 - dt.weekday()
    if days_to_go:
        dt += timedelta(days=days_to_go)
    return dt
