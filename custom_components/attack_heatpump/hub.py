"""TCP server the heat pump panel connects to."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
import contextlib
import ipaddress
import logging
import secrets
import socket
import struct
import time

from .const import CLOUD_PORT
from .protocol import (
    ACKS,
    BROADCAST,
    CMD_GET_LIVE,
    CMD_GET_SETTINGS,
    CMD_LIVE,
    CMD_SETTINGS,
    FROM_PANEL,
    TO_PANEL,
    Frame,
    FrameReader,
    write_frame,
)

_LOGGER = logging.getLogger(__name__)

DNS_SERVER = "1.1.1.1"
FIRST_FRAME_TIMEOUT = 60
PANEL_TIMEOUT = 120  # the panel reports every 10 s
CONFIRM_TIMEOUT = 45  # a change was seen confirmed within 10 s
CLOUD_TIMEOUT = 15
CLOUD_RETRY = 60
LOOP_WINDOW = 10
LOOP_RETRY = 900


class NotConnectedError(Exception):
    """The panel is not connected."""


class NotConfirmedError(Exception):
    """The panel did not confirm a new value."""


def resolve_public(host: str, server: str = DNS_SERVER) -> str:
    """Resolve via a public DNS server.

    The local DNS may point the cloud's name at Home Assistant itself, which
    would make the integration connect to its own port.
    """
    with contextlib.suppress(ValueError):
        return str(ipaddress.ip_address(host))
    query_id = secrets.token_bytes(2)
    query = query_id + b"\x01\x00\x00\x01" + bytes(6)
    for label in host.rstrip(".").split("."):
        raw = label.encode("idna")
        query += bytes([len(raw)]) + raw
    query += b"\0\0\1\0\1"
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.settimeout(5)
        sock.connect((server, 53))
        sock.send(query)
        reply = sock.recv(1024)
    try:
        if reply[:2] != query_id:
            raise OSError("unexpected DNS reply")
        pos = len(query)
        for _ in range(struct.unpack_from(">H", reply, 6)[0]):
            while reply[pos] and reply[pos] < 0xC0:
                pos += reply[pos] + 1
            pos += 2 if reply[pos] >= 0xC0 else 1
            kind, _, _, size = struct.unpack_from(">HHIH", reply, pos)
            pos += 10
            if kind == 1:
                return socket.inet_ntoa(reply[pos : pos + 4])
            pos += size
    except (IndexError, struct.error) as err:
        raise OSError("malformed DNS reply") from err
    raise OSError(f"no address found for {host}")


class HeatPumpHub:
    """Talks to one panel and optionally passes the traffic to the cloud."""

    def __init__(
        self, port: int, cloud_host: str | None, cloud_port: int = CLOUD_PORT
    ) -> None:
        """Without cloud_host the hub stands in for the cloud completely."""
        self.port = port
        self._cloud_host = cloud_host
        self._cloud_port = cloud_port
        self.live: dict[int, float] = {}
        self.settings: dict[int, float] = {}
        self.cloud_connected = False
        self._server: asyncio.Server | None = None
        self._panel: asyncio.StreamWriter | None = None
        self._cloud: asyncio.StreamWriter | None = None
        self._ident: bytes | None = None
        self._tasks: set[asyncio.Task[None]] = set()
        self._listeners: set[Callable[[], None]] = set()
        self._settings_event = asyncio.Event()
        self._write_lock = asyncio.Lock()
        self._forwarded: tuple[float, Frame] | None = None
        self._cloud_blocked_until = 0.0

    @property
    def connected(self) -> bool:
        """Whether a panel is connected."""
        return self._panel is not None

    @property
    def uses_cloud(self) -> bool:
        """Whether traffic is passed to the manufacturer's server."""
        return self._cloud_host is not None

    async def start(self) -> None:
        """Start listening. Raises OSError when the port is taken."""
        self._server = await asyncio.start_server(self._client, "0.0.0.0", self.port)
        self.port = self._server.sockets[0].getsockname()[1]

    async def stop(self) -> None:
        """Stop listening and drop the connections."""
        if self._server:
            self._server.close()
        tasks = list(self._tasks)
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)

    def add_listener(self, listener: Callable[[], None]) -> Callable[[], None]:
        """Call listener after every change; returns the unsubscribe function."""
        self._listeners.add(listener)
        return lambda: self._listeners.discard(listener)

    def _notify(self) -> None:
        for listener in list(self._listeners):
            listener()

    async def write(self, index: int, value: float) -> None:
        """Set one parameter and wait until the panel reports it back."""
        async with self._write_lock:
            if self._panel is None or self._ident is None:
                raise NotConnectedError
            if self.settings.get(index) == value:
                return
            self._panel.write(write_frame(self._ident, index, value).encode())
            _LOGGER.debug("Sent p%s = %s", index, value)
            try:
                async with asyncio.timeout(CONFIRM_TIMEOUT):
                    while self.settings.get(index) != value:
                        self._settings_event.clear()
                        await self._settings_event.wait()
            except TimeoutError as err:
                raise NotConfirmedError from err

    async def _client(
        self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        task = asyncio.current_task()
        assert task
        self._tasks.add(task)
        try:
            await self._session(reader, writer)
        except (OSError, TimeoutError) as err:
            _LOGGER.debug("Connection ended: %r", err)
        finally:
            self._tasks.discard(task)
            writer.close()

    async def _session(
        self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        frames = FrameReader(FROM_PANEL)
        cloud_task: asyncio.Task[None] | None = None
        adopted = False
        try:
            while True:
                # Until a valid message arrives this may be anyone, so it
                # must not push out the real panel.
                timeout = PANEL_TIMEOUT if adopted else FIRST_FRAME_TIMEOUT
                async with asyncio.timeout(timeout):
                    data = await reader.read(4096)
                if not data or (adopted and self._panel is not writer):
                    return
                for frame in frames.feed(data):
                    if not adopted:
                        if self._is_loop(frame):
                            return
                        adopted = True
                        self._adopt(writer, frame)
                        if self._cloud_host:
                            cloud_task = asyncio.create_task(self._cloud_loop(writer))
                            self._tasks.add(cloud_task)
                            cloud_task.add_done_callback(self._tasks.discard)
                    self._handle(frame, writer)
                await writer.drain()
        finally:
            if cloud_task:
                cloud_task.cancel()
            if self._panel is writer:
                self._panel = None
                self._ident = None
                _LOGGER.info("Heat pump panel disconnected")
                self._notify()

    def _adopt(self, writer: asyncio.StreamWriter, frame: Frame) -> None:
        if self._panel:
            self._panel.close()
        self._panel = writer
        self._ident = frame.ident
        self.live = {}
        self.settings = {}
        _LOGGER.info("Heat pump panel connected")
        if not self._cloud_host:
            for command in (CMD_GET_LIVE, CMD_GET_SETTINGS):
                writer.write(Frame(TO_PANEL, BROADCAST, command).encode())

    def _is_loop(self, frame: Frame) -> bool:
        """Detect our own cloud connection being redirected back to us."""
        if (
            self._forwarded is None
            or self._forwarded[1] != frame
            or time.monotonic() - self._forwarded[0] > LOOP_WINDOW
        ):
            return False
        self._cloud_blocked_until = time.monotonic() + LOOP_RETRY
        _LOGGER.error(
            "The connection to the ATTACK server was redirected back to Home "
            "Assistant. Exclude Home Assistant from the redirect in the router; "
            "until then the heat pump is served locally"
        )
        return True

    def _handle(self, frame: Frame, panel: asyncio.StreamWriter) -> None:
        # Messages differ in length, a short one must not erase the rest.
        if frame.command == CMD_LIVE:
            self.live.update(frame.values())
        elif frame.command == CMD_SETTINGS:
            self.settings.update(frame.values())
            self._settings_event.set()
        if self._cloud:
            self._forwarded = (time.monotonic(), frame)
            self._cloud.write(frame.encode())
        elif frame.command in ACKS:
            panel.write(Frame(TO_PANEL, frame.ident, ACKS[frame.command]).encode())
        self._notify()

    async def _cloud_loop(self, panel: asyncio.StreamWriter) -> None:
        """Keep a connection to the cloud for as long as the panel is here."""
        assert self._cloud_host
        loop = asyncio.get_running_loop()
        while True:
            if (wait := self._cloud_blocked_until - time.monotonic()) > 0:
                await asyncio.sleep(wait)
            writer: asyncio.StreamWriter | None = None
            try:
                async with asyncio.timeout(CLOUD_TIMEOUT):
                    address = await loop.run_in_executor(
                        None, resolve_public, self._cloud_host
                    )
                    reader, writer = await asyncio.open_connection(
                        address, self._cloud_port
                    )
                self._cloud = writer
                self.cloud_connected = True
                self._notify()
                frames = FrameReader(TO_PANEL)
                while data := await reader.read(4096):
                    # Whole messages only, so ours never land inside one.
                    for frame in frames.feed(data):
                        panel.write(frame.encode())
                    await panel.drain()
            except (OSError, TimeoutError) as err:
                _LOGGER.debug("ATTACK server unavailable: %r", err)
            finally:
                if writer:
                    writer.close()
                    if self._cloud is writer:
                        self._cloud = None
                        self.cloud_connected = False
                        self._notify()
            await asyncio.sleep(CLOUD_RETRY)
