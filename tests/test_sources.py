"""Find a car's sources and pick the freshest usable value."""
from __future__ import annotations

from xpeng_drive_tracker_isolated.sources import (
    PLATFORM_GPSLOGGER,
    PLATFORM_XPENG,
    ROLE_CHARGING,
    ROLE_GEAR,
    ROLE_GPS_POSITION,
    ROLE_GPS_SPEED,
    ROLE_HEADING,
    ROLE_POSITION,
    ROLE_SPEED,
    ROLES,
    Sample,
    gps_sources,
    pick,
    role_for,
    vin_of,
)

VIN = "L1NSPGHB1PA000000"  # invented
SPEED = ROLES[ROLE_SPEED][0]
STARTED = 1000.0


def test_vin_comes_out_of_an_xpeng_unique_id() -> None:
    assert vin_of(f"xpeng_{VIN}_location") == VIN
    assert vin_of(f"xpeng_{VIN}_speed") == VIN
    assert vin_of("gpslogger_b5624671b0002d1d") is None
    assert vin_of("sensor_with_no_vin") is None


def test_roles_are_found_by_unique_id() -> None:
    found = role_for(PLATFORM_XPENG, "sensor", f"xpeng_{VIN}_speed", VIN)
    assert [role for role, _ in found] == [ROLE_SPEED]
    found = role_for(PLATFORM_XPENG, "sensor", f"xpeng_{VIN}_shift_state", VIN)
    assert [role for role, _ in found] == [ROLE_GEAR]


def test_the_tracker_fills_position_heading_and_speed() -> None:
    found = role_for(PLATFORM_XPENG, "device_tracker", f"xpeng_{VIN}_location", VIN)
    assert sorted(role for role, _ in found) == [
        ROLE_HEADING,
        ROLE_POSITION,
        ROLE_SPEED,
    ]
    attributes = {
        role: source.attribute for role, source in found if source.attribute
    }
    assert attributes == {ROLE_HEADING: "bearing", ROLE_SPEED: "speed"}


def test_both_charging_shapes_are_known() -> None:
    found = role_for(
        PLATFORM_XPENG, "binary_sensor", f"xpeng_{VIN}_charging", VIN
    )
    assert [role for role, _ in found] == [ROLE_CHARGING]
    found = role_for(
        PLATFORM_XPENG, "sensor", f"xpeng_{VIN}_charging_state", VIN
    )
    assert [role for role, _ in found] == [ROLE_CHARGING]


def test_another_cars_entity_fills_nothing() -> None:
    other = "L1NSPGHB1PA000001"
    assert role_for(PLATFORM_XPENG, "sensor", f"xpeng_{other}_speed", VIN) == []


def test_gpslogger_fills_three_roles() -> None:
    roles = gps_sources()
    assert set(roles) == {ROLE_GPS_POSITION, "gps_heading", ROLE_GPS_SPEED}
    assert roles[ROLE_GPS_SPEED][0].unit == "m/s"
    assert roles[ROLE_GPS_POSITION][0].platform == PLATFORM_GPSLOGGER


def test_freshest_wins() -> None:
    samples = [(SPEED, Sample(30.0, 2000.0)), (SPEED, Sample(40.0, 2010.0))]
    assert pick(samples, 2020.0, STARTED) == 40.0


def test_a_restored_value_never_counts() -> None:
    assert pick([(SPEED, Sample(60.0, 900.0))], 2000.0, STARTED) is None


def test_a_pushed_speed_goes_stale() -> None:
    # The car's drive block has not been repeated in five minutes, so it is not
    # a measurement of now.
    assert pick([(SPEED, Sample(60.0, 2000.0))], 2299.0, STARTED) == 60.0
    assert pick([(SPEED, Sample(60.0, 2000.0))], 2301.0, STARTED) is None


def test_invalid_states_are_skipped() -> None:
    samples = [
        (SPEED, Sample("unavailable", 2010.0)),
        (SPEED, Sample(5.0, 2000.0)),
    ]
    assert pick(samples, 2020.0, STARTED) == 5.0


def test_a_zero_is_a_measurement() -> None:
    assert pick([(SPEED, Sample(0.0, 2010.0))], 2020.0, STARTED) == 0.0
