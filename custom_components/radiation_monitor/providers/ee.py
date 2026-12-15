"""Estonia: Estonian Environment Agency radiation stations via ohuseire.ee."""
from __future__ import annotations

from datetime import timedelta
from typing import Any

from .base import Provider, Reading, parse_local, to_float, utcnow

from zoneinfo import ZoneInfo

STATIONS_URL = "https://ohuseire.ee/api/station/en"
DATA_URL = "https://ohuseire.ee/api/monitoring/en"
INDICATOR = 80  # ambient gamma dose rate, nSv/h
TZ = "Europe/Tallinn"


def parse_stations(payload: dict[str, Any]) -> dict[str, Reading]:
    stations: dict[str, Reading] = {}
    for feature in payload.get("features") or []:
        if feature.get("id") is None:
            continue
        station_id = str(feature["id"])
        props = feature.get("properties") or {}
        coords = (feature.get("geometry") or {}).get("coordinates") or [None, None]
        name = str(props.get("name") or station_id).strip()
        if name.lower().endswith(" kiirgus"):
            name = name[: -len(" kiirgus")]
        stations[station_id] = Reading(
            station_id=station_id,
            name=name,
            value=None,
            measured_at=None,
            latitude=to_float(coords[1]) if len(coords) > 1 else None,
            longitude=to_float(coords[0]) if coords else None,
        )
    return stations


def merge_values(stations: dict[str, Reading], rows: list[dict[str, Any]]) -> dict[str, Reading]:
    for row in rows or []:
        if row.get("indicator") not in (INDICATOR, str(INDICATOR)):
            continue
        reading = stations.get(str(row.get("station")))
        if reading is None:
            continue
        # "measured" is local Estonian time without a zone.
        measured_at = parse_local(row.get("measured"), "%Y-%m-%d %H:%M:%S", TZ)
        value = to_float(row.get("value"))
        if measured_at is None or value is None:
            continue
        if reading.measured_at is None or measured_at > reading.measured_at:
            reading.measured_at = measured_at
            reading.value = value
    return stations


class EstoniaProvider(Provider):
    country = "EE"
    country_name = "Estonia"
    attribution = "Data: Estonian Environment Agency (ohuseire.ee)"

    async def async_fetch(self, http):
        stations = parse_stations(
            await http.get_json(STATIONS_URL, params={"type": "RADIATION"})
        )
        if not stations:
            return {}
        today = utcnow().astimezone(ZoneInfo(TZ)).date()
        yesterday = today - timedelta(days=1)
        rows = await http.get_json(
            DATA_URL,
            params={
                "stations": ",".join(stations),
                "indicators": str(INDICATOR),
                "range": f"{yesterday:%d.%m.%Y},{today:%d.%m.%Y}",
                "type": "RADIATION",
            },
        )
        return merge_values(stations, rows if isinstance(rows, list) else [])
