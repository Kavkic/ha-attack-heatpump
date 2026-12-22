"""Shared fixtures."""

import asyncio
import json
from pathlib import Path

import pytest

from custom_components.attack_heatpump import hub as hub_module
from custom_components.attack_heatpump.protocol import (
    CMD_WRITE,
    FROM_PANEL,
    TO_PANEL,
    Frame,
    FrameReader,
)

FRAMES = {
    name: bytes.fromhex(raw)
    for name, raw in json.loads(
        (Path(__file__).parent / "frames.json").read_text()
    ).items()
}


@pytest.fixture(autouse=True)
def _enable(enable_custom_integrations, socket_enabled):
    """Allow the custom integration and real local sockets."""


class FakePanel:
    """Plays the heat pump panel."""

    def __init__(self, reader, writer, confirm=True):
        self.reader, self.writer, self.confirm = reader, writer, confirm
        self.received: list[Frame] = []
        (self.settings,) = FrameReader(FROM_PANEL).feed(FRAMES["settings"])
        self.task = asyncio.create_task(self._run())

    @classmethod
    async def connect(cls, port, **kwargs):
        panel = cls(*await asyncio.open_connection("127.0.0.1", port), **kwargs)
        panel.writer.write(FRAMES["live"] + FRAMES["settings"])
        return panel

    async def _run(self):
        frames = FrameReader(TO_PANEL)
        while data := await self.reader.read(4096):
            for frame in frames.feed(data):
                self.received.append(frame)
                if frame.command == CMD_WRITE and self.confirm:
                    index = int.from_bytes(frame.payload[:2], "little")
                    raw = bytearray(self.settings.payload)
                    raw[2 + 4 * index : 6 + 4 * index] = frame.payload[2:]
                    self.settings = Frame(
                        FROM_PANEL, self.settings.ident, 2, bytes(raw)
                    )
                    self.writer.write(self.settings.encode())

    async def close(self):
        self.task.cancel()
        self.writer.close()


async def until(condition):
    """Wait for something that happens over the network."""
    async with asyncio.timeout(3):
        while not condition():
            await asyncio.sleep(0.01)


@pytest.fixture
def fast(monkeypatch):
    """Shorten the waits."""
    monkeypatch.setattr(hub_module, "CONFIRM_TIMEOUT", 0.3)
    monkeypatch.setattr(hub_module, "CLOUD_RETRY", 0.05)
