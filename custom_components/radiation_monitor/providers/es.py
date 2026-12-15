"""Spain: CSN REA network (automatic radiological monitoring stations)."""
from __future__ import annotations

from typing import Any

from .base import Provider, Reading, to_float

URL = "https://rea.csn.es/rea-api/V1.0/mapa/estaciones"


def _round(value: float | None) -> float | None:
    return None if value is None else round(value, 2)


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
            value=_round(to_float(props.get("tasagamma"))),  # nSv/h
            measured_at=None,  # the map feed carries no time; values are 10-min
            latitude=to_float(coords[1]) if len(coords) > 1 else None,
            longitude=to_float(coords[0]) if coords else None,
            extra={"source_status": props.get("status")},
        )
    return readings


class SpainProvider(Provider):
    country = "ES"
    country_name = "Spain"
    attribution = "Data: Consejo de Seguridad Nuclear, REA network (Spain)"
    timestamp_unknown = True

    async def async_fetch(self, http):
        return parse(await http.get_json(URL))
