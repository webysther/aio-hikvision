"""The exchanges of port 8000: the login, a command, the logout, each on a connection of its own.

A :class:`Channel` is a command whose connection stays open after its answer: alarms, a call, a voice.
"""

from __future__ import annotations

import asyncio
import socket
import time
from contextlib import asynccontextmanager, contextmanager
from typing import TYPE_CHECKING, Self

from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from aiohikvision._aes import BLOCK
from aiohikvision.isapi.wire.faults import NameNotResolved, NotIsapi, Unreachable
from aiohikvision.sdk.frames import (
    ANSWER_HEADER,
    CHALLENGE_ENCRYPTED,
    CHALLENGE_SIZE,
    LENGTH_SIZE,
    MAX_FRAME,
    PUBLIC_KEY_BITS,
    SALT_SIZE,
    Answer,
    Challenge,
    Login,
    Refusal,
    Status,
    answer_challenge,
    ask_for_challenge,
    build_command,
    read_answer,
    read_identity,
    read_refusal,
    read_user_id,
)

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Iterator

    from aiohikvision.isapi.wire.link import Endpoint

_PUBLIC_EXPONENT = 65537
NOT_THE_PORT = "this port does not speak the protocol of Hikvision's SDK (port 8000)"


class LoginRefused(Exception):  # noqa: N818  # what happened, as the faults of the library are named
    """The device refused the login; :class:`~aiohikvision.sdk.link.SdkLink` says what it means."""

    def __init__(self, refusal: Refusal) -> None:
        """Keep what the device said."""
        super().__init__(f"login status {refusal.status:#x}")
        self.refusal = refusal


@contextmanager
def _faults(endpoint: Endpoint) -> Iterator[None]:
    """Make what goes wrong with a connection a fault of the library."""
    try:
        yield
    except socket.gaierror as err:
        raise NameNotResolved(endpoint.host) from err
    except (TimeoutError, OSError, EOFError) as err:
        msg = f"{type(err).__name__}: {err}"
        raise Unreachable(msg) from err


@asynccontextmanager
async def _connection(
    endpoint: Endpoint, *, connect: float | None, total: float | None
) -> AsyncIterator[tuple[asyncio.StreamReader, asyncio.StreamWriter]]:
    """Open a connection to the port for one exchange; what goes wrong with it is a fault of the library.

    ``connect`` and ``total`` bound the opening and the whole exchange, in seconds.
    """
    with _faults(endpoint):
        async with asyncio.timeout(total):
            async with asyncio.timeout(connect):
                reader, writer = await asyncio.open_connection(endpoint.host, endpoint.port)
            try:
                yield reader, writer
            finally:
                writer.close()


async def _receive(reader: asyncio.StreamReader) -> Answer:
    """Read one frame of the device."""
    head = await reader.readexactly(LENGTH_SIZE)
    length = int.from_bytes(head, "big")
    if not ANSWER_HEADER <= length <= MAX_FRAME:
        raise NotIsapi(NOT_THE_PORT)
    return read_answer(head + await reader.readexactly(length - LENGTH_SIZE))


def _new_key() -> tuple[rsa.RSAPrivateKey, bytes]:
    """Make the key of a login, and its public half as the device takes it."""
    key = rsa.generate_private_key(_PUBLIC_EXPONENT, PUBLIC_KEY_BITS)
    return key, key.public_key().public_bytes(Encoding.DER, PublicFormat.PKCS1)


def _decrypt_challenge(key: rsa.RSAPrivateKey, answer: Answer) -> Challenge:
    """Read the device's challenge; anything else than one is another protocol: nothing more is sent."""
    sealed, rest = answer.body[:CHALLENGE_ENCRYPTED], answer.body[CHALLENGE_ENCRYPTED:]
    if len(rest) < SALT_SIZE:
        raise NotIsapi(NOT_THE_PORT)
    try:
        random = key.decrypt(sealed, padding.PKCS1v15())
    except ValueError as err:
        raise NotIsapi(NOT_THE_PORT) from err
    # OpenSSL answers random bytes, not an error, to what the key did not encrypt
    if len(random) != CHALLENGE_SIZE or not random.isalnum():
        raise NotIsapi(NOT_THE_PORT)
    return Challenge(random, rest[:SALT_SIZE], answer.session)


