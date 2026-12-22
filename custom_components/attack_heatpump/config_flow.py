"""Config flow of the ATTACK heat pump integration."""

from __future__ import annotations

import asyncio
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.const import CONF_PORT
from homeassistant.core import callback
from homeassistant.helpers import config_validation as cv

from .const import (
    CONF_ALLOW_CONTROL,
    CONF_CLOUD,
    CONF_CLOUD_HOST,
    DEFAULT_CLOUD_HOST,
    DEFAULT_PORT,
    DOMAIN,
)

OPTIONS = {
    vol.Required(CONF_CLOUD, default=True): bool,
    vol.Required(CONF_ALLOW_CONTROL, default=False): bool,
}
USER_SCHEMA = vol.Schema(
    {vol.Required(CONF_PORT, default=DEFAULT_PORT): cv.port, **OPTIONS}
)
OPTIONS_SCHEMA = vol.Schema(
    {**OPTIONS, vol.Required(CONF_CLOUD_HOST, default=DEFAULT_CLOUD_HOST): str}
)


async def _port_free(port: int) -> bool:
    try:
        server = await asyncio.start_server(lambda r, w: w.close(), "0.0.0.0", port)
    except OSError:
        return False
    server.close()
    await server.wait_closed()
    return True


class AttackConfigFlow(ConfigFlow, domain=DOMAIN):
    """Ask for the port and the way of operation."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the only step."""
        errors = {}
        if user_input is not None:
            self._async_abort_entries_match({CONF_PORT: user_input[CONF_PORT]})
            if await _port_free(user_input[CONF_PORT]):
                return self.async_create_entry(
                    title="ATTACK",
                    data={CONF_PORT: user_input.pop(CONF_PORT)},
                    options=user_input,
                )
            errors[CONF_PORT] = "port_in_use"
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(USER_SCHEMA, user_input),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> AttackOptionsFlow:
        """Return the options flow."""
        return AttackOptionsFlow()


class AttackOptionsFlow(OptionsFlowWithReload):
    """Change the way of operation."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the only step."""
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(
                OPTIONS_SCHEMA, self.config_entry.options
            ),
        )
