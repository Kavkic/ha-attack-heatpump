"""Protocol and server tests without Home Assistant entities."""

import asyncio

import pytest

from custom_components.attack_heatpump.hub import (
    HeatPumpHub,
    NotConfirmedError,
    NotConnectedError,
)
from custom_components.attack_heatpump.protocol import (
    FROM_PANEL,
    TO_PANEL,
    Frame,
    FrameReader,
    write_frame,
)

from .conftest import FRAMES, FakePanel, until


@pytest.fixture
async def hub(fast):
    hub = HeatPumpHub(0, None)
    await hub.start()
    yield hub
    await hub.stop()


def test_reader_split_garbage_and_bad_crc():
    broken = bytearray(FRAMES["live"])
    broken[50] ^= 1
    stream = b"\x00\xaa" + bytes(broken) + FRAMES["live"] + FRAMES["settings"]
    reader = FrameReader(FROM_PANEL)
    found = [f for i in range(len(stream)) for f in reader.feed(stream[i : i + 1])]
    assert [f.encode() for f in found] == [FRAMES["live"], FRAMES["settings"]]


def test_known_command_bytes():
    # Requests recorded from the manufacturer's server.
    ident = bytes.fromhex("0100000000000001")
    assert (
        Frame(TO_PANEL, ident, 6).encode().hex() == "55aa0100000000000001010006d2263a"
    )
    assert write_frame(ident, 54, 40).payload.hex() == "360000002042"


async def test_local_server_answers_and_merges(hub):
    panel = await FakePanel.connect(hub.port)
    await until(lambda: len(panel.received) >= 4)
    assert [f.command for f in panel.received] == [6, 7, 3, 4]
    panel.writer.write(FRAMES["live_short"])
    await until(lambda: len(panel.received) >= 5)
    assert 56 in hub.live
    await panel.close()
    await until(lambda: not hub.connected)


async def test_write(hub):
    with pytest.raises(NotConnectedError):
        await hub.write(54, 41)
    panel = await FakePanel.connect(hub.port)
    await until(lambda: hub.settings)
    await hub.write(54, 45.0)
    assert hub.settings[54] == 45
    panel.confirm = False
    with pytest.raises(NotConfirmedError):
        await hub.write(54, 40.0)
    await panel.close()


async def test_stranger_does_not_replace_panel(hub):
    panel = await FakePanel.connect(hub.port)
    await until(lambda: hub.connected)
    _, stranger = await asyncio.open_connection("127.0.0.1", hub.port)
    stranger.write(b"GET / HTTP/1.1\r\n\r\n")
    await asyncio.sleep(0.05)
    panel.writer.write(FRAMES["live"])
    count = len(panel.received)
    await until(lambda: len(panel.received) > count)
    stranger.close()
    # A reconnecting panel does replace the old connection.
    second = await FakePanel.connect(hub.port)
    await until(lambda: panel.task.done())
    assert hub.connected
    await second.close()


async def test_cloud_passthrough_and_outage(fast):
    seen, clouds = bytearray(), []

    async def cloud(reader, writer):
        clouds.append(writer)
        while data := await reader.read(4096):
            seen.extend(data)

    server = await asyncio.start_server(cloud, "127.0.0.1", 0)
    hub = HeatPumpHub(0, "127.0.0.1", server.sockets[0].getsockname()[1])
    await hub.start()
    panel = await FakePanel.connect(hub.port)
    await until(lambda: hub.cloud_connected and clouds)
    await until(lambda: len(panel.received) >= 2)  # acked locally until connected
    panel.received.clear()
    panel.writer.write(FRAMES["live"])
    await until(lambda: bytes(seen).endswith(FRAMES["live"]))
    assert panel.received == []  # only the cloud answers
    command = write_frame(panel.settings.ident, 54, 43)
    clouds[0].write(command.encode())
    await until(lambda: hub.settings.get(54) == 43)
    assert panel.received == [command]
    # Outage: the hub takes over without dropping the panel.
    server.close()
    clouds[0].close()
    await until(lambda: not hub.cloud_connected)
    panel.received.clear()
    panel.writer.write(FRAMES["live"])
    await until(lambda: panel.received)
    assert panel.received[0].command == 3
    assert not panel.task.done()
    await panel.close()
    await hub.stop()


async def test_redirect_loop_is_detected(fast, caplog):
    hub = HeatPumpHub(0, "127.0.0.1")
    await hub.start()
    hub._cloud_port = hub.port
    panel = await FakePanel.connect(hub.port)
    await until(lambda: hub.cloud_connected)
    panel.writer.write(FRAMES["live"])
    await until(lambda: "redirected back" in caplog.text)
    await until(lambda: not hub.cloud_connected)
    panel.received.clear()
    panel.writer.write(FRAMES["live"])
    await until(lambda: panel.received)
    assert not panel.task.done()
    await panel.close()
    await hub.stop()
