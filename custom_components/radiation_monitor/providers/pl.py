"""Poland: PAA (National Atomic Energy Agency) early warning network."""
from __future__ import annotations

from datetime import timedelta
from typing import Any

from .base import Provider, Reading, micro_to_nano, parse_iso_utc, to_float, utcnow

URL = "https://monitoring.paa.gov.pl/geoserver/ows"
# Numeric export layers; never query these unfiltered (millions of rows).
LAYERS = ("paa:kcad_siec_pms_moc_dawki_eksport", "paa:kcad_siec_imgw_auto_moc_dawki_eksport")
WINDOW = timedelta(hours=6)


def parse(payloads: list[dict[str, Any]]) -> dict[str, Reading]:
    readings: dict[str, Reading] = {}
    for payload in payloads:
        for feature in payload.get("features") or []:
            props = feature.get("properties") or {}
            name = str(props.get("stacja") or "").strip()
            if not name:
                continue
            measured_at = parse_iso_utc(props.get("d_kon_pom"))  # end of the hour, UTC
            current = readings.get(name)
            if current and current.measured_at and measured_at and current.measured_at >= measured_at:
                continue
            coords = (feature.get("geometry") or {}).get("coordinates") or []
            readings[name] = Reading(
                station_id=name,
                name=name,
                value=micro_to_nano(to_float(props.get("moc_dawki"))),
                measured_at=measured_at,
                latitude=to_float(coords[1]) if len(coords) > 1 else None,
                longitude=to_float(coords[0]) if coords else None,
            )
    return readings


class PolandProvider(Provider):
    country = "PL"
    country_name = "Poland"
    attribution = "Data: Państwowa Agencja Atomistyki (Poland)"

    async def async_fetch(self, http):
        since = (utcnow() - WINDOW).strftime("%Y-%m-%dT%H:%M:%SZ")
        payloads = []
        for layer in LAYERS:
            payloads.append(
                await http.get_json(
                    URL,
                    params={
                        "service": "WFS",
                        "version": "2.0.0",
                        "request": "GetFeature",
                        "typeNames": layer,
                        "outputFormat": "application/json",
                        "CQL_FILTER": f"d_kon_pom>'{since}'",
                    },
                    timeout=60,
                )
            )
        return parse(payloads)
