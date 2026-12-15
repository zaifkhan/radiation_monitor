"""HTTP client and per-country cache shared by all config entries."""
from __future__ import annotations

import asyncio
import json
import logging
from datetime import datetime
from typing import Any

import aiohttp

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_create_clientsession

from .const import (
    DOMAIN,
    MIN_FETCH_GAP,
    REQUEST_TIMEOUT,
    RETRY_ATTEMPTS,
    RETRY_DELAY,
    SETUP_RETRY_AFTER_FAILURE,
)
from .providers import PROVIDER_CLASSES, Provider, Reading
from .providers.base import utcnow

_LOGGER = logging.getLogger(__name__)


class SourceError(Exception):
    """Raised when a data source cannot be reached or returns unusable data."""


class HttpClient:
    """Thin aiohttp wrapper implementing the providers' Http protocol."""

    def __init__(self, session: aiohttp.ClientSession) -> None:
        self._session = session
        # No custom User-Agent: Home Assistant's shared session sends its standard one.
        self._headers = {"Accept": "application/json, text/xml, */*"}

    async def _get(self, url: str, params: dict | None, timeout: int) -> str:
        """GET with one retry: some sources occasionally stall on a request."""
        host = url.split("/")[2]
        last_err: Exception | None = None
        for attempt in range(1, RETRY_ATTEMPTS + 1):
            try:
                async with self._session.get(
                    url,
                    params=params,
                    headers=self._headers,
                    timeout=aiohttp.ClientTimeout(total=timeout),
                ) as resp:
                    if resp.status != 200:
                        raise SourceError(f"HTTP {resp.status} from {resp.url.host}")
                    return await resp.text()
            except (asyncio.TimeoutError, aiohttp.ClientError) as err:
                last_err = err
                if attempt < RETRY_ATTEMPTS:
                    _LOGGER.debug("No answer from %s (attempt %s), retrying", host, attempt)
                    await asyncio.sleep(RETRY_DELAY)
        if isinstance(last_err, asyncio.TimeoutError):
            raise SourceError(
                f"no answer from {host} within {timeout} s, tried {RETRY_ATTEMPTS} times "
                "(server down, slow, or not reachable from this network)"
            ) from last_err
        raise SourceError(f"{type(last_err).__name__} contacting {host}: {last_err}") from last_err

    async def get_text(self, url: str, params: dict | None = None, timeout: int = REQUEST_TIMEOUT) -> str:
        return await self._get(url, params, timeout)

    async def get_json(self, url: str, params: dict | None = None, timeout: int = REQUEST_TIMEOUT) -> Any:
        text = await self._get(url, params, timeout)
        try:
            return json.loads(text)
        except ValueError as err:
            raise SourceError(f"Invalid JSON from {url.split('/')[2]}") from err


class CountrySource:
    """Contacts one country's source at most once per MIN_FETCH_GAP.

    Every caller (station timers, reloads, setup retries, the refresh service,
    the setup flow) goes through async_get, so the gap cannot be bypassed.
    """

    def __init__(self, hass: HomeAssistant, provider: Provider) -> None:
        self.hass = hass
        self.provider = provider
        self._lock = asyncio.Lock()
        self._data: dict[str, Reading] | None = None
        self._error: SourceError | None = None
        self._attempt_at: datetime | None = None
        # Per-station sources: full station listing for the setup flow.
        self._listing: dict[str, Reading] | None = None
        self._listing_error: SourceError | None = None
        self._listing_at: datetime | None = None
        # Stations configured by entries; used by per-station sources.
        self.wanted: set[str] = set()

    async def async_get(self, all_stations: bool = False) -> dict[str, Reading]:
        """Latest readings; all_stations=True lists every station (setup only)."""
        async with self._lock:
            if self.provider.fetches_per_station:
                if all_stations:
                    return await self._get_listing()
                return await self._get_wanted()
            return await self._get_country(all_stations)

    def _blocked(self, last: datetime | None, error: SourceError | None, setup: bool) -> bool:
        if last is None:
            return False
        age = utcnow() - last
        if setup and error is not None:
            return age < SETUP_RETRY_AFTER_FAILURE
        return age < MIN_FETCH_GAP

    async def _get_country(self, setup: bool) -> dict[str, Reading]:
        if self._blocked(self._attempt_at, self._error, setup):
            if self._error is not None:
                raise self._error
            if self._data is not None:
                return self._data
        self._attempt_at = utcnow()
        try:
            self._data = await self._fetch(None)
        except SourceError as err:
            self._error = err
            raise
        self._error = None
        return self._data

    async def _get_wanted(self) -> dict[str, Reading]:
        wanted = sorted(self.wanted)
        if self._blocked(self._attempt_at, self._error, False):
            if self._error is not None:
                raise self._error
            if self._data is not None:
                # A station added since the last call is fetched once, on its own.
                missing = [s for s in wanted if s not in self._data]
                if missing:
                    self._data = {**self._data, **await self._fetch(missing)}
                return self._data
        self._attempt_at = utcnow()
        try:
            self._data = await self._fetch(wanted)
        except SourceError as err:
            self._error = err
            raise
        self._error = None
        return self._data

    async def _get_listing(self) -> dict[str, Reading]:
        if self._blocked(self._listing_at, self._listing_error, True):
            if self._listing_error is not None:
                raise self._listing_error
            if self._listing is not None:
                return self._listing
        self._listing_at = utcnow()
        try:
            self._listing = await self._fetch(None)
        except SourceError as err:
            self._listing_error = err
            raise
        self._listing_error = None
        return self._listing

    async def _fetch(self, station_ids: list[str] | None) -> dict[str, Reading]:
        http = HttpClient(_session(self.hass))
        try:
            if self.provider.fetches_per_station:
                return await self.provider.async_fetch(http, station_ids)
            return await self.provider.async_fetch(http)
        except SourceError:
            raise
        except Exception as err:  # parser problems: surface as a source error
            raise SourceError(f"Unexpected data from {self.provider.country_name}: {err}") from err


def _session(hass: HomeAssistant) -> aiohttp.ClientSession:
    """One session for all sources, with no cookie jar.

    Some sources set load-balancer cookies; discarding them keeps successive
    requests from being linked by cookie. Home Assistant closes the session on stop.
    """
    store = hass.data.setdefault(DOMAIN, {})
    if "session" not in store:
        store["session"] = async_create_clientsession(hass, cookie_jar=aiohttp.DummyCookieJar())
    return store["session"]


def get_country_source(hass: HomeAssistant, country: str) -> CountrySource:
    """Return the shared CountrySource for a country, creating it on first use."""
    sources: dict[str, CountrySource] = hass.data.setdefault(DOMAIN, {}).setdefault("sources", {})
    if country not in sources:
        sources[country] = CountrySource(hass, PROVIDER_CLASSES[country]())
    return sources[country]
