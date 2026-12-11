"""Adding a car and setting its options."""
from __future__ import annotations

from pytest_homeassistant_custom_component.common import MockConfigEntry

from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from custom_components.xpeng_drive_tracker.const import (
    CONF_CAR_COLOR,
    CONF_CAR_MODEL,
    CONF_GPS_TRACKER,
    CONF_RECORD_DAYS,
    CONF_RECORD_DRIVES,
    CONF_ROLES,
    CONF_VIN,
    DOMAIN,
)

from .conftest import VIN, Car


async def start_flow(hass: HomeAssistant):
    return await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )


async def test_no_cars_aborts(hass: HomeAssistant) -> None:
    result = await start_flow(hass)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "no_cars"


async def test_a_car_is_added(
    hass: HomeAssistant, car: Car, entry: MockConfigEntry
) -> None:
    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    result = await start_flow(hass)
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_VIN: VIN}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Test Car"
    assert result["data"] == {CONF_VIN: VIN}
    await hass.async_block_till_done()
    await hass.config_entries.async_unload(result["result"].entry_id)


async def test_a_car_already_added_is_not_offered(
    hass: HomeAssistant, car: Car
) -> None:
    result = await start_flow(hass)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "no_cars"


async def test_options_are_saved_and_reloaded(
    hass: HomeAssistant, car: Car
) -> None:
    await car.start()
    result = await hass.config_entries.options.async_init(car.entry.entry_id)
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            CONF_GPS_TRACKER: car.entity_ids["gps"],
            CONF_CAR_MODEL: "g9",
            CONF_CAR_COLOR: "#112233",
            "speed": "sensor.custom_speed",
            CONF_RECORD_DRIVES: True,
            CONF_RECORD_DAYS: 14.0,
        },
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == {
        CONF_GPS_TRACKER: car.entity_ids["gps"],
        CONF_ROLES: {"speed": "sensor.custom_speed"},
        CONF_CAR_MODEL: "g9",
        CONF_CAR_COLOR: "#112233",
        CONF_RECORD_DRIVES: True,
        CONF_RECORD_DAYS: 14,
    }
    await hass.async_block_till_done()

    # The options flow reloads the entry, so the override is live.
    assert car.coordinator.sources["speed"][0][0] == "sensor.custom_speed"
    assert car.coordinator.data.model == "g9"
    await car.stop()


async def test_an_empty_options_form_keeps_recording_off(
    hass: HomeAssistant, car: Car
) -> None:
    await car.start()
    result = await hass.config_entries.options.async_init(car.entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {CONF_RECORD_DRIVES: False, CONF_RECORD_DAYS: 7.0},
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == {
        CONF_GPS_TRACKER: None,
        CONF_ROLES: {},
        CONF_RECORD_DRIVES: False,
        CONF_RECORD_DAYS: 7,
    }
    await hass.async_block_till_done()
    await car.stop()
