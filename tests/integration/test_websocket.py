"""The card's live feed."""
from __future__ import annotations

from homeassistant.core import HomeAssistant

from custom_components.xpeng_drive_tracker.const import DOMAIN

from .conftest import VIN, Car


async def subscribe(hass_ws_client, hass: HomeAssistant, entry_id: str):
    client = await hass_ws_client(hass)
    await client.send_json_auto_id(
        {"type": f"{DOMAIN}/subscribe", "entry_id": entry_id}
    )
    result = await client.receive_json()
    return client, result


async def test_snapshot_then_only_what_changed(
    car: Car, hass: HomeAssistant, hass_ws_client
) -> None:
    await car.start()
    client, result = await subscribe(hass_ws_client, hass, car.entry.entry_id)
    assert result["success"]
    snapshot = (await client.receive_json())["event"]
    assert snapshot["type"] == "snapshot"
    assert snapshot["state"] == "parked"
    assert snapshot["trail"] == []

    await car.report("speed", "40")
    delta = (await client.receive_json())["event"]
    assert delta["type"] == "delta"
    assert delta["speed"] == 40.0
    assert delta["state"] == "driving"
    assert delta["driving"] is True
    # Only what moved: the battery has not.
    assert "battery" not in delta
    await car.stop()


async def test_the_snapshot_carries_the_trail_and_deltas_do_not(
    car: Car, hass: HomeAssistant, hass_ws_client
) -> None:
    await car.start()
    await car.report("gear", "D")
    await car.wait(15)
    await car.move_phone(10.01, 20.0, speed=10)
    await car.move_phone(10.02, 20.0, speed=10)

    client, _ = await subscribe(hass_ws_client, hass, car.entry.entry_id)
    snapshot = (await client.receive_json())["event"]
    assert [point[:2] for point in snapshot["trail"]] == [
        [10.0, 20.0],
        [10.01, 20.0],
        [10.02, 20.0],
    ]

    await car.move_phone(10.03, 20.0, speed=10)
    delta = (await client.receive_json())["event"]
    assert delta["type"] == "delta"
    assert delta["latitude"] == 10.03
    assert "trail" not in delta
    await car.stop()


async def test_an_unknown_car_is_refused(
    car: Car, hass: HomeAssistant, hass_ws_client
) -> None:
    await car.start()
    _, result = await subscribe(hass_ws_client, hass, "no_such_entry")
    assert not result["success"]
    assert result["error"]["code"] == "not_found"
    await car.stop()


async def test_another_integrations_entry_is_refused(
    car: Car, hass: HomeAssistant, hass_ws_client, source_entry
) -> None:
    await car.start()
    _, result = await subscribe(hass_ws_client, hass, source_entry.entry_id)
    assert not result["success"]
    assert result["error"]["code"] == "not_found"
    await car.stop()


async def test_an_unloaded_car_says_closed(
    car: Car, hass: HomeAssistant, hass_ws_client
) -> None:
    await car.start()
    client, _ = await subscribe(hass_ws_client, hass, car.entry.entry_id)
    await client.receive_json()
    await car.stop()
    assert (await client.receive_json())["event"] == {"type": "closed"}


async def test_cars_are_listed_without_their_vin(
    car: Car, hass: HomeAssistant, hass_ws_client
) -> None:
    await car.start()
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": f"{DOMAIN}/cars"})
    result = (await client.receive_json())["result"]
    assert result == [{"entry_id": car.entry.entry_id, "name": "Test Car"}]
    assert VIN not in str(result)
    await car.stop()
