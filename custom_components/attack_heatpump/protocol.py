"""Wire protocol of the ATTACK heat pump panel. No Home Assistant imports."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
import struct

FROM_PANEL = b"\xaa\x55"
TO_PANEL = b"\x55\xaa"
END = 0x3A
MAX_LENGTH = 4000
HEADER = 12  # magic (2) + ident (8) + length (2)

CMD_LIVE = 1
CMD_SETTINGS = 2
CMD_ACK_LIVE = 3
CMD_ACK_SETTINGS = 4
CMD_WRITE = 5
CMD_GET_LIVE = 6
CMD_GET_SETTINGS = 7

ACKS = {CMD_LIVE: CMD_ACK_LIVE, CMD_SETTINGS: CMD_ACK_SETTINGS}
BROADCAST = bytes.fromhex("0100000000000001")


def crc16(data: bytes) -> int:
    """CRC-16/MODBUS."""
    crc = 0xFFFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ 0xA001 if crc & 1 else crc >> 1
    return crc


@dataclass(frozen=True, slots=True)
class Frame:
    """One complete message."""

    magic: bytes
    ident: bytes
    command: int
    payload: bytes = b""

    def encode(self) -> bytes:
        """Return the bytes on the wire."""
        body = (
            self.ident
            + struct.pack("<HB", len(self.payload) + 1, self.command)
            + self.payload
        )
        return self.magic + body + struct.pack("<H", crc16(body)) + bytes([END])

    def values(self) -> dict[int, float]:
        """Return the parameters of a live-data or settings message."""
        count = max(0, (len(self.payload) - 2) // 4)
        return dict(enumerate(struct.unpack_from(f"<{count}f", self.payload, 2)))


def write_frame(ident: bytes, index: int, value: float) -> Frame:
    """Build a command that sets one parameter."""
    return Frame(TO_PANEL, ident, CMD_WRITE, struct.pack("<Hf", index, value))


class FrameReader:
    """Cut a byte stream into valid frames, skipping anything else."""

    def __init__(self, magic: bytes) -> None:
        """Accept only frames that start with the given magic."""
        self._magic = magic
        self._buffer = b""

    def feed(self, data: bytes) -> Iterator[Frame]:
        """Add data and yield every frame completed by it."""
        self._buffer += data
        while True:
            start = self._buffer.find(self._magic)
            if start < 0:
                self._buffer = self._buffer[-1:]
                return
            self._buffer = self._buffer[start:]
            if len(self._buffer) < HEADER:
                return
            (length,) = struct.unpack_from("<H", self._buffer, 10)
            if not 1 <= length <= MAX_LENGTH:
                self._buffer = self._buffer[1:]
                continue
            total = HEADER + length + 3
            if len(self._buffer) < total:
                return
            raw = self._buffer[:total]
            (crc,) = struct.unpack_from("<H", raw, total - 3)
            if raw[-1] != END or crc != crc16(raw[2:-3]):
                self._buffer = self._buffer[1:]
                continue
            self._buffer = self._buffer[total:]
            yield Frame(raw[:2], raw[2:10], raw[12], raw[13:-3])
