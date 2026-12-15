"""The Radiation Monitor integration.

Reads ambient gamma dose rates from national radiation monitoring networks.
Version 2 replaced the JRC REMap source, which now requires a captcha-bound
token and is not open to third parties.
"""
from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.typing import ConfigType
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import SourceError, get_country_source
from .const import (
    CONF_COUNTRY,
    CONF_SCAN_INTERVAL,
    CONF_STATION_CODE,
    CONF_STATION_ID,
    CONF_STATION_NAME,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    ISSUE_LEGACY_ENTRY,
    MIN_SCAN_INTERVAL,
    PLATFORMS,
    STALE_AFTER,
)
from .providers.base import utcnow

_LOGGER = logging.getLogger(__name__)

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Set up the integration (services are registered once, for its lifetime)."""
    hass.data.setdefault(DOMAIN, {})
    from .services import async_setup_services

    await async_setup_services(hass)
    return True


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Version 1 entries point at the retired JRC source and cannot be converted.

    Station codes differ between JRC and the national networks, so we raise a
    repair issue asking the user to remove the entry and add the station again.
    """
    if entry.version == 1:
        ir.async_create_issue(
            hass,
            DOMAIN,
            f"{ISSUE_LEGACY_ENTRY}_{entry.entry_id}",
            is_fixable=False,
            is_persistent=False,
            severity=ir.IssueSeverity.ERROR,
            translation_key=ISSUE_LEGACY_ENTRY,
            translation_placeholders={
                "title": entry.title,
                "code": str(entry.data.get(CONF_STATION_CODE, "?")).strip(),
            },
        )
        _LOGGER.error(
            "Radiation Monitor: '%s' uses the retired JRC REMap source. Remove it and "
            "add the station again from its national network",
            entry.title,
        )
        return False
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up one station from a config entry."""
    coordinator = RadiationUpdateCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_reload_on_options_change))
    return True


async def _async_reload_on_options_change(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        coordinator = hass.data[DOMAIN].pop(entry.entry_id, None)
        if coordinator is not None:
            coordinator.source.wanted.discard(coordinator.station_id)
    return unload_ok


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Clear the legacy-entry repair issue when the user removes the old entry."""
    ir.async_delete_issue(hass, DOMAIN, f"{ISSUE_LEGACY_ENTRY}_{entry.entry_id}")


def _scan_interval(entry: ConfigEntry) -> int:
    value = entry.options.get(
        CONF_SCAN_INTERVAL, entry.data.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
    )
    try:
        return max(int(value), MIN_SCAN_INTERVAL)
    except (TypeError, ValueError):
        return DEFAULT_SCAN_INTERVAL


class RadiationUpdateCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Polls one station's national network."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.entry = entry
        self.country: str = entry.data[CONF_COUNTRY]
        self.station_id: str = str(entry.data[CONF_STATION_ID]).strip()
        self.station_name: str = entry.data.get(CONF_STATION_NAME, self.station_id)
        self.source = get_country_source(hass, self.country)
        self.source.wanted.add(self.station_id)
        self._last_status: str | None = None
        super().__init__(
            hass,
            _LOGGER,
            name=f"Radiation {self.country} {self.station_name}",
            update_interval=timedelta(seconds=_scan_interval(entry)),
        )

    @property
    def attribution(self) -> str:
        return self.source.provider.attribution

    def _log_status(self, status: str, message: str, level: int) -> None:
        """Log on state change only; repeats drop to DEBUG."""
        if status == "online":
            if self._last_status not in (None, "online"):
                _LOGGER.info("Radiation Monitor: %s recovered", self.station_name)
        elif status != self._last_status:
            _LOGGER.log(level, message)
        else:
            _LOGGER.debug(message)
        self._last_status = status

    def _degrade(self, status: str, message: str, level: int) -> dict[str, Any]:
        """Keep the last value (flagged) if we have one, otherwise mark unavailable."""
        self._log_status(status, message, level)
        if self.data and self.data.get("value") is not None:
            return {**self.data, "status": status, "is_stale": True}
        raise UpdateFailed(message)

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            readings = await self.source.async_get()
        except SourceError as err:
            return self._degrade(
                "unreachable",
                f"Radiation Monitor: {self.source.provider.country_name} source unavailable "
                f"for {self.station_name}: {err}",
                logging.WARNING,
            )

        reading = readings.get(self.station_id)
        if reading is None:
            return self._degrade(
                "offline",
                f"Radiation Monitor: station {self.station_name} ({self.station_id}) is not "
                f"in the {self.source.provider.country_name} feed",
                logging.WARNING,
            )
        if reading.value is None:
            return self._degrade(
                "no_data",
                f"Radiation Monitor: station {self.station_name} ({self.station_id}) has no value",
                logging.WARNING,
            )

        status = "online"
        is_stale = False
        if reading.measured_at is not None and utcnow() - reading.measured_at > STALE_AFTER:
            status, is_stale = "stale", True
            self._log_status(
                status,
                f"Radiation Monitor: newest reading for {self.station_name} is from "
                f"{reading.measured_at.isoformat()}, treating as stale",
                logging.WARNING,
            )
        else:
            self._log_status(status, "", logging.DEBUG)

        return {
            "value": round(reading.value, 1),
            "measured_at": reading.measured_at.isoformat() if reading.measured_at else None,
            "latitude": reading.latitude,
            "longitude": reading.longitude,
            "status": status,
            "is_stale": is_stale,
            "extra": reading.extra,
        }
