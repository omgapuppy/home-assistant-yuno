"""Tests for usage freshness and safe public diagnostics."""

from datetime import UTC, date, datetime
from types import SimpleNamespace
from typing import Any

import pytest

from custom_components.yuno_energy.const import DOMAIN
from custom_components.yuno_energy.diagnostics import async_get_config_entry_diagnostics
from custom_components.yuno_energy.freshness import latest_completed_usage_hour
from custom_components.yuno_energy.sensor import SENSORS, YunoEnergySensor
from custom_components.yuno_energy.yuno_api.models import HourlyUsageDay


def _day(day: date, hours: int = 24) -> HourlyUsageDay:
    return HourlyUsageDay(day, [0.0] * hours, [], [], None, None)


def test_latest_usage_ignores_response_order_future_and_incomplete_day_shape() -> None:
    now = datetime(2026, 12, 7, 11, 45, tzinfo=UTC)
    days = [
        _day(date(2026, 12, 6)),
        _day(date(2026, 12, 8)),
        _day(date(2026, 12, 7)),
    ]
    assert latest_completed_usage_hour(days, now) == datetime(2026, 12, 7, 10, tzinfo=UTC)
    assert latest_completed_usage_hour([_day(date(2026, 12, 7), 12)], now) is None
    assert latest_completed_usage_hour([], now) is None
    assert latest_completed_usage_hour(days[:1], now) == datetime(2026, 12, 6, 23, tzinfo=UTC)


@pytest.mark.parametrize(
    ("day", "expected"),
    [
        (date(2026, 3, 29), datetime(2026, 3, 29, 0, tzinfo=UTC)),
        (date(2026, 10, 25), datetime(2026, 10, 24, 23, tzinfo=UTC)),
    ],
)
def test_latest_usage_skips_ambiguous_clock_change_hour(day: date, expected: datetime) -> None:
    now = datetime.combine(day, datetime.min.time(), tzinfo=UTC).replace(hour=1)
    assert latest_completed_usage_hour([_day(day)], now) == expected


async def test_diagnostics_and_timestamps_keep_last_success_without_leaking_data() -> None:
    latest = datetime(2026, 12, 6, 23, tzinfo=UTC)
    poll = datetime(2026, 12, 7, 11, tzinfo=UTC)
    coordinator: Any = SimpleNamespace(
        data={
            "last_update": poll,
            "latest_completed_usage_hour": latest,
            "raw_usage": "must not leak",
            "session_token": "must not leak",
        },
        last_update_success=False,
        config_entry=None,
    )
    hass: Any = SimpleNamespace(data={DOMAIN: {"test-id": coordinator}})
    entry: Any = SimpleNamespace(entry_id="test-id", data={"account": "must not leak"})
    assert await async_get_config_entry_diagnostics(hass, entry) == {
        "last_poll_succeeded": False,
        "last_successful_poll": poll.isoformat(),
        "latest_completed_usage_hour": latest.isoformat(),
    }
    wanted = {"latest_completed_usage_hour": latest, "last_successful_poll": poll}
    for description in SENSORS:
        if description.key in wanted:
            sensor = YunoEnergySensor(coordinator, entry.entry_id, description)
            assert sensor.available
            assert sensor.native_value == wanted[description.key]
    no_coordinator: Any = SimpleNamespace(data={})
    assert await async_get_config_entry_diagnostics(no_coordinator, entry) == {
        "last_poll_succeeded": None,
        "last_successful_poll": None,
        "latest_completed_usage_hour": None,
    }
