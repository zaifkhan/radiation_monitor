"""Austria: BMLUK radiation early warning system (Strahlenfrühwarnsystem)."""
from __future__ import annotations

from typing import Any

from .base import Provider, Reading, from_unix, to_float

URL = "https://mb.strahlenschutz.gv.at/api/current"


def parse(payload: dict[str, Any]) -> dict[str, Reading]:
    # One timestamp (unix seconds, UTC) for the whole hourly snapshot.
    measured_at = from_unix(payload.get("time"))
    readings: dict[str, Reading] = {}
    for item in payload.get("data") or []:
        station_id = str(item.get("nummer") or "").strip()
        if not station_id:
            continue
        readings[station_id] = Reading(
            station_id=station_id,
            name=str(item.get("name") or station_id).strip(),
            value=to_float(item.get("messwert")),  # already nSv/h
            measured_at=measured_at,
        )
    return readings


class AustriaProvider(Provider):
    country = "AT"
    country_name = "Austria"
    attribution = "Data: BMLUK Strahlenfrühwarnsystem (Austria)"

    async def async_fetch(self, http):
        return parse(await http.get_json(URL))
