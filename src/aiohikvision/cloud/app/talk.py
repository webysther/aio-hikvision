# Copyright (c) Tomas Bedrich and the hikconnect contributors, MIT License
"""Two-way audio through the cloud: a TCP connection of its own, with the sound of both sides.

Each message is four numbers (its type, its command, a result and the length of its body) and the
body: the request with the address of the talk, an answer with the codec of the device, then sound
as it is encoded, both ways.
"""

from __future__ import annotations

import asyncio
import re
import socket
import struct
import time
import uuid
from contextlib import aclosing, suppress
from typing import TYPE_CHECKING, Final, NamedTuple, Self

from aiohikvision.cloud.app.live import read_tokens
from aiohikvision.cloud.app.login import CLIENT_TYPE
from aiohikvision.isapi.wire.faults import Unreachable, Unsupported
from aiohikvision.isapi.wire.scrub import LOG_SCRUBBER, scrubbed_logger
from aiohikvision.models.talk import TalkCodec
from aiohikvision.parsers._json import integer, text
from aiohikvision.parsers.cloud import block

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator
    from types import TracebackType

    from aiohikvision.cloud.app.route import HikConnectApp

_LOGGER = scrubbed_logger(__name__)

CONNECT_WITHIN: Final = 10.0
ANSWER_WITHIN: Final = 15.0
"""Seconds the server has to answer: it asks the device."""
STOP_WITHIN: Final = 1.0
MAX_SENT: Final = 1 << 20
"""The most sound a message may carry to the device."""
MAX_RECEIVED: Final = 0x2C00
"""The most a message of the device may carry."""
UNREAD_PACKETS: Final = 500
"""Packets of the device kept for a reader that is late (10 s of them): the next ones are dropped."""

_HEADER: Final = struct.Struct(">4I")
REQUEST: Final = 1
ANSWER: Final = 2
SOUND: Final = 3
ERROR: Final = 4
_OTHER_ANSWER: Final = 6
_OTHER_ERROR: Final = 8

STARTED: Final = 1
STOP: Final = 2
FAILED: Final = 3
START: Final = 4
TALKING: Final = 0x4100
GO_TO: Final = 6
"""The result of a server that sends to another one, once."""


class Server(NamedTuple):
    """Where a talk is, and what to ask for."""

    host: str
    port: int
    address: str


async def read_talk_server(route: HikConnectApp, serial: str, channel: int) -> Server:
    """Ask the cloud where to talk to a device; ``Unsupported`` for one it cannot talk to."""
    host, port = None, None
    async with aclosing(route.pages("TTS")) as pages:
        async for page in pages:
            found = block(block(page, "TTS") or block(page, "ttsInfos"), serial)
            host, port = text(found.get("domain")), integer(found.get("port"))
            if host is not None:
                break
    if host is None or port is None:
        msg = "the device has no two-way audio through the cloud"
        raise Unsupported(msg)
    # The server wants its own address in what it is asked, not its name: that of IPv4, if it has one,
    # as a name may have an IPv6 address this machine has no way to
    try:
        known = await asyncio.get_running_loop().getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except OSError as err:
        msg = f"the server of the two-way audio is not found: {err}"
        raise Unreachable(msg) from err
    number = str(min(known, key=lambda found: found[0] != socket.AF_INET)[4][0])
    token = (await read_tokens(route, 1))[0]
    LOG_SCRUBBER.remember(token)
    return Server(
        number,
        port,
        f"tts://{f'[{number}]' if ':' in number else number}:{port}/talk?dev={serial}&chann={channel}"
        f"&encodetype=1&authssn={token}&cln={CLIENT_TYPE}&talktype=0",
    )


def pack(kind: int, command: int, body: bytes) -> bytes:
    """Write a message."""
    return _HEADER.pack(kind, command, 0, len(body)) + body


def start_body(address: str, timestamp: int, talk_id: str) -> bytes:
    """Write the request of a talk, in the layout of the app: ``tls=0`` says it is in clear."""
    return (
        f'{{\r\n"url":"{address}&tls=0",\r\n"timestamp":"{timestamp}",\r\n"uuid":"{talk_id}"\r\n}}'
    ).encode()


def read_codec(answer: str) -> TalkCodec:
    """Read the codec of the device from the answer that starts a talk; µ-law when it does not say.

    It gives its number, or its name: the first name of the list the answer has anywhere in it is
    taken, as the app does.
    """
    _, named, rest = answer.partition("audio_code_value")
    if named and ";" in rest:
        number = re.match(r"=\s*(\d+)", rest)
        return (TalkCodec.from_code(int(number[1])) if number else None) or TalkCodec.G711_ULAW
    if "audio_code_type" in answer:
        return next((codec for codec in TalkCodec if codec.value in answer), TalkCodec.G711_ULAW)
    return TalkCodec.G711_ULAW


def read_next_server(answer: str) -> Server:
    """Read where an answer sends to: ``tts://<host>:<port>/talk://…``, which is what to ask there."""
    found = re.match(r"tts://([^:]+):\s*(\d+)/.*?talk://", answer, re.DOTALL)
    if found is None or not 0 < int(found[2]) < 1 << 16:
        msg = "the cloud sends the talk to a server without a host or a port"
        raise Unreachable(msg)
    return Server(found[1], int(found[2]), answer)


