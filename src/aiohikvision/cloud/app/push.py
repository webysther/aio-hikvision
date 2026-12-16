# Copyright (c) Tomas Bedrich and the hikconnect contributors, MIT License
"""What happens on the devices of an account, as the cloud tells the app: rings, alarms, devices gone."""

from __future__ import annotations

import asyncio
import json
import logging
import os
import time
from contextlib import aclosing, suppress
from typing import TYPE_CHECKING, Any, Final, NamedTuple

from aiohikvision.cloud.app.login import APP_ID, PUSH_REGISTRATION, code_of
from aiohikvision.cloud.app.login import OK as ACCEPTED
from aiohikvision.cloud.app.push_frames import (
    ANSWERS,
    AUTHENTICATE,
    CONNECTED,
    CONTROL,
    DISCONNECT,
    FIND_BROKER,
    GO_OFFLINE,
    KNOWN_CLIENT,
    MESSAGE,
    MOBILE,
    NEW_CLIENT,
    NEW_INTERVAL,
    PING,
    PUBLISH,
    PUBLISHED,
    RENEW,
    RENEWED,
    SESSION_EXISTS,
    SUBSCRIBED,
    UNKNOWN_CLIENT,
    WRONG_CODE,
    WRONG_KEY,
    Refused,
    check,
    compact,
    connect_packet,
    decrypt,
    encrypt,
    master_key,
    packet,
    read_delivery,
    session_digest,
    shared_key,
    sign,
    split_publish,
    subscribe_packet,
)
from aiohikvision.errors import HikvisionError
from aiohikvision.isapi.wire.faults import BadCredentials, Unreachable
from aiohikvision.isapi.wire.scrub import LOG_SCRUBBER, scrubbed_logger
from aiohikvision.parsers._json import integer, text
from aiohikvision.parsers.cloud import block, parse_message

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator, Callable, Mapping

    from aiohikvision.cloud.app.route import HikConnectApp
    from aiohikvision.models.cloud import CloudMessage

_LOGGER = scrubbed_logger(__name__)

CONNECT_WITHIN: Final = 10.0
ANSWER_WITHIN: Final = 10.0
INTERVAL: Final = 30
"""Seconds between two signs of life; the server may ask for others."""
LONGEST_INTERVAL: Final = 0xFFFF
"""The most MQTT can say."""
KEY_LASTS: Final = 3 * 24 * 3600
"""Seconds the key that brings the one of each session is used for."""
RETRY_STEP: Final = 2.0
"""Seconds added to the wait before each new try."""
LONGEST_WAIT: Final = 120.0
REGISTER_AGAIN_AFTER: Final = 600.0
"""The least seconds between two renewals of the session for a registration the cloud did not take."""
MAX_PACKET: Final = 1 << 20
_FAILED: Final = (HikvisionError, Refused, OSError, EOFError, ValueError)
"""What another connection may mend: anything but refused credentials, which stop the messages."""
WARN_AT: Final = 3
"""The failures in a row after which the log says so above its debug level, once."""


class _Keys(NamedTuple):
    """What the handshake gives."""

    client_id: bytes
    master: bytes
    session: bytes


async def read_packet(reader: asyncio.StreamReader) -> tuple[int, bytes]:
    """Receive a packet: its first byte and its body."""
    first = (await reader.readexactly(1))[0]
    length = 0
    for shift in (0, 7, 14, 21):
        digit = (await reader.readexactly(1))[0]
        length |= (digit & 0x7F) << shift
        if not digit & 0x80:
            break
    else:
        length = MAX_PACKET + 1  # MQTT has no longer one
    if length > MAX_PACKET:
        msg = f"a packet of {length} bytes"
        raise ValueError(msg)
    return first, await reader.readexactly(length)


async def register(route: HikConnectApp) -> bool:
    """Have the cloud send the account its messages; return whether it takes that."""
    asked = {"pushRegisterJson": PUSH_REGISTRATION["pushRegisterJson"]}
    return code_of(await route.ask("PUT", "/v3/push/token", data=asked)) == ACCEPTED


