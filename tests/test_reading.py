"""Build a Reading from the values picked for each role."""
from __future__ import annotations

from datetime import UTC, datetime

from xpeng_drive_tracker_isolated.reading import (
    build_reading,
    car_model,
    number,
)
from xpeng_drive_tracker_isolated.sources import (
    ROLE_BATTERY,
    ROLE_CHARGING,
    ROLE_GEAR,
    ROLE_MODE,
    ROLE_SPEED,
)

NOW = datetime(2026, 1, 15, 12, 0, tzinfo=UTC)


def test_an_empty_reading_knows_nothing() -> None:
    reading = build_reading({}, NOW.timestamp())
    assert reading.speed is None
    assert reading.gear is None
    assert reading.mode is None
    assert reading.charging is None
    assert reading.battery is None
    assert reading.online


def test_a_gear_is_normalised() -> None:
    assert build_reading({ROLE_GEAR: "d"}, 0).gear == "D"
    assert build_reading({ROLE_GEAR: "P"}, 0).gear == "P"
    assert build_reading({ROLE_GEAR: "N"}, 0).gear == "N"


def test_an_unknown_gear_is_no_gear() -> None:
    assert build_reading({ROLE_GEAR: "SNA"}, 0).gear is None
    assert build_reading({ROLE_GEAR: "unknown"}, 0).gear is None


def test_the_vehicle_mode_is_read_as_words() -> None:
    assert build_reading({ROLE_MODE: "Driving"}, 0).mode == "driving"
    assert build_reading({ROLE_MODE: "Parked"}, 0).mode == "parked"
    assert build_reading({ROLE_MODE: "Standby"}, 0).mode == "standby"
    assert build_reading({ROLE_MODE: "asleep"}, 0).mode is None


def test_speed_arrives_as_text_from_a_state() -> None:
    assert build_reading({ROLE_SPEED: "61.5"}, 0).speed == 61.5
    assert build_reading({ROLE_SPEED: "fast"}, 0).speed is None


def test_charging_comes_from_a_switch_or_from_words() -> None:
    assert build_reading({ROLE_CHARGING: "on"}, 0).charging is True
    assert build_reading({ROLE_CHARGING: "off"}, 0).charging is False
    assert build_reading({ROLE_CHARGING: "Charging"}, 0).charging is True
    assert build_reading({ROLE_CHARGING: "starting"}, 0).charging is True
    assert build_reading({ROLE_CHARGING: "Connected"}, 0).charging is False
    assert build_reading({ROLE_CHARGING: "Complete"}, 0).charging is False


def test_a_battery_is_a_percentage_number() -> None:
    assert build_reading({ROLE_BATTERY: "72"}, 0).battery == 72.0
    assert build_reading({ROLE_BATTERY: "unknown"}, 0).battery is None


def test_number_refuses_what_is_not_one() -> None:
    assert number(None) is None
    assert number("") is None
    assert number("1.5") == 1.5
    assert number("x") is None


def test_a_model_comes_from_either_spelling() -> None:
    assert car_model("XPENG G6") == "g6"
    assert car_model("g6") == "g6"
    assert car_model(None, "Xpeng G9") == "g9"
    assert car_model("P7i") == "p7"
    assert car_model("G3i") == "g3"
    assert car_model("x9") == "x9"


def test_a_car_type_beats_the_device_model() -> None:
    assert car_model("g6", "G9") == "g6"


def test_an_unknown_model_is_unknown() -> None:
    assert car_model("roadster") is None
    assert car_model(None, None) is None
