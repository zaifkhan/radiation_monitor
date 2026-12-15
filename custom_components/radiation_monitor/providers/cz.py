"""Czech Republic: SÚJB radiation monitoring network, early warning stations."""
from __future__ import annotations

import json
from typing import Any

from .base import Provider, Reading, parse_iso_utc, to_float

URL = "https://sujb.gov.cz/geoserver/ows"
PARAMS = {
    "service": "WFS",
    "version": "1.0.0",
    "request": "GetFeature",
    "typeName": "nuvia_wps:nuvia_svz",
    "outputFormat": "application/json",
}


def _first_value(raw: Any) -> tuple[float | None, str | None]:
    # values1 is a JSON-encoded string: '[{"nuklid":null,"hodnota":135.0,"jednotka":"nSv/h"}]'
    try:
        values = json.loads(raw) if isinstance(raw, str) else raw
    except ValueError:
        return None, None
    if not values:
        return None, None
    first = values[0] or {}
    return to_float(first.get("hodnota")), first.get("jednotka")


def parse(payload: dict[str, Any]) -> dict[str, Reading]:
    readings: dict[str, Reading] = {}
    for feature in payload.get("features") or []:
        props = feature.get("properties") or {}
        station_id = str(props.get("idLokace") or "").strip()
        if not station_id:
            continue
        value, unit = _first_value(props.get("values1"))
        if value is not None and unit and unit.lower().startswith(("µ", "u", "mikro")):
            value = round(value * 1000.0, 3)
        coords = (feature.get("geometry") or {}).get("coordinates") or [None, None]
        readings[station_id] = Reading(
            station_id=station_id,
            name=str(props.get("lokace") or station_id).strip(),
            value=value,
            # datumZac is the start of the hourly interval (UTC).
            measured_at=parse_iso_utc(props.get("datumZac")),
            latitude=to_float(coords[1]) if len(coords) > 1 else None,
            longitude=to_float(coords[0]) if coords else None,
            extra={"operator": props.get("subjekt")},
        )
    return readings


class CzechProvider(Provider):
    country = "CZ"
    country_name = "Czech Republic"
    attribution = "Data: SÚJB radiation monitoring network (Czech Republic)"

    async def async_fetch(self, http):
        return parse(await http.get_json(URL, params=PARAMS))
