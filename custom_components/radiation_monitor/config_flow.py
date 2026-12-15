"""Config flow for Radiation Monitor: pick a country, then a station."""
from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

from .api import SourceError, get_country_source
from .const import (
    CONF_COUNTRY,
    CONF_SCAN_INTERVAL,
    CONF_STATION_ID,
    CONF_STATION_NAME,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    LIST_MAX_AGE,
    MAX_SCAN_INTERVAL,
    MIN_SCAN_INTERVAL,
)
from .providers import COUNTRY_NAMES
from .providers.base import Reading, is_recent

_LOGGER = logging.getLogger(__name__)

SCAN_INTERVAL_VALIDATOR = vol.All(
    vol.Coerce(int), vol.Range(min=MIN_SCAN_INTERVAL, max=MAX_SCAN_INTERVAL)
)


class RadiationMonitorConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Radiation Monitor."""

    VERSION = 2

    def __init__(self) -> None:
        self._country: str | None = None
        self._stations: dict[str, Reading] = {}

    async def async_step_user(self, user_input: dict[str, Any] | None = None):
        """Step 1: choose a country."""
        if user_input is not None:
            self._country = user_input[CONF_COUNTRY]
            return await self.async_step_station()

        options = [
            SelectOptionDict(value=code, label=name)
            for code, name in sorted(COUNTRY_NAMES.items(), key=lambda item: item[1])
        ]
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_COUNTRY): SelectSelector(
                        SelectSelectorConfig(options=options, mode=SelectSelectorMode.DROPDOWN)
                    )
                }
            ),
        )

    async def async_step_station(self, user_input: dict[str, Any] | None = None):
        """Step 2: choose a station from the country's live list."""
        assert self._country is not None
        errors: dict[str, str] = {}

        if user_input is not None:
            station_id = str(user_input[CONF_STATION_ID]).strip()
            reading = self._stations.get(station_id)
            if reading is None:
                errors["base"] = "invalid_station"
            else:
                await self.async_set_unique_id(f"{self._country}_{station_id}")
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=f"{reading.name} ({COUNTRY_NAMES[self._country]})",
                    data={
                        CONF_COUNTRY: self._country,
                        CONF_STATION_ID: station_id,
                        CONF_STATION_NAME: reading.name,
                    },
                    options={CONF_SCAN_INTERVAL: user_input[CONF_SCAN_INTERVAL]},
                )

        if not self._stations:
            try:
                readings = await get_country_source(self.hass, self._country).async_get(
                    all_stations=True
                )
            except SourceError as err:
                _LOGGER.warning("Radiation Monitor: cannot load stations for %s: %s", self._country, err)
                return self.async_abort(
                    reason="cannot_connect",
                    description_placeholders={"country": COUNTRY_NAMES[self._country]},
                )
            # Hide stations that report nothing or only old readings.
            self._stations = {
                sid: r for sid, r in readings.items() if is_recent(r, LIST_MAX_AGE)
            }
            if not self._stations:
                return self.async_abort(
                    reason="no_stations",
                    description_placeholders={"country": COUNTRY_NAMES[self._country]},
                )

        options = [
            SelectOptionDict(value=sid, label=f"{r.name} · {r.value:.0f} nSv/h")
            for sid, r in sorted(self._stations.items(), key=lambda item: item[1].name.casefold())
        ]
        return self.async_show_form(
            step_id="station",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_STATION_ID): SelectSelector(
                        SelectSelectorConfig(options=options, mode=SelectSelectorMode.DROPDOWN)
                    ),
                    vol.Required(
                        CONF_SCAN_INTERVAL, default=DEFAULT_SCAN_INTERVAL
                    ): SCAN_INTERVAL_VALIDATOR,
                }
            ),
            errors=errors,
            description_placeholders={
                "country": COUNTRY_NAMES[self._country],
                "count": str(len(self._stations)),
            },
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return RadiationMonitorOptionsFlow(config_entry)


class RadiationMonitorOptionsFlow(config_entries.OptionsFlow):
    """Adjust the update interval (the entry reloads automatically)."""

    def __init__(self, config_entry) -> None:
        # Stored by id: assigning self.config_entry is deprecated in recent HA.
        self._entry_id = config_entry.entry_id

    async def async_step_init(self, user_input: dict[str, Any] | None = None):
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)

        entry = self.hass.config_entries.async_get_entry(self._entry_id)
        current = entry.options.get(
            CONF_SCAN_INTERVAL, entry.data.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
        )
        current = max(int(current), MIN_SCAN_INTERVAL)
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {vol.Required(CONF_SCAN_INTERVAL, default=current): SCAN_INTERVAL_VALIDATOR}
            ),
        )
