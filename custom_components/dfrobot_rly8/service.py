"""Services for the DFRobot RLY-8 integration."""

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import ATTR_ENTITY_ID
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import entity_registry as er

from .const import (
    ATTR_DURATION,
    DEFAULT_PULSE_DURATION,
    DOMAIN,
    MAX_PULSE_DURATION,
    MIN_PULSE_DURATION,
    RELAY_COUNT,
    SERVICE_PULSE_RELAY,
)
from .coordinator import DFRobotRly8Coordinator

SERVICE_SCHEMA = vol.Schema(
    {
        vol.Required(
            ATTR_ENTITY_ID,
        ): cv.entity_ids,
        vol.Optional(
            ATTR_DURATION,
            default=DEFAULT_PULSE_DURATION,
        ): vol.All(
            cv.positive_float,
            vol.Range(
                min=MIN_PULSE_DURATION,
                max=MAX_PULSE_DURATION,
            ),
        ),
    }
)


async def async_setup_services(
    hass: HomeAssistant,
) -> None:
    """Register integration services."""
    if hass.services.has_service(
        DOMAIN,
        SERVICE_PULSE_RELAY,
    ):
        return

    async def async_handle_pulse(
        call: ServiceCall,
    ) -> None:
        """Handle pulse_relay service."""
        duration = call.data[ATTR_DURATION]

        registry = er.async_get(hass)

        for entity_id in call.data[ATTR_ENTITY_ID]:
            entity = registry.async_get(entity_id)

            if entity is None:
                continue

            if entity.domain != "switch":
                continue

            if entity.platform != DOMAIN:
                continue

            config_entry_id = entity.config_entry_id

            if config_entry_id is None:
                continue

            entry = hass.config_entries.async_get_entry(config_entry_id)

            if entry is None:
                continue

            coordinator: DFRobotRly8Coordinator = entry.runtime_data

            relay = _relay_from_entity_id(
                entity.unique_id,
                entry,
            )

            if relay is None:
                continue

            await coordinator.async_pulse_relay(
                relay,
                duration,
            )

    hass.services.async_register(
        DOMAIN,
        SERVICE_PULSE_RELAY,
        async_handle_pulse,
        schema=SERVICE_SCHEMA,
    )


def _relay_from_entity_id(
    unique_id: str | None,
    entry: ConfigEntry,
) -> int | None:
    """Extract relay number from an entity unique ID."""
    if not unique_id:
        return None

    prefix = f"{entry.unique_id}_relay_"

    if not unique_id.startswith(prefix):
        return None

    try:
        relay = int(unique_id.removeprefix(prefix))
    except ValueError:
        return None

    if not 1 <= relay <= RELAY_COUNT:
        return None

    return relay
