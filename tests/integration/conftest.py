"""A car made of the entities Xpengtk and GPSLogger would register."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import timedelta
from typing import Any

import pytest
from freezegun.api import FrozenDateTimeFactory
from pytest_homeassistant_custom_component.common import MockConfigEntry

from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

from custom_components.xpeng_drive_tracker import DATA_STARTED_AT
from custom_components.xpeng_drive_tracker.const import CONF_VIN, DOMAIN
from custom_components.xpeng_drive_tracker.engine import DriveEvent

VIN = "L1NSPGHB1PA000000"  # invented
GPS_UNIQUE_ID = "b5624671b0002d1d"  # what a phone posts as device=
START = "2026-01-15T20:00:00+00:00"
TICK = 15

#: role -> (domain, unique_id suffix, entity_id suggestion) on platform "xpeng".
XPENG_ENTITIES = {
    "position": ("device_tracker", "_location", "xpeng_test_car_location"),
    "speed": ("sensor", "_speed", "xpeng_test_car_speed"),
    "gear": ("sensor", "_shift_state", "xpeng_test_car_shift_state"),
    "mode": ("sensor", "_vehicle_mode", "xpeng_test_car_vehicle_mode"),
    "battery": ("sensor", "_battery_soc", "xpeng_test_car_battery_soc"),
    "odometer": ("sensor", "_odometer", "xpeng_test_car_odometer"),
    "charging": ("binary_sensor", "_charging", "xpeng_test_car_charging"),
}

#: What a healthy, parked car reports before anything else happens.
PARKED_STATES: dict[str, tuple[str, dict[str, Any]]] = {
    "position": (
        "not_home",
        {"latitude": 10.0, "longitude": 20.0, "bearing": 0.0, "speed": 0.0},
    ),
    "speed": ("0", {"unit_of_measurement": "km/h"}),
    "gear": ("P", {}),
    "mode": ("Parked", {}),
    "battery": ("80", {"unit_of_measurement": "%"}),
    "odometer": ("1000", {"unit_of_measurement": "km"}),
    "charging": ("off", {}),
    "gps": (
        "not_home",
        {
            "latitude": 10.0,
            "longitude": 20.0,
            "speed": 0.0,
            "direction": 0.0,
        },
    ),
}


@dataclass
class Car:
    """Reports values the way the source entities would, on a frozen clock."""

    hass: HomeAssistant
    freezer: FrozenDateTimeFactory
    entry: MockConfigEntry
    entity_ids: dict[str, str]
    events: list[DriveEvent] = field(default_factory=list)
    clock: float = 0

    @property
    def coordinator(self):
        return self.entry.runtime_data

    @property
    def types(self) -> list[str]:
        return [event.type for event in self.events]

    async def start(self) -> None:
        """Load the integration and listen to its events."""
        await self.hass.config_entries.async_setup(self.entry.entry_id)
        await self.hass.async_block_till_done()
        self.listen()

    def listen(self) -> None:
        self.coordinator.async_add_event_listener(self.events.append)

    async def reload(self) -> None:
        await self.hass.config_entries.async_reload(self.entry.entry_id)
        await self.hass.async_block_till_done()
        self.listen()

    async def restart(self) -> None:
        """What a restart does: everything reported so far becomes restored."""
        await self.stop()
        self.freezer.tick(timedelta(seconds=30))
        self.clock += 30
        self.hass.data[DATA_STARTED_AT] = dt_util.utcnow().timestamp()
        await self.hass.config_entries.async_setup(self.entry.entry_id)
        await self.hass.async_block_till_done()
        self.listen()

    async def stop(self) -> None:
        await self.hass.config_entries.async_unload(self.entry.entry_id)
        await self.hass.async_block_till_done()

    async def report(
        self, role: str, value: Any, attributes: dict[str, Any] | None = None
    ) -> None:
        """Set one source's state, as a push from that integration would."""
        if role == "speed":
            # Xpengtk reports speed on the sensor and repeats it on the tracker.
            # Set both, or the newer of the two would be the only one read.
            tracker = self.hass.states.get(self.entity_ids["position"])
            if tracker is not None:
                repeated = dict(tracker.attributes)
                repeated["speed"] = value
                self.hass.states.async_set(
                    self.entity_ids["position"], tracker.state, repeated
                )
        self.hass.states.async_set(self.entity_ids[role], value, attributes or {})
        await self.hass.async_block_till_done()

    async def move(
        self,
        latitude: float,
        longitude: float,
        *,
        bearing: float | None = None,
        speed: float | None = None,
    ) -> None:
        """Move the car's own fix, keeping what it otherwise reports."""
        state = self.hass.states.get(self.entity_ids["position"])
        attributes: dict[str, Any] = dict(state.attributes) if state else {}
        attributes.update({"latitude": latitude, "longitude": longitude})
        if bearing is not None:
            attributes["bearing"] = bearing
        if speed is not None:
            attributes["speed"] = speed
        await self.report("position", state.state if state else "not_home", attributes)

    async def move_phone(
        self,
        latitude: float,
        longitude: float,
        *,
        speed: float = 0.0,
        direction: float = 0.0,
    ) -> None:
        """Move the phone's fix; its speed is in metres per second."""
        await self.report(
            "gps",
            "not_home",
            {
                "latitude": latitude,
                "longitude": longitude,
                "speed": speed,
                "direction": direction,
            },
        )

    async def wait(self, seconds: float) -> None:
        """Let time pass, ticking the way the coordinator's interval would."""
        target = self.clock + seconds
        while self.clock < target:
            step = min(TICK, target - self.clock)
            self.freezer.tick(timedelta(seconds=step))
            self.clock += step
            await self.coordinator.async_refresh()
            await self.hass.async_block_till_done()

    async def wait_without_integration(self, seconds: float) -> None:
        """Let time pass while the integration is not listening."""
        self.freezer.tick(timedelta(seconds=seconds))
        self.clock += seconds


