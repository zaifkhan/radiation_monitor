# Radiation Monitor

A Home Assistant custom component that shows the ambient gamma dose rate (nSv/h) from official national radiation monitoring networks in Europe.

## What changed in 2.0.0, and why

Since August 2026 the JRC REMap (EURDEP) map only answers with `HTTP status 401`: it now needs a captcha-bound token, and JRC says the service is not open to third parties ([#3](https://github.com/zaifkhan/radiation_monitor/issues/3), [#4](https://github.com/zaifkhan/radiation_monitor/issues/4)). Version 2 therefore reads each country's own monitoring network.

- Setup: pick a country, then a station from a live list (no more typing codes).
- Existing stations show a repair notice. Remove them and add them again; the national station codes differ from JRC's.
- Minimum update interval is now 30 minutes; the invalid `radiation` device class is gone.

Full details are in the [CHANGELOG](CHANGELOG.md).

## Supported countries

| Country | Source | Update | Time of reading |
|---|---|---|---|
| Austria | BMLUK Strahlenfrühwarnsystem | hourly | yes |
| Belgium | FANC/AFCN TELERAD | hourly | yes |
| Czech Republic | SÚJB radiation monitoring network | hourly | yes |
| Estonia | Estonian Environment Agency (ohuseire.ee) | hourly | yes |
| Finland | STUK via FMI open data (CC BY 4.0) | 10 min | yes |
| France | ASNR Téléray | 10 min | yes |
| Germany | BfS ODL (dl-de/by-2-0) | hourly | yes |
| Hungary | BM OKF background radiation network | 10 min | yes (zone assumed UTC) |
| Poland | PAA early warning network | hourly | yes |
| Portugal | APA RADNET (may not be reachable from outside Portugal) | hourly | yes |
| Slovakia | SHMÚ | hourly | not published |
| Spain | CSN REA network | 10 min | not published |
| Sweden | SSM gamma stations | hourly | yes |

Other EU countries publish live data only through EURDEP, or their national sites could not be reached.

> **Note:** some providers may only answer requests from inside their own country. If setup keeps showing "no answer from …" after a few attempts, the source is probably not reachable from your network; a single timeout can also just be a slow server, so try again first. This has been seen with Portugal, and Latvia, Slovenia and Greece are left out for the same reason.

## Installation

### HACS
1. HACS → Integrations → ⋮ → Custom repositories
2. Add `https://github.com/zaifkhan/radiation_monitor` as an Integration
3. Install **Radiation Monitor** and restart Home Assistant

### Manual
Copy `custom_components/radiation_monitor` into your Home Assistant `custom_components` folder and restart.

## Configuration

Settings → Devices & services → Add integration → **Radiation Monitor**:

1. Choose a country.
2. Choose a station from the list. Only stations that reported in the last 24 hours are listed, with their latest value.
3. Set the update interval (default 3600 s, minimum 1800 s).

The interval can be changed later under the entry's **Configure** button.

## Sensor

- State: dose rate in nSv/h (state class `measurement`, so history and long-term statistics work).
- Attributes: `country`, `station_id`, `measured_at` (UTC, empty where the source gives no time), `status` (`online`, `stale`, `unreachable`, `offline`, `no_data`), `is_stale`, `latitude`, `longitude`, and the data `attribution`.
- A reading older than 3 hours is flagged `stale`. If the source is down, the last value is kept and flagged; with no previous value the sensor becomes unavailable.
- Service `radiation_monitor.update_radiation_data` refreshes the selected sensors. It also respects the 30-minute limit: within 30 minutes of the last call it returns the cached value.

Each country's source is contacted at most once every 30 minutes, however many stations, reloads, retries or service calls there are. Stations in the same country share that call (Portugal's call covers one request per configured station). A request that gets no answer is tried once more after 3 s. Cookies set by the sources are discarded.

## Data sources and terms

The data belongs to the national authorities listed above; each sensor carries their attribution.

- Germany (BfS) and Finland (FMI/STUK) publish under open licences that require attribution.
- The other sources are the public data files behind each authority's own map website. They publish no API terms, may change without notice, and may stop working.
- This project is not affiliated with or endorsed by any of these authorities or by the European Commission.
- **Do not rely on these values for emergency decisions.** Follow your national authority's official channels.

**Disclaimer:** this component is provided as is. The author gives no guarantee that the data is accurate, complete, current or available, and accepts no liability for any use of it.

If you represent one of these data providers and would like your data removed, please [open a GitHub issue](https://github.com/zaifkhan/radiation_monitor/issues) and it will be taken out.

## Development

```
pip install pytest-homeassistant-custom-component
pytest tests/test_providers.py   # parsers, no Home Assistant needed
pytest tests/ha                  # config flow, sensor, repair issue
```

## License

[MIT License](LICENSE)
