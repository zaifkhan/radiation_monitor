"""Belgium: FANC TELERAD network (public ArcGIS feature service)."""
from __future__ import annotations

from typing import Any

from .base import Provider, Reading, micro_to_nano, parse_iso_utc, to_float

URL = (
    "https://services2.arcgis.com/u7PyKqO7hEPx3GAs/arcgis/rest/services/"
    "Station_WebProj2_1_PROD/FeatureServer/0/query"
)
PARAMS = {
    "where": "StationType='L'",
    "outFields": "Id,Name,Location,Lat,Lon,InUse,Unite,Station_Value,Date_Time,StationType",
    "returnGeometry": "false",
    "f": "json",
}


def parse(payload: dict[str, Any]) -> dict[str, Reading]:
    readings: dict[str, Reading] = {}
    for feature in payload.get("features") or []:
        attrs = feature.get("attributes") or {}
        # "L" = ambient gamma; "W" = river water monitors (counts per second).
        if attrs.get("StationType") != "L" or attrs.get("Id") is None:
            continue
        station_id = str(attrs["Id"])
        location = str(attrs.get("Location") or "").strip()
        code = str(attrs.get("Name") or "").strip()
        name = f"{location} ({code})" if location and code else location or code or station_id
        # Ignore Date_Value: it is a constant 2017 epoch on every row.
        readings[station_id] = Reading(
            station_id=station_id,
            name=name,
            value=micro_to_nano(to_float(attrs.get("Station_Value"))),
            measured_at=parse_iso_utc(attrs.get("Date_Time")),
            latitude=to_float(attrs.get("Lat")),
            longitude=to_float(attrs.get("Lon")),
            extra={"in_use": attrs.get("InUse") == -1},
        )
    return readings


class BelgiumProvider(Provider):
    country = "BE"
    country_name = "Belgium"
    attribution = "Data: FANC/AFCN TELERAD (Belgium)"

    async def async_fetch(self, http):
        return parse(await http.get_json(URL, params=PARAMS))
