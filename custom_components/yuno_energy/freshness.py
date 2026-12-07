"""Freshness metadata for the hourly usage response."""

from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from .yuno_api.models import HourlyUsageDay

_DUBLIN = ZoneInfo("Europe/Dublin")
_HOUR = timedelta(hours=1)


def latest_completed_usage_hour(
    days: list[HourlyUsageDay], as_of: datetime
) -> datetime | None:
    """Find the newest unambiguous, completed hourly slot returned by Yuno."""
    cutoff = as_of.astimezone(UTC)
    for day in sorted(days, key=lambda item: item.date, reverse=True):
        if len(day.usage_kwh) != 24:
            continue
        midnight = datetime.combine(day.date, datetime.min.time(), tzinfo=_DUBLIN)
        for hour in range(23, -1, -1):
            local_start = midnight.replace(hour=hour)
            # The API supplies no offset/fold on clock-change days.
            if local_start.utcoffset() != local_start.replace(fold=1).utcoffset():
                continue
            start = local_start.astimezone(UTC)
            if start + _HOUR <= cutoff:
                return start
    return None
