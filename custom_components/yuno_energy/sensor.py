"""Sensors for the Yuno Energy integration."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, cast

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CURRENCY_EURO, EntityCategory, UnitOfEnergy
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import YunoEnergyCoordinator
from .device import device_info_for_entry


def _daily_value(data: dict[str, Any], attr: str) -> float | None:
    latest = data.get("latest_daily")
    if latest is None:
        return None
    value = getattr(latest, attr)
    return float(value) if isinstance(value, (int, float)) else None


def _freshness_lag(data: dict[str, Any]) -> int | None:
    latest = data.get("latest_hourly")
    if latest is None:
        return None
    today = datetime.now().astimezone().date()
    latest_date: date = latest.date
    return (today - latest_date).days


@dataclass(frozen=True, kw_only=True)
class YunoSensorEntityDescription(SensorEntityDescription):
    """Description for a Yuno sensor."""

    value_fn: Callable[[dict[str, Any]], Any]


SENSORS = [
    YunoSensorEntityDescription(
        key="latest_completed_usage_hour",
        name="Latest completed usage hour",
        value_fn=lambda data: data.get("latest_completed_usage_hour"),
        device_class=SensorDeviceClass.TIMESTAMP,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    YunoSensorEntityDescription(
        key="last_successful_poll",
        name="Last successful poll",
        value_fn=lambda data: data.get("last_update"),
        device_class=SensorDeviceClass.TIMESTAMP,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    YunoSensorEntityDescription(
        key="latest_usage_date",
        name="Latest usage date",
        value_fn=lambda data: data["latest_hourly"].date if data.get("latest_hourly") else None,
    ),
    YunoSensorEntityDescription(
        key="latest_read_type",
        name="Latest read type",
        value_fn=lambda data: (
            data["latest_hourly"].read_type if data.get("latest_hourly") else None
        ),
    ),
    YunoSensorEntityDescription(
        key="yesterday_kwh",
        name="Yesterday usage",
        value_fn=lambda data: _daily_value(data, "usage_kwh"),
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL,
    ),
    YunoSensorEntityDescription(
        key="yesterday_usage_cost_eur",
        name="Yesterday usage cost",
        value_fn=lambda data: _daily_value(data, "usage_eur"),
        native_unit_of_measurement=CURRENCY_EURO,
        device_class=SensorDeviceClass.MONETARY,
        state_class=SensorStateClass.TOTAL,
    ),
    YunoSensorEntityDescription(
        key="yesterday_standing_charge_eur",
        name="Yesterday standing charge",
        value_fn=lambda data: _daily_value(data, "standing_charge_eur"),
        native_unit_of_measurement=CURRENCY_EURO,
        device_class=SensorDeviceClass.MONETARY,
        state_class=SensorStateClass.TOTAL,
    ),
    YunoSensorEntityDescription(
        key="days_returned",
        name="Days returned",
        value_fn=lambda data: data.get("days_returned"),
        state_class=SensorStateClass.MEASUREMENT,
    ),
    YunoSensorEntityDescription(
        key="data_freshness_lag",
        name="Data freshness lag",
        value_fn=_freshness_lag,
        native_unit_of_measurement="d",
        state_class=SensorStateClass.MEASUREMENT,
    ),
]


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Yuno Energy sensors."""
    coordinator: YunoEnergyCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        YunoEnergySensor(coordinator, entry.entry_id, description) for description in SENSORS
    )


class YunoEnergySensor(CoordinatorEntity[YunoEnergyCoordinator], SensorEntity):
    """A Yuno Energy sensor."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: YunoEnergyCoordinator,
        entry_id: str,
        description: YunoSensorEntityDescription,
    ) -> None:
        super().__init__(coordinator)
        self._description = description
        self.entity_description = description
        self._attr_unique_id = f"{entry_id}_{description.key}"
        self._attr_translation_key = description.key
        self._attr_name = cast(str | None, description.name)
        self._attr_device_info = device_info_for_entry(entry_id)
        self._attr_native_unit_of_measurement = description.native_unit_of_measurement
        self._attr_device_class = description.device_class
        self._attr_state_class = description.state_class
        self._attr_entity_category = description.entity_category

    @property
    def available(self) -> bool:
        """Keep the last observed diagnostic timestamps visible after a failed poll."""
        if self._description.device_class == SensorDeviceClass.TIMESTAMP:
            return self.coordinator.data is not None
        return super().available

    @property
    def native_value(self) -> Any:
        """Return sensor state."""
        if not self.coordinator.data:
            return None
        return self._description.value_fn(self.coordinator.data)
