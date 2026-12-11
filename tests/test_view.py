"""What gets published about a car."""
from __future__ import annotations

from xpeng_drive_tracker_isolated.engine import Reading, TripEngine
from xpeng_drive_tracker_isolated.view import build_view, changed


def on_a_trip(km: float | None = 12.0) -> TripEngine:
    engine = TripEngine()
    engine.update(Reading(0, speed=50, gear="D", odometer=100.0, battery=80.0))
    engine.update(Reading(600, speed=50, gear="D", odometer=100.0 + (km or 0)))
    return engine


def test_a_trip_publishes_its_distance_duration_and_battery() -> None:
    view = build_view(
        on_a_trip(), now=600, odometer=110.0, battery=74.0, latitude=10.0, longitude=20.0
    )
    assert view.trip_distance == 10.0
    assert view.trip_duration == 10
    assert view.trip_battery_used == 6.0
    assert view.trip_average_speed == 60.0
    assert view.state == "driving"


def test_the_odometer_is_not_needed_for_distance() -> None:
    engine = TripEngine()
    engine.update(Reading(0, speed=50, gear="D", battery=80.0))
    engine.update(Reading(60, speed=50, gear="D", travelled=0.4, battery=79.5))
    view = build_view(engine, now=60, travelled=0.4, battery=79.5)
    assert view.trip_distance == 0.4
    assert view.trip_duration == 1


def test_a_finished_trip_is_held_as_the_last_one() -> None:
    held = {
        "distance": 12.5,
        "duration": 900.0,
        "average_speed": 50.0,
        "battery_used": 4.0,
    }
    view = build_view(TripEngine(), now=1000, last_trip=held)
    assert view.trip_started_at is None
    assert view.last_trip_distance == 12.5
    assert view.last_trip_duration == 15
    assert view.last_trip_average_speed == 50.0
    assert view.last_trip_battery_used == 4.0


def test_a_charging_car_says_so() -> None:
    engine = TripEngine()
    engine.update(Reading(0, speed=0, gear="P", charging=True))
    assert build_view(engine, now=0).state == "charging"


def test_changed_reports_only_what_moved() -> None:
    old = {"state": "parked", "speed": 0.0, "battery": 70.0}
    new = {"state": "parked", "speed": 12.0, "battery": 70.0}
    assert changed(old, new) == {"speed": 12.0}
    assert changed(old, dict(old)) == {}
