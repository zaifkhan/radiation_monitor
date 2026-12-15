"""Constants for the Radiation Monitor integration."""
from datetime import timedelta

DOMAIN = "radiation_monitor"
VERSION = "2.0.0"

# Config entry keys
CONF_COUNTRY = "country"
CONF_STATION_ID = "station_id"
CONF_STATION_NAME = "station_name"
CONF_SCAN_INTERVAL = "scan_interval"

# Kept for reading legacy (v1, JRC REMap) entries
CONF_STATION_CODE = "station_code"

# Polling: most sources publish hourly values; 30 min is the floor to keep
# load on the (mostly unofficial) public endpoints low.
DEFAULT_SCAN_INTERVAL = 3600
MIN_SCAN_INTERVAL = 1800
MAX_SCAN_INTERVAL = 86400

# Hard floor per country: whatever triggers an update (timers, several stations,
# reloads, setup retries, services), a country's source is contacted at most once
# per MIN_FETCH_GAP. The few seconds of slack absorb Home Assistant's timer rounding.
MIN_FETCH_GAP = timedelta(seconds=MIN_SCAN_INTERVAL - 5)
# Only the setup station list may be retried sooner, and only after a failed attempt.
SETUP_RETRY_AFTER_FAILURE = timedelta(seconds=60)

# Readings older than this are flagged as stale.
STALE_AFTER = timedelta(hours=3)
# Stations without a reading this recent are hidden from the setup list.
LIST_MAX_AGE = timedelta(hours=24)

PLATFORMS = ["sensor"]

ISSUE_LEGACY_ENTRY = "legacy_jrc_entry"

# Sensor attributes
ATTR_COUNTRY = "country"
ATTR_STATION_ID = "station_id"
ATTR_MEASURED_AT = "measured_at"
ATTR_STATUS = "status"
ATTR_IS_STALE = "is_stale"
ATTR_LATITUDE = "latitude"
ATTR_LONGITUDE = "longitude"

# HTTP: per-attempt timeout (s), attempts per request, pause between attempts (s).
REQUEST_TIMEOUT = 25
RETRY_ATTEMPTS = 2
RETRY_DELAY = 3
