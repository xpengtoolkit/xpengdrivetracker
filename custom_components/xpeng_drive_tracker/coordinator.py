"""Follow one car's sources and publish what the rule modules make of them.

Nothing here polls the car. XPENG's integration pushes, and GPSLogger's phone
posts, so source state changes drive this; the coordinator's interval is the
clock the trip engine needs for a car that has gone quiet.

The two position sources are used for different jobs:

- **GPSLogger** is the live one while the car is moving, because a phone reports
  every 30 s or 25 m and XPENG's own drive block can be a minute old, or hours
  old when the car is asleep.
- **XPENG** is the authority when parked, and the fallback whenever the phone
  tracker is missing or stale, so a phone left at home can't drag the marker.
"""
from __future__ import annotations

from collections.abc import Callable
from datetime import timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    ATTR_LATITUDE,
    ATTR_LONGITUDE,
    ATTR_UNIT_OF_MEASUREMENT,
    UnitOfLength,
    UnitOfSpeed,
)
from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.debounce import Debouncer
from homeassistant.helpers.event import (
    async_track_state_change_event,
    async_track_time_interval,
)
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util
from homeassistant.util.unit_conversion import DistanceConverter, SpeedConverter

from .const import (
    CONF_CAR_COLOR,
    CONF_CAR_MODEL,
    CONF_GPS_TRACKER,
    CONF_RECORD_DAYS,
    CONF_RECORD_DRIVES,
    CONF_ROLES,
    CONF_VIN,
    DEFAULT_RECORD_DAYS,
    DOMAIN,
    LOGGER,
    OFFLINE_SECONDS,
    RECORD_FLUSH_SECONDS,
    RESOLVE_COOLDOWN_SECONDS,
    SAVE_EVERY_SECONDS,
    STORAGE_VERSION,
    TICK_SECONDS,
)
from .engine import (
    CREEP_SPEED_KMH,
    EVENT_DRIVE_ENDED,
    EVENT_DRIVE_STARTED,
    DriveEvent,
    TripEngine,
)
from .geo import distance_km
from .reading import build_reading, car_model, number
from .recording import DriveRecording, recordings_folder
from .resolver import PLATFORMS, Sources, find_device_model, find_sources
from .sources import (
    ROLE_BATTERY,
    ROLE_GEAR,
    ROLE_GPS_HEADING,
    ROLE_GPS_POSITION,
    ROLE_GPS_SPEED,
    ROLE_HEADING,
    ROLE_MODE,
    ROLE_ODOMETER,
    ROLE_POSITION,
    ROLE_SPEED,
    Sample,
    Source,
    pick,
    pick_sample,
)
from .trail import Trail
from .view import DriveView, build_view

type DriveConfigEntry = ConfigEntry[DriveCoordinator]
type EventListener = Callable[[DriveEvent], None]

# The engine works in km and km/h, which is what XPENG reports.
ROLE_UNITS = {
    ROLE_SPEED: (SpeedConverter, UnitOfSpeed.KILOMETERS_PER_HOUR),
    ROLE_GPS_SPEED: (SpeedConverter, UnitOfSpeed.KILOMETERS_PER_HOUR),
    ROLE_ODOMETER: (DistanceConverter, UnitOfLength.KILOMETERS),
}


def _in_engine_units(role: str, value: Any, unit: str | None) -> Any:
    """A source value in the engine's units, or ``None`` when it can't be."""
    if role not in ROLE_UNITS or unit is None:
        return value
    converter, target = ROLE_UNITS[role]
    amount = number(value)
    if amount is None:
        return value
    try:
        return converter.convert(amount, unit, target)
    except HomeAssistantError:
        return None


def _store(hass: HomeAssistant, entry_id: str) -> Store[dict[str, Any]]:
    return Store(hass, STORAGE_VERSION, f"{DOMAIN}.{entry_id}")


async def async_remove_storage(hass: HomeAssistant, entry_id: str) -> None:
    """Delete a removed car's trail and trip memory."""
    await _store(hass, entry_id).async_remove()


