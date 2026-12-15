"""Services for Radiation Monitor."""
from __future__ import annotations

import logging

import voluptuous as vol

from homeassistant.const import ATTR_ENTITY_ID
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import entity_registry as er

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

SERVICE_UPDATE_RADIATION_DATA = "update_radiation_data"

# Accepts entity_id from service data or from the UI "target" picker.
SERVICE_SCHEMA = vol.Schema({vol.Required(ATTR_ENTITY_ID): cv.entity_ids}, extra=vol.ALLOW_EXTRA)


async def async_setup_services(hass: HomeAssistant) -> None:
    """Register services once, for the lifetime of the integration."""
    if hass.services.has_service(DOMAIN, SERVICE_UPDATE_RADIATION_DATA):
        return

    async def async_update_radiation_data(call: ServiceCall) -> None:
        registry = er.async_get(hass)
        for entity_id in call.data[ATTR_ENTITY_ID]:
            entry = registry.async_get(entity_id)
            if not entry or entry.platform != DOMAIN:
                _LOGGER.error("%s is not a Radiation Monitor entity", entity_id)
                continue
            coordinator = hass.data.get(DOMAIN, {}).get(entry.config_entry_id)
            if coordinator is None:
                _LOGGER.error("%s is not loaded", entity_id)
                continue
            # Goes through the per-country limit: the source is contacted only if
            # its last call was at least 30 minutes ago; otherwise cached data is used.
            await coordinator.async_request_refresh()

    hass.services.async_register(
        DOMAIN,
        SERVICE_UPDATE_RADIATION_DATA,
        async_update_radiation_data,
        schema=SERVICE_SCHEMA,
    )
