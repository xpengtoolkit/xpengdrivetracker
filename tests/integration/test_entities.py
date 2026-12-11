"""What the integration publishes about a car, and what the sources drive."""
from __future__ import annotations

import pytest

from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from .conftest import Car, zone

DRIVE_STATE = "sensor.test_car_drive_state"
ZONE = "sensor.test_car_zone"
TRIP_DISTANCE = "sensor.test_car_trip_distance"
TRIP_DURATION = "sensor.test_car_trip_duration"
TRIP_AVERAGE_SPEED = "sensor.test_car_trip_average_speed"
TRIP_BATTERY_USED = "sensor.test_car_trip_battery_used"
LAST_DISTANCE = "sensor.test_car_last_trip_distance"
LAST_DURATION = "sensor.test_car_last_trip_duration"
LAST_AVERAGE_SPEED = "sensor.test_car_last_trip_average_speed"
LAST_BATTERY_USED = "sensor.test_car_last_trip_battery_used"
DRIVING = "binary_sensor.test_car_driving"
ARRIVING = "binary_sensor.test_car_arriving"

PUBLISHED = {
    DRIVE_STATE: "sensor",
    ZONE: "sensor",
    TRIP_DISTANCE: "sensor",
    TRIP_DURATION: "sensor",
    TRIP_AVERAGE_SPEED: "sensor",
    TRIP_BATTERY_USED: "sensor",
    LAST_DISTANCE: "sensor",
    LAST_DURATION: "sensor",
    LAST_AVERAGE_SPEED: "sensor",
    LAST_BATTERY_USED: "sensor",
    DRIVING: "binary_sensor",
    ARRIVING: "binary_sensor",
}


async def test_the_published_entities_are_the_whole_contract(
    car: Car, hass: HomeAssistant
) -> None:
    await car.start()
    entries = er.async_entries_for_config_entry(
        er.async_get(hass), car.entry.entry_id
    )
    assert {entry.entity_id for entry in entries} == set(PUBLISHED)
    assert {entry.domain for entry in entries} == {"sensor", "binary_sensor"}
    assert len({entry.device_id for entry in entries}) == 1

    assert hass.states.get(DRIVE_STATE).state == "parked"
    assert hass.states.get(ZONE).state == STATE_UNKNOWN
    assert hass.states.get(DRIVING).state == STATE_OFF
    assert hass.states.get(ARRIVING).state == STATE_OFF
    await car.stop()


@pytest.mark.parametrize(
    ("role", "value"),
    [("speed", "20"), ("gear", "D"), ("mode", "Driving")],
)
async def test_any_kind_of_evidence_starts_a_drive(
    car: Car, hass: HomeAssistant, role: str, value: str
) -> None:
    await car.start()
    await car.report(role, value)
    assert car.types == ["drive_started"]
    assert car.coordinator.data.driving is True
    assert hass.states.get(DRIVE_STATE).state == "driving"
    assert hass.states.get(DRIVING).state == STATE_ON
    await car.stop()


async def test_the_phone_draws_the_car_while_driving_and_the_car_when_parked(
    car: Car, hass: HomeAssistant
) -> None:
    await car.start()
    await car.report("speed", "0")
    await car.report("gear", "P")
    await car.move(10.5, 20.5)
    assert car.coordinator.data.position_source == "xpeng"
    assert car.coordinator.data.latitude == 10.5

    await car.report("gear", "D")
    await car.wait(15)
    assert car.coordinator.data.position_source == "gpslogger"
    assert car.coordinator.data.latitude == 10.0

    await car.move_phone(10.0, 20.0, speed=0)
    await car.report("gear", "P")
    await car.report("speed", "0")
    await car.wait(75)
    assert car.coordinator.data.driving is False
    assert car.coordinator.data.position_source == "xpeng"
    assert car.coordinator.data.latitude == 10.5
    await car.stop()


async def test_a_phone_fix_older_than_two_minutes_falls_back_to_the_car(
    car: Car,
) -> None:
    await car.start()
    await car.move(10.5, 20.5)
    await car.move_phone(10.0, 20.0, speed=10)
    assert car.coordinator.data.position_source == "gpslogger"

    await car.report("gear", "D")
    await car.wait(65)
    await car.report("gear", "D")
    await car.wait(65)
    # The phone posted at t=0, so its fix is now stale; the gear keeps the trip alive.
    assert car.coordinator.data.driving is True
    assert car.coordinator.data.position_source == "xpeng"
    assert car.coordinator.data.latitude == 10.5
    await car.stop()


async def test_the_cars_speed_goes_stale_but_its_position_does_not(
    car: Car,
) -> None:
    await car.start()
    await car.move(10.5, 20.5)
    await car.report("gear", "D")
    await car.report("speed", "40")
    await car.wait(150)
    await car.report("gear", "D")
    await car.wait(150)
    await car.report("gear", "D")
    await car.wait(10)

    # The pushed speed expires after five minutes; the parked-position sample does not.
    assert car.coordinator.data.speed is None
    assert car.coordinator.data.latitude == 10.5
    assert car.coordinator.data.longitude == 20.5
    assert car.coordinator.data.driving is True
    await car.stop()


