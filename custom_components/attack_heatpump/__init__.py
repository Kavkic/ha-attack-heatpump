"""Local integration of ATTACK heat pumps."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_PORT, Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady

from .const import CONF_CLOUD, CONF_CLOUD_HOST, DEFAULT_CLOUD_HOST, DOMAIN
from .hub import HeatPumpHub

PLATFORMS = [
    Platform.BINARY_SENSOR,
    Platform.NUMBER,
    Platform.SELECT,
    Platform.SENSOR,
    Platform.SWITCH,
]

type HeatPumpConfigEntry = ConfigEntry[HeatPumpHub]


async def async_setup_entry(hass: HomeAssistant, entry: HeatPumpConfigEntry) -> bool:
    """Start the server for the panel."""
    config = {**entry.data, **entry.options}
    hub = HeatPumpHub(
        config[CONF_PORT],
        config.get(CONF_CLOUD_HOST, DEFAULT_CLOUD_HOST) if config[CONF_CLOUD] else None,
    )
    try:
        await hub.start()
    except OSError as err:
        raise ConfigEntryNotReady(
            translation_domain=DOMAIN,
            translation_key="port_in_use",
            translation_placeholders={"port": str(config[CONF_PORT])},
        ) from err
    entry.runtime_data = hub
    entry.async_on_unload(hub.stop)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: HeatPumpConfigEntry) -> bool:
    """Unload the entities; the server stops with the entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
