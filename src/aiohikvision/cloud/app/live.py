# Copyright (c) Tomas Bedrich and the hikconnect contributors, MIT License
"""Live video through the cloud: which servers have it, the connection, and the pictures.

A first server says which one has the stream, and that one sends it, over TCP, in clear or in an
:class:`~aiohikvision.cloud.app.envelope.Envelope` when the device has a key for it.
"""

from __future__ import annotations

import asyncio
import struct
import time
from base64 import b64decode
from contextlib import aclosing, suppress
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from aiohikvision.cloud.app.cipher import cipher_key, key_fits
from aiohikvision.cloud.app.demux import Demuxer, Picture
from aiohikvision.cloud.app.envelope import Envelope
from aiohikvision.cloud.app.login import CLIENT_TYPE
from aiohikvision.cloud.app.messages import (
    CHANNEL_MEDIA,
    CHANNEL_MESSAGE,
    CHANNEL_SEALED_MEDIA,
    CHANNEL_SEALED_MESSAGE,
    CHANNEL_SEALED_RTP,
    GO_TO,
    HEADER,
    KEEP_ALIVE,
    KEEP_ALIVE_ANSWER,
    MAGIC,
    MEDIA_HEAD,
    OPEN_STREAM,
    SERVER,
    STOP,
    STREAM_ID,
    STREAM_KEY,
    Fields,
    frame,
    open_request,
    read_fields,
    result_of,
    server_of,
    text_field,
    text_of,
)
from aiohikvision.cloud.statuses import VerificationCodeNeeded
from aiohikvision.isapi.wire.faults import Unreachable, Unsupported
from aiohikvision.isapi.wire.scrub import LOG_SCRUBBER, scrubbed_logger
from aiohikvision.media.webcodecs import DecoderConfig, VideoChunk, video_codec
from aiohikvision.parsers._json import integer, text
from aiohikvision.parsers.cloud import block, entries

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator
    from typing import Any

    from aiohikvision.cloud.app.route import HikConnectApp

_LOGGER = scrubbed_logger(__name__)

TOKEN_PATH: Final = "/api/user/token/get"  # noqa: S105  # a path
CONNECT_WITHIN: Final = 10.0
"""Seconds both servers have to open the stream."""
KEEP_ALIVE_EVERY: Final = 3.0
SILENT_FOR: Final = 20.0
"""Seconds a stream may take to its first picture, and its server to answer what keeps it alive."""
STALLED_FOR: Final = 5.0
"""Seconds without a picture after the first: some devices stop after a few minutes and say nothing."""
ATTEMPTS: Final = 3
RETRY_AFTER: Final = 1.0
"""Seconds before the second try; twice as many before the third."""
MAX_SKIPPED: Final = 250
"""Pictures waited through for one a decoder can start at: about ten seconds of them."""
_CLOCK: Final = 90_000
"""Ticks in a second of the devices' clock."""
_PICTURE_TICKS: Final = 3600
"""The time of a picture that does not say when it is: 25 a second."""
_LONGEST_STEP: Final = 10 * _CLOCK
"""A jump of the clock longer than this is another clock."""
_MICROSECONDS: Final = 1_000_000


class _Lost(Exception):  # noqa: N818  # named for what happened
    """The stream ended, or did not open: another connection may work."""


_RECOVERABLE: Final = (_Lost, Unreachable, OSError, EOFError, ValueError, struct.error)


@dataclass(frozen=True, slots=True)
class Target:
    """Where a stream is asked for."""

    host: str
    port: int
    addresses: tuple[str, ...]
    """What to ask for, once for each try: each has a token that works once."""
    public_key: bytes | None = None
    """The key of the device, for an encrypted stream; None for one in clear."""
    key_version: int = 1


async def read_tokens(route: HikConnectApp, count: int) -> list[str]:
    """Get tokens for the servers of the streams: each works once."""
    # Some regions want the session in the form, not in the headers
    asked = {"sessionId": (await route.session()).value, "featureCode": route.terminal, "count": count}
    answer = await route.ask("POST", TOKEN_PATH, data=asked)
    given = answer.get("tokenArray")
    tokens = [token for item in given if (token := text(item))] if isinstance(given, list) else []
    if not tokens:
        msg = "the cloud gave no token for its streams"
        raise Unreachable(msg)
    return tokens


