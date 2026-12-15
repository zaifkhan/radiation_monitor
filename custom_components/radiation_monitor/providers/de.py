"""Germany: BfS ODL network (official open data WFS, dl-de/by-2-0)."""
from __future__ import annotations

from typing import Any

from .base import Provider, Reading, micro_to_nano, parse_iso_utc, to_float

URL = "https://www.imis.bfs.de/ogc/opendata/ows"
PARAMS = {
    "service": "WFS",
    "version": "1.1.0",
    "request": "GetFeature",
    "typeName": "opendata:odlinfo_odl_1h_latest",
    "outputFormat": "application/json",
}


def parse(payload: dict[str, Any]) -> dict[str, Reading]:
    readings: dict[str, Reading] = {}
    for feature in payload.get("features") or []:
        props = feature.get("properties") or {}
        station_id = str(props.get("kenn") or "").strip()
        if not station_id:
            continue
        value = to_float(props.get("value"))
        unit = str(props.get("unit") or "µSv/h")
        if value is not None and not unit.lower().startswith("n"):
            value = micro_to_nano(value)
        coords = (feature.get("geometry") or {}).get("coordinates") or [None, None]
        readings[station_id] = Reading(
            station_id=station_id,
            name=str(props.get("name") or station_id).strip(),
            value=value,
            measured_at=parse_iso_utc(props.get("end_measure")),
            latitude=to_float(coords[1]) if len(coords) > 1 else None,
            longitude=to_float(coords[0]) if coords else None,
            extra={
                "site_status": props.get("site_status_text"),
                "validated": props.get("validated") == 1,
                "eurdep_id": props.get("id"),
            },
        )
    return readings


class GermanyProvider(Provider):
    country = "DE"
    country_name = "Germany"
    attribution = "Data: Bundesamt für Strahlenschutz (BfS), dl-de/by-2-0"

    async def async_fetch(self, http):
        return parse(await http.get_json(URL, params=PARAMS, timeout=60))
