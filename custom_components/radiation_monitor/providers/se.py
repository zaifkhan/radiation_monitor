"""Sweden: SSM (Swedish Radiation Safety Authority) gamma stations."""
from __future__ import annotations

from typing import Any

from .base import Provider, Reading, micro_to_nano, parse_iso_utc, to_float

URL = "https://karttjanst.ssm.se/data/gammastations"


def parse(payload: list[dict[str, Any]]) -> dict[str, Reading]:
    readings: dict[str, Reading] = {}
    for item in payload or []:
        location = item.get("location") or {}
        latest = item.get("latest") or {}
        if location.get("locationId") is None:
            continue
        station_id = str(location["locationId"])
        readings[station_id] = Reading(
            station_id=station_id,
            name=str(location.get("name") or station_id).strip(),
            value=micro_to_nano(to_float(latest.get("value"))),
            measured_at=parse_iso_utc(latest.get("date")),
            latitude=to_float(location.get("lat")),
            longitude=to_float(location.get("lon")),
            extra={"municipality": location.get("municipality")},
        )
    return readings


class SwedenProvider(Provider):
    country = "SE"
    country_name = "Sweden"
    attribution = "Data: Strålsäkerhetsmyndigheten (SSM, Sweden)"

    async def async_fetch(self, http):
        payload = await http.get_json(URL)
        return parse(payload if isinstance(payload, list) else [])