async def _read_servers(
    route: HikConnectApp, serial: str, channel: int
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Return the server of a device's streams, and its public key (may be empty)."""
    async with aclosing(route.pages("VTM,TTS")) as pages:
        async for page in pages:
            server = block(page.get("VTM"), serial)
            talk = block(page, "TTS") or block(page, "ttsInfos")
            key = block(block(talk, serial), "publicKey")
            if server or key:
                break
    if not server:
        answer = await route.do("GET", f"/v3/streaming/vtm/{serial}/{channel}")
        server = block(answer, "streamServerConfig")
    return server, key


async def read_target(route: HikConnectApp, serial: str, channel: int, *, main: bool) -> Target:
    """Ask the cloud where the stream of a channel is."""
    server, key = await _read_servers(route, serial, channel)
    host, port = text(server.get("domain")), integer(server.get("port"))
    if host is None or port is None:
        msg = "the device has no live video through the cloud"
        raise Unsupported(msg)
    answer = await route.do("GET", "/v3/userdevices/v1/cameras/info", params={"deviceSerial": serial})
    camera = next(
        (entry for entry in entries(answer.get("cameraInfos")) if integer(entry.get("channelNo")) == channel),
        {},
    )
    business = text(camera.get("streamBizUrl"))
    public_key = text(key.get("key"))
    # One for the encrypted try, one for the one in clear
    tokens = await read_tokens(route, 2 if public_key else 1)
    LOG_SCRUBBER.remember(*tokens)
    addresses = tuple(
        f"ysproto://{host}:{port}/live?dev={serial}&chn={channel}&stream={1 if main else 2}"
        f"&cln={CLIENT_TYPE}&isp=0&auth=1&ssn={token}{f'&{business}' if business else ''}"
        f"&vip=0&timestamp={int(time.time() * 1000)}"
        for token in tokens
    )
    return Target(
        host, port, addresses, b64decode(public_key) if public_key else None, integer(key.get("version")) or 1
    )


class _Connection:
    """A connection to a server of the streams."""

    def __init__(
        self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter, envelope: Envelope | None
    ) -> None:
        self._reader = reader
        self._writer = writer
        self.envelope = envelope

    def send(self, body: bytes, code: int) -> None:
        """Send a message, encrypted when the connection is."""
        if self.envelope is None:
            self._writer.write(frame(body, CHANNEL_MESSAGE, code))
        else:
            self._writer.write(frame(self.envelope.seal(body), CHANNEL_SEALED_MESSAGE, code))

    async def receive(self) -> tuple[int, int, bytes]:
        """Receive a frame: its channel, its code and its body."""
        magic, channel, length, _, code = HEADER.unpack(await self._reader.readexactly(HEADER.size))
        if magic != MAGIC:
            msg = "what came is no frame of the cloud"
            raise ValueError(msg)
        return channel, code, await self._reader.readexactly(length)

    def read_message(self, channel: int, body: bytes) -> Fields:
        """Read the message of a frame."""
        if channel == CHANNEL_SEALED_MESSAGE and self.envelope is not None:
            body = self.envelope.open(body)
        return read_fields(body)

    def close(self) -> None:
        """Close the connection."""
        self._writer.close()


async def _request(
    host: str, port: int, peer: tuple[bytes, int] | None, body: bytes
) -> tuple[_Connection, Fields]:
    """Ask a server for a stream; return the connection and its answer."""
    envelope = Envelope(*peer) if peer else None
    reader, writer = await asyncio.open_connection(host, port)
    connection = _Connection(reader, writer, envelope)
    try:
        connection.send(body, OPEN_STREAM)
        channel, _, answer = await connection.receive()
        return connection, connection.read_message(channel, answer)
    except BaseException:
        connection.close()
        raise


async def _negotiate(
    target: Target, address: str, peer: tuple[bytes, int] | None
) -> tuple[_Connection, Fields]:
    """Ask the first server which one has the stream, and that one for it."""
    connection, answer = await _request(target.host, target.port, peer, open_request(address))
    connection.close()
    if result_of(answer) not in (0, GO_TO) or SERVER not in answer:
        msg = f"the cloud refused the stream ({result_of(answer)})"
        raise _Lost(msg)
    host, port = server_of(text_of(answer, SERVER))
    connection, answer = await _request(host, port, peer, open_request(address, text_of(answer, STREAM_KEY)))
    if result_of(answer) != 0:
        connection.close()
        msg = f"the server of the stream refused it ({result_of(answer)})"
        raise _Lost(msg)
    return connection, answer


async def _open(target: Target) -> tuple[_Connection, Fields]:
    """Open a stream: encrypted when the device has a key, and in clear if that fails."""
    ways: list[tuple[bytes, int] | None] = [None]
    if target.public_key is not None:
        ways.insert(0, (target.public_key, target.key_version))
    failure: Exception = _Lost("the cloud gave too few tokens")
    for address, peer in zip(target.addresses, ways, strict=False):
        try:
            async with asyncio.timeout(CONNECT_WITHIN):
                return await _negotiate(target, f"{address}&ecdh=1" if peer else address, peer)
        except _RECOVERABLE as err:
            _LOGGER.debug("The %s stream did not open: %r", "encrypted" if peer else "clear", err)
            failure = err
    raise failure


async def _keep_alive(connection: _Connection, stream: bytes) -> None:
    """Tell the server, all along, that somebody watches."""
    while True:
        connection.send(stream, KEEP_ALIVE)
        await asyncio.sleep(KEEP_ALIVE_EVERY)


def read_media(envelope: Envelope | None, channel: int, body: bytes) -> bytes | None:
    """Return the media of a frame; empty for what cannot be read, None for a frame with a message."""
    if channel == CHANNEL_MEDIA:
        return body
    if channel not in (CHANNEL_SEALED_MEDIA, CHANNEL_SEALED_RTP) or envelope is None:
        return None
    clear = body[:12] if channel == CHANNEL_SEALED_RTP else b""
    try:
        media = envelope.open(body[len(clear) :])
    except (ValueError, struct.error):
        return b""  # one of many: without the key of the session no picture comes, and the stream is lost
    if len(media) <= 1:
        return b""  # the first one brings the key only
    # What comes after the header has no padding any more
    return bytes((clear[0] & 0xDF,)) + clear[1:] + media if clear else media


async def _watch(target: Target, key: bytes | None) -> AsyncGenerator[Picture]:
    """Open a stream and give its pictures until it is lost."""
    connection, answer = await _open(target)
    stream = text_field(1, text_of(answer, STREAM_ID))
    keeping = asyncio.create_task(_keep_alive(connection, stream))
    # The video has a session of its own, which the other side begins
    envelope = Envelope() if connection.envelope is not None else None
    demuxer = Demuxer(text_of(answer, MEDIA_HEAD), key)
    last_picture = last_answer = time.monotonic()
    patience = SILENT_FOR
    try:
        while True:
            now = time.monotonic()
            if now - last_picture > patience or now - last_answer > SILENT_FOR:
                msg = "the stream fell silent"
                raise _Lost(msg)
            async with asyncio.timeout(patience):
                channel, code, body = await connection.receive()
            media = read_media(envelope, channel, body)
            if media is None:
                if code == KEEP_ALIVE_ANSWER:
                    last_answer = time.monotonic()
                    if result := result_of(connection.read_message(channel, body)):
                        msg = f"the cloud ended the stream ({result})"
                        raise _Lost(msg)
                continue
            for picture in demuxer.feed(media, in_chunks=channel == CHANNEL_SEALED_MEDIA):
                yield picture
                patience = STALLED_FOR
                last_picture = time.monotonic()  # after the reader: it may be slow
    finally:
        keeping.cancel()
        with suppress(Exception):  # the connection may be gone
            connection.send(stream, STOP)
        connection.close()


class Clock:
    """Puts the times of the pictures on one clock, which starts at 0 and never goes back.

    Each connection, and a device that sets its clock, starts another one: the first picture after it
    comes a step after the last.
    """

    def __init__(self) -> None:
        """Begin before the first picture."""
        self._last = -_PICTURE_TICKS
        self._step = _PICTURE_TICKS
        self._offset: int | None = None

    def at(self, timestamp: int | None) -> int:
        """Return the time of the next picture, in microseconds, from its own time (90 kHz)."""
        value = self._last + self._step
        if timestamp is not None:
            ahead = None if self._offset is None else timestamp + self._offset - self._last
            if ahead is not None and 0 < ahead <= _LONGEST_STEP:
                value = self._last + ahead
                self._step = min(ahead, 5 * _PICTURE_TICKS)
            else:
                self._offset = value - timestamp
        self._last = value
        return value * _MICROSECONDS // _CLOCK


async def play(
    route: HikConnectApp, serial: str, channel: int, *, main: bool, code: str | None
) -> AsyncGenerator[DecoderConfig | VideoChunk]:
    """Give the pictures of a channel until the reader stops, connecting again when the stream is lost."""
    key = cipher_key(code) if code else None
    clock = Clock()
    config: DecoderConfig | None = None
    failures = 0
    while True:
        playing = False
        try:
            target = await read_target(route, serial, channel, main=main)
            skipped = 0
            async with aclosing(_watch(target, key)) as pictures:
                async for picture in pictures:
                    is_key = picture.is_key
                    codec = video_codec(picture.codec, picture.data) if is_key else None
                    if is_key and picture.encrypted and key_fits(picture.codec, picture.data) is False:
                        raise VerificationCodeNeeded(_WRONG_CODE)
                    if not playing and codec is None:
                        skipped += 1
                        if skipped > MAX_SKIPPED:
                            _give_up(picture)
                        continue
                    playing = True
                    failures = 0
                    if codec is not None and codec != (config.codec if config else None):
                        config = DecoderConfig(codec)
                        yield config
                    yield VideoChunk(clock.at(picture.timestamp), is_key, picture.data)
        except _RECOVERABLE as err:
            failures += 1
            if failures >= ATTEMPTS:
                msg = f"no live video through the cloud after {failures} tries: {err}"
                raise Unreachable(msg) from err
            _LOGGER.debug("The stream of channel %s was lost (%r): connecting again", channel, err)
            if not playing:
                await asyncio.sleep(RETRY_AFTER * failures)


_WRONG_CODE: Final = "the video cannot be read with the verification code given"


def _give_up(picture: Picture) -> None:
    """Say why no picture can be shown: with the wrong code, none looks like one to start at."""
    if picture.encrypted:
        raise VerificationCodeNeeded(_WRONG_CODE)
    msg = "no picture a decoder can start at"
    raise _Lost(msg)
