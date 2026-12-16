"""A device's port 8000, the one of Hikvision's SDK, serving the answers of a fake ISAPI device.

It speaks the device's side: it makes the challenge, checks both proofs and the checksum of every
command, and answers each on a connection of its own. What it answers to a request comes from a
:class:`~tests.fakes.isapi.FakeIsapiDevice`, so that the same documents are read over HTTP and here.
"""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import struct
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from http import HTTPStatus
from typing import TYPE_CHECKING, Self

from aiohttp import web
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.serialization import load_der_public_key

from aiohikvision.sdk.frames import Challenge, Command, Login, Status, build_command
from aiohikvision.sdk.voice_frames import VoiceCodec, VoiceCommand
from tests.fakes.isapi import FakeIsapiDevice

if TYPE_CHECKING:
    from types import TracebackType

RANDOM = b"00112233445566778899aabbccddeeff"
SALT = b"0123456789abcdef" * 4
FIRST_NUMBER = 0x00123456
SECOND_NUMBER = 0x00ABCDEF
USER_ID = 0x00345678
NOT_SUPPORTED = (
    "<ResponseStatus><statusCode>4</statusCode><subStatusCode>notSupport</subStatusCode></ResponseStatus>"
)
DONE = "<ResponseStatus><statusCode>1</statusCode><subStatusCode>ok</subStatusCode></ResponseStatus>"
REFUSED = 0x0D
"""The status a DS-KD8003 (V3.7.3) answers to what it does not support."""

NO_CHANNEL = 0x07
"""The status it answers to the picture of a channel it does not have."""


def proof(text: bytes) -> bytes:
    """Compute what the device expects as the proof of a text."""
    return hmac.digest(RANDOM, text, "md5")


CLOCKS_APART = 30
"""How many seconds later than the device the client may have started to count."""


