"""Add a car, and choose where its figures come from."""
from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.core import callback
from homeassistant.helpers import selector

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
    MAX_RECORD_DAYS,
)
from .coordinator import DriveConfigEntry
from .reading import MODELS
from .resolver import find_cars, gps_trackers
from .sources import ROLES


class DriveTrackerConfigFlow(ConfigFlow, domain=DOMAIN):
    """Pick a car Xpengtk already knows."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(entry: DriveConfigEntry) -> DriveTrackerOptionsFlow:
        return DriveTrackerOptionsFlow()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        cars = find_cars(self.hass)
        if user_input is not None:
            vin = user_input[CONF_VIN]
            await self.async_set_unique_id(vin)
            self._abort_if_unique_id_configured()
            return self.async_create_entry(
                title=cars.get(vin, vin), data={CONF_VIN: vin}
            )

        configured = {entry.unique_id for entry in self._async_current_entries()}
        available = {
            vin: name for vin, name in cars.items() if vin not in configured
        }
        if not available:
            return self.async_abort(reason="no_cars")
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_VIN): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=[
                                selector.SelectOptionDict(
                                    value=vin, label=f"{name} (…{vin[-6:]})"
                                )
                                for vin, name in available.items()
                            ]
                        )
                    )
                }
            ),
        )


class DriveTrackerOptionsFlow(OptionsFlowWithReload):
    """The phone tracker to follow, how the car is drawn, and recording."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            roles = {
                role: user_input[role]
                for role in ROLES
                if user_input.get(role)
            }
            look = {
                key: user_input[key]
                for key in (CONF_CAR_MODEL, CONF_CAR_COLOR)
                if user_input.get(key)
            }
            return self.async_create_entry(
                data={
                    CONF_GPS_TRACKER: user_input.get(CONF_GPS_TRACKER) or None,
                    CONF_ROLES: roles,
                    **look,
                    CONF_RECORD_DRIVES: user_input[CONF_RECORD_DRIVES],
                    CONF_RECORD_DAYS: int(user_input[CONF_RECORD_DAYS]),
                }
            )

        options = self.config_entry.options
        trackers = gps_trackers(self.hass)
        schema: dict[Any, Any] = {
            vol.Optional(
                CONF_GPS_TRACKER,
                description={
                    "suggested_value": options.get(CONF_GPS_TRACKER)
                    or _only(trackers)
                },
            ): selector.EntitySelector(
                selector.EntitySelectorConfig(domain="device_tracker")
            )
        }
        schema[
            vol.Optional(
                CONF_CAR_MODEL,
                description={"suggested_value": options.get(CONF_CAR_MODEL)},
            )
        ] = selector.SelectSelector(
            selector.SelectSelectorConfig(
                options=sorted(MODELS), translation_key=CONF_CAR_MODEL
            )
        )
        schema[
            vol.Optional(
                CONF_CAR_COLOR,
                description={"suggested_value": options.get(CONF_CAR_COLOR)},
            )
        ] = selector.TextSelector()
        roles = options.get(CONF_ROLES, {})
        for role in ROLES:
            schema[
                vol.Optional(
                    role, description={"suggested_value": roles.get(role)}
                )
            ] = selector.EntitySelector(selector.EntitySelectorConfig())
        schema[
            vol.Required(
                CONF_RECORD_DRIVES, default=options.get(CONF_RECORD_DRIVES, False)
            )
        ] = selector.BooleanSelector()
        schema[
            vol.Required(
                CONF_RECORD_DAYS,
                default=options.get(CONF_RECORD_DAYS, DEFAULT_RECORD_DAYS),
            )
        ] = selector.NumberSelector(
            selector.NumberSelectorConfig(
                min=1,
                max=MAX_RECORD_DAYS,
                step=1,
                mode=selector.NumberSelectorMode.BOX,
                unit_of_measurement="days",
            )
        )
        return self.async_show_form(
            step_id="init", data_schema=vol.Schema(schema)
        )


def _only(trackers: dict[str, str]) -> str | None:
    """The one phone tracker set up, so the field isn't blank for most owners."""
    return next(iter(trackers)) if len(trackers) == 1 else None
