"""Diagnostics keep the car and where it goes out."""
from __future__ import annotations

from homeassistant.core import HomeAssistant

from custom_components.xpeng_drive_tracker.diagnostics import (
    async_get_config_entry_diagnostics,
)

from .conftest import VIN, Car, zone


async def test_nothing_identifying_gets_out(car: Car, hass: HomeAssistant) -> None:
    zone(hass, "work", 10.5, 20.5, radius=200)
    await car.start()
    await car.move(10.5, 20.5)
    await car.report("gear", "D")

    result = await async_get_config_entry_diagnostics(hass, car.entry)
    text = str(result)
    for secret in (VIN, "work", "10.5", "20.5"):
        assert secret not in text

    assert result["view"]["state"] == "driving"
    assert result["view"]["zone"] == "**REDACTED**"
    assert result["trail_points"] >= 1
    assert result["sources"]["position"] == [car.entity_ids["position"]]
    await car.stop()
