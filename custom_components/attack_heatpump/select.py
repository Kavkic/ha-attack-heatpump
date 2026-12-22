"""Operating mode."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity, SelectEntityDescription
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import HeatPumpConfigEntry
from .const import MODES, SET_MODE
from .entity import HeatPumpEntity, control_allowed

PARALLEL_UPDATES = 1
MODE = SelectEntityDescription(key="mode_control", options=list(MODES.values()))
VALUES = {name: value for value, name in MODES.items()}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HeatPumpConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the mode if control is enabled."""
    if control_allowed(entry):
        async_add_entities([HeatPumpMode(entry, MODE)])


class HeatPumpMode(HeatPumpEntity, SelectEntity):
    """Heating, hot water or both."""

    @property
    def current_option(self) -> str | None:
        """Return the mode, or None for one this integration does not know."""
        return MODES.get(int(self.hub.settings.get(SET_MODE, 0)))

    async def async_select_option(self, option: str) -> None:
        """Send the new mode."""
        await self.write(SET_MODE, float(VALUES[option]))
