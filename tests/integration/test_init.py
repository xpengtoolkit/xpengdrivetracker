"""Loading, unloading and following the registry."""
from __future__ import annotations

from typing import Any

from pytest_homeassistant_custom_component.common import MockConfigEntry

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir

from custom_components.xpeng_drive_tracker.const import (
    CARD_FILENAME,
    CONF_CAR_COLOR,
    CONF_CAR_MODEL,
    CONF_ROLES,
    DOMAIN,
    URL_BASE,
)

from .conftest import VIN, Car


async def test_unload_saves_and_removal_deletes_the_trail(
    car: Car, hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    await car.start()
    assert car.entry.state is ConfigEntryState.LOADED
    await car.report("gear", "D")
    await car.stop()

    assert car.entry.state is ConfigEntryState.NOT_LOADED
    key = f"{DOMAIN}.{car.entry.entry_id}"
    assert key in hass_storage

    await hass.config_entries.async_remove(car.entry.entry_id)
    await hass.async_block_till_done()
    assert key not in hass_storage


async def test_no_sources_raises_a_repair(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    issue = ir.async_get(hass).async_get_issue(DOMAIN, f"no_sources_{entry.entry_id}")
    assert issue is not None
    assert issue.translation_key == "no_sources"
    await hass.config_entries.async_unload(entry.entry_id)


async def test_a_found_source_clears_the_repair(
    car: Car, hass: HomeAssistant
) -> None:
    ir.async_create_issue(
        hass,
        DOMAIN,
        f"no_sources_{car.entry.entry_id}",
        is_fixable=False,
        severity=ir.IssueSeverity.WARNING,
        translation_key="no_sources",
        translation_placeholders={"name": "Test Car"},
    )
    await car.start()
    assert (
        ir.async_get(hass).async_get_issue(
            DOMAIN, f"no_sources_{car.entry.entry_id}"
        )
        is None
    )
    await car.stop()


async def test_a_new_xpeng_entity_joins_the_sources(
    car: Car, hass: HomeAssistant
) -> None:
    await car.start()
    assert len(car.coordinator.sources["heading"]) == 1
    device_id = er.async_get(hass).async_get(car.entity_ids["position"]).device_id
    heading = er.async_get(hass).async_get_or_create(
        "sensor",
        "xpeng",
        f"xpeng_{VIN}_heading",
        suggested_object_id="xpeng_test_car_heading",
        device_id=device_id,
    )

    await car.coordinator._async_check_sources()
    await hass.async_block_till_done()

    assert {entity_id for entity_id, _ in car.coordinator.sources["heading"]} == {
        car.entity_ids["position"],
        heading.entity_id,
    }
    await car.stop()


async def test_an_override_replaces_the_found_source(
    car: Car, hass: HomeAssistant
) -> None:
    hass.config_entries.async_update_entry(
        car.entry, options={CONF_ROLES: {"speed": "sensor.custom_speed"}}
    )
    await car.start()
    assert car.coordinator.sources["speed"][0][0] == "sensor.custom_speed"

    hass.states.async_set("sensor.custom_speed", "20")
    await hass.async_block_till_done()
    assert car.types == ["drive_started"]
    await car.stop()


async def test_the_car_is_drawn_from_its_device_then_the_owners_choice(
    car: Car, hass: HomeAssistant
) -> None:
    await car.start()
    assert car.coordinator.data.model == "g6"
    assert car.coordinator.data.paint is None

    hass.config_entries.async_update_entry(
        car.entry,
        options={CONF_CAR_MODEL: "g9", CONF_CAR_COLOR: "#112233"},
    )
    await car.reload()
    assert car.coordinator.data.model == "g9"
    assert car.coordinator.data.paint == "#112233"
    await car.stop()


async def test_a_parked_car_keeps_its_place_after_a_restart(car: Car) -> None:
    await car.start()
    await car.move(10.5, 20.5)
    await car.restart()

    # The position is worth keeping; a pushed battery is not repeated by a
    # sleeping car, so it is not a measurement of now.
    assert car.coordinator.data.latitude == 10.5
    assert car.coordinator.data.longitude == 20.5
    assert car.coordinator.data.battery is None
    assert car.coordinator.data.state == "offline"
    await car.stop()


async def test_a_restored_value_never_reaches_the_engine(car: Car) -> None:
    await car.start()
    await car.move(10.5, 20.5)
    await car.restart()
    await car.report("gear", "D")

    assert car.types == ["drive_started"]
    assert car.events[0].data["battery"] is None
    await car.stop()


async def test_a_drive_ended_event_reaches_the_bus(
    car: Car, hass: HomeAssistant
) -> None:
    heard: list[Any] = []
    hass.bus.async_listen(f"{DOMAIN}_drive_ended", heard.append)

    await car.start()
    await car.report("gear", "D")
    await car.report("odometer", "1000")
    await car.report("battery", "80")
    await car.move_phone(10.2, 20.2, speed=10)
    await car.report("odometer", "1001.2")
    await car.report("battery", "74.4")
    await car.wait(120)
    await car.move_phone(10.1, 20.1, speed=0)
    await car.report("speed", "0")
    await car.report("gear", "P")
    await car.wait(200)

    assert len(heard) == 1
    data = heard[0].data
    assert data["distance"] == 1.2
    assert data["duration"] == 120
    assert data["battery_used"] == 5.6
    assert data["ended_zone"] is None
    assert data["entry_id"] == car.entry.entry_id
    await car.stop()


async def test_the_card_is_served(
    car: Car, hass: HomeAssistant, hass_client
) -> None:
    await car.start()
    client = await hass_client()
    response = await client.get(f"{URL_BASE}/{CARD_FILENAME}")
    assert response.status == 200
    assert "xpeng-drive-tracker-card" in await response.text()
    await car.stop()
