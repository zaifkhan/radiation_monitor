"""Shared types and helpers for the national radiation data providers.

This module deliberately has no Home Assistant imports so the parsers can be
unit-tested on their own.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Awaitable, Callable, Protocol
from zoneinfo import ZoneInfo


@dataclass
class Reading:
    """Latest reading of one station, normalised to nSv/h."""

    station_id: str
    name: str
    value: float | None  # nSv/h
    measured_at: datetime | None  # aware UTC datetime, None if the source gives none
    latitude: float | None = None
    longitude: float | None = None
    extra: dict[str, Any] = field(default_factory=dict)


class Http(Protocol):
    """Minimal HTTP interface the providers need (implemented with aiohttp)."""

    async def get_json(self, url: str, params: dict | None = None, timeout: int = 30) -> Any: ...

    async def get_text(self, url: str, params: dict | None = None, timeout: int = 30) -> str: ...


class Provider:
    """Base class for one country's data source."""

    country: str = ""  # ISO 3166-1 alpha-2
    country_name: str = ""
    attribution: str = ""
    # True if the source does not publish a measurement time for the latest value.
    timestamp_unknown: bool = False
    # True if the source needs one request per station; async_fetch then
    # accepts station_ids to limit the work to configured stations.
    fetches_per_station: bool = False

    async def async_fetch(self, http: Http) -> dict[str, Reading]:
        """Return the latest reading of every station, keyed by station id."""
        raise NotImplementedError


def to_float(value: Any) -> float | None:
    """Parse numbers that may arrive as strings, with comma decimals or units."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip().replace(",", ".")
    if not text or text.lower() in ("null", "none", "nan", "-"):
        return None
    # Strip a trailing unit such as "0.060 µSv/h".
    text = text.split()[0]
    try:
        return float(text)
    except ValueError:
        return None


def micro_to_nano(value: float | None) -> float | None:
    """Convert µSv/h to nSv/h."""
    return None if value is None else round(value * 1000.0, 3)


def parse_iso_utc(value: Any) -> datetime | None:
    """Parse an ISO 8601 timestamp; naive values are treated as UTC."""
    if not isinstance(value, str) or not value.strip():
        return None
    text = value.strip().replace(" UTC", "").replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(text)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def parse_local(value: Any, fmt: str, tz: str) -> datetime | None:
    """Parse a naive local timestamp in the given IANA zone and return UTC."""
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        dt = datetime.strptime(value.strip(), fmt)
    except ValueError:
        return None
    return dt.replace(tzinfo=ZoneInfo(tz)).astimezone(timezone.utc)


def from_unix(value: Any, millis: bool = False) -> datetime | None:
    """Convert a unix timestamp (seconds or milliseconds) to aware UTC."""
    number = to_float(value)
    if number is None:
        return None
    if millis:
        number /= 1000.0
    return datetime.fromtimestamp(number, tz=timezone.utc)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def is_recent(reading: Reading, max_age: timedelta, now: datetime | None = None) -> bool:
    """True if a reading has a value and, when its time is known, is not older than max_age."""
    if reading.value is None:
        return False
    if reading.measured_at is None:
        return True
    return (now or utcnow()) - reading.measured_at <= max_age


FetchFn = Callable[[Http], Awaitable[dict[str, Reading]]]