class DriveCoordinator(DataUpdateCoordinator[DriveView]):
    """Runs the trip engine for one car."""

    config_entry: DriveConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        entry: DriveConfigEntry,
        started_at: Callable[[], float],
    ) -> None:
        super().__init__(
            hass,
            LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=timedelta(seconds=TICK_SECONDS),
        )
        self.vin: str = entry.data[CONF_VIN]
        self.sources: Sources = {}
        self.trail = Trail()
        self.last_trip: dict[str, Any] | None = None
        self.closers: set[CALLBACK_TYPE] = set()
        self._started_at = started_at
        self._engine = TripEngine()
        self._store = _store(hass, entry.entry_id)
        self._recording = DriveRecording(
            hass,
            recordings_folder(hass, entry.entry_id),
            on=entry.options.get(CONF_RECORD_DRIVES, False),
            days=entry.options.get(CONF_RECORD_DAYS, DEFAULT_RECORD_DAYS),
        )
        self._saved_at = 0.0
        self._event_listeners: list[EventListener] = []
        self._device_model: str | None = None
        self._resolver = Debouncer(
            hass,
            LOGGER,
            cooldown=RESOLVE_COOLDOWN_SECONDS,
            immediate=False,
            function=self._async_check_sources,
        )

    async def _async_setup(self) -> None:
        stored = await self._store.async_load() or {}
        if "engine" in stored:
            self._engine = TripEngine.from_dict(stored["engine"])
        self.last_trip = stored.get("last_trip")
        self.trail = Trail([tuple(point) for point in stored.get("trail", [])])

        self.sources = self._resolve()
        self._device_model = find_device_model(self.hass, self.vin)
        self._report_sources()
        entity_ids = {
            entity_id
            for candidates in self.sources.values()
            for entity_id, _ in candidates
        }
        self.config_entry.async_on_unload(
            async_track_state_change_event(
                self.hass, entity_ids, self._on_source_change
            )
        )
        self.config_entry.async_on_unload(
            self.hass.bus.async_listen(
                er.EVENT_ENTITY_REGISTRY_UPDATED, self._on_registry_update
            )
        )
        self.config_entry.async_on_unload(self._resolver.async_shutdown)
        self.config_entry.async_on_unload(
            async_track_time_interval(
                self.hass,
                self._recording.async_flush,
                timedelta(seconds=RECORD_FLUSH_SECONDS),
            )
        )

    async def _async_update_data(self) -> DriveView:
        return self._compute()

    def _resolve(self) -> Sources:
        return find_sources(
            self.hass,
            self.vin,
            self.config_entry.options.get(CONF_GPS_TRACKER),
            self.config_entry.options.get(CONF_ROLES),
        )

    def _report_sources(self) -> None:
        """Say so when nothing can tell whether this car is driving."""
        issue = f"no_sources_{self.config_entry.entry_id}"
        if any(
            role in self.sources
            for role in (ROLE_SPEED, ROLE_GEAR, ROLE_MODE, ROLE_GPS_SPEED)
        ):
            ir.async_delete_issue(self.hass, DOMAIN, issue)
            return
        ir.async_create_issue(
            self.hass,
            DOMAIN,
            issue,
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key="no_sources",
            translation_placeholders={"name": self.config_entry.title},
        )

    @callback
    def _on_source_change(self, event: Event) -> None:
        self.async_set_updated_data(self._compute())

    @callback
    def _on_registry_update(
        self, event: Event[er.EventEntityRegistryUpdatedData]
    ) -> None:
        """Notice a source renamed or removed, or a new XPENG entity added."""
        entry = er.async_get(self.hass).async_get(event.data["entity_id"])
        if entry is None or entry.platform in PLATFORMS:
            self._resolver.async_schedule_call()

    async def _async_check_sources(self) -> None:
        """Reload for new sources, because a new role can add entities."""
        if self._resolve() != self.sources:
            self.hass.config_entries.async_schedule_reload(
                self.config_entry.entry_id
            )

    def _samples(self, role: str) -> list[tuple[Source, Sample]]:
        samples = []
        for entity_id, source in self.sources.get(role, ()):
            state = self.hass.states.get(entity_id)
            if state is None:
                continue
            value = state.state
            if source.attribute is not None:
                value = state.attributes.get(source.attribute, value)
            unit = state.attributes.get(ATTR_UNIT_OF_MEASUREMENT) or source.unit
            sample = Sample(
                _in_engine_units(role, value, unit),
                state.last_reported_timestamp,
                number(state.attributes.get(ATTR_LATITUDE)),
                number(state.attributes.get(ATTR_LONGITUDE)),
            )
            samples.append((source, sample))
        return samples

    def _zones(self) -> list[tuple[str, float, float, float]]:
        """Every zone as name, latitude, longitude and radius in km."""
        zones = []
        for state in self.hass.states.async_all("zone"):
            attributes = state.attributes
            try:
                zones.append(
                    (
                        state.entity_id.removeprefix("zone."),
                        float(attributes[ATTR_LATITUDE]),
                        float(attributes[ATTR_LONGITUDE]),
                        float(attributes.get("radius", 0)) / 1000,
                    )
                )
            except (KeyError, TypeError, ValueError):
                continue
        return zones

    @staticmethod
    def _zone_at(
        zones: list[tuple[str, float, float, float]],
        latitude: float,
        longitude: float,
    ) -> str | None:
        """The smallest zone holding this point, or ``None`` outside them all."""
        found: tuple[float, str] | None = None
        for name, zone_lat, zone_lon, radius in zones:
            distance = distance_km((latitude, longitude), (zone_lat, zone_lon))
            if distance <= radius and (found is None or distance < found[0]):
                found = (distance, name)
        return None if found is None else found[1]

    @staticmethod
    def _home_distance(
        zones: list[tuple[str, float, float, float]],
        latitude: float,
        longitude: float,
    ) -> float | None:
        for name, zone_lat, zone_lon, _radius in zones:
            if name == "home":
                return distance_km((latitude, longitude), (zone_lat, zone_lon))
        return None

    def _position(
        self,
        xpeng: Sample | None,
        gps: Sample | None,
        gps_speed: float | None,
    ) -> tuple[Sample | None, str | None]:
        """Which fix to draw: the phone while moving, the car otherwise."""
        moving = gps_speed is not None and gps_speed >= CREEP_SPEED_KMH
        if gps is not None and (self._engine.driving or moving):
            return gps, "gpslogger"
        if xpeng is not None:
            return xpeng, "xpeng"
        if gps is not None:
            return gps, "gpslogger"
        return None, None

    def _online(self, samples: list[tuple[Source, Sample]], now: float) -> bool:
        """Whether anything about the car has reported recently.

        A parked car repeats nothing, so the position is included: the hourly
        passive query can answer with a stub that carries no drive block, and
        the integration's own last-data timestamp is what moves then.
        """
        reported = [
            sample.reported_at
            for source, sample in samples
            if sample.value is not None and sample.reported_at >= self._started_at()
        ]
        if not reported:
            return False
        return now - max(reported) <= OFFLINE_SECONDS

    def _compute(self) -> DriveView:
        now = dt_util.utcnow().timestamp()
        started_at = self._started_at()
        samples = {role: self._samples(role) for role in self.sources}
        values = {
            role: pick(candidates, now, started_at)
            for role, candidates in samples.items()
        }
        gps_speed = number(values.get(ROLE_GPS_SPEED))
        # A parked car's last fix is still where it is after a restart, so the
        # display never discards a restored position; freshness is enforced by
        # each source's own max age instead.
        xpeng_position = pick_sample(samples.get(ROLE_POSITION, ()), now, 0)
        gps_position = pick_sample(samples.get(ROLE_GPS_POSITION, ()), now, 0)
        position, position_source = self._position(
            xpeng_position, gps_position, gps_speed
        )
        located = position is not None and position.latitude is not None

        zones = self._zones()
        zone = (
            self._zone_at(zones, position.latitude, position.longitude)
            if located
            else None
        )
        speed = (
            gps_speed
            if position_source == "gpslogger" and gps_speed is not None
            else number(values.get(ROLE_SPEED))
        )
        if speed is None:
            speed = gps_speed

        reading = build_reading(
            {**values, ROLE_SPEED: speed},
            now,
            at_home=None if zone is None else zone == "home",
            zone=zone,
            distance_home=(
                self._home_distance(zones, position.latitude, position.longitude)
                if located
                else None
            ),
            travelled=self.trail.length_km,
            online=self._online(
                [
                    pair
                    for role in (ROLE_POSITION, ROLE_SPEED, ROLE_GEAR, ROLE_MODE)
                    for pair in samples.get(role, ())
                ],
                now,
            ),
        )
        events = self._engine.update(reading)
        for event in events:
            self._on_event(event)
        if located and self._engine.trip is not None:
            self.trail.add(position.latitude, position.longitude, now)

        view = build_view(
            self._engine,
            now=now,
            odometer=reading.odometer,
            travelled=self.trail.length_km,
            last_trip=self.last_trip,
            latitude=position.latitude if located else None,
            longitude=position.longitude if located else None,
            position_at=position.reported_at if located else None,
            position_source=position_source,
            heading=self._heading(values, position_source),
            speed=speed,
            battery=number(values.get(ROLE_BATTERY)),
            zone=zone,
            **self._look(),
        )
        self._save_later(now, bool(events))
        self._recording.add(view, now)
        return view

    @staticmethod
    def _heading(values: dict[str, Any], position_source: str | None) -> float | None:
        """The heading of the fix being drawn, falling back to the other source."""
        if position_source == "gpslogger":
            order = (ROLE_GPS_HEADING, ROLE_HEADING)
        else:
            order = (ROLE_HEADING, ROLE_GPS_HEADING)
        for role in order:
            heading = number(values.get(role))
            if heading is not None:
                return heading
        return None

    def _look(self) -> dict[str, str | None]:
        """How the card should draw the car. XPENG reports no paint."""
        options = self.config_entry.options
        return {
            "model": options.get(CONF_CAR_MODEL)
            or car_model(None, self._device_model),
            "paint": options.get(CONF_CAR_COLOR),
            "roof": None,
        }

    def _on_event(self, event: DriveEvent) -> None:
        if event.type == EVENT_DRIVE_STARTED:
            self.trail.clear()
        elif event.type == EVENT_DRIVE_ENDED:
            self.last_trip = dict(event.data)
        # On the bus as well as in here: an automation hooks trips and arrivals
        # through `event_type`, and nothing outside this integration can reach
        # the in-process listeners.
        self.hass.bus.async_fire(
            f"{DOMAIN}_{event.type}", {**event.data, "entry_id": self.config_entry.entry_id}
        )
        for listener in self._event_listeners:
            listener(event)

    @callback
    def async_add_event_listener(self, listener: EventListener) -> CALLBACK_TYPE:
        """Hear drive events."""
        self._event_listeners.append(listener)
        return lambda: self._event_listeners.remove(listener)

    def _stored(self) -> dict[str, Any]:
        return {
            "engine": self._engine.as_dict(),
            "last_trip": self.last_trip,
            "trail": self.trail.points,
        }

    def _save_later(self, now: float, soon: bool) -> None:
        """Save at a steady pace, because a delayed save restarts on every call."""
        if soon or now - self._saved_at >= SAVE_EVERY_SECONDS:
            self._saved_at = now
            self._store.async_delay_save(self._stored, 1)

    async def async_save(self) -> None:
        """Write everything now, for an unload."""
        await self._store.async_save(self._stored())
        await self._recording.async_flush()

    @callback
    def async_close_subscribers(self) -> None:
        """Tell open websockets this car has gone."""
        for close in list(self.closers):
            close()
