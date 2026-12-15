"""Parser tests built from trimmed real responses (captured 2026-12-15)."""
from datetime import datetime, timezone

from providers import at, be, cz, de, ee, es, fi, fr, hu, pl, se, sk
from providers.base import to_float


def utc(*args):
    return datetime(*args, tzinfo=timezone.utc)


def test_to_float_variants():
    assert to_float("47,9241") == 47.9241
    assert to_float("0.060 µSv/h") == 0.06
    assert to_float("NULL") is None
    assert to_float(None) is None


def test_austria():
    r = at.parse({"time": 1797339600, "data": [{"nummer": "AT0012", "name": "Braunau/Inn AMS", "koordinatenX": 316, "koordinatenY": 105, "messwert": 89}]})
    assert r["AT0012"].value == 89
    assert r["AT0012"].measured_at == datetime.fromtimestamp(1797339600, tz=timezone.utc)


def test_belgium():
    r = be.parse({"features": [
        {"attributes": {"Id": 341, "Name": "IMA/C01", "Location": "Treignes", "Lat": 50.09105, "Lon": 4.68354, "InUse": -1, "Unite": "microSv/h", "Station_Value": 0.1, "Date_Value": 1513088817000, "Date_Time": "2026-12-15 13:00:00 UTC", "StationType": "L"}},
        {"attributes": {"Id": 9, "StationType": "W", "Station_Value": 12}},
    ]})
    assert list(r) == ["341"]
    assert r["341"].value == 100.0
    assert r["341"].measured_at == utc(2026, 12, 15, 13)
    assert r["341"].name == "Treignes (IMA/C01)"


def test_czech():
    r = cz.parse({"features": [{"geometry": {"type": "Point", "coordinates": [16.241835, 49.2864314]}, "properties": {"datumZac": "2026-12-15T13:00Z", "lokace": "Velká Bíteš", "idLokace": "3606", "velicina": "SVZ", "values1": "[{\"nuklid\":null,\"hodnota\":135.00,\"jednotka\":\"nSv/h\"}]", "subjekt": "SÚJB"}}]})
    assert r["3606"].value == 135.0
    assert r["3606"].measured_at == utc(2026, 12, 15, 13)
    assert r["3606"].latitude == 49.2864314


def test_germany():
    r = de.parse({"features": [
        {"geometry": {"type": "Point", "coordinates": [10.65, 52.13]}, "properties": {"id": "DEZ3395", "kenn": "031580361", "name": "Wittmar NLB09", "site_status": 1, "site_status_text": "in Betrieb", "end_measure": "2026-12-15T13:00:00Z", "value": 0.108, "unit": "µSv/h", "validated": 1}},
        {"geometry": {"type": "Point", "coordinates": [10, 52]}, "properties": {"kenn": "000000001", "name": "Defect", "value": None, "end_measure": None}},
    ]})
    assert r["031580361"].value == 108.0
    assert r["031580361"].measured_at == utc(2026, 12, 15, 13)
    assert r["000000001"].value is None


def test_estonia_local_time():
    stations = ee.parse_stations({"features": [{"id": 45, "geometry": {"type": "Point", "coordinates": [26.541094, 59.521381]}, "properties": {"name": "Kunda kiirgus", "indicators": [80]}}]})
    assert stations["45"].name == "Kunda"
    r = ee.merge_values(stations, [
        {"measured": "2026-12-15 13:00:00", "value": "50.1", "station": 45, "indicator": 80},
        {"measured": "2026-12-15 14:00:00", "value": "51.5", "station": 45, "indicator": 80},
    ])
    assert r["45"].value == 51.5
    assert r["45"].measured_at == utc(2026, 12, 15, 12)  # EET = UTC+2 in winter


def test_spain():
    r = es.parse({"features": [{"type": "Feature", "id": 143061, "geometry": {"type": "Point", "coordinates": [0.515894, 40.81455]}, "properties": {"name": "Tortosa", "tasagamma": 42.954, "status": "ok_ok"}}]})
    assert r["143061"].value == 42.95
    assert r["143061"].measured_at is None


FI_SIMPLE = """<?xml version="1.0" encoding="UTF-8"?>
<wfs:FeatureCollection xmlns:wfs="http://www.opengis.net/wfs/2.0" xmlns:gml="http://www.opengis.net/gml/3.2" xmlns:BsWfs="http://xml.fmi.fi/schema/wfs/2.0">
<wfs:member><BsWfs:BsWfsElement gml:id="a"><BsWfs:Location><gml:Point gml:id="p1" srsName="http://www.opengis.net/def/crs/EPSG/0/4258"><gml:pos>60.22290 25.17880 </gml:pos></gml:Point></BsWfs:Location><BsWfs:Time>2026-12-15T13:00:00Z</BsWfs:Time><BsWfs:ParameterName>DR_PT10M_avg</BsWfs:ParameterName><BsWfs:ParameterValue>0.107</BsWfs:ParameterValue></BsWfs:BsWfsElement></wfs:member>
<wfs:member><BsWfs:BsWfsElement gml:id="b"><BsWfs:Location><gml:Point gml:id="p2" srsName="http://www.opengis.net/def/crs/EPSG/0/4258"><gml:pos>60.22290 25.17880 </gml:pos></gml:Point></BsWfs:Location><BsWfs:Time>2026-12-15T13:00:00Z</BsWfs:Time><BsWfs:ParameterName>DRS1_PT10M_avg</BsWfs:ParameterName><BsWfs:ParameterValue>0.009</BsWfs:ParameterValue></BsWfs:BsWfsElement></wfs:member>
</wfs:FeatureCollection>"""