@dataclass
class FakeSdkDevice:
    """A device's port 8000; use it in ``async with``."""

    isapi: FakeIsapiDevice
    """What it answers, and the account it takes."""
    adds_second_number: bool = False
    """It wants the second number in the checksums, as a recorder does."""
    encrypts: bool = False
    """It encrypts its answers."""
    refusal: tuple[int, bytes] | None = None
    """The status and body every login is refused with."""
    first_answer: bytes | None = None
    """What it sends instead of the challenge."""
    last_answer: bytes | None = None
    """The body of an accepted login, instead of the user id."""
    challenge: bytes = RANDOM
    """The challenge, before it is encrypted."""
    answers: dict[str, tuple[int, bytes]] = field(default_factory=dict)
    """The status and document of some paths, instead of those of the ISAPI device."""
    picture: bytes | None = b"\xff\xd8picture\xff\xd9"
    """The picture of channel 1; None refuses the command."""
    handlers: dict[int, Callable[[bytes], tuple[int, bytes]]] = field(
        default_factory=lambda: {VoiceCommand.CODEC: lambda _: (Status.OK, bytes((VoiceCodec.ULAW,)))}
    )
    """What answers some commands: from their body, the status and the body of the answer."""
    channels: dict[int, Callable[[bytes, asyncio.StreamReader, asyncio.StreamWriter], Awaitable[None]]] = (
        field(default_factory=dict)
    )
    """What serves the connection of some commands, from their body: the first answer is its own to send
    (:meth:`frame`), and the connection ends when it returns."""
    silent: bool = False
    """It takes the commands and answers none."""
    logins: int = 0
    """The logins it accepted."""
    commands: list[int] = field(default_factory=list)
    """Every command it got, in order."""
    open: bool = False
    """A session is open."""
    port: int = 0
    """The port it listens on, once entered."""

    async def __aenter__(self) -> Self:
        """Listen on loopback."""
        self._server = await asyncio.start_server(self._serve, "127.0.0.1", 0)
        self.port = self._server.sockets[0].getsockname()[1]
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Stop listening."""
        self._server.close()

    def end_session(self) -> None:
        """Forget the session, as a device that restarted."""
        self.open = False

    async def _serve(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        """Answer one connection: a login's two frames, or one command."""
        try:
            while True:
                head = await reader.readexactly(4)
                frame = head + await reader.readexactly(int.from_bytes(head, "big") - 4)
                serve = self.channels.get(int.from_bytes(frame[12:16], "big"))
                if serve is not None and (refusal := self._refused(frame)) is None:
                    await serve(frame[32:], reader, writer)
                    return
                answer = refusal if serve is not None else self._answer(frame)
                if answer is None:
                    await reader.read()  # silent: until the client gives up
                    return
                writer.write(answer)
        except asyncio.IncompleteReadError:
            pass  # the client closed the connection
        finally:
            writer.close()

    def _answer(self, frame: bytes) -> bytes | None:
        """Tell a login from a command."""
        if frame[4:8] == b"\x63\0\0\0":
            return self._command(frame)
        content = frame[36:]
        if len(content) == 32 + 16 + 140:
            return self._challenge(content[48:])
        return self._check(content)

    def _challenge(self, public_key: bytes) -> bytes:
        """Answer the first frame of a login."""
        if self.refusal is not None:
            return self.frame(*self.refusal)
        if self.first_answer is not None:
            return self.first_answer
        key = load_der_public_key(public_key)
        assert isinstance(key, rsa.RSAPublicKey)
        sealed = key.encrypt(self.challenge, padding.PKCS1v15())
        self._since = time.monotonic()
        return self.frame(Status.CHALLENGE, sealed + SALT, FIRST_NUMBER)

    def _check(self, content: bytes) -> bytes:
        """Answer the second frame of a login: both proofs must be the account's."""
        user, password = self.isapi.username.encode(), self.isapi.password.encode()
        hashed = hashlib.sha256(user + SALT + password).hexdigest().encode()
        if content != proof(user) + bytes(16) + proof(hashed):
            self.isapi.failed_logins += 1
            left = self.isapi.lock_after - self.isapi.failed_logins
            details = struct.pack(">BBI", 4, left, 0) if self.isapi.report_retries else b""
            return self.frame(Status.WRONG_ACCOUNT, bytes(0x56) + details)
        self.logins += 1
        self.open = True
        body = struct.pack(">I", USER_ID) if self.last_answer is None else self.last_answer
        return self.frame(Status.OK, body, SECOND_NUMBER)

    def _command(self, frame: bytes) -> bytes | None:
        """Answer a command of the session."""
        if self.silent:
            self.commands.append(int.from_bytes(frame[12:16], "big"))
            return None
        if (refusal := self._refused(frame)) is not None:
            return refusal
        command = int.from_bytes(frame[12:16], "big")
        if command in self.handlers:
            return self.frame(*self.handlers[command](frame[32:]))
        if command == Command.LOG_OUT:
            self.open = False
            return self.frame(Status.OK)
        if command == Command.PICTURE:
            return self._capture(frame[32:])
        carries_isapi = command in (Command.GET, Command.PUT, Command.POST, Command.DELETE)
        return self._isapi(frame[32:]) if carries_isapi else self.frame(REFUSED)

    def _refused(self, frame: bytes) -> bytes | None:
        """Note a command; answer one without a session or a right checksum."""
        command = int.from_bytes(frame[12:16], "big")
        self.commands.append(command)
        if not self.open:
            return self.frame(Status.NO_SESSION)
        login = Login(
            USER_ID,
            Challenge(RANDOM, SALT, FIRST_NUMBER),
            SECOND_NUMBER,
            self._since,
            adds_second_number=self.adds_second_number,
        )
        # The client counts the seconds from a moment later than the device does: how much later
        # depends on how busy the machine that runs both is
        now = time.monotonic()
        if frame not in [
            build_command(login, command, frame[32:], now - late) for late in range(CLOCKS_APART)
        ]:
            return self.frame(Status.BAD_CHECKSUM)
        return None

    def _capture(self, body: bytes) -> bytes:
        """Answer the picture command: the device has channel 1 only."""
        if int.from_bytes(body[:4], "big") != 1 or self.picture is None:
            return self.frame(NO_CHANNEL)
        return self.frame(Status.OK, self.picture)

    def _isapi(self, body: bytes) -> bytes:
        """Answer the request a command carries."""
        size = int.from_bytes(body[12:16], "big")
        method, path = body[20 : 20 + size].decode().split()
        rest = body[20 + size :]
        self.isapi.requests.append((method, path))
        written = rest[12:].decode()
        if method != "GET":
            assert not rest or int.from_bytes(rest[4:8], "big") == len(rest) - 12
            self.isapi.writes.append((method, path, written))
        status, document = self.answers.get(path) or self._document(method, path, written)
        content = struct.pack(">II", 8 + len(document), 0) + b"\x01\0\0\0" + document
        if not self.encrypts:
            return self.frame(status, content)
        whole = len(content) - len(content) % 16
        cipher = Cipher(algorithms.AES(RANDOM[:16]), modes.ECB()).encryptor()  # noqa: S305  # as devices do
        sealed = cipher.update(content[:whole]) + cipher.finalize() + content[whole:]
        return self.frame(status, sealed, flags=0x01000000)

    def _document(self, method: str, path: str, written: str) -> tuple[int, bytes]:
        """Find the answer of the ISAPI device, and the status the port gives it."""
        if (responder := self.isapi.responders.get(path.partition("?")[0])) is not None:
            response = responder(method, written)
            assert isinstance(response, web.Response)
            return (Status.OK if response.status == HTTPStatus.OK else REFUSED), (
                response.text or ""
            ).encode()
        if method != "GET":
            return Status.OK, DONE.encode()
        http, text = self.isapi.overrides.get(path) or self.isapi._index.get(path, (403, NOT_SUPPORTED))
        return (Status.OK if http == 200 else REFUSED), text.encode()

    @staticmethod
    def frame(status: int, body: bytes = b"", session: int = 0, flags: int = 0) -> bytes:
        """Build an answer."""
        return struct.pack(">IIII", 16 + len(body), session, status, flags) + body
