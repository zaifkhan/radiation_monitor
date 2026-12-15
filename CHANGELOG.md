# Changelog

## v2.0.0 (unreleased)

### Why
Since August 2026 the JRC REMap API answers every request with `HTTP status 401`: it now needs a token tied to a captcha, and JRC has stated the service is not open to third parties. No fix on our side could restore it, so v2 reads each country's own monitoring network instead.

### Breaking
- Replaced the JRC REMap source with national networks for 13 countries: Austria, Belgium, Czech Republic, Estonia, Finland, France, Germany, Hungary, Poland, Portugal, Slovakia, Spain and Sweden.
- Setup now picks a country, then a station from a live list. Old entries raise a repair notice and must be removed and added again.
- New unique IDs (`radiation_<country>_<station>`); the `stamp`, `divisor`, `raw_value` and `returned_code` attributes are gone.

### Fixed
- `Radiation Monitor: station … returned HTTP status 401` and "Setup failed, will retry" for every station ([#3](https://github.com/zaifkhan/radiation_monitor/issues/3), [#4](https://github.com/zaifkhan/radiation_monitor/issues/4)): JRC source replaced.
- Station codes with stray spaces, such as `CZ1509 ` in #4, are no longer possible: stations are picked from a list.
- Setup accepted any station code, even after a 401 or network error. It now only offers stations that are reporting.
- The update interval set in options was ignored. It is now used, reloads the entry, and has a 1800 s minimum.
- The refresh service disappeared after removing and re-adding stations, and failed when called with a UI target.
- Removed the invalid `radiation` device class (Home Assistant has none for dose rate).
- Removed the Latin-1 decoding fallback and the redundant setup check.
- Requests that time out or lose the connection are retried once after 3 s (25 s per try), because some sources, such as Estonia's, occasionally stall on a single request.

### Errors and statuses in v2
Logged once when the state changes (repeats drop to DEBUG); a recovery logs one INFO line. If a previous value exists it is kept and flagged; otherwise the sensor becomes unavailable.

| `status` attribute | Log message | Meaning |
|---|---|---|
| `online` | – | Fresh reading |
| `stale` | `newest reading for <station> is from <time>, treating as stale` (WARNING) | Reading older than 3 h |
| `unreachable` | `<country> source unavailable for <station>: HTTP <code> / timeout …` (WARNING) | Source down or returned bad data |
| `offline` | `station <name> (<id>) is not in the <country> feed` (WARNING) | Station missing from the source |
| `no_data` | `station <name> (<id>) has no value` (WARNING) | Station listed without a value |
| – | `'<title>' uses the retired JRC REMap source…` (ERROR) + repair notice | v1 entry after upgrading |

Setup logs `cannot load stations for <country>: no answer from <host> within 25 s, tried 2 times …` and aborts with "Could not load the station list" if a source is down, or "No station is reporting" if the list is empty.

### Added
- Each country's source is contacted at most once every 30 minutes, shared by all its stations; reloads, Home Assistant setup retries and the refresh service cannot go below that. Cookies from sources are discarded.
- `measured_at`, `latitude`, `longitude` and per-source attribution on each sensor.
- Parser and Home Assistant tests.

## v1.2.0 (2026-08-23)

### Changed
- Updated the JRC REMap API base URL to the new `/mapSvc` path (the old endpoint no longer works). The base URL now lives in a single `API_BASE_URL` constant in `const.py`.
- Switched to Home Assistant's shared aiohttp session instead of creating a new session on every poll.
- Replaced the deprecated `datetime.utcnow()` with `datetime.now(timezone.utc)` (API timestamp format unchanged).

### Added
- Clear Home Assistant logging for offline, stale, unreachable, HTTP-error, and malformed-data conditions, each naming the affected station. Messages are logged on state change (repeats drop to DEBUG) to avoid log spam, with a single INFO recovery line when a station comes back.
- Entities now go `unavailable` on hard failure (no fresh data and no usable cached value) via `UpdateFailed`.
- New `status` and `is_stale` attributes so degraded/stale conditions are visible in the entity state, not just the logs.

## v1.1.0 (2025-04-06)

### Fixed
- Resolved API encoding issues with station codes in responses
- Fixed AttributeError related to response charset property
- Improved error handling for empty or unexpected API responses

### Added
- Retry mechanism (3 attempts) for handling transient errors
- Extended data fetch window from 24 to 72 hours
- Multiple encoding fallbacks (UTF-8 and Latin-1)
- Additional attributes for debugging (returned_code, status)

### Changed
- Enhanced logging with more detailed diagnostic information
- Improved data state persistence during API failures
- More resilient JSON parsing for handling encoding variations

## v1.0.0 (2025-03-15)

### Initial Release
- First public release of the Radiation Monitor integration
- Support for REMAP JRC radiation monitoring stations
- Configurable update intervals
- Custom services for forcing data updates
