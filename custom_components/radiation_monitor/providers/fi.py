"""Finland: STUK dose rate network via FMI open data WFS (CC BY 4.0)."""
from __future__ import annotations

import xml.etree.ElementTree as ET

from .base import Provider, Reading, micro_to_nano, parse_iso_utc, to_float

URL = "https://opendata.fmi.fi/wfs"
LATEST_QUERY = "stuk::observations::external-radiation::latest::simple"
NAMES_QUERY = "stuk::observations::external-radiation::latest::multipointcoverage"
PARAMETER = "DR_PT10M_avg"  # 10-minute mean ambient dose rate, µSv/h

NS = {
    "wfs": "http://www.opengis.net/wfs/2.0",
    "gml": "http://www.opengis.net/gml/3.2",
    "BsWfs": "http://xml.fmi.fi/schema/wfs/2.0",
}


def _key(lat: float, lon: float) -> str:
    """Stations in the simple format carry only coordinates, so use them as the id."""
    return f"{lat:.4f},{lon:.4f}"


def _split_pos(text: str | None) -> tuple[float, float] | None:
    parts = (text or "").split()
    if len(parts) < 2:
        return None
    lat, lon = to_float(parts[0]), to_float(parts[1])
    if lat is None or lon is None:
        return None
    return lat, lon


def parse_names(xml_text: str) -> dict[str, str]:
    """Map coordinate key -> station name from the multipointcoverage response.

    Station points appear as gml:Point elements carrying a gml:name and gml:pos
    ("LAT LON").
    """
    names: dict[str, str] = {}
    root = ET.fromstring(xml_text)
    for point in root.iter(f"{{{NS['gml']}}}Point"):
        name_el = point.find("gml:name", NS)
        pos = _split_pos(point.findtext("gml:pos", default="", namespaces=NS))
        if name_el is None or not (name_el.text or "").strip() or pos is None:
            continue
        names[_key(*pos)] = name_el.text.strip()
    return names


def parse_latest(xml_text: str, names: dict[str, str] | None = None) -> dict[str, Reading]:
    names = names or {}
    readings: dict[str, Reading] = {}
    root = ET.fromstring(xml_text)
    for element in root.iter(f"{{{NS['BsWfs']}}}BsWfsElement"):
        if element.findtext("BsWfs:ParameterName", default="", namespaces=NS) != PARAMETER:
            continue
        pos = _split_pos(
            element.findtext("BsWfs:Location/gml:Point/gml:pos", default="", namespaces=NS)
        )
        if pos is None:
            continue
        key = _key(*pos)
        measured_at = parse_iso_utc(element.findtext("BsWfs:Time", default="", namespaces=NS))
        value = micro_to_nano(
            to_float(element.findtext("BsWfs:ParameterValue", default="", namespaces=NS))
        )
        current = readings.get(key)
        if current and current.measured_at and measured_at and current.measured_at >= measured_at:
            continue
        readings[key] = Reading(
            station_id=key,
            name=names.get(key, f"Station {key}"),
            value=value,
            measured_at=measured_at,
            latitude=pos[0],
            longitude=pos[1],
        )
    return readings


class FinlandProvider(Provider):
    country = "FI"
    country_name = "Finland"
    attribution = "Data: STUK / Finnish Meteorological Institute, CC BY 4.0"

    def __init__(self) -> None:
        self._names: dict[str, str] = {}

    async def async_fetch(self, http):
        base = {"service": "WFS", "version": "2.0.0", "request": "getFeature"}
        if not self._names:
            try:
                self._names = parse_names(
                    await http.get_text(URL, params={**base, "storedquery_id": NAMES_QUERY}, timeout=60)
                )
            except Exception:  # names are cosmetic; fall back to coordinates
                self._names = {}
        latest = await http.get_text(URL, params={**base, "storedquery_id": LATEST_QUERY}, timeout=60)
        return parse_latest(latest, self._names)