async def read_server(route: HikConnectApp) -> tuple[str, int]:
    """Ask which server the messages start at."""
    info = block(await route.do("GET", "/v3/configurations/system/info"), "systemConfigInfo")
    host, port = text(info.get("pushDasDomain")), integer(info.get("pushDasPort"))
    if host is None or port is None:
        msg = "the cloud did not say where its messages are"
        raise Unreachable(msg)
    return host, port


class _Handshake:
    """The talk with the first server, which knows the account and gives the keys."""

    def __init__(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter, client: bytes) -> None:
        self._reader = reader
        self._writer = writer
        self._client = client

    async def _ask(self, request: int, body: bytes) -> bytes:
        """Send a request; return its answer, or raise its refusal."""
        self._writer.write(packet(request << 4, body))
        async with asyncio.timeout(ANSWER_WITHIN):
            first, answer = await read_packet(self._reader)
        if first >> 4 != ANSWERS[request] or len(answer) < 4:  # noqa: PLR2004  # a version, and its result
            msg = "the server of the messages answered something else"
            raise ValueError(msg)
        if answer[3]:
            raise Refused(answer[3])
        return answer[4:]

    async def authenticate(self, shared: bytes, client_id: bytes | None) -> _Keys:
        """Prove the account, and get the keys; without an id, the server makes a client."""
        client = self._client
        ours, ours_too = os.urandom(1), os.urandom(1)
        answer = await self._ask(
            AUTHENTICATE, bytes((1, 3, 0, 2, len(client))) + client + ours + sign(client + ours, shared)
        )
        theirs = answer[:1]
        check(answer[1:], client + ours + theirs, shared)
        proof = sign(client + theirs + ours_too, shared)
        known = b"" if client_id is None else bytes((len(client_id),)) + client_id
        request = NEW_CLIENT if client_id is None else KNOWN_CLIENT
        answer = await self._ask(request, bytes((1, 1, 0)) + ours_too + known + proof)
        theirs_too = answer[:1]
        master = master_key(ours + theirs + ours_too + theirs_too, shared)
        at = 1
        given: list[bytes] = []
        for _ in range(2 if client_id is None else 1):
            size = answer[at] if at < len(answer) else 0
            given.append(decrypt(master, answer[at + 1 : at + 1 + size]))
            at += 1 + size
        check(answer[at:], client + ours_too + theirs_too, shared)
        return _Keys(client_id or given[0], master, given[-1])

    async def renew(self, client_id: bytes, master: bytes) -> bytes:
        """Get the key of a new session with the one that brings it."""
        ours = os.urandom(1)
        asked = bytes((1, 1, 0, len(self._client))) + self._client + bytes((len(client_id),)) + client_id
        plain = decrypt(master, await self._ask(RENEW, asked + encrypt(master, ours)))
        if plain[:1] != ours:
            msg = "the server of the messages answered another client"
            raise ValueError(msg)
        self._writer.write(packet(RENEWED << 4, bytes((1, 1, 0)) + encrypt(master, plain[1:2])))
        return plain[2:]

    async def find_broker(self, key: bytes) -> tuple[str, int]:
        """Ask which server sends the messages."""
        asked = {"DevSerial": self._client.decode(), "Type": "DAS", "Mode": 4}
        answer = await self._ask(FIND_BROKER, bytes((1, 1, 0)) + encrypt(key, compact(asked)))
        broker = block(json.loads(decrypt(key, answer)), "DasInfo")
        host, port = text(broker.get("Address")), integer(broker.get("Port"))
        if host is None or port is None:
            msg = "the server of the messages did not say where they are"
            raise ValueError(msg)
        return host, port


