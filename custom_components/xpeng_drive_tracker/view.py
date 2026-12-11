"""What the integration publishes about a car at one moment.

Entities and the websocket both read this one object, so a value hidden here is
hidden everywhere.

There is no destination, route, ETA or traffic figure: XPENG's API exposes none,
and inventing one would be worse than saying nothing. What is published is what
the car and the phone did - where it is, how fast, which zone it is in, how far
the current trip has run and what the last one was.

This module imports nothing from Home Assistant.
"""
from __future__ import annotations

from dataclasses import dataclass, fields
from typing import Any

from .engine import TripEngine, trip_km


@dataclass(frozen=True, slots=True)
class DriveView:
    """One car, ready to publish, with anything unknown as ``None``."""

    state: str
    driving: bool
    zone: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    heading: float | None = None
    speed: float | None = None
    battery: float | None = None
    odometer: float | None = None
    position_at: float | None = None
    position_source: str | None = None
    trip_started_at: float | None = None
    trip_distance: float | None = None
    trip_duration: int | None = None
    trip_average_speed: float | None = None
    trip_battery_used: float | None = None
    last_trip_distance: float | None = None
    last_trip_duration: int | None = None
    last_trip_average_speed: float | None = None
    last_trip_battery_used: float | None = None
    model: str | None = None
    paint: str | None = None
    roof: str | None = None

    def as_wire(self) -> dict[str, Any]:
        """Plain data for the websocket."""
        return {item.name: getattr(self, item.name) for item in fields(self)}


def changed(old: dict[str, Any], new: dict[str, Any]) -> dict[str, Any]:
    """What differs in ``new`` from ``old``, as a card is sent it."""
    return {key: value for key, value in new.items() if value != old.get(key)}


def _minutes(seconds: float | None) -> int | None:
    return None if seconds is None else round(seconds / 60)


def build_view(
    engine: TripEngine,
    *,
    now: float,
    odometer: float | None = None,
    travelled: float | None = None,
    last_trip: dict[str, Any] | None = None,
    **car: float | str | None,
) -> DriveView:
    """The view of a car from what the engine and its sources say now."""
    trip = engine.trip
    held = last_trip or {}

    trip_distance = None
    trip_duration = None
    trip_battery_used = None
    trip_average_speed = None
    if trip is not None:
        distance = trip_km(trip, odometer, travelled)
        duration = max(now - trip.started_at, 0.0)
        trip_distance = None if distance is None else round(distance, 1)
        trip_duration = _minutes(duration)
        if trip.start_battery is not None and car.get("battery") is not None:
            trip_battery_used = round(trip.start_battery - car["battery"], 1)
        if trip_distance is not None and duration > 0:
            trip_average_speed = round(trip_distance / (duration / 3600), 1)

    return DriveView(
        state=engine.state,
        driving=engine.driving,
        trip_started_at=trip.started_at if trip is not None else None,
        trip_distance=trip_distance,
        trip_duration=trip_duration,
        trip_average_speed=trip_average_speed,
        trip_battery_used=trip_battery_used,
        last_trip_distance=held.get("distance"),
        last_trip_duration=_minutes(held.get("duration")),
        last_trip_average_speed=held.get("average_speed"),
        last_trip_battery_used=held.get("battery_used"),
        odometer=odometer,
        **car,
    )
