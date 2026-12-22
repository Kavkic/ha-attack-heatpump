"""Binary sensors of the heat pump."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass as DC,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import HeatPumpConfigEntry
from .entity import HeatPumpEntity
from .hub import HeatPumpHub

PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class HeatPumpBinaryDescription(BinarySensorEntityDescription):
    """How to read the state."""

    value: Callable[[HeatPumpHub], bool | None]
    always_available: bool = False


def _live(index: int) -> Callable[[HeatPumpHub], bool | None]:
    return lambda hub: bool(hub.live[index]) if index in hub.live else None


PANEL = HeatPumpBinaryDescription(
    key="panel",
    device_class=DC.CONNECTIVITY,
    entity_category=EntityCategory.DIAGNOSTIC,
    value=lambda hub: hub.connected,
    always_available=True,
)
CLOUD = HeatPumpBinaryDescription(
    key="cloud",
    device_class=DC.CONNECTIVITY,
    entity_category=EntityCategory.DIAGNOSTIC,
    value=lambda hub: hub.cloud_connected,
    always_available=True,
)
SENSORS = (
    HeatPumpBinaryDescription(
        key="compressor", device_class=DC.RUNNING, value=_live(21)
    ),
    HeatPumpBinaryDescription(key="pump", device_class=DC.RUNNING, value=_live(34)),
    HeatPumpBinaryDescription(key="valve_dhw", value=_live(55)),
    HeatPumpBinaryDescription(
        key="circuit_1", device_class=DC.RUNNING, value=_live(35)
    ),
    HeatPumpBinaryDescription(
        key="circuit_2", device_class=DC.RUNNING, value=_live(36)
    ),
    PANEL,
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HeatPumpConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the binary sensors."""
    descriptions = (*SENSORS, CLOUD) if entry.runtime_data.uses_cloud else SENSORS
    async_add_entities(HeatPumpBinarySensor(entry, item) for item in descriptions)


class HeatPumpBinarySensor(HeatPumpEntity, BinarySensorEntity):
    """One on/off value."""

    entity_description: HeatPumpBinaryDescription

    @property
    def available(self) -> bool:
        """Connection sensors stay available without the panel."""
        return self.entity_description.always_available or super().available

    @property
    def is_on(self) -> bool | None:
        """Return the state."""
        return self.entity_description.value(self.hub)
