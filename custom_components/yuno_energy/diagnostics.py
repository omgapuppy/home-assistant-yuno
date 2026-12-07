"""Privacy-safe Yuno Energy integration diagnostics."""

from datetime import datetime
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import DOMAIN
from .coordinator import YunoEnergyCoordinator


def _timestamp(value: object) -> str | None:
    return value.isoformat() if isinstance(value, datetime) else None


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry
) -> dict[str, Any]:
    """Report only allowlisted freshness metadata, never entry or usage data."""
    coordinator: YunoEnergyCoordinator | None = hass.data.get(DOMAIN, {}).get(entry.entry_id)
    data = (coordinator.data or {}) if coordinator is not None else {}
    return {
        "last_poll_succeeded": (
            coordinator.last_update_success if coordinator is not None else None
        ),
        "last_successful_poll": _timestamp(data.get("last_update")),
        "latest_completed_usage_hour": _timestamp(data.get("latest_completed_usage_hour")),
    }
