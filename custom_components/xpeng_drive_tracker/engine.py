"""Decide when a car is on a drive, and what happened during it.

Every rule here comes from a drive that went wrong on the platform this was
ported from, and the reasons still hold:

- Speed proves driving on its own. XPENG's ``instant.drive.shift_state`` has
  frozen at ``P`` for a whole drive while ``interval.drive`` and the odometer
  kept moving, so a real ``D``, ``R`` or ``N`` is proof but ``P`` proves nothing.
- ``charging`` is only ever evidence *against* driving when the car is not
  moving: a stale restored ``Charging`` must not veto a car clearly at speed.
- Silence is not parking. XPENG answers a parked car's hourly query with a stub
  that carries nothing, so a value that stops arriving must not read as zero.

There is no route, destination, ETA or arrival time on XPENG. What replaces them
is honest: a trip is a speed, a start and an end; a zone crossing is an arrival;
home within ``ARRIVING_KM`` is "arriving". Nothing here predicts the road.

``None`` in a ``Reading`` means the value is unknown or stale, which is different
from a car reporting zero. A silent stream therefore pauses the engine rather
than looking like a parked car, and a trip that stays silent for 30 minutes is
dropped without an event.

``update`` must also be called on a timer, because a car asleep in a garage sends
nothing and the delays below only advance when a reading arrives.

This module imports nothing from Home Assistant, so a recorded drive can be
replayed through it directly.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

PROOF_SPEED_KMH = 15
CREEP_SPEED_KMH = 5
MOVING_GEARS = frozenset({"D", "R", "N"})

DRIVING_OFF_SECONDS = 60
TRIP_END_SECONDS = 180
SILENT_TRIP_MAX_SECONDS = 1800

# A car that stops reporting mid-drive is parked with a dead phone far more often
# than it is still driving, so a long enough silence ends the trip quietly.
SILENT_END_SECONDS = 600

EVENT_DRIVE_STARTED = "drive_started"
EVENT_DRIVE_ENDED = "drive_ended"
EVENT_ARRIVED = "arrived"

STATE_PARKED = "parked"
STATE_DRIVING = "driving"
STATE_ARRIVING = "arriving"
STATE_CHARGING = "charging"
STATE_OFFLINE = "offline"

#: How close to home counts as arriving, in kilometres. A radius, not a route.
ARRIVING_KM = 1.5


@dataclass(frozen=True, slots=True)
class Reading:
    """The car at one moment, with anything unknown or stale as ``None``."""

    timestamp: float
    speed: float | None = None
    gear: str | None = None
    mode: str | None = None
    charging: bool | None = None
    odometer: float | None = None
    travelled: float | None = None
    battery: float | None = None
    at_home: bool | None = None
    zone: str | None = None
    distance_home: float | None = None
    online: bool = True


@dataclass(frozen=True, slots=True)
class DriveEvent:
    """Something an automation can hook."""

    type: str
    data: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class Trip:
    """One drive, kept across a restart so its events never repeat."""

    started_at: float
    from_home: bool | None = None
    start_odometer: float | None = None
    start_battery: float | None = None
    zones_seen: list[str] = field(default_factory=list)
    restored: bool = False


def driving_evidence(reading: Reading) -> bool | None:
    """What this reading alone says, or ``None`` when it says nothing."""
    if reading.speed is None and reading.gear is None and reading.mode is None:
        return None
    speed = reading.speed or 0
    if speed >= PROOF_SPEED_KMH or reading.gear in MOVING_GEARS:
        return True
    if reading.mode == "driving":
        return True
    if reading.charging:
        return False
    return speed >= CREEP_SPEED_KMH


def trip_km(
    trip: Trip, odometer: float | None, travelled: float | None
) -> float | None:
    """How far a trip has gone, by the odometer if it was read at both ends.

    XPENG's odometer is whole kilometres, so a trip shorter than a kilometre can
    read as zero. The path driven stands in whenever the odometer can't tell.
    """
    if odometer is not None and trip.start_odometer is not None:
        distance = odometer - trip.start_odometer
        if distance > 0:
            return distance
    return travelled


def is_home(name: str) -> bool:
    """Whether a zone name means home."""
    return name.lower() == "home"


class TripEngine:
    """Turns a stream of readings into a driving state and drive events."""

    def __init__(self, arriving_km: float = ARRIVING_KM) -> None:
        self.arriving_km = arriving_km
        self.driving = False
        self.trip: Trip | None = None
        self._last_evidence_at: float | None = None
        self._idle_since: float | None = None
        self._last: Reading | None = None

    def update(self, reading: Reading) -> list[DriveEvent]:
        """Take one reading and return the events it caused."""
        events: list[DriveEvent] = []
        self._expire_silent_trip(reading)

        evidence = driving_evidence(reading)
        if evidence is not None:
            self._last_evidence_at = reading.timestamp
        if evidence is True:
            self._on_driving(reading, events)
        elif evidence is False or self._idle_since is not None or self._silent_too_long(reading):
            self._on_idle(reading, events)

        if self.trip is not None and self.driving:
            self._report_zone(reading, events)
        self._last = reading
        return events

    def _silent_too_long(self, reading: Reading) -> bool:
        """Whether nothing has been heard for long enough to call the car stopped."""
        if self.trip is None or self._last_evidence_at is None:
            return False
        return reading.timestamp - self._last_evidence_at > SILENT_END_SECONDS

    def _expire_silent_trip(self, reading: Reading) -> None:
        """Drop a trip nothing has been heard about for a long time.

        A long outage leaves a restored trip with no meaning, and the bias is to
        miss an event rather than start a drive nobody took.
        """
        if (
            self.trip is not None
            and self._last_evidence_at is not None
            and reading.timestamp - self._last_evidence_at > SILENT_TRIP_MAX_SECONDS
        ):
            self.trip = None
            self.driving = False
            self._idle_since = None

    def _on_driving(self, reading: Reading, events: list[DriveEvent]) -> None:
        self._idle_since = None
        self.driving = True
        if self.trip is not None:
            self.trip.restored = False
            return
        # The place a drive begins is not somewhere it arrived.
        self.trip = Trip(
            started_at=reading.timestamp,
            from_home=reading.at_home,
            start_odometer=reading.odometer,
            start_battery=reading.battery,
            zones_seen=[reading.zone] if reading.zone else [],
        )
        events.append(
            DriveEvent(
                EVENT_DRIVE_STARTED,
                {
                    "from_home": reading.at_home,
                    "battery": reading.battery,
                    "odometer": reading.odometer,
                },
            )
        )

    def _on_idle(self, reading: Reading, events: list[DriveEvent]) -> None:
        if self._idle_since is None:
            self._idle_since = reading.timestamp
        idle = reading.timestamp - self._idle_since
        if idle >= DRIVING_OFF_SECONDS:
            self.driving = False
        if self.trip is None or idle < TRIP_END_SECONDS:
            return
        trip = self.trip
        self.trip = None
        # A drive that ended across a restart stays silent: the bias here is
        # to miss an event rather than to fire a wrong one.
        if not trip.restored:
            events.append(self._ended(trip, reading))

    def _ended(self, trip: Trip, reading: Reading) -> DriveEvent:
        ended_at = self._idle_since or reading.timestamp
        duration = ended_at - trip.started_at
        distance = trip_km(trip, reading.odometer, reading.travelled)
        if distance is not None:
            distance = round(distance, 1)
        battery_used = None
        if reading.battery is not None and trip.start_battery is not None:
            battery_used = round(trip.start_battery - reading.battery, 1)
        average_speed = None
        if distance is not None and duration > 0:
            average_speed = round(distance / (duration / 3600), 1)
        return DriveEvent(
            EVENT_DRIVE_ENDED,
            {
                "distance": distance,
                "duration": round(duration),
                "average_speed": average_speed,
                "battery_used": battery_used,
                "ended_zone": reading.zone,
            },
        )

    def _report_zone(self, reading: Reading, events: list[DriveEvent]) -> None:
        """Announce a zone the car entered after the drive began."""
        trip = self.trip
        zone = reading.zone
        if trip is None or not zone or zone in trip.zones_seen:
            return
        trip.zones_seen.append(zone)
        events.append(
            DriveEvent(EVENT_ARRIVED, {"zone": zone, "home": is_home(zone)})
        )

    @property
    def state(self) -> str:
        """The drive state of the last reading."""
        last = self._last
        if last is None:
            return STATE_OFFLINE
        if not self.driving:
            if not last.online:
                return STATE_OFFLINE
            return STATE_CHARGING if last.charging else STATE_PARKED
        if (
            last.distance_home is not None
            and last.distance_home <= self.arriving_km
        ):
            return STATE_ARRIVING
        return STATE_DRIVING

    @property
    def arriving(self) -> bool:
        """Whether the last reading has the car close to home and moving."""
        last = self._last
        return bool(
            self.driving
            and last is not None
            and last.distance_home is not None
            and last.distance_home <= self.arriving_km
        )

    def as_dict(self) -> dict[str, Any]:
        """The engine's memory as plain data for ``Store``."""
        return {
            "driving": self.driving,
            "trip": asdict(self.trip) if self.trip is not None else None,
            "last_evidence_at": self._last_evidence_at,
            "idle_since": self._idle_since,
        }

    @classmethod
    def from_dict(
        cls, data: dict[str, Any], arriving_km: float = ARRIVING_KM
    ) -> TripEngine:
        """Rebuild an engine after a restart.

        The trip is marked restored, so a drive that ended across a restart never
        fires a second ``drive_ended``.
        """
        engine = cls(arriving_km)
        engine.driving = data.get("driving", False)
        trip = data.get("trip")
        if trip is not None:
            engine.trip = Trip(**{**trip, "restored": True})
        engine._last_evidence_at = data.get("last_evidence_at")
        engine._idle_since = data.get("idle_since")
        return engine
