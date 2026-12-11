"""Constants for the XPENG Drive Tracker integration."""
from __future__ import annotations

import logging

DOMAIN = "xpeng_drive_tracker"
LOGGER = logging.getLogger(__package__)

CONF_VIN = "vin"
CONF_ROLES = "roles"
CONF_GPS_TRACKER = "gps_tracker"
CONF_CAR_MODEL = "car_model"
CONF_CAR_COLOR = "car_color"
CONF_RECORD_DRIVES = "record_drives"
CONF_RECORD_DAYS = "record_days"

DEFAULT_RECORD_DAYS = 7
MAX_RECORD_DAYS = 90

URL_BASE = "/xpeng_drive_tracker"
CARD_FILENAME = "xpeng-drive-tracker-card.js"

# Bumped with the view: the first release kept a destination and a route line.
STORAGE_VERSION = 2

# The car pushes, so this is only the clock the trip engine and the trail need.
TICK_SECONDS = 15
SAVE_EVERY_SECONDS = 30
RESOLVE_COOLDOWN_SECONDS = 5
RECORD_FLUSH_SECONDS = 10

# XPENG only refreshes its drive block while the car is awake, and a parked car
# can answer the hourly query with a stub that carries nothing. Silence for this
# long is an offline car, not a bug.
OFFLINE_SECONDS = 15 * 60

