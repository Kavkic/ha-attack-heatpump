"""Tests inside Home Assistant."""

import json
from pathlib import Path
import socket

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.attack_heatpump import (
    binary_sensor,
    number,
    select,
    sensor,
    switch,
)
from custom_components.attack_heatpump.const import DOMAIN
from custom_components.attack_heatpump.diagnostics import (
    async_get_config_entry_diagnostics,
)
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er

from .conftest import FakePanel, until


@pytest.fixture
def port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


async def _setup(hass, port, control):
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="ATTACK",
        data={"port": port},
        options={"cloud": False, "allow_control": control},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    panel = await FakePanel.connect(port)
    await until(lambda: entry.runtime_data.settings)
    await hass.async_block_till_done()
    return entry, panel


def _state(hass, entry, domain, key):
    entity_id = er.async_get(hass).async_get_entity_id(
        domain, DOMAIN, f"{entry.entry_id}_{key}"
    )
    return hass.states.get(entity_id)


async def test_read_only_by_default(hass, port):
    entry, panel = await _setup(hass, port, False)
    values = {
        "state": "dhw",
        "mode": "heating_dhw",
        "outdoor_temperature": 4.4,
        "dhw_setpoint": 41.0,
        "curve_4": 42.0,
        "curve2_1": 39.0,
        "target_circuit_2": 41.0,
    }
    for key, expected in values.items():
        value = _state(hass, entry, "sensor", key).state
        if isinstance(expected, float):
            assert float(value) == pytest.approx(expected, abs=0.1), key
        else:
            assert value == expected
    power = float(_state(hass, entry, "sensor", "power").state)
    amps = float(_state(hass, entry, "sensor", "current").state)
    volts = float(_state(hass, entry, "sensor", "voltage").state)
    assert power == pytest.approx(amps * volts / 1000, abs=0.01)
    curve = _state(hass, entry, "sensor", "curve_4")
    assert curve.attributes["outdoor_temperature"] == 5
    for domain in ("number", "select", "switch"):
        assert not hass.states.async_entity_ids(domain)
    diagnostics = await async_get_config_entry_diagnostics(hass, entry)
    assert diagnostics["settings"]["137"] == "**REDACTED**"
    await panel.close()
    await until(lambda: not entry.runtime_data.connected)
    assert _state(hass, entry, "sensor", "power").state == "unavailable"
    assert _state(hass, entry, "binary_sensor", "panel").state == "off"
    assert await hass.config_entries.async_unload(entry.entry_id)
    with socket.socket() as sock:  # the port is released
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind(("0.0.0.0", port))


async def test_control(hass, port, fast):
    entry, panel = await _setup(hass, port, True)
    assert len(hass.states.async_entity_ids("number")) == 13
    assert len(hass.states.async_entity_ids("select")) == 1
    assert len(hass.states.async_entity_ids("switch")) == 3

    async def call(domain, service, key, **data):
        entity_id = _state(hass, entry, domain, key).entity_id
        await hass.services.async_call(
            domain, service, {"entity_id": entity_id, **data}, blocking=True
        )

    await call("number", "set_value", "dhw_setpoint_control", value=45)
    await call("number", "set_value", "curve_4_control", value=44)
    await call("select", "select_option", "mode_control", option="dhw")
    await call("switch", "turn_off", "heating_curve")
    await call("switch", "turn_on", "heating_curve_2")
    assert entry.runtime_data.settings[68] == 1
    await call("switch", "turn_off", "zone_2")
    await call("number", "set_value", "water_setpoint_2_control", value=38)
    await call("number", "set_value", "curve2_1_control", value=40)
    settings = entry.runtime_data.settings
    assert (settings[66], settings[74], settings[69]) == (0, 38, 40)
    assert (settings[54], settings[32], settings[3], settings[23]) == (45, 44, 3, 0)
    assert _state(hass, entry, "select", "mode_control").state == "dhw"
    panel.confirm = False
    with pytest.raises(HomeAssistantError):
        await call("number", "set_value", "dhw_setpoint_control", value=40)
    await panel.close()
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_flows(hass, port):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )
    with socket.socket() as taken:
        taken.bind(("0.0.0.0", 0))
        taken.listen()
        data = {"cloud": False, "allow_control": False}
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"port": taken.getsockname()[1], **data}
        )
        assert result["errors"] == {"port": "port_in_use"}
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"port": port, **data}
    )
    assert result["type"] == "create_entry"
    await hass.async_block_till_done()
    entry = result["result"]
    assert entry.state.value == "loaded"
    options = await hass.config_entries.options.async_init(entry.entry_id)
    await hass.config_entries.options.async_configure(
        options["flow_id"],
        {"cloud": False, "allow_control": True, "cloud_host": "heatpump.attack.sk"},
    )
    await hass.async_block_till_done()
    assert entry.state.value == "loaded"
    assert hass.states.async_entity_ids("select")
    assert await hass.config_entries.async_unload(entry.entry_id)


@pytest.mark.parametrize("language", ["en", "cs"])
def test_every_entity_is_translated(language):
    root = Path(sensor.__file__).parent / "translations"
    names = json.loads((root / f"{language}.json").read_text())["entity"]
    expected = {
        "sensor": {d.key for d in sensor.SENSORS},
        "binary_sensor": {d.key for d in (*binary_sensor.SENSORS, binary_sensor.CLOUD)},
        "number": {d.key for d in number.NUMBERS},
        "select": {select.MODE.key},
        "switch": {d.key for d in switch.SWITCHES},
    }
    assert {domain: set(items) for domain, items in names.items()} == expected