class Push:
    """The connection the messages come on, opened again whenever it is lost."""

    def __init__(
        self,
        route: HikConnectApp,
        state: Mapping[str, str] | None,
        on_state: Callable[[dict[str, str]], None] | None,
        *,
        connected: asyncio.Event | None = None,
    ) -> None:
        """Go on from a state kept before, if there is one; ``connected`` is set while messages may come."""
        self._route = route
        self._state = dict(state or {})
        self._on_state = on_state
        self._connected = connected or asyncio.Event()
        self._interval = INTERVAL
        self._upper = True
        self._first_time = True
        self._resume = False
        self._registered_at = float("-inf")

    async def messages(self) -> AsyncGenerator[CloudMessage]:
        """Give each message as it comes."""
        async with aclosing(self.documents()) as documents:
            async for document in documents:
                yield parse_message(document)

    async def documents(self) -> AsyncGenerator[dict[str, Any]]:
        """Give each message as the cloud wrote it."""
        failures = 0
        while True:
            try:
                async with aclosing(self._connection()) as connection:
                    async for document in connection:
                        failures = 0
                        if document is not None:
                            yield document
            except BadCredentials:
                raise
            except _FAILED as err:
                failures += 1
                self._learn_from(err)
                level = logging.WARNING if failures == WARN_AT else logging.DEBUG
                _LOGGER.log(level, "The messages of the cloud stopped (%s in a row): %r", failures, err)
            await asyncio.sleep(min(RETRY_STEP * failures, LONGEST_WAIT))

    def _learn_from(self, err: Exception) -> None:
        """Forget what the server does not take any more."""
        if not isinstance(err, Refused):
            return
        if err.code == UNKNOWN_CLIENT:
            self._keep(client_id="", master_key="")
        elif err.code == WRONG_KEY:
            self._keep(master_key="")
        elif err.code == WRONG_CODE:
            self._upper = not self._upper

    def _keep(self, **changes: str) -> None:
        """Change the state, and hand it to whoever keeps it."""
        self._state |= changes
        if self._on_state is not None:
            self._on_state(dict(self._state))

    # ------------------------------------------------------------ connection

    async def _connection(self) -> AsyncGenerator[dict[str, Any] | None]:
        """Connect once, and give the messages until the connection is lost; None once it works."""
        server, port = await self._register()
        session = await self._route.session()
        client = f"MOBILE:{APP_ID}:{session.user_id}:{self._route.terminal}".encode()
        reader, writer = await _connect(server, port)
        try:
            handshake = _Handshake(reader, writer, client)
            key = await self._session_key(handshake, client, session_digest(session.value))
            broker = await handshake.find_broker(key)
        finally:
            writer.close()
        reader, writer = await _connect(*broker)
        try:
            await self._subscribe(reader, writer, client, key, server)
            self._connected.set()
            yield None
            async for first, body in self._packets(reader, writer):
                if first & 0xF0 == PUBLISH and (document := self._take(writer, first, body, key)) is not None:
                    yield document
        finally:
            self._connected.clear()
            with suppress(OSError):
                writer.write(packet(DISCONNECT, b""))
            writer.close()

    async def _register(self) -> tuple[str, int]:
        """Have the cloud send the account its messages; return the first server.

        A login registers it, and so does a renewal of the session: one is made when the cloud does not
        take the registration again, but not more than every ten minutes.
        """
        session = await self._route.session()
        taken = session.gets_messages and await register(self._route)
        if not taken and time.monotonic() - self._registered_at >= REGISTER_AGAIN_AFTER:
            self._registered_at = time.monotonic()
            await self._route.renew_session()
        return await read_server(self._route)

    async def _session_key(self, handshake: _Handshake, client: bytes, digest: bytes) -> bytes:
        """Get the key of a session: by the one kept before when it still holds, else by the account."""
        state = self._state
        client_id = b""
        if state.get("client") == client.decode():
            with suppress(ValueError):  # a state that was spoilt: the server makes another client
                client_id = bytes.fromhex(state.get("client_id", ""))
        master = state.get("master_key", "").encode()
        age = time.time() - (integer(state.get("made_at")) or 0)
        LOG_SCRUBBER.remember(master.decode())
        if client_id and master and state.get("session") == digest.decode() and 0 <= age < KEY_LASTS:
            return await handshake.renew(client_id, master)
        keys = await handshake.authenticate(shared_key(digest, client, upper=self._upper), client_id or None)
        LOG_SCRUBBER.remember(keys.master.decode())
        self._keep(
            client=client.decode(),
            session=digest.decode(),
            client_id=keys.client_id.hex(),
            master_key=keys.master.decode(),
            made_at=str(int(time.time())),
        )
        return keys.session

    async def _subscribe(
        self,
        reader: asyncio.StreamReader,
        writer: asyncio.StreamWriter,
        client: bytes,
        key: bytes,
        server: str,
    ) -> None:
        """Open the MQTT connection, and ask for the messages."""
        writer.write(
            connect_packet(
                client,
                bytes.fromhex(self._state["client_id"]),
                key,
                interval=self._interval,
                server=server,
                first_time=self._first_time,
                resume=self._resume,
            )
        )
        async with asyncio.timeout(ANSWER_WITHIN):
            first, body = await read_packet(reader)
        self._resume = body[1:] == bytes((SESSION_EXISTS,))
        if first != CONNECTED or body[1:] != b"\0":
            msg = f"the server of the messages refused the connection ({first:#x} {body.hex()})"
            raise ValueError(msg)
        writer.write(subscribe_packet(client))
        async with asyncio.timeout(ANSWER_WITHIN):
            first, body = await read_packet(reader)
        if first != SUBSCRIBED or body[2:] not in (b"\0", b"\x01"):
            msg = f"the server of the messages refused them ({first:#x} {body.hex()})"
            raise ValueError(msg)
        self._first_time = False
        _LOGGER.debug("The messages of the cloud come now")

    async def _packets(
        self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> AsyncGenerator[tuple[int, bytes]]:
        """Give each packet, with a sign of life every interval; two silent ones lose the connection."""
        reading = asyncio.ensure_future(read_packet(reader))
        heard = told = time.monotonic()
        try:
            while True:
                await asyncio.wait({reading}, timeout=max(told + self._interval - time.monotonic(), 0))
                now = time.monotonic()
                if reading.done():
                    yield reading.result()
                    heard = now
                    reading = asyncio.ensure_future(read_packet(reader))
                elif now - heard > 2 * self._interval:
                    msg = "the server of the messages fell silent"
                    raise Unreachable(msg)
                if now - told >= self._interval:
                    writer.write(packet(PING, b""))
                    told = now
        finally:
            reading.cancel()

    def _take(
        self, writer: asyncio.StreamWriter, first: int, body: bytes, key: bytes
    ) -> dict[str, Any] | None:
        """Confirm a message and read it; None for one to this client itself, or that cannot be read."""
        topic, number, sealed = split_publish(first, body)
        if number:
            writer.write(packet(PUBLISHED, number))
        try:
            delivery = read_delivery(topic, sealed, key)
            about = delivery.about
            if about == (CONTROL, GO_OFFLINE):
                msg = "the server of the messages closed the connection"
                raise Unreachable(msg)
            if about == (MOBILE, MESSAGE):
                return delivery.document()
            if about == (CONTROL, NEW_INTERVAL):
                interval = integer(block(delivery.document(), "KeepAlive").get("Interval"))
                if interval is not None and 0 < interval <= LONGEST_INTERVAL:
                    self._interval = interval
        except ValueError as err:
            _LOGGER.debug("A message of the cloud could not be read: %s", err)
        return None


async def _connect(host: str, port: int) -> tuple[asyncio.StreamReader, asyncio.StreamWriter]:
    async with asyncio.timeout(CONNECT_WITHIN):
        return await asyncio.open_connection(host, port)


def follow(
    route: HikConnectApp,
    state: Mapping[str, str] | None,
    on_state: Callable[[dict[str, str]], None] | None,
) -> AsyncGenerator[CloudMessage]:
    """Give the messages of an account, from now on."""
    return Push(route, state, on_state).messages()
