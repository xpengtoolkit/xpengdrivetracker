"""Turn the values picked for each role into a ``Reading``.

The platforms disagree on names and units: XPENG reports speed in km/h, gear as
a small enum decoded to ``N``/``D``/``R``/``P`` and a charge state as words,
while GPSLogger reports metres per second and calls the heading ``direction``.
Everything here is metric, which is what the car reports.

This module imports nothing from Home Assistant.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from .engine import Reading
from .sources import (
    ROLE_BATTERY,
    ROLE_CHARGING,
    ROLE_GEAR,
    ROLE_MODE,
    ROLE_ODOMETER,
    ROLE_SPEED,
)

CHARGING_STATES = frozenset({"charging", "starting"})

MODELS = frozenset({"g6", "g9", "p7", "p5", "g3", "x9"})

# The compact entity set can name a model in the device registry as ``XPENG G6``
# or just ``G6``; a longer trim is still one model name.
MODEL_ALIASES = {
    "g6": "g6",
    "g9": "g9",
    "g9l": "g9",
    "p7": "p7",
    "p7i": "p7",
    "p5": "p5",
    "g3": "g3",
    "g3i": "g3",
    "x9": "x9",
}


def number(value: Any) -> float | None:
    """A float from a state, or ``None`` when it isn't one."""
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _gear(value: Any) -> str | None:
    gear = str(value).upper() if value is not None else None
    return gear if gear in {"P", "D", "R", "N"} else None


def _mode(value: Any) -> str | None:
    """The car's own parked/standby/driving verdict, in lower case."""
    if value is None:
        return None
    text = str(value).strip().lower()
    return text if text in {"parked", "standby", "driving"} else None


def _charging(value: Any) -> bool | None:
    """Whether the car is charging, from a switch or from the state's words."""
    if value is None:
        return None
    if isinstance(value, bool):
        return value
    text = str(value).strip().lower()
    if text in {"on", "off"}:
        return text == "on"
    return text in CHARGING_STATES


def car_model(car_type: Any, device_model: str | None = None) -> str | None:
    """Which drawing a car gets, from ``XPENG G6`` or ``g6``, if it's known."""
    for value in (car_type, device_model):
        text = str(value or "").lower().replace("_", "").replace(" ", "")
        text = text.removeprefix("xpeng").removeprefix("model")
        if text in MODEL_ALIASES:
            return MODEL_ALIASES[text]
    return None


def build_reading(
    values: Mapping[str, Any],
    now: float,
    *,
    at_home: bool | None = None,
    zone: str | None = None,
    distance_home: float | None = None,
    travelled: float | None = None,
    online: bool = True,
) -> Reading:
    """The car right now, from the value picked for each role."""
    return Reading(
        timestamp=now,
        speed=number(values.get(ROLE_SPEED)),
        gear=_gear(values.get(ROLE_GEAR)),
        mode=_mode(values.get(ROLE_MODE)),
        charging=_charging(values.get(ROLE_CHARGING)),
        odometer=number(values.get(ROLE_ODOMETER)),
        travelled=travelled,
        battery=number(values.get(ROLE_BATTERY)),
        at_home=at_home,
        zone=zone,
        distance_home=distance_home,
        online=online,
    )
