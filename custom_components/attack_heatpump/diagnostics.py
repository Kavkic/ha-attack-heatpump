"""Diagnostics download, used to work out the unknown parameters."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant

from . import HeatPumpConfigEntry

# Meaning unknown, looks like a number identifying the unit.
REDACTED_SETTINGS = {137}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: HeatPumpConfigEntry
) -> dict[str, Any]:
    """Return all raw parameters, without the MAC address."""
    hub = entry.runtime_data
    return {
        "options": dict(entry.options),
        "connected": hub.connected,
        "cloud_connected": hub.cloud_connected,
        "live": {str(i): round(v, 4) for i, v in hub.live.items()},
        "settings": {
            str(i): "**REDACTED**" if i in REDACTED_SETTINGS else round(v, 4)
            for i, v in hub.settings.items()
        },
    }
