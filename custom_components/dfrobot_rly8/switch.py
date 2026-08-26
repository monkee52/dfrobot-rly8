"""Switch entities."""

from typing import Any, cast

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, RELAY_COUNT
from .coordinator import DFRobotRly8Coordinator


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up relay switches."""
    coordinator: DFRobotRly8Coordinator = entry.runtime_data

    async_add_entities(
        DFRobotRly8Relay(
            coordinator,
            entry,
            relay,
        )
        for relay in range(1, RELAY_COUNT + 1)
    )


class DFRobotRly8Relay(
    CoordinatorEntity[DFRobotRly8Coordinator], SwitchEntity  # type: ignore[misc]
):
    """A relay switch."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: DFRobotRly8Coordinator,
        entry: ConfigEntry,
        relay: int,
    ) -> None:
        """Create the relay switch."""
        super().__init__(coordinator)

        self.relay = relay

        self._attr_unique_id = f"{entry.unique_id}_relay_{relay}"

        self._attr_name = f"Relay {relay}"

        self._attr_device_info = {
            "identifiers": {
                (DOMAIN, entry.entry_id),
            },
            "name": (coordinator.device_name or "DFRobot RLY-8"),
            "sw_version": coordinator.device_version,
            "manufacturer": "DFRobot",
            "model": "RLY-8",
        }

    @property
    def is_on(self) -> bool:
        """Return relay state."""
        if self.coordinator.data is None:
            return False

        return cast(bool, self.coordinator.data[self.relay - 1])

    async def async_turn_on(
        self,
        **kwargs: Any,
    ) -> None:
        """Turn relay on."""
        await self.coordinator.async_set_relay(
            self.relay,
            True,
        )

    async def async_turn_off(
        self,
        **kwargs: Any,
    ) -> None:
        """Turn relay off."""
        await self.coordinator.async_set_relay(
            self.relay,
            False,
        )
