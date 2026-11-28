"""Read and write the harness input format.

The format is described in docs/harness.md and in the header comment of
src/harness/fuzz_lwip.c. An input is a sequence of records:

    record := delay:u32be  len_flags:u16be  frame:u8[len]

len_flags holds the frame length in bits 0..10, the pbuf chain layout in
bits 11..14 and the interface selector in bit 15. Applications that receive
data read an extra "len:u16be data:u8[len]" reply from the stream right after
the record that delivered the data.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass

FRAME_MAX_LEN = 1514
LEN_MASK = 0x07FF
CHUNK_SHIFT = 11
CHUNK_MASK = 0x0F
NETIF_BIT = 0x8000

NETIF_ETH = 0  # interface "fz": static IPv4, IPv6, mDNS, DHCPv6
NETIF_DHCP = 1  # interface "dh": DHCPv4 client


def record(frame: bytes, delay_ms: int = 0, chunk: int = 0, netif: int = NETIF_ETH) -> bytes:
    """Encode one frame record."""
    if not 1 <= len(frame) <= FRAME_MAX_LEN:
        raise ValueError(f"frame length {len(frame)} out of range")
    if not 0 <= chunk <= CHUNK_MASK:
        raise ValueError(f"chunk selector {chunk} out of range")
    len_flags = len(frame) | (chunk << CHUNK_SHIFT) | (NETIF_BIT if netif else 0)
    return struct.pack(">IH", delay_ms, len_flags) + frame


def app_reply(data: bytes) -> bytes:
    """Encode the bytes an application sends back after receiving data."""
    if len(data) > 0xFFFF:
        raise ValueError("application reply too long")
    return struct.pack(">H", len(data)) + data


@dataclass
class Record:
    """One decoded frame record."""

    delay_ms: int
    frame: bytes
    chunk: int
    netif: int


def parse_records(data: bytes) -> list[Record]:
    """Decode the frame records of an input, as the harness would.

    Application replies cannot be told apart from records without running
    the stack, so this parser is only exact for inputs that contain no
    application replies. tools/check_seeds.py uses it with the per-record
    offsets that tools/gen_seeds.py writes into the seed manifest instead.
    """
    out = []
    pos = 0
    while len(data) - pos > 6:
        delay, len_flags = struct.unpack_from(">IH", data, pos)
        pos += 6
        n = min(len_flags & LEN_MASK, FRAME_MAX_LEN, len(data) - pos)
        if n == 0:
            continue
        out.append(Record(delay, data[pos:pos + n], (len_flags >> CHUNK_SHIFT) & CHUNK_MASK,
                          1 if len_flags & NETIF_BIT else 0))
        pos += n
    return out


def record_at(data: bytes, offset: int) -> Record:
    """Decode the single record that starts at offset."""
    delay, len_flags = struct.unpack_from(">IH", data, offset)
    n = min(len_flags & LEN_MASK, FRAME_MAX_LEN, len(data) - offset - 6)
    frame = data[offset + 6:offset + 6 + n]
    return Record(delay, frame, (len_flags >> CHUNK_SHIFT) & CHUNK_MASK,
                  1 if len_flags & NETIF_BIT else 0)
