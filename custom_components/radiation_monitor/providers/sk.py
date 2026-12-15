"""Slovakia: SHMÚ radiation monitoring network."""
from __future__ import annotations

from typing import Any

from .base import Provider, Reading, to_float

URL = "https://www.shmu.sk/popups/meteo/radiacia_get_stations_geojson.php"


def parse(payload: dict[str, Any]) -> dict[str, Reading]:
    readings: dict[str, Reading] = {}
    for feature in payload.get("features") or []:
        if feature.get("id") is None:
            continue
        station_id = str(feature["id"])
        props = feature.get("properties") or {}
        coords = (feature.get("geometry") or {}).get("coordinates") or [None, None]
        readings[station_id] = Reading(
            station_id=station_id,
            name=str(props.get("name") or station_id).strip(),
            value=to_float(props.get("value")),  # nSv/h, latest full hour
            measured_at=None,  # the feed carries no time
            latitude=to_float(coords[1]) if len(coords) > 1 else None,
            longitude=to_float(coords[0]) if coords else None,
            extra={"source_state": props.get("prop_state")},
        )
    return readings


class SlovakiaProvider(Provider):
    country = "SK"
    country_name = "Slovakia"
    attribution = "Data: Slovenský hydrometeorologický ústav (SHMÚ)"
    timestamp_unknown = True

    async def async_fetch(self, http):
        return parse(await http.get_json(URL))
