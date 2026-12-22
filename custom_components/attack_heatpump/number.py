"""Adjustable temperatures."""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.number import (
    NumberDeviceClass,
    NumberEntity,
    NumberEntityDescription,
)
from homeassistant.const import UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import HeatPumpConfigEntry
from .const import CURVE_POINTS, SET_DHW, SET_WATER, SET_WATER_2
from .entity import HeatPumpEntity, control_allowed

PARALLEL_UPDATES = 1


@dataclass(frozen=True, kw_only=True)
class HeatPumpNumberDescription(NumberEntityDescription):
    """Which setting to change."""

    index: int
    outdoor_index: int | None = None


NUMBERS = tuple(
    HeatPumpNumberDescription(
        key=key,
        index=index,
        outdoor_index=outdoor,
        device_class=NumberDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        native_min_value=low,
        native_max_value=high,
        native_step=1,
    )
    for key, index, outdoor, low, high in (
        ("dhw_setpoint_control", SET_DHW, None, 35, 50),
        ("water_setpoint_control", SET_WATER, None, 25, 45),
        ("water_setpoint_2_control", SET_WATER_2, None, 25, 45),
        *(
            (f"{key}_control", water, outdoor, 20, 55)
            for key, water, outdoor in CURVE_POINTS
        ),
    )
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HeatPumpConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the numbers if control is enabled."""
    if control_allowed(entry):
        async_add_entities(HeatPumpNumber(entry, item) for item in NUMBERS)


class HeatPumpNumber(HeatPumpEntity, NumberEntity):
    """One adjustable temperature."""

    entity_description: HeatPumpNumberDescription

    @property
    def native_value(self) -> float | None:
        """Return the value stored in the panel."""
        return self.hub.settings.get(self.entity_description.index)

    async def async_set_native_value(self, value: float) -> None:
        """Send the new value."""
        await self.write(self.entity_description.index, float(round(value)))

    @property
    def extra_state_attributes(self) -> dict[str, float | None] | None:
        """Return the outdoor temperature a curve point belongs to."""
        if (index := self.entity_description.outdoor_index) is None:
            return None
        return {"outdoor_temperature": self.hub.settings.get(index)}