async def log_in(
    endpoint: Endpoint, username: str, password: str, *, connect: float | None, total: float | None
) -> Login:
    """Log in to a device; raise :class:`LoginRefused` with what it said when it refuses.

    The password never travels: the device gets a proof of it, made with its own challenge.
    """
    user = username.encode()
    key, public_key = await asyncio.to_thread(_new_key)
    async with _connection(endpoint, connect=connect, total=total) as (reader, writer):
        writer.write(ask_for_challenge(user, public_key))
        answer = await _receive(reader)
        if answer.status != Status.CHALLENGE:
            raise LoginRefused(read_refusal(answer))
        started = time.monotonic()
        challenge = _decrypt_challenge(key, answer)
        writer.write(answer_challenge(user, password.encode(), challenge))
        answer = await _receive(reader)
    if answer.status != Status.OK:
        raise LoginRefused(read_refusal(answer))
    user_id = read_user_id(answer)
    if user_id is None:
        raise NotIsapi(NOT_THE_PORT)
    return Login(user_id, challenge, answer.session, started, identity=read_identity(answer))


def _decrypted(login: Login, body: bytes) -> bytes:
    """Decrypt the whole blocks of an answer, as the device encrypts them; the rest is plain."""
    whole = len(body) - len(body) % BLOCK
    # ECB is the device's choice
    cipher = Cipher(algorithms.AES(login.challenge.random[:BLOCK]), modes.ECB())  # noqa: S305
    decryptor = cipher.decryptor()
    return decryptor.update(body[:whole]) + decryptor.finalize() + body[whole:]


async def send_command(
    endpoint: Endpoint,
    login: Login,
    command: int,
    body: bytes = b"",
    *,
    connect: float | None,
    total: float | None,
) -> tuple[int, bytes]:
    """Send a command of the session; return the status of the answer and its body, decrypted."""
    async with _connection(endpoint, connect=connect, total=total) as (reader, writer):
        writer.write(build_command(login, command, body, time.monotonic()))
        answer = await _receive(reader)
    return answer.status, _decrypted(login, answer.body) if answer.encrypted else answer.body


class Channel:
    """The connection of a command that stays open: the device and the library both write on it.

    Close it (:meth:`close`), or use it in ``async with``: the device then ends what it was for.
    """

    def __init__(
        self, endpoint: Endpoint, reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        """Take an open connection; :func:`open_channel` makes one."""
        self._endpoint = endpoint
        self._reader = reader
        self._writer = writer
        self._head = b""

    async def receive(self, within: float | None = None) -> bytes:
        """Wait for the next frame of the device, its length included.

        ``within``: seconds to wait, after which :class:`TimeoutError` says that nothing came and the
        channel is still good. One the device closed raises
        :class:`~aiohikvision.isapi.wire.faults.Unreachable`.
        """
        async with asyncio.timeout(within):
            with _faults(self._endpoint):
                # Kept between calls: a wait that ends between the length and the rest loses nothing.
                # Zeros are no frame: a DS-KD8003 (V3.7.3) sends blocks of them between its alarms
                while not any(self._head):
                    self._head = await self._reader.readexactly(LENGTH_SIZE)
                length = int.from_bytes(self._head, "big")
                if not LENGTH_SIZE <= length <= MAX_FRAME:
                    raise NotIsapi(NOT_THE_PORT)
                rest = await self._reader.readexactly(length - LENGTH_SIZE)
        frame, self._head = self._head + rest, b""
        return frame

    async def send(self, frame: bytes) -> None:
        """Write a frame, as it is, and wait while the device is slow to take it."""
        with _faults(self._endpoint):
            self._writer.write(frame)
            await self._writer.drain()

    def write(self, frame: bytes, backlog: int) -> bool:
        """Write without waiting; False when dropped: the device is gone, or late by ``backlog`` bytes."""
        if self._writer.is_closing() or self._writer.transport.get_write_buffer_size() > backlog:
            return False
        self._writer.write(frame)
        return True

    def close(self) -> None:
        """Close the connection."""
        self._writer.close()

    async def __aenter__(self) -> Self:
        """Use the channel in ``async with``."""
        return self

    async def __aexit__(self, *_exc: object) -> None:
        """Close the connection."""
        self.close()


async def open_channel(
    endpoint: Endpoint,
    login: Login,
    command: int,
    body: bytes = b"",
    *,
    connect: float | None,
    total: float | None,
) -> tuple[int, bytes, Channel]:
    """Send a command and keep its connection; return its answer's status and body, and the channel.

    ``total`` bounds the opening and the first answer, not what comes after. The channel is the
    caller's to close, whatever the status.
    """
    with _faults(endpoint):
        async with asyncio.timeout(total):
            async with asyncio.timeout(connect):
                reader, writer = await asyncio.open_connection(endpoint.host, endpoint.port)
            try:
                writer.write(build_command(login, command, body, time.monotonic()))
                answer = await _receive(reader)
            except BaseException:
                writer.close()
                raise
    body = _decrypted(login, answer.body) if answer.encrypted else answer.body
    return answer.status, body, Channel(endpoint, reader, writer)
