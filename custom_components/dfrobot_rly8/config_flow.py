"""Config flow for DFRobot RLY-8."""

from typing import Any

import homeassistant.config_entries as config_entries
import voluptuous as vol
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import HomeAssistant

from .const import DEFAULT_PORT, DOMAIN
from .coordinator import (
    DFRobotRly8Client,
    Rly8Error,
)


async def _async_test_connection(
    hass: HomeAssistant,
    host: str,
    port: int,
) -> None:
    """Test communication with the RLY-8."""
    client = DFRobotRly8Client(
        host,
        port,
    )

    try:
        await client.async_get_relay_status()
    finally:
        await client.async_disconnect()


class ConfigFlow(
    config_entries.ConfigFlow,  # type: ignore[misc]
    domain=DOMAIN,  # type: ignore[call-arg]
):
    """Handle a DFRobot RLY-8 config flow."""

    VERSION = 1

    async def async_step_user(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> config_entries.ConfigFlowResult:
        """Handle the user configuration step."""
        errors: dict[str, str] = {}

        if user_input is not None:
            host: str = user_input[CONF_HOST]
            port: int = user_input[CONF_PORT]

            await self.async_set_unique_id(f"{host}:{port}")

            self._abort_if_unique_id_configured()

            try:
                await _async_test_connection(
                    self.hass,
                    host,
                    port,
                )

            except Rly8Error:
                errors["base"] = "cannot_connect"

            else:
                return self.async_create_entry(
                    title=f"DFRobot RLY-8 ({host})",
                    data={
                        CONF_HOST: host,
                        CONF_PORT: port,
                    },
                )

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_HOST): str,
                    vol.Required(
                        CONF_PORT,
                        default=DEFAULT_PORT,
                    ): vol.All(
                        vol.Coerce(int),
                        vol.Range(
                            min=1,
                            max=65535,
                        ),
                    ),
                }
            ),
            errors=errors,
        )
