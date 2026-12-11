"""Sensors for a car's drive."""
from __future__ import annotations

from collections.abc import Callable, Hashable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import PERCENTAGE, UnitOfLength, UnitOfSpeed, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import DriveConfigEntry
from .engine import (
    STATE_ARRIVING,
    STATE_CHARGING,
    STATE_DRIVING,
    STATE_OFFLINE,
    STATE_PARKED,
)
from .entity import DriveEntity
from .view import DriveView

PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class DriveSensorDescription(SensorEntityDescription):
    """A sensor and the view field it shows."""

    value_fn: Callable[[DriveView], Any]


SENSORS: tuple[DriveSensorDescription, ...] = (
    DriveSensorDescription(
        key="drive_state",
        translation_key="drive_state",
        device_class=SensorDeviceClass.ENUM,
        options=[
            STATE_PARKED,
            STATE_DRIVING,
            STATE_ARRIVING,
            STATE_CHARGING,
            STATE_OFFLINE,
        ],
        value_fn=lambda view: view.state,
    ),
    DriveSensorDescription(
        key="zone",
        translation_key="zone",
        icon="mdi:map-marker-radius",
        value_fn=lambda view: view.zone,
    ),
    DriveSensorDescription(
        key="trip_distance",
        translation_key="trip_distance",
        device_class=SensorDeviceClass.DISTANCE,
        native_unit_of_measurement=UnitOfLength.KILOMETERS,
        suggested_display_precision=1,
        value_fn=lambda view: view.trip_distance,
    ),
    DriveSensorDescription(
        key="trip_duration",
        translation_key="trip_duration",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.MINUTES,
        value_fn=lambda view: view.trip_duration,
    ),
    DriveSensorDescription(
        key="trip_average_speed",
        translation_key="trip_average_speed",
        device_class=SensorDeviceClass.SPEED,
        native_unit_of_measurement=UnitOfSpeed.KILOMETERS_PER_HOUR,
        suggested_display_precision=1,
        value_fn=lambda view: view.trip_average_speed,
    ),
    DriveSensorDescription(
        key="trip_battery_used",
        translation_key="trip_battery_used",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:battery-minus",
        suggested_display_precision=1,
        value_fn=lambda view: view.trip_battery_used,
    ),
    DriveSensorDescription(
        key="last_trip_distance",
        translation_key="last_trip_distance",
        device_class=SensorDeviceClass.DISTANCE,
        native_unit_of_measurement=UnitOfLength.KILOMETERS,
        suggested_display_precision=1,
        value_fn=lambda view: view.last_trip_distance,
    ),
    DriveSensorDescription(
        key="last_trip_duration",
        translation_key="last_trip_duration",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.MINUTES,
        value_fn=lambda view: view.last_trip_duration,
    ),
    DriveSensorDescription(
        key="last_trip_average_speed",
        translation_key="last_trip_average_speed",
        device_class=SensorDeviceClass.SPEED,
        native_unit_of_measurement=UnitOfSpeed.KILOMETERS_PER_HOUR,
        suggested_display_precision=1,
        value_fn=lambda view: view.last_trip_average_speed,
    ),
    DriveSensorDescription(
        key="last_trip_battery_used",
        translation_key="last_trip_battery_used",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:battery-minus-outline",
        suggested_display_precision=1,
        value_fn=lambda view: view.last_trip_battery_used,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: DriveConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the sensors."""
    coordinator = entry.runtime_data
    async_add_entities(
        DriveSensor(coordinator, description) for description in SENSORS
    )


class DriveSensor(DriveEntity, SensorEntity):
    """One published figure."""

    entity_description: DriveSensorDescription

    @property
    def native_value(self) -> Any:
        return self.entity_description.value_fn(self.coordinator.data)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        if self.entity_description.key == "zone":
            # Where the car is, and how fresh the fix is, without a second entity.
            return {
                "position_source": self.coordinator.data.position_source,
                "position_at": self.coordinator.data.position_at,
            }
        if self.entity_description.key == "trip_distance":
            return {
                "started_at": self.coordinator.data.trip_started_at,
                "travelled": round(self.coordinator.trail.length_km or 0, 2),
            }
        return None

    def _showing(self) -> Hashable:
        return (self.native_value, self.extra_state_attributes)
