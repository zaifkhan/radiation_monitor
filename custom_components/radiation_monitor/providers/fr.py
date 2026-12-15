"""France: ASNR Téléray network."""
from __future__ import annotations

from datetime import timedelta
from typing import Any

from .base import Provider, Reading, parse_iso_utc, to_float, utcnow

STATIONS_URL = "https://teleray.asnr.fr/api/stations"
MEASURES_URL = "https://teleray.asnr.fr/api/measures"
WINDOW = timedelta(minutes=90)


def _props(feature: dict[str, Any]) -> dict[str, Any]:
    return feature.get("properties") or {}


def parse_stations(payload: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Station metadata keyed by Téléray station code (properties.name)."""
    stations: dict[str, dict[str, Any]] = {}
    for feature in payload.get("features") or []:
        props = _props(feature)
        code = str(props.get("name") or "").strip()
        # Skip stations at embassies abroad.
        if not code or props.get("strategie") == "AMBASSADE":
            continue
        coords = (feature.get("geometry") or {}).get("coordinates") or [None, None]
        stations[code] = {
            "name": str(props.get("publicName") or code).strip(),
            "lat": to_float(coords[1]) if len(coords) > 1 else None,
            "lon": to_float(coords[0]) if coords else None,
        }
    return stations


def parse_measures(payload: dict[str, Any], stations: dict[str, dict[str, Any]]) -> dict[str, Reading]:
    readings: dict[str, Reading] = {}
    for feature in payload.get("features") or []:
        props = _props(feature)
        code = str(props.get("name") or "").strip()
        if not code or (stations and code not in stations):
            continue
        measured_at = parse_iso_utc(feature.get("time") or props.get("measurementDate"))
        current = readings.get(code)
        if current and current.measured_at and measured_at and current.measured_at >= measured_at:
            continue
        meta = stations.get(code, {})
        readings[code] = Reading(
            station_id=code,
            name=meta.get("name") or str(props.get("publicName") or code),
            value=to_float(props.get("doseRateRaw")),  # gross dose rate, nSv/h
            measured_at=measured_at,
            latitude=meta.get("lat"),
            longitude=meta.get("lon"),
            extra={"validation": props.get("validation")},
        )
    return readings


class FranceProvider(Provider):
    country = "FR"
    country_name = "France"
    attribution = "Data: ASNR Téléray network (France)"

    def __init__(self) -> None:
        self._stations: dict[str, dict[str, Any]] = {}

    async def async_fetch(self, http):
        if not self._stations:
            self._stations = parse_stations(
                await http.get_json(STATIONS_URL, params={"$limit": "1000"})
            )
        since = (utcnow() - WINDOW).strftime("%Y-%m-%dT%H:%M:%S.000Z")
        payload = await http.get_json(
            MEASURES_URL,
            params={"$limit": "2000", "$sort[time]": "-1", "time[$gte]": since},
        )
        return parse_measures(payload, self._stations)
