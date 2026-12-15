"""Hungary: national disaster management (BM OKF) background radiation network."""
from __future__ import annotations

from typing import Any

from .base import Provider, Reading, parse_iso_utc, to_float

URL = "https://www.katasztrofavedelem.hu/application/uploads/cache/hattersugarzas/RAD.json"


def parse(payload: list[dict[str, Any]]) -> dict[str, Reading]:
    readings: dict[str, Reading] = {}
    for item in payload or []:
        station_id = str(item.get("name") or "").strip()  # e.g. "HU0101"
        if not station_id:
            continue
        location = str(item.get("location") or "").strip()
        readings[station_id] = Reading(
            station_id=station_id,
            name=f"{location} ({station_id})" if location else station_id,
            value=to_float(item.get("lastMeasurement")),  # nSv/h
            # The source gives no zone; it appears to be UTC (unconfirmed).
            measured_at=parse_iso_utc(item.get("lastMeasurementTime")),
            latitude=to_float(item.get("lat")),
            longitude=to_float(item.get("long")),
            extra={"operator": item.get("operator"), "active": str(item.get("active")).lower() == "true"},
        )
    return readings


class HungaryProvider(Provider):
    country = "HU"
    country_name = "Hungary"
    attribution = "Data: BM Országos Katasztrófavédelmi Főigazgatóság (Hungary)"

    async def async_fetch(self, http):
        payload = await http.get_json(URL)
        # The file wraps the list: {"errorCode": 0, "errorMessage": "OK", "data": [...]}.
        if isinstance(payload, dict):
            payload = payload.get("data")
        return parse(payload if isinstance(payload, list) else [])
