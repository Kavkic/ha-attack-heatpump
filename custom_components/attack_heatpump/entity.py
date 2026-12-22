"""Shared entity code."""

from __future__ import annotations

from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import Entity, EntityDescription

from . import HeatPumpConfigEntry
from .const import CONF_ALLOW_CONTROL, DOMAIN
from .hub import HeatPumpHub, NotConfirmedError, NotConnectedError


def control_allowed(entry: HeatPumpConfigEntry) -> bool:
    """Whether the user enabled writing to the heat pump."""
    return entry.options.get(CONF_ALLOW_CONTROL, False)


class HeatPumpEntity(Entity):
    """Entity updated by messages from the panel."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(
        self, entry: HeatPumpConfigEntry, description: EntityDescription
    ) -> None:
        """Attach to the hub of the entry."""
        self.hub: HeatPumpHub = entry.runtime_data
        self.entity_description = description
        self._attr_translation_key = description.key
        self._attr_unique_id = f"{entry.entry_id}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            manufacturer="ATTACK",
            name="ATTACK",
            model="Heat pump",
        )

    @property
    def available(self) -> bool:
        """Values are only valid while the panel is connected."""
        return self.hub.connected

    async def async_added_to_hass(self) -> None:
        """Subscribe to changes."""
        self.async_on_remove(self.hub.add_listener(self.async_write_ha_state))

    async def write(self, index: int, value: float) -> None:
        """Set a parameter, reporting failure to the user."""
        try:
            await self.hub.write(index, value)
        except NotConnectedError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="not_connected"
            ) from err
        except NotConfirmedError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="not_confirmed"
            ) from err
