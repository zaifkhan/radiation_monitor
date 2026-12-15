"""Sensor platform for Radiation Monitor."""
from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import RadiationUpdateCoordinator
from .const import (
    ATTR_COUNTRY,
    ATTR_IS_STALE,
    ATTR_LATITUDE,
    ATTR_LONGITUDE,
    ATTR_MEASURED_AT,
    ATTR_STATION_ID,
    ATTR_STATUS,
    DOMAIN,
)
from .providers import COUNTRY_NAMES


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator: RadiationUpdateCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([RadiationSensor(coordinator)])


class RadiationSensor(CoordinatorEntity[RadiationUpdateCoordinator], SensorEntity):
    """Ambient gamma dose rate at one station, in nSv/h.

    Home Assistant has no device class for radiation dose rate, so none is set;
    the unit and state class are what drive history and long-term statistics.
    """

    _attr_has_entity_name = True
    _attr_translation_key = "dose_rate"
    _attr_native_unit_of_measurement = "nSv/h"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 0
    _attr_icon = "mdi:radioactive"

    def __init__(self, coordinator: RadiationUpdateCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"radiation_{coordinator.country}_{coordinator.station_id}"
        self._attr_attribution = coordinator.attribution
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"{coordinator.country}_{coordinator.station_id}")},
            name=f"Radiation {coordinator.station_name}",
            manufacturer=coordinator.source.provider.attribution.removeprefix("Data: "),
            model=f"{COUNTRY_NAMES[coordinator.country]} monitoring station",
            entry_type=DeviceEntryType.SERVICE,
        )

    @property
    def native_value(self) -> float | None:
        data = self.coordinator.data
        return None if not data else data.get("value")

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        data = self.coordinator.data or {}
        attrs: dict[str, Any] = {
            ATTR_COUNTRY: self.coordinator.country,
            ATTR_STATION_ID: self.coordinator.station_id,
            ATTR_MEASURED_AT: data.get("measured_at"),
            ATTR_STATUS: data.get("status"),
            ATTR_IS_STALE: data.get("is_stale"),
        }
        if data.get("latitude") is not None and data.get("longitude") is not None:
            attrs[ATTR_LATITUDE] = data["latitude"]
            attrs[ATTR_LONGITUDE] = data["longitude"]
        return attrs
