"""Sensors of the heat pump."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.sensor import (
    SensorDeviceClass as DC,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass as SC,
)
from homeassistant.const import (
    REVOLUTIONS_PER_MINUTE,
    EntityCategory,
    UnitOfElectricCurrent,
    UnitOfElectricPotential,
    UnitOfEnergy,
    UnitOfFrequency,
    UnitOfPower,
    UnitOfPressure,
    UnitOfTemperature,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import HeatPumpConfigEntry
from .const import CURVE_POINTS, MODES, SET_DHW, SET_MODE, SET_WATER, SET_WATER_2
from .entity import HeatPumpEntity

PARALLEL_UPDATES = 0
STATES = {0: "idle", 1: "dhw", 2: "heating", 3: "cooling"}


@dataclass(frozen=True, kw_only=True)
class HeatPumpSensorDescription(SensorEntityDescription):
    """Where a sensor takes its value from."""

    index: int
    outdoor_index: int | None = None
    setting: bool = False
    convert: Callable[[float], float | str | None] = lambda value: value


def _temperature(key: str, index: int, **kwargs) -> HeatPumpSensorDescription:
    return HeatPumpSensorDescription(
        key=key,
        index=index,
        device_class=DC.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SC.MEASUREMENT,
        suggested_display_precision=1,
        **kwargs,
    )


def _diagnostic(key: str, index: int, **kwargs) -> HeatPumpSensorDescription:
    return HeatPumpSensorDescription(
        key=key,
        index=index,
        state_class=SC.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        **kwargs,
    )


def _energy(key: str, index: int) -> HeatPumpSensorDescription:
    # Counted by the panel in tenths of a kWh.
    return HeatPumpSensorDescription(
        key=key,
        index=index,
        device_class=DC.ENERGY,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        state_class=SC.TOTAL_INCREASING,
        suggested_display_precision=2,
        convert=lambda value: round(value / 10, 3),
    )


SENSORS = (
    HeatPumpSensorDescription(
        key="state",
        index=2,
        device_class=DC.ENUM,
        options=list(STATES.values()),
        convert=lambda value: STATES.get(int(value)),
    ),
    HeatPumpSensorDescription(
        key="mode",
        index=SET_MODE,
        setting=True,
        device_class=DC.ENUM,
        options=list(MODES.values()),
        convert=lambda value: MODES.get(int(value)),
    ),
    _temperature("outlet_temperature", 5),
    _temperature("inlet_temperature", 6),
    _temperature("dhw_temperature", 8),
    _temperature("heating_temperature", 9),
    _temperature("room_temperature", 12),
    _temperature("outdoor_temperature", 25),
    _temperature("target_water_temperature", 37),
    _temperature("dhw_setpoint", SET_DHW, setting=True),
    _temperature("water_setpoint", SET_WATER, setting=True),
    _temperature("water_setpoint_2", SET_WATER_2, setting=True),
    _temperature("target_circuit_1", 51),
    _temperature("target_circuit_2", 52),
    _temperature("exchanger_temperature", 7, entity_category=EntityCategory.DIAGNOSTIC),
    _temperature(
        "discharge_temperature", 26, entity_category=EntityCategory.DIAGNOSTIC
    ),
    _temperature("suction_temperature", 27, entity_category=EntityCategory.DIAGNOSTIC),
    _temperature(
        "evaporator_temperature", 28, entity_category=EntityCategory.DIAGNOSTIC
    ),
    *(
        _temperature(
            key,
            water,
            outdoor_index=outdoor,
            setting=True,
            entity_category=EntityCategory.DIAGNOSTIC,
        )
        for key, water, outdoor in CURVE_POINTS
    ),
    HeatPumpSensorDescription(
        key="power",
        index=46,
        device_class=DC.POWER,
        native_unit_of_measurement=UnitOfPower.KILO_WATT,
        state_class=SC.MEASUREMENT,
        suggested_display_precision=2,
    ),
    _energy("energy_heating", 57),
    _energy("energy_dhw", 59),
    HeatPumpSensorDescription(
        key="compressor_frequency",
        index=21,
        device_class=DC.FREQUENCY,
        native_unit_of_measurement=UnitOfFrequency.HERTZ,
        state_class=SC.MEASUREMENT,
        suggested_display_precision=0,
    ),
    _diagnostic("expansion_valve", 22, suggested_display_precision=0),
    _diagnostic(
        "high_pressure",
        23,
        device_class=DC.PRESSURE,
        native_unit_of_measurement=UnitOfPressure.BAR,
        suggested_display_precision=1,
    ),
    _diagnostic(
        "low_pressure",
        24,
        device_class=DC.PRESSURE,
        native_unit_of_measurement=UnitOfPressure.BAR,
        suggested_display_precision=1,
    ),
    _diagnostic(
        "fan_speed",
        29,
        native_unit_of_measurement=REVOLUTIONS_PER_MINUTE,
        suggested_display_precision=0,
    ),
    _diagnostic(
        "current",
        31,
        device_class=DC.CURRENT,
        native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
        suggested_display_precision=1,
    ),
    _diagnostic(
        "voltage",
        32,
        device_class=DC.VOLTAGE,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        suggested_display_precision=0,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HeatPumpConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the sensors."""
    async_add_entities(HeatPumpSensor(entry, description) for description in SENSORS)


class HeatPumpSensor(HeatPumpEntity, SensorEntity):
    """One parameter reported by the panel."""

    entity_description: HeatPumpSensorDescription

    @property
    def native_value(self) -> float | str | None:
        """Return the last reported value."""
        description = self.entity_description
        source = self.hub.settings if description.setting else self.hub.live
        if (value := source.get(description.index)) is None:
            return None
        return description.convert(value)

    @property
    def extra_state_attributes(self) -> dict[str, float | None] | None:
        """Return the outdoor temperature a curve point belongs to."""
        if (index := self.entity_description.outdoor_index) is None:
            return None
        return {"outdoor_temperature": self.hub.settings.get(index)}
