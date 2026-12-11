"""Where each piece of a car's data comes from.

Entities are found through the registry by platform and unique_id, never by
entity_id text, because owners rename things.

XPENG (``xpengtoolkit/xpengtoolkit``) names its unique_ids
``xpeng_<VIN>_<suffix>``: the tracker is ``xpeng_<VIN>_location`` and the
sensors are ``xpeng_<VIN>_speed``, ``..._shift_state`` and so on. The VIN in the
middle is how a car is recognised and paired.

GPSLogger (Home Assistant's built-in webhook tracker) has no VIN: its unique_id
is whatever ``device=`` string the phone posts. One phone is chosen for a car in
the config entry, because a phone rides in the car rather than belonging to it.

The two platforms differ in what they measure:

- XPENG pushes from the cloud and can go quiet for an hour while parked, so a
  value is only trusted while it is fresh, except the position and the battery,
  which a parked car legitimately leaves alone.
- GPSLogger reports from a phone every 30 s or 25 m, with ``speed`` in m/s and
  ``direction`` in degrees, and is the fresher source for a moving car.

This module imports nothing from Home Assistant.
"""
from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

PLATFORM_XPENG = "xpeng"
PLATFORM_GPSLOGGER = "gpslogger"

# A pushed value that has not been repeated in this long is not a measurement of
# now. The car's drive block is refreshed every 60 s while awake, so this is
# several missed cycles rather than a hiccup.
XPENG_MAX_AGE_SECONDS = 300.0

# A phone tracker reports every 30 s or 25 m; older than this and the car's own
# (slower but authoritative) fix wins, so a phone left at home can't drag the
# marker along the road.
GPS_MAX_AGE_SECONDS = 120.0

ROLE_POSITION = "position"
ROLE_HEADING = "heading"
ROLE_SPEED = "speed"
ROLE_GEAR = "gear"
ROLE_MODE = "mode"
ROLE_BATTERY = "battery"
ROLE_CHARGING = "charging"
ROLE_ODOMETER = "odometer"
ROLE_GPS_POSITION = "gps_position"
ROLE_GPS_HEADING = "gps_heading"
ROLE_GPS_SPEED = "gps_speed"

INVALID_STATES = frozenset({"unknown", "unavailable", "none", ""})
MOVING_GEARS = frozenset({"D", "R", "N"})

VIN_PATTERN = re.compile(r"^xpeng_([0-9A-HJ-NPR-Z]{17})_")
VIN_IN_UNIQUE_ID = re.compile(r"(?<=xpeng_)[0-9A-HJ-NPR-Z]{17}")


@dataclass(frozen=True, slots=True)
class Source:
    """One entity that can fill a role, found by its unique_id's ending."""

    platform: str
    domain: str
    suffix: str
    attribute: str | None = None
    max_age: float | None = None
    # Where the reading is measured when the state carries no unit attribute.
    unit: str | None = None


def _xpeng(domain: str, suffix: str, attribute: str | None = None) -> Source:
    return Source(
        PLATFORM_XPENG,
        domain,
        suffix,
        attribute,
        max_age=None if attribute == "bearing" else XPENG_MAX_AGE_SECONDS,
    )


ROLES: dict[str, tuple[Source, ...]] = {
    # A parked car repeats neither, so these have no age limit of their own; the
    # coordinator decides when the last frame is too old to mean "online".
    ROLE_POSITION: (Source(PLATFORM_XPENG, "device_tracker", "_location"),),
    ROLE_HEADING: (
        _xpeng("sensor", "_heading"),
        Source(PLATFORM_XPENG, "device_tracker", "_location", "bearing"),
    ),
    ROLE_SPEED: (
        _xpeng("sensor", "_speed"),
        _xpeng("device_tracker", "_location", "speed"),
    ),
    ROLE_GEAR: (_xpeng("sensor", "_shift_state"),),
    ROLE_MODE: (_xpeng("sensor", "_vehicle_mode"),),
    ROLE_BATTERY: (Source(PLATFORM_XPENG, "sensor", "_battery_soc"),),
    # The compact entity set keeps the switch and drops binary_sensor.charging,
    # so both shapes are accepted and the freshest one wins.
    ROLE_CHARGING: (
        _xpeng("binary_sensor", "_charging"),
        _xpeng("sensor", "_charging_state"),
    ),
    ROLE_ODOMETER: (_xpeng("sensor", "_odometer"),),
}


@dataclass(frozen=True, slots=True)
class Sample:
    """A source's current value and when it last reported."""

    value: Any
    reported_at: float
    latitude: float | None = None
    longitude: float | None = None


def vin_of(unique_id: str) -> str | None:
    """The VIN a unique_id carries, or ``None`` when it carries none."""
    match = VIN_IN_UNIQUE_ID.search(unique_id)
    return match.group(0) if match else None


def role_for(
    platform: str, domain: str, unique_id: str, vin: str
) -> list[tuple[str, Source]]:
    """Every role one registry entry can fill for a car."""
    match = VIN_PATTERN.match(unique_id)
    if match is None or match.group(1) != vin:
        return []
    suffix = unique_id[match.end() - 1 :]
    return [
        (role, source)
        for role, sources in ROLES.items()
        for source in sources
        if (source.platform, source.domain, source.suffix)
        == (platform, domain, suffix)
    ]


def gps_sources() -> dict[str, tuple[Source, ...]]:
    """The roles one chosen GPSLogger tracker fills.

    ``speed`` is m/s in the webhook's attributes, and ``direction`` is the phone's
    name for the heading. Neither carries a unit attribute, so the unit lives on
    the source.
    """
    position = Source(
        PLATFORM_GPSLOGGER,
        "device_tracker",
        "",
        max_age=GPS_MAX_AGE_SECONDS,
    )
    return {
        ROLE_GPS_POSITION: (position,),
        ROLE_GPS_HEADING: (
            Source(
                PLATFORM_GPSLOGGER,
                "device_tracker",
                "",
                "direction",
                max_age=GPS_MAX_AGE_SECONDS,
            ),
        ),
        ROLE_GPS_SPEED: (
            Source(
                PLATFORM_GPSLOGGER,
                "device_tracker",
                "",
                "speed",
                max_age=GPS_MAX_AGE_SECONDS,
                unit="m/s",
            ),
        ),
    }


def _usable(source: Source, sample: Sample, now: float, started_at: float) -> bool:
    value = sample.value
    if value is None or str(value).lower() in INVALID_STATES:
        return False
    if sample.reported_at < started_at:
        return False
    return source.max_age is None or now - sample.reported_at <= source.max_age


def pick_sample(
    samples: Iterable[tuple[Source, Sample]], now: float, started_at: float
) -> Sample | None:
    """The freshest usable sample of a role, or ``None`` when there isn't one."""
    usable = [
        (source, sample)
        for source, sample in samples
        if _usable(source, sample, now, started_at)
    ]
    if not usable:
        return None
    return max(usable, key=lambda pair: pair[1].reported_at)[1]


def pick(
    samples: Iterable[tuple[Source, Sample]], now: float, started_at: float
) -> Any:
    """The freshest usable value of a role, or ``None`` when there isn't one."""
    sample = pick_sample(samples, now, started_at)
    return None if sample is None else sample.value