async def test_a_trip_publishes_its_figures_and_holds_the_last_one(
    car: Car, hass: HomeAssistant
) -> None:
    await car.start()
    await car.report("gear", "D")
    await car.report("odometer", "1000")
    await car.report("battery", "80")
    await car.move_phone(10.2, 20.2, speed=10)
    await car.report("odometer", "1001.2")
    await car.report("battery", "74.4")
    await car.wait(120)

    assert hass.states.get(TRIP_DISTANCE).state == "1.2"
    assert hass.states.get(TRIP_DURATION).state == "2"
    assert hass.states.get(TRIP_AVERAGE_SPEED).state == "36.0"
    assert hass.states.get(TRIP_BATTERY_USED).state == "5.6"

    await car.move_phone(10.1, 20.1, speed=0)
    await car.report("speed", "0")
    await car.report("gear", "P")
    await car.wait(200)

    assert car.types == ["drive_started", "drive_ended"]
    ended = car.events[-1].data
    assert ended["distance"] == 1.2
    assert ended["duration"] == 120
    assert ended["average_speed"] == 36.0
    assert ended["battery_used"] == 5.6
    assert hass.states.get(TRIP_DISTANCE).state == STATE_UNKNOWN
    assert hass.states.get(LAST_DISTANCE).state == "1.2"
    assert hass.states.get(LAST_DURATION).state == "2"
    assert hass.states.get(LAST_AVERAGE_SPEED).state == "36.0"
    assert hass.states.get(LAST_BATTERY_USED).state == "5.6"
    assert hass.states.get(DRIVE_STATE).state == "parked"
    await car.stop()


async def test_the_trail_grows_only_in_a_trip_and_restarts_with_the_next(
    car: Car,
) -> None:
    await car.start()
    assert car.coordinator.trail.points == []

    await car.report("gear", "D")
    await car.move_phone(10.01, 20.0, speed=10)
    await car.move_phone(10.02, 20.0, speed=10)
    assert len(car.coordinator.trail.points) == 3

    # The car's own fix is left where it stopped, so switching back adds nothing.
    await car.move(10.02, 20.0)
    await car.move_phone(10.02, 20.0, speed=0)
    await car.report("speed", "0")
    await car.report("gear", "P")
    await car.wait(200)
    assert car.types == ["drive_started", "drive_ended"]

    await car.move_phone(10.5, 20.5, speed=0)
    assert len(car.coordinator.trail.points) == 3

    await car.report("gear", "D")
    # The reading that starts the trip still draws the car's last parked fix.
    assert len(car.coordinator.trail.points) == 1
    assert car.coordinator.trail.points[0][:2] == (10.02, 20.0)
    await car.wait(15)
    assert [point[:2] for point in car.coordinator.trail.points] == [
        (10.02, 20.0),
        (10.5, 20.5),
    ]
    await car.stop()


async def test_entering_a_zone_after_the_start_fires_arrived(
    car: Car, hass: HomeAssistant
) -> None:
    zone(hass, "home", 10.0, 20.0)
    zone(hass, "work", 10.005, 20.0, radius=300)
    await car.start()
    await car.report("gear", "D")
    assert car.types == ["drive_started"]
    assert hass.states.get(ZONE).state == "home"

    await car.move_phone(10.005, 20.0, speed=10)
    assert car.types == ["drive_started", "arrived"]
    assert car.events[-1].data == {"zone": "work", "home": False}
    assert hass.states.get(ZONE).state == "work"
    assert hass.states.get(ZONE).attributes["position_source"] == "gpslogger"
    await car.stop()


async def test_arriving_is_home_within_1_5_km_while_driving(
    car: Car, hass: HomeAssistant
) -> None:
    zone(hass, "home", 10.0, 20.0)
    await car.start()
    await car.report("gear", "D")
    await car.move_phone(10.01, 20.0, speed=10)
    assert hass.states.get(DRIVE_STATE).state == "arriving"
    assert hass.states.get(ARRIVING).state == STATE_ON

    await car.move_phone(10.02, 20.0, speed=10)
    assert hass.states.get(DRIVE_STATE).state == "driving"
    assert hass.states.get(ARRIVING).state == STATE_OFF
    await car.stop()


async def test_a_charging_car_says_so(car: Car, hass: HomeAssistant) -> None:
    await car.start()
    await car.report("charging", "on")
    assert hass.states.get(DRIVE_STATE).state == "charging"
    assert hass.states.get(DRIVING).state == STATE_OFF

    await car.report("charging", "off")
    assert hass.states.get(DRIVE_STATE).state == "parked"
    await car.stop()


async def test_a_car_that_stops_reporting_goes_offline(car: Car) -> None:
    await car.start()
    await car.wait(920)
    assert car.coordinator.data.state == "offline"
    # A parked car's last fix is still where the car is.
    assert car.coordinator.data.latitude == 10.0
    await car.stop()


async def test_a_quiet_entity_is_not_rewritten(car: Car, hass: HomeAssistant) -> None:
    await car.start()
    await car.report("speed", "40")
    before = hass.states.get(DRIVE_STATE).last_reported
    car.freezer.tick(1)
    await car.report("speed", "41")
    assert hass.states.get(DRIVE_STATE).state == "driving"
    assert hass.states.get(DRIVE_STATE).last_reported == before
    await car.stop()