def zone(
    hass: HomeAssistant,
    name: str,
    latitude: float,
    longitude: float,
    radius: float = 100,
) -> None:
    """Put a zone in the state machine, as the zone integration would."""
    hass.states.async_set(
        f"zone.{name}",
        "0",
        {
            "latitude": latitude,
            "longitude": longitude,
            "radius": radius,
            "passive": False,
        },
    )


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: None) -> None:
    """Let Home Assistant load the integration under test."""


@pytest.fixture
def entry(hass: HomeAssistant) -> MockConfigEntry:
    config = MockConfigEntry(
        domain=DOMAIN, unique_id=VIN, title="Test Car", data={CONF_VIN: VIN}
    )
    config.add_to_hass(hass)
    return config


@pytest.fixture
def source_entry(hass: HomeAssistant) -> MockConfigEntry:
    """The Xpengtk entry whose registry entries a real car would own."""
    config = MockConfigEntry(domain="xpeng", unique_id=VIN, title="XPENG")
    config.add_to_hass(hass)
    return config


@pytest.fixture
def gps_entry(hass: HomeAssistant) -> MockConfigEntry:
    """The GPSLogger entry behind the phone tracker."""
    config = MockConfigEntry(
        domain="gpslogger", unique_id=GPS_UNIQUE_ID, title="Phone"
    )
    config.add_to_hass(hass)
    return config


@pytest.fixture
def car(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    entry: MockConfigEntry,
    source_entry: MockConfigEntry,
    gps_entry: MockConfigEntry,
) -> Car:
    """A car with its XPENG entities and one GPSLogger phone, parked at home."""
    freezer.move_to(START)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=source_entry.entry_id,
        identifiers={("xpeng", VIN)},
        name="Test Car",
        model="XPENG G6",
    )
    registry = er.async_get(hass)
    entity_ids = {
        role: registry.async_get_or_create(
            domain,
            "xpeng",
            f"xpeng_{VIN}{suffix}",
            suggested_object_id=suggestion,
            config_entry=source_entry,
            device_id=device.id,
        ).entity_id
        for role, (domain, suffix, suggestion) in XPENG_ENTITIES.items()
    }
    phone = registry.async_get_or_create(
        "device_tracker",
        "gpslogger",
        GPS_UNIQUE_ID,
        suggested_object_id="phone",
        config_entry=gps_entry,
        original_name="Phone",
    )
    entity_ids["gps"] = phone.entity_id

    for role, (value, attributes) in PARKED_STATES.items():
        hass.states.async_set(entity_ids[role], value, attributes)

    return Car(hass, freezer, entry, entity_ids)
