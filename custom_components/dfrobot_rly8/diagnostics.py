"""Diagnostics for the DFRobot RLY-8 integration."""

from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .coordinator import DFRobotRly8Coordinator


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant,
    entry: ConfigEntry,
) -> dict[str, Any]:
    """Return diagnostics for a config entry."""
    coordinator: DFRobotRly8Coordinator = entry.runtime_data

    return {
        "entry": {
            "title": entry.title,
            "entry_id": entry.entry_id,
            "unique_id": entry.unique_id,
        },
        "device": {
            "host": coordinator.host,
            "port": coordinator.port,
            "name": coordinator.device_name,
            "version": coordinator.device_version,
        },
        "connection": {
            "connected": coordinator.client.connected,
        },
        "relay_state": coordinator.data,
    }