FI_NAMES = """<?xml version="1.0" encoding="UTF-8"?>
<wfs:FeatureCollection xmlns:wfs="http://www.opengis.net/wfs/2.0" xmlns:gml="http://www.opengis.net/gml/3.2">
<gml:MultiPoint><gml:pointMember><gml:Point gml:id="point-103170" srsName="x"><gml:name>Helsinki Vuosaaren Satama</gml:name><gml:pos>60.22290 25.17880 </gml:pos></gml:Point></gml:pointMember></gml:MultiPoint>
</wfs:FeatureCollection>"""


def test_finland():
    names = fi.parse_names(FI_NAMES)
    r = fi.parse_latest(FI_SIMPLE, names)
    assert list(r) == ["60.2229,25.1788"]
    reading = r["60.2229,25.1788"]
    assert reading.value == 107.0
    assert reading.name == "Helsinki Vuosaaren Satama"
    assert reading.measured_at == utc(2026, 12, 15, 13)


def test_france():
    stations = fr.parse_stations({"features": [
        {"geometry": {"type": "Point", "coordinates": [2.894, 42.7]}, "properties": {"name": "PERPIGNAN_66_AGG_CP", "publicName": "PERPIGNAN", "strategie": "NATIONAL"}},
        {"geometry": {"type": "Point", "coordinates": [0, 0]}, "properties": {"name": "EMB_X", "publicName": "Embassy", "strategie": "AMBASSADE"}},
    ]})
    assert list(stations) == ["PERPIGNAN_66_AGG_CP"]
    r = fr.parse_measures({"features": [
        {"properties": {"name": "PERPIGNAN_66_AGG_CP", "doseRateRaw": 104}, "time": "2026-12-15T13:20:51.000Z"},
        {"properties": {"name": "PERPIGNAN_66_AGG_CP", "doseRateRaw": 106}, "time": "2026-12-15T13:30:51.000Z"},
        {"properties": {"name": "EMB_X", "doseRateRaw": 50}, "time": "2026-12-15T13:30:51.000Z"},
    ]}, stations)
    assert list(r) == ["PERPIGNAN_66_AGG_CP"]
    assert r["PERPIGNAN_66_AGG_CP"].value == 106
    assert r["PERPIGNAN_66_AGG_CP"].name == "PERPIGNAN"


def test_hungary():
    r = hu.parse([{"id": "189", "name": "HU0101", "operator": "BM OKF", "location": "Rétság", "lat": "47,9241", "long": "19,1302", "active": "true", "lastMeasurementTime": "2026-12-15 12:30:00", "lastMeasurement": "116.47"}])
    assert r["HU0101"].value == 116.47
    assert r["HU0101"].latitude == 47.9241
    assert r["HU0101"].measured_at == utc(2026, 12, 15, 12, 30)


class FakeHttp:
    def __init__(self, payload):
        self.payload = payload

    async def get_json(self, url, params=None, timeout=30):
        return self.payload


async def _fetch(provider, payload):
    return await provider.async_fetch(FakeHttp(payload))


def test_hungary_wrapped_payload():
    import asyncio
    wrapped = {"errorCode": 0, "errorMessage": "OK", "data": [{"name": "HU0101", "location": "Rétság", "lastMeasurementTime": "2026-12-15 12:30:00", "lastMeasurement": "116.47"}]}
    r = asyncio.run(_fetch(hu.HungaryProvider(), wrapped))
    assert r["HU0101"].value == 116.47


def test_poland():
    r = pl.parse([{"features": [
        {"properties": {"stacja": "Walily Stacja", "d_pocz_pom": "2026-12-15T10:00:00Z", "d_kon_pom": "2026-12-15T11:00:00Z", "moc_dawki": 0.07}},
        {"properties": {"stacja": "Walily Stacja", "d_pocz_pom": "2026-12-15T11:00:00Z", "d_kon_pom": "2026-12-15T12:00:00Z", "moc_dawki": 0.06}},
    ]}])
    assert r["Walily Stacja"].value == 60.0
    assert r["Walily Stacja"].measured_at == utc(2026, 12, 15, 12)


def test_sweden():
    r = se.parse([
        {"location": {"locationId": 5, "name": "Brämön", "lat": 62.2182, "lon": 17.7409}, "latest": {"date": "2026-12-15T13:00:00Z", "value": 0.133}},
        {"location": {"locationId": 20, "name": "Bjuruklubb"}, "latest": {"date": "2019-01-01T00:00:00Z", "value": None}},
    ])
    assert r["5"].value == 133.0
    assert r["20"].value is None


def test_slovakia():
    r = sk.parse({"features": [{"type": "Feature", "id": "11813", "properties": {"name": "Bratislava - Koliba", "prop_state": "default", "value": 100}, "geometry": {"type": "Point", "coordinates": [17.1, 48.16667]}}]})
    assert r["11813"].value == 100
    assert r["11813"].measured_at is None


def test_portugal_station():
    from providers import pt
    names = pt.parse_list([{"id": 7, "nome": "Lisboa"}, {"id": 8, "nome": "Porto"}])
    assert names == {"7": "Lisboa", "8": "Porto"}
    r = pt.parse_station("7", "Lisboa", {"estadoEstacao": {"codigo": "A"}, "medidas": [
        {"tipoMedida": {"codigo": "ddrgar"}, "valor": 58.1, "data": "2026-12-15T14:00:00.000+0000"},
        {"tipoMedida": {"codigo": "ddrgar"}, "valor": 59.8, "data": "2026-12-15T15:00:00.000+0000"},
        {"tipoMedida": {"codigo": "other"}, "valor": 1, "data": "2026-12-15T16:00:00.000+0000"},
    ]})
    assert r.value == 59.8
    assert r.measured_at == utc(2026, 12, 15, 15)
