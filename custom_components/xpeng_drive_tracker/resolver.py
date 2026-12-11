"""Find cars and their sources in the entity registry.

XPENG is the car: its entities carry the VIN in the unique_id, so a car is a VIN
with a device behind it. GPSLogger is a phone, which is why one is chosen for the
car rather than discovered from it; with exactly one phone tracker set up the
choice is made for the owner.
"""
from __future__ import annotations

from collections.abc import Mapping

from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from .sources import (
    PLATFORM_GPSLOGGER,
    PLATFORM_XPENG,
    ROLES,
    Source,
    gps_sources,
    role_for,
    vin_of,
)

PLATFORMS = frozenset({PLATFORM_XPENG, PLATFORM_GPSLOGGER})

type Sources = dict[str, list[tuple[str, Source]]]


def find_cars(hass: HomeAssistant) -> dict[str, str]:
    """Every XPENG car the integration knows about, as VIN to display name."""
    devices = dr.async_get(hass)
    cars: dict[str, str] = {}
    for entry in er.async_get(hass).entities.values():
        if entry.platform != PLATFORM_XPENG:
            continue
        vin = vin_of(entry.unique_id)
        if vin is None:
            continue
        device = devices.async_get(entry.device_id) if entry.device_id else None
        name = device and (device.name_by_user or device.name)
        if name or vin not in cars:
            cars[vin] = name or vin
    return cars


def find_device_model(hass: HomeAssistant, vin: str) -> str | None:
    """The model XPENG's integration reports for this car."""
    devices = dr.async_get(hass)
    for entry in er.async_get(hass).entities.values():
        if (
            entry.platform == PLATFORM_XPENG
            and entry.device_id
            and vin_of(entry.unique_id) == vin
        ):
            device = devices.async_get(entry.device_id)
            if device is not None and device.model:
                return device.model
    return None


def gps_trackers(hass: HomeAssistant) -> dict[str, str]:
    """Every GPSLogger tracker set up, as entity_id to the name it posts."""
    entities = er.async_get(hass)
    found: dict[str, str] = {}
    for entry in entities.entities.values():
        if entry.platform != PLATFORM_GPSLOGGER or entry.disabled:
            continue
        found[entry.entity_id] = entry.name or entry.original_name or entry.unique_id
    return found


def find_sources(
    hass: HomeAssistant,
    vin: str,
    gps_tracker: str | None = None,
    overrides: Mapping[str, str] | None = None,
) -> Sources:
    """The entities that can fill each role, with overrides replacing the rest."""
    sources: Sources = {}
    for entry in er.async_get(hass).entities.values():
        if entry.platform != PLATFORM_XPENG or entry.disabled:
            continue
        for role, source in role_for(
            entry.platform, entry.domain, entry.unique_id, vin
        ):
            sources.setdefault(role, []).append((entry.entity_id, source))

    trackers = gps_trackers(hass)
    chosen = gps_tracker
    if chosen not in trackers and gps_tracker is None and len(trackers) == 1:
        chosen = next(iter(trackers))
    if chosen in trackers:
        for role, candidates in gps_sources().items():
            sources[role] = [(chosen, candidates[0])]

    for role, entity_id in (overrides or {}).items():
        if role in ROLES:
            domain = entity_id.partition(".")[0]
            source = Source("", domain, "", ROLES[role][0].attribute)
            sources[role] = [(entity_id, source)]
        elif role in gps_sources():
            domain = entity_id.partition(".")[0]
            source = Source("", domain, "", gps_sources()[role][0].attribute)
            sources[role] = [(entity_id, source)]
    return sources
