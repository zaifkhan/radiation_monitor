"""Portugal: APA RADNET early warning network (SIRAD public API).

The API has no bulk "latest values" call, so a refresh costs one request per
station. To keep load low, regular updates only fetch the stations that are
actually configured; the full list is fetched once, when adding a station.
"""
from __future__ import annotations

import asyncio
from typing import Any, Iterable

from .base import Provider, Reading, parse_iso_utc, to_float

BASE_URL = "https://siradgeo.apambiente.pt/sig-rest/api/monitorizacao-emergencia/estacoes-radnet"
DOSE_RATE_CODE = "ddrgar"  # gamma dose rate in air, nSv/h
MAX_PARALLEL = 4


def _code(obj: Any) -> str | None:
    if isinstance(obj, dict):
        value = obj.get("codigo")
        return str(value) if value is not None else None
    return None


def parse_list(payload: Any) -> dict[str, str]:
    """Station id -> name."""
    stations: dict[str, str] = {}
    for item in payload or []:
        if not isinstance(item, dict) or item.get("id") is None:
            continue
        stations[str(item["id"])] = str(item.get("nome") or item["id"]).strip()
    return stations


def parse_station(station_id: str, name: str, payload: dict[str, Any]) -> Reading:
    """Newest dose-rate measurement of one station."""
    best_value, best_time = None, None
    for measure in payload.get("medidas") or []:
        if _code(measure.get("tipoMedida")) != DOSE_RATE_CODE:
            continue
        measured_at = parse_iso_utc(_normalise_offset(measure.get("data")))
        value = to_float(measure.get("valor"))
        if value is None or measured_at is None:
            continue
        if best_time is None or measured_at > best_time:
            best_value, best_time = value, measured_at
    return Reading(
        station_id=station_id,
        name=str(payload.get("nome") or name).strip(),
        value=best_value,
        measured_at=best_time,
        extra={"station_state": _code(payload.get("estadoEstacao"))},
    )


def _normalise_offset(value: Any) -> Any:
    # "2026-12-15T15:00:00.000+0000" -> "...+00:00" for fromisoformat on older Pythons.
    if isinstance(value, str) and len(value) > 5 and value[-5] in "+-" and value[-4:].isdigit():
        return f"{value[:-2]}:{value[-2:]}"
    return value


class PortugalProvider(Provider):
    country = "PT"
    country_name = "Portugal"
    attribution = "Data: Agência Portuguesa do Ambiente, RADNET (Portugal)"
    fetches_per_station = True

    def __init__(self) -> None:
        self._names: dict[str, str] = {}

    async def async_fetch(self, http, station_ids: Iterable[str] | None = None):
        if not self._names:
            self._names = parse_list(await http.get_json(BASE_URL))
        wanted = list(self._names) if station_ids is None else [s for s in station_ids if s in self._names]
        semaphore = asyncio.Semaphore(MAX_PARALLEL)

        async def one(station_id: str) -> Reading | None:
            async with semaphore:
                try:
                    payload = await http.get_json(f"{BASE_URL}/{station_id}")
                except Exception:  # one bad station must not hide the others
                    return None
            if not isinstance(payload, dict):
                return None
            return parse_station(station_id, self._names[station_id], payload)

        results = await asyncio.gather(*(one(s) for s in wanted))
        return {r.station_id: r for r in results if r is not None}
