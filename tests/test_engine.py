"""Replay the drives behind each trip engine rule.

Each scenario follows a real incident, with invented names and no positions.
Fixtures in this repo must never hold a real home or a real destination.
"""
from __future__ import annotations

from xpeng_drive_tracker_isolated.engine import (
    STATE_ARRIVING,
    STATE_CHARGING,
    STATE_DRIVING,
    STATE_OFFLINE,
    STATE_PARKED,
    Reading,
    Trip,
    TripEngine,
    driving_evidence,
    trip_km,
)

MOVING = {"speed": 60.0, "gear": "D"}
PARKED = {"speed": 0.0, "gear": "P"}


def feed(engine: TripEngine, start: int, stop: int, step: int = 10, **fields):
    """Send identical readings from ``start`` to ``stop`` and return the event
    names."""
    names = []
    for now in range(start, stop, step):
        names += [e.type for e in engine.update(Reading(now, **fields))]
    return names


def test_speed_proves_driving_when_gear_sticks_at_park() -> None:
    # The car's shift_state froze at P for a whole drive while the odometer
    # and the interval speed kept moving.
    assert driving_evidence(Reading(0, speed=95, gear="P")) is True
    assert driving_evidence(Reading(0, speed=0, gear="P")) is False


def test_a_real_gear_proves_driving() -> None:
    assert driving_evidence(Reading(0, speed=0, gear="D")) is True
    assert driving_evidence(Reading(0, speed=0, gear="R")) is True


def test_the_vehicle_mode_proves_driving() -> None:
    assert driving_evidence(Reading(0, speed=0, gear="P", mode="driving")) is True


def test_a_real_gear_holds_a_drive_through_stopped_traffic() -> None:
    engine = TripEngine()
    feed(engine, 0, 60, **MOVING)
    assert feed(engine, 60, 600, speed=0.0, gear="D") == []
    assert engine.driving


def test_stale_charging_cannot_veto_a_moving_car() -> None:
    # Restored mid-charge, and never updated on the unplug.
    engine = TripEngine()
    assert feed(engine, 0, 60, speed=70.0, gear="D", charging=True) == [
        "drive_started"
    ]


def test_charging_vetoes_a_slow_blip() -> None:
    engine = TripEngine()
    assert feed(engine, 0, 60, speed=4.0, gear="P", charging=True) == []
    assert not engine.driving


def test_a_drive_ends_after_three_minutes_stopped() -> None:
    engine = TripEngine()
    feed(engine, 0, 60, **MOVING)
    assert feed(engine, 60, 200, **PARKED) == []
    events = [event for event in engine.update(Reading(240, **PARKED))]
    assert [event.type for event in events] == ["drive_ended"]
    ended = events[0].data
    # The trip ended when the car stopped, at 60, not when that was noticed.
    assert ended["duration"] == 60
    assert engine.trip is None


def test_a_trip_reports_distance_battery_and_average() -> None:
    engine = TripEngine()
    engine.update(Reading(0, speed=50, gear="D", odometer=1000, battery=80))
    engine.update(Reading(60, speed=50, gear="D", odometer=1010, battery=76))
    engine.update(Reading(600, speed=0, gear="P", odometer=1015, battery=74))
    events = engine.update(Reading(900, speed=0, gear="P", odometer=1015, battery=74))
    ended = next(event for event in events if event.type == "drive_ended").data
    assert ended["distance"] == 15
    assert ended["battery_used"] == 6.0
    assert ended["duration"] == 600
    assert ended["average_speed"] == 90.0


def test_the_odometer_stands_in_when_it_cannot_tell() -> None:
    trip = Trip(started_at=0, start_odometer=None)
    assert trip_km(trip, 10, 3.5) == 3.5
    # An odometer that did not move is a free-place, not a zero-length drive.
    short = Trip(started_at=0, start_odometer=100.0)
    assert trip_km(short, 100.0, 0.4) == 0.4


def test_a_zone_announces_once_and_not_the_one_it_started_in() -> None:
    engine = TripEngine()
    assert feed(engine, 0, 20, speed=50.0, gear="D", zone="home") == [
        "drive_started"
    ]
    assert feed(engine, 20, 40, speed=50.0, gear="D", zone="work") == ["arrived"]
    # Stopping inside the zone and driving on does not announce it again.
    assert feed(engine, 40, 120, speed=50.0, gear="D", zone="work") == []
    assert feed(engine, 120, 140, speed=50.0, gear="D", zone="shop") == ["arrived"]


def test_a_silent_car_finally_ends_its_trip() -> None:
    engine = TripEngine()
    engine.update(Reading(0, speed=50, gear="D"))
    assert engine.driving
    # Nothing at all arrives: no speed, no gear, no mode.
    assert feed(engine, 10, 620) == []
    assert engine.driving
    types = feed(engine, 620, 900)
    assert types == ["drive_ended"]
    assert not engine.driving
    assert engine.trip is None


def test_a_restored_trip_never_ends_twice() -> None:
    engine = TripEngine.from_dict(
        {
            "driving": True,
            "trip": {
                "started_at": 0,
                "from_home": True,
                "start_odometer": 100.0,
                "start_battery": 80.0,
                "zones_seen": ["home"],
            },
            "last_evidence_at": 0,
            "idle_since": None,
        }
    )
    assert engine.trip is not None and engine.trip.restored
    events = engine.update(Reading(30, speed=0, gear="P", odometer=101.0))
    events += engine.update(Reading(400, speed=0, gear="P", odometer=101.0))
    assert [event.type for event in events] == []


def test_the_state_follows_the_car() -> None:
    engine = TripEngine()
    engine.update(Reading(0, speed=0, gear="P"))
    assert engine.state == STATE_PARKED
    engine.update(Reading(10, speed=0, gear="P", charging=True))
    assert engine.state == STATE_CHARGING
    engine.update(Reading(20, speed=0, gear="P", online=False))
    assert engine.state == STATE_OFFLINE
    engine.update(Reading(30, speed=50, gear="D"))
    assert engine.state == STATE_DRIVING
    engine.update(Reading(40, speed=50, gear="D", distance_home=1.0))
    assert engine.state == STATE_ARRIVING
    assert engine.arriving
