# Copyright (c) Tomas Bedrich and the hikconnect contributors, MIT License
"""The messages of the cloud's live video: frames over TCP, their bodies in Protocol Buffers. No I/O.

A frame is ``$``, its channel, the length of its body, two zero bytes and a code. The requests have
four fields and the answers seven, texts and numbers only: they are written and read here, as no
generated code nor the ``protobuf`` library is worth them.
"""

from __future__ import annotations

import base64
import struct
from typing import Final, NamedTuple
from urllib.parse import urlsplit

type Fields = dict[int, list[int | bytes]]
"""The fields of a message, by number: each may come more than once."""

MAGIC: Final = 0x24
HEADER: Final = struct.Struct(">BBHHH")

CHANNEL_MESSAGE: Final = 0x00
CHANNEL_MEDIA: Final = 0x01
CHANNEL_SEALED_MESSAGE: Final = 0x0A
CHANNEL_SEALED_MEDIA: Final = 0x0B
"""Encrypted media, cut in chunks."""
CHANNEL_SEALED_RTP: Final = 0x0C
"""Encrypted RTP, its header in clear."""

STOP: Final = 0x130
KEEP_ALIVE: Final = 0x132
KEEP_ALIVE_ANSWER: Final = 0x133
OPEN_STREAM: Final = 0x13B

GO_TO: Final = 5302
"""The ``result`` of a server that sends to the one with the stream."""
CLIENT: Final = "v3.10.1.20260710"
"""What the app's player calls itself."""

RESULT: Final = 1
MEDIA_HEAD: Final = 3
STREAM_ID: Final = 4
STREAM_KEY: Final = 5
SERVER: Final = 7

_MORE: Final = 0x80
_NUMBER: Final = 0
_TEXT: Final = 2
_HEAD_MAGIC: Final = b"IMKH"
_HEAD_BYTES: Final = 14
_CONTAINERS: Final = {2: "ps", 4: "rtp"}
_CODECS: Final = {0x1: "h264", 0x100: "h264", 0x5: "hevc"}


def varint(number: int) -> bytes:
    """Write a number in groups of 7 bits, the lowest first (MQTT writes its lengths so too)."""
    written = bytearray()
    while number >= _MORE:
        written.append(number & 0x7F | _MORE)
        number >>= 7
    written.append(number)
    return bytes(written)


def number_field(field: int, value: int) -> bytes:
    """Write a field with a number."""
    return varint(field << 3 | _NUMBER) + varint(value)


def text_field(field: int, value: bytes) -> bytes:
    """Write a field with a text."""
    return varint(field << 3 | _TEXT) + varint(len(value)) + value


def _read_varint(data: bytes, at: int) -> tuple[int, int]:
    """Read a number; return it and where the next thing starts."""
    value = shift = 0
    while True:
        byte = data[at]
        at += 1
        value |= (byte & 0x7F) << shift
        shift += 7
        if not byte & _MORE:
            return value, at


def read_fields(data: bytes) -> Fields:
    """Read a message; ``ValueError`` for one cut short, or with a type no message here has."""
    fields: Fields = {}
    at = 0
    try:
        while at < len(data):
            key, at = _read_varint(data, at)
            value: int | bytes
            value, at = _read_varint(data, at)
            if key & 7 == _TEXT:
                length = int(value)
                value, at = data[at : at + length], at + length
            elif key & 7 != _NUMBER:
                msg = f"a message with a field of type {key & 7}"
                raise ValueError(msg)
            fields.setdefault(key >> 3, []).append(value)
    except IndexError as err:
        msg = "a message cut short"
        raise ValueError(msg) from err
    return fields


def text_of(fields: Fields, field: int) -> bytes:
    """Return a text of a message; empty when it has none."""
    value = fields.get(field, [b""])[0]
    if not isinstance(value, bytes):
        msg = f"a number where the text {field} was expected"
        raise ValueError(msg)  # noqa: TRY004  # the message is wrong, not the caller
    return value


def result_of(fields: Fields) -> int:
    """Return the result of an answer, 0 when all is well."""
    value = fields.get(RESULT, [0])[0]
    return value if isinstance(value, int) else -1


def open_request(address: str, key: bytes = b"") -> bytes:
    """Write the request of a stream; ``key`` is the one the first server gave for the second."""
    return (
        text_field(1, address.encode())
        + (text_field(2, key) if key else b"")
        + text_field(3, CLIENT.encode())
        + number_field(4, 0)
        + text_field(6, CLIENT.encode())
    )


def frame(body: bytes, channel: int, code: int) -> bytes:
    """Put a body in a frame."""
    return HEADER.pack(MAGIC, channel, len(body), 0, code) + body


def server_of(address: bytes) -> tuple[str, int]:
    """Return the host and port of the server an answer sends to."""
    parts = urlsplit(address.decode())
    if not parts.hostname or not parts.port:
        msg = "the cloud sends to a server without a host or a port"
        raise ValueError(msg)
    return parts.hostname, parts.port


class MediaHead(NamedTuple):
    """What the head of a stream says of it; None for what it does not."""

    container: str | None = None
    """``rtp`` or ``ps`` (a program stream)."""
    codec: str | None = None
    """``h264`` or ``hevc``."""


def read_media_head(written: bytes) -> MediaHead:
    """Read the head of a stream: Hikvision's file header (``IMKH``), in base64."""
    try:
        head = base64.b64decode(written)
    except ValueError:
        return MediaHead()
    if head[:4] != _HEAD_MAGIC or len(head) < _HEAD_BYTES:
        return MediaHead()
    container, codec = struct.unpack("<HH", head[8:12])
    return MediaHead(_CONTAINERS.get(container), _CODECS.get(codec))
