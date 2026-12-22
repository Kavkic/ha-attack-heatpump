"""On/off settings."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from homeassistant.components.switch import SwitchEntity, SwitchEntityDescription
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import HeatPumpConfigEntry
from .const import SET_CURVE, SET_CURVE_2, SET_ZONE2
from .entity import HeatPumpEntity, control_allowed

PARALLEL_UPDATES = 1


@dataclass(frozen=True, kw_only=True)
class HeatPumpSwitchDescription(SwitchEntityDescription):
    """Which setting to change."""

    index: int


SWITCHES = (
    HeatPumpSwitchDescription(key="heating_curve", index=SET_CURVE),
    HeatPumpSwitchDescription(key="zone_2", index=SET_ZONE2),
    HeatPumpSwitchDescription(key="heating_curve_2", index=SET_CURVE_2),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HeatPumpConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the switches if control is enabled."""
    if control_allowed(entry):
        async_add_entities(HeatPumpSwitch(entry, item) for item in SWITCHES)


class HeatPumpSwitch(HeatPumpEntity, SwitchEntity):
    """One on/off setting."""

    entity_description: HeatPumpSwitchDescription

    @property
    def is_on(self) -> bool | None:
        """Return the value stored in the panel."""
        value = self.hub.settings.get(self.entity_description.index)
        return None if value is None else bool(value)

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn the setting on."""
        await self.write(self.entity_description.index, 1.0)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn the setting off."""
        await self.write(self.entity_description.index, 0.0)