async def _read_body(reader: asyncio.StreamReader, length: int) -> bytes:
    if length > MAX_RECEIVED:
        msg = f"a message of {length} bytes in the two-way audio"
        raise Unreachable(msg)
    return await reader.readexactly(length)


class CloudTalk:
    """An open talk: send the sound of one side, read the other's. Use it in ``async with``.

    ::

        async with await account.at(device).talk() as talk:
            await talk.send(frame)          # in talk.codec, as a person speaks
            async for sound in talk.received(): ...
    """

    def __init__(
        self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter, address: str, codec: TalkCodec
    ) -> None:
        """Take the connection the server answered on."""
        self.codec = codec
        """The codec of both sides, which the device chose: the sound is sent and read in it."""
        self._writer = writer
        self._address = address
        self._heard: asyncio.Queue[bytes | None] = asyncio.Queue()
        self._failure: Unreachable | None = None
        self._listening = asyncio.create_task(self._listen(reader))

    async def send(self, sound: bytes) -> None:
        """Send a packet of sound, at once: 20 ms each, one every 20 ms (160 bytes of G.711)."""
        if self._listening.done():
            raise self._failure or Unreachable("the talk is over")
        if not 0 < len(sound) <= MAX_SENT:
            msg = f"a packet of {len(sound)} bytes of sound"
            raise ValueError(msg)
        try:
            self._writer.write(pack(SOUND, TALKING, sound))
            await self._writer.drain()
        except OSError as err:
            msg = "the talk was cut"
            raise Unreachable(msg) from err

    async def received(self) -> AsyncGenerator[bytes]:
        """Give what the device hears, a packet at a time, until the talk ends."""
        while (sound := await self._heard.get()) is not None:
            yield sound
        self._heard.put_nowait(None)  # for whoever reads it again
        if self._failure is not None:
            raise self._failure

    async def _listen(self, reader: asyncio.StreamReader) -> None:
        """Keep what the device hears, and say how the talk ended."""
        try:
            while True:
                kind, command, result, length = _HEADER.unpack(await reader.readexactly(_HEADER.size))
                if kind in (ERROR, _OTHER_ERROR) or command == FAILED:
                    self._failure = Unreachable(f"the cloud ended the talk ({result})")
                    return
                if kind in (ANSWER, _OTHER_ANSWER) and command == STOP:
                    return
                body = await _read_body(reader, length)
                if kind == SOUND and body and self._heard.qsize() < UNREAD_PACKETS:
                    self._heard.put_nowait(body)
        except Unreachable as err:
            self._failure = err
        except (EOFError, OSError):
            self._failure = Unreachable("the talk was cut")
        finally:
            self._heard.put_nowait(None)

    async def close(self) -> None:
        """End the talk."""
        if self._writer.is_closing():
            return
        with suppress(OSError, TimeoutError):
            self._writer.write(pack(REQUEST, STOP, self._address.encode()))
            async with asyncio.timeout(STOP_WITHIN):
                await self._writer.drain()
        self._writer.close()
        self._listening.cancel()
        with suppress(asyncio.CancelledError):
            await self._listening
        self._heard.put_nowait(None)  # a talk closed as it opens never listened: its reader ends too

    async def __aenter__(self) -> Self:
        """Use the talk in ``async with``."""
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """End the talk."""
        await self.close()


class _Answer(NamedTuple):
    """What a server answered a request of a talk with."""

    kind: int
    command: int
    result: int
    text: str


async def _ask(server: Server, body: bytes) -> tuple[asyncio.StreamReader, asyncio.StreamWriter, _Answer]:
    """Ask a server for a talk."""
    try:
        async with asyncio.timeout(CONNECT_WITHIN):
            reader, writer = await asyncio.open_connection(server.host, server.port)
    except (OSError, TimeoutError) as err:
        msg = f"the server of the two-way audio does not answer: {type(err).__name__}"
        raise Unreachable(msg) from err
    try:
        writer.write(pack(REQUEST, START, body))
        async with asyncio.timeout(ANSWER_WITHIN):
            kind, command, result, length = _HEADER.unpack(await reader.readexactly(_HEADER.size))
            said = await _read_body(reader, length)
    except (EOFError, OSError, TimeoutError) as err:
        writer.close()
        msg = f"the server of the two-way audio did not answer: {type(err).__name__}"
        raise Unreachable(msg) from err
    except BaseException:
        writer.close()
        raise
    # A text ends at its first zero
    return reader, writer, _Answer(kind, command, result, said.split(b"\0", 1)[0].decode(errors="replace"))


async def open_talk(server: Server) -> CloudTalk:
    """Start a talk; ``Unreachable`` when the server, or the device behind it, refuses."""
    timestamp, talk_id = int(time.time() * 1000), str(uuid.uuid4())
    for may_go_on in (True, False):  # pragma: no branch  # the second always leaves
        reader, writer, answer = await _ask(server, start_body(server.address, timestamp, talk_id))
        started = (answer.kind, answer.command) == (ANSWER, STARTED)
        if started and answer.result == 0:
            codec = read_codec(answer.text)
            _LOGGER.debug("The two-way audio started, in %s", codec.value)
            return CloudTalk(reader, writer, server.address, codec)
        writer.close()
        if not (started and answer.result == GO_TO and may_go_on):
            break
        server = read_next_server(answer.text)
    msg = f"the cloud refused the two-way audio ({answer.kind}, {answer.command}, {answer.result})"
    raise Unreachable(msg)
