from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import pytest
import voluptuous as vol

from homeassistant import config_entries
from homeassistant.config_entries import ConfigEntryState
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.radiation_monitor.const import DOMAIN
from custom_components.radiation_monitor.providers.base import Reading

NOW = datetime.now(timezone.utc)
READINGS = {
    "45": Reading("45", "Kunda", 51.5, NOW - timedelta(hours=1), 59.5, 26.5),
    "46": Reading("46", "Old", 40.0, NOW - timedelta(days=3)),
    "47": Reading("47", "Empty", None, None),
}


async def fake_fetch(self, http):
    return {k: Reading(**vars(v)) for k, v in READINGS.items()}


PATCH = "custom_components.radiation_monitor.providers.ee.EstoniaProvider.async_fetch"


class _Resp:
    status = 200

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def text(self):
        return "ok"


class _FlakySession:
    """Times out on the first n calls, then answers."""

    def __init__(self, failures):
        self.failures = failures
        self.calls = 0

    def get(self, *args, **kwargs):
        self.calls += 1
        if self.calls <= self.failures:
            raise TimeoutError
        return _Resp()


async def test_http_retries_once_after_timeout():
    from custom_components.radiation_monitor import api

    with patch.object(api, "RETRY_DELAY", 0):
        session = _FlakySession(failures=1)
        assert await api.HttpClient(session).get_text("https://example.invalid/x") == "ok"
        assert session.calls == 2

        session = _FlakySession(failures=5)
        with pytest.raises(api.SourceError, match="tried 2 times"):
            await api.HttpClient(session).get_text("https://example.invalid/x")
        assert session.calls == 2


async def test_config_flow_and_sensor(hass):
    with patch(PATCH, fake_fetch):
        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
        assert result["type"] is FlowResultType.FORM
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {"country": "EE"})
        assert result["step_id"] == "station"
        options = result["data_schema"].schema
        station_selector = [v for k, v in options.items() if str(k) == "station_id"][0]
        values = [o["value"] for o in station_selector.config["options"]]
        assert values == ["45"]  # stale and empty stations hidden
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"station_id": "45", "scan_interval": 1800}
        )
        assert result["type"] is FlowResultType.CREATE_ENTRY
        await hass.async_block_till_done()

        states = hass.states.async_all("sensor")
        assert len(states) == 1
        state = states[0]
        assert state.state == "51.5"
        assert state.attributes["unit_of_measurement"] == "nSv/h"
        assert state.attributes["status"] == "online"
        assert "device_class" not in state.attributes
        assert "Estonian" in state.attributes["attribution"]

        await hass.services.async_call(DOMAIN, "update_radiation_data", {"entity_id": state.entity_id}, blocking=True)


async def test_scan_interval_minimum(hass):
    with patch(PATCH, fake_fetch):
        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {"country": "EE"})
        with pytest.raises(vol.Invalid):
            await hass.config_entries.flow.async_configure(result["flow_id"], {"station_id": "45", "scan_interval": 300})


async def test_legacy_entry_raises_issue(hass):
    entry = MockConfigEntry(domain=DOMAIN, version=1, title="Radiation Tallinn",
                            data={"station_code": "EE20395 ", "station_name": "Tallinn", "scan_interval": 3600})
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.MIGRATION_ERROR
    issue = ir.async_get(hass).async_get_issue(DOMAIN, f"legacy_jrc_entry_{entry.entry_id}")
    assert issue is not None
    assert issue.translation_placeholders["code"] == "EE20395"


async def test_source_down_marks_unavailable_then_keeps_last_value(hass):
    from custom_components.radiation_monitor.api import SourceError
    entry = MockConfigEntry(domain=DOMAIN, version=2, title="Kunda",
                            data={"country": "EE", "station_id": "45", "station_name": "Kunda"},
                            options={"scan_interval": 1800}, unique_id="EE_45")
    entry.add_to_hass(hass)
    with patch(PATCH, fake_fetch):
        await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    coordinator = hass.data[DOMAIN][entry.entry_id]

    async def boom(self, http):
        raise SourceError("HTTP 503")

    with patch(PATCH, boom):
        coordinator.source._attempt_at = None  # pretend 30 min have passed
        await coordinator.async_refresh()
    assert coordinator.data["status"] == "unreachable"
    assert coordinator.data["value"] == 51.5


async def test_source_contacted_at_most_once_per_30_min(hass):
    """Timers, a second station, reloads, the service and setup retries share one call."""
    calls = []

    async def counting_fetch(self, http):
        calls.append(1)
        return await fake_fetch(self, http)

    entries = []
    for sid in ("45", "46"):
        entry = MockConfigEntry(domain=DOMAIN, version=2, title=sid,
                                data={"country": "EE", "station_id": sid, "station_name": sid},
                                options={"scan_interval": 60}, unique_id=f"EE_{sid}")
        entry.add_to_hass(hass)
        entries.append(entry)
    with patch(PATCH, counting_fetch):
        await hass.config_entries.async_setup(entries[0].entry_id)  # sets up both
        await hass.async_block_till_done()
        assert all(e.state is ConfigEntryState.LOADED for e in entries)
        coordinator = hass.data[DOMAIN][entries[0].entry_id]
        assert coordinator.update_interval.total_seconds() == 1800  # stored 60 s is clamped
        await coordinator.async_refresh()
        await hass.config_entries.async_reload(entries[0].entry_id)
        await hass.async_block_till_done()
        entity_id = hass.states.async_all("sensor")[0].entity_id
        await hass.services.async_call(DOMAIN, "update_radiation_data", {"entity_id": entity_id}, blocking=True)
        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
        await hass.config_entries.flow.async_configure(result["flow_id"], {"country": "EE"})
    assert len(calls) == 1


async def test_failed_call_is_not_retried_by_polling_within_30_min(hass):
    from custom_components.radiation_monitor.api import SourceError, get_country_source

    calls = []

    async def failing(self, http):
        calls.append(1)
        raise SourceError("no answer")

    source = get_country_source(hass, "EE")
    with patch(PATCH, failing):
        for _ in range(3):
            with pytest.raises(SourceError):
                await source.async_get()
    assert len(calls) == 1

