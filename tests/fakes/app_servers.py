"""The servers of the app's cloud that are no HTTP: the live video, the two-way audio and the messages.

The bytes are made here from the description of each protocol, apart from the library's own where the
library only reads them (the packages of the device, the streams), so that a mistake shows.
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import json
import struct
import zlib
from collections.abc import Callable  # dataclasses read it
from contextlib import suppress
from dataclasses import dataclass, field
from functools import cache
from typing import TYPE_CHECKING, Any, Self

from cryptography.hazmat.primitives import padding, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

if TYPE_CHECKING:
    from types import TracebackType

START = b"\x00\x00\x00\x01"


class TcpServer:
    """A server on loopback that answers each connection with :meth:`serve`; use it in ``async with``."""

    async def __aenter__(self) -> Self:
        """Listen."""
        self._writers: list[asyncio.StreamWriter] = []
        self._server = await asyncio.start_server(self._connected, "127.0.0.1", 0)
        self.port: int = self._server.sockets[0].getsockname()[1]
        return self

    async def _connected(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        self._writers.append(writer)
        with suppress(asyncio.IncompleteReadError, ConnectionError):
            await self.serve(reader, writer)

    async def serve(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        """Answer a connection."""
        raise NotImplementedError

    def cut(self) -> None:
        """Cut every connection."""
        for writer in self._writers:
            writer.close()

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Stop listening."""
        self.cut()
        self._server.close()


# ----------------------------------------------------------------- live video


def varint(number: int) -> bytes:
    """Write a number in groups of 7 bits."""
    written = b""
    while number > 127:
        written += bytes((number & 127 | 128,))
        number >>= 7
    return written + bytes((number,))


def text(number: int, value: bytes) -> bytes:
    """Write a text of a message."""
    return bytes((number << 3 | 2,)) + varint(len(value)) + value


def result(value: int) -> bytes:
    """Write the result of an answer."""
    return b"\x08" + varint(value)


def read_message(data: bytes) -> dict[int, bytes | int]:
    """Read a message (texts and numbers, each field once)."""
    found: dict[int, bytes | int] = {}
    at = 0

    def number() -> int:
        nonlocal at
        value = shift = 0
        while True:
            at += 1
            value |= (data[at - 1] & 127) << shift
            shift += 7
            if data[at - 1] < 128:
                return value

    while at < len(data):
        key = number()
        value = number()
        if key & 7 == 2:
            found[key >> 3] = data[at : at + value]
            at += value
        else:
            found[key >> 3] = value
    return found


def media_head(container: int = 4, codec: int = 0x100) -> bytes:
    """Make the head of a stream: RTP (4) or a program stream (2), H.264 or H.265 (5)."""
    return base64.b64encode(b"IMKH\x01\x01\x00\x00" + struct.pack("<HH", container, codec) + bytes(28))


def rtp(
    payload: bytes, timestamp: int, *, kind: int = 96, source: int = 1, extension: bytes = b"", csrc: int = 0
) -> bytes:
    """Make an RTP packet."""
    first = 0x80 | csrc | (0x10 if extension else 0)
    return struct.pack(">BBHII", first, kind, 0, timestamp, source) + bytes(4 * csrc) + extension + payload


def descriptor(kind: int = 1, *, algorithm: int = 1, size: int = 1, lengths: bool = False) -> bytes:
    """Say how a device encrypts its video."""
    return b"\x80\x06\x00\x01" + bytes(((3 if lengths else 0) << 4 | algorithm, kind << 4 | size, 0, 0))


def encryption_extension(**how: Any) -> bytes:  # noqa: ANN401
    """Make the RTP header extension with that description."""
    return b"\x40\x00\x00\x02" + descriptor(**how)


def program_stream(
    pictures: list[bytes], *, description: bytes = b"", codec: int = 0x1B, start: int = 5000
) -> bytes:
    """Make a program stream, one pack for each picture, 3600 ticks apart."""
    pack = b"\x00\x00\x01\xba" + bytes(9) + b"\xf8"
    pack = pack[:13] + b"\xf9" + b"\xff"  # one byte of stuffing
    program = b"\xe0\xff" + struct.pack(">H", len(description)) + description
    program += struct.pack(">H", 8) + b"\x90\xc0\x00\x00" + bytes((codec, 0xE0, 0, 0)) + bytes(4)
    written = b""
    for number, picture in enumerate(pictures):
        written += pack + b"\x00\x00\x01\xbc" + struct.pack(">H", len(program)) + program
        for at in range(0, len(picture), 1000):
            time = start + 3600 * number
            when = bytes(
                (
                    0x21 | time >> 29 & 0x0E,
                    time >> 22 & 0xFF,
                    0x01 | time >> 14 & 0xFE,
                    time >> 7 & 0xFF,
                    0x01 | time << 1 & 0xFE,
                )
            )
            body = (b"\x80\x00\x00" if at else b"\x80\x80\x05" + when) + picture[at : at + 1000]
            written += b"\x00\x00\x01\xe0" + struct.pack(">H", len(body)) + body
        written += b"\x00\x00\x01\xc0\x00\x04\x80\x00\x00\x55"  # sound
    return written + pack


@cache
def device_key() -> ec.EllipticCurvePrivateKey:
    """Return the key of the device."""
    return ec.generate_private_key(ec.SECP256R1())


def public_key(key: ec.EllipticCurvePrivateKey | None = None) -> bytes:
    """Return a public key in DER, the device's unless given another."""
    return (
        (key or device_key())
        .public_key()
        .public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
    )


def _chacha(key: bytes, number: int, data: bytes) -> bytes:
    nonce = bytes(4) + struct.pack("<I", number) + bytes(8)
    return Cipher(algorithms.ChaCha20(key, nonce), None).encryptor().update(data)


def _mac(key: bytes, head: bytes, sealed: bytes) -> bytes:
    signed = f"{zlib.crc32(head)}{zlib.crc32(sealed)}".encode().ljust(8, b"\0")[:8]
    return hmac.digest(key, signed, hashlib.sha256)


def first_package(peer: bytes, session: bytes, data: bytes, *, extra: bytes = b"") -> bytes:
    """Make a package of the device that brings the key of a session."""
    public = serialization.load_der_public_key(peer)
    assert isinstance(public, ec.EllipticCurvePublicKey)
    secret = device_key().exchange(ec.ECDH(), public)
    wrapped = Cipher(algorithms.AES(secret), modes.ECB()).encryptor().update(session)  # noqa: S305
    head = b"\x24\x01" + bytes((len(extra),)) + extra + struct.pack(">HBBI", len(data), 1, 1, 1)
    head += wrapped + public_key()
    sealed = _chacha(session, 1, data)
    return head + sealed + _mac(secret, head, sealed)


def next_package(session: bytes, number: int, data: bytes) -> bytes:
    """Make one of the next packages."""
    head = b"\x24\x02\x00" + struct.pack(">HHI", len(data), 0, number)
    sealed = _chacha(session, number, data)
    return head + sealed + _mac(session, head, sealed)


def open_first(package: bytes) -> tuple[bytes, bytes, bytes]:
    """Open the first package of the library: the public key it came with, the session and its data."""
    peer = package[43:134]
    public = serialization.load_der_public_key(peer)
    assert isinstance(public, ec.EllipticCurvePublicKey)
    secret = device_key().exchange(ec.ECDH(), public)
    session = Cipher(algorithms.AES(secret), modes.ECB()).decryptor().update(package[11:43])  # noqa: S305
    length = struct.unpack(">H", package[3:5])[0]
    sealed = package[134 : 134 + length]
    assert package[134 + length :] == _mac(secret, package[:134], sealed)
    return peer, session, _chacha(session, 1, sealed)


@dataclass
class FakeStreamServer(TcpServer):
    """The two servers of the live video in one: the first answer sends to the second, here too."""

    packets: list[bytes] = field(default_factory=list)
    """The media, a packet for each frame."""
    head: bytes = field(default_factory=media_head)
    takes_encrypted: bool = True
    """Whether it answers an encrypted request; else it cuts the connection."""
    chunked: bool = True
    """Whether encrypted media come in chunks of 1200 bytes; else as RTP with its header in clear."""
    first_result: int = 5302
    second_result: int = 0
    gives_server: bool = True
    then: str = "wait"
    """What it does after the media: ``wait``, ``cut`` or ``end`` (a result in its answer)."""
    answers_keep_alive: bool = True
    asked: list[dict[int, bytes | int]] = field(default_factory=list)
    """Every request of a stream."""
    encrypted: list[bool] = field(default_factory=list)
    codes: list[int] = field(default_factory=list)
    """The code of every other message."""
    noise: list[bytes] = field(default_factory=list)
    """Frames sent before the media, as they are."""

    async def _receive(self, reader: asyncio.StreamReader) -> tuple[int, int, bytes]:
        magic, channel, length, _, code = struct.unpack(">BBHHH", await reader.readexactly(8))
        assert magic == 0x24
        return channel, code, await reader.readexactly(length)

    async def serve(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        """Answer a request, and play the media to one the first server sent."""
        channel, code, body = await self._receive(reader)
        assert code == 0x13B
        sealed = channel == 0x0A
        self.encrypted.append(sealed)
        if sealed and not self.takes_encrypted:
            writer.close()
            return
        peer, session = b"", b""
        if sealed:
            peer, session, body = open_first(body)
        request = read_message(body)
        self.asked.append(request)
        number = 1

        def say(message: bytes, code: int) -> None:
            nonlocal number
            if sealed:
                number += 1
                message = next_package(session, number, message)
            writer.write(frame(message, 0x0A if sealed else 0, code))

        if 2 not in request:
            answer = result(self.first_result) + text(5, b"key-of-the-stream")
            if self.gives_server:
                answer += text(7, f"ysproto://127.0.0.1:{self.port}/live".encode())
            say(answer, 0x13C)
            writer.close()
            return
        assert request[2] == b"key-of-the-stream"
        say(result(self.second_result) + text(3, self.head) + text(4, b"stream-1"), 0x13C)
        for noise in self.noise:
            writer.write(noise)
        self._play(writer, peer)
        if self.then == "cut":
            writer.close()
            return
        if self.then == "end":
            say(result(5500), 0x133)
        while True:
            _, code, _ = await self._receive(reader)
            self.codes.append(code)
            if code == 0x132 and self.answers_keep_alive:
                say(result(0), 0x133)

    def _play(self, writer: asyncio.StreamWriter, peer: bytes) -> None:
        """Send the media."""
        if not peer:
            for packet in self.packets:
                writer.write(frame(packet, 1, 0))
            return
        session = bytes(range(32))
        if self.chunked:
            writer.write(frame(first_package(peer, session, b"\0"), 0x0B, 0))
            pieces = [packet[at : at + 1200] for packet in self.packets for at in range(0, len(packet), 1200)]
            for number, piece in enumerate(pieces, 2):
                writer.write(frame(next_package(session, number, piece), 0x0B, 0))
            return
        clear = self.packets[0][:12]
        writer.write(frame(clear + first_package(peer, session, b"\0"), 0x0C, 0))
        for number, packet in enumerate(self.packets, 2):
            writer.write(frame(packet[:12] + next_package(session, number, packet[12:]), 0x0C, 0))


def frame(body: bytes, channel: int, code: int) -> bytes:
    """Put a body in a frame of the live video."""
    return struct.pack(">BBHHH", 0x24, channel, len(body), 0, code) + body


# ------------------------------------------------------------- two-way audio


@dataclass
class FakeTalkServer(TcpServer):
    """The server of the two-way audio: it gives back the sound it is sent."""

    answer: tuple[int, int, int, bytes] = (2, 1, 0, b"audio_code_value=2;\0garbage")
    """Its first answer: the type, the command, the result and the text."""
    sends_to: int | None = None
    """The port it sends the first request on to."""
    before: bytes = b""
    """What it sends after its answer."""
    started: list[str] = field(default_factory=list)
    stopped: list[str] = field(default_factory=list)
    silent: bool = False

    async def serve(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        """Answer a talk."""
        while True:
            kind, command, _, length = struct.unpack(">4I", await reader.readexactly(16))
            body = await reader.readexactly(length)
            if (kind, command) == (1, 4):
                self.started.append(body.decode())
                if self.silent:
                    continue
                kind, command, outcome, said = self.answer
                if self.sends_to is not None:
                    outcome = 6
                    said = f"tts://127.0.0.1:{self.sends_to}/talk://127.0.0.1:1/talk?dev=1".encode()
                writer.write(struct.pack(">4I", kind, command, outcome, len(said)) + said + self.before)
            elif (kind, command) == (1, 2):
                self.stopped.append(body.decode())
                writer.close()
                return
            else:
                assert (kind, command) == (3, 0x4100)
                writer.write(struct.pack(">4I", 3, 0x4100, 0, length) + body)


# ----------------------------------------------------------------- messages


def seal(key: bytes, data: bytes) -> bytes:
    """Encrypt as the servers of the messages do."""
    padder = padding.PKCS7(128).padder()
    encryptor = Cipher(algorithms.AES(key), modes.CBC(b"01234567" + bytes(8))).encryptor()
    return encryptor.update(padder.update(data) + padder.finalize()) + encryptor.finalize()


def unseal(key: bytes, data: bytes) -> bytes:
    """Decrypt what :func:`seal` made."""
    decryptor = Cipher(algorithms.AES(key), modes.CBC(b"01234567" + bytes(8))).decryptor()
    unpadder = padding.PKCS7(128).unpadder()
    return unpadder.update(decryptor.update(data) + decryptor.finalize()) + unpadder.finalize()


def _upper(data: bytes) -> bytes:
    return hashlib.md5(data, usedforsecurity=False).hexdigest().upper().encode()


async def read_packet(reader: asyncio.StreamReader) -> tuple[int, bytes]:
    """Receive a packet of the handshake or of MQTT."""
    first = (await reader.readexactly(1))[0]
    length = shift = 0
    while True:
        digit = (await reader.readexactly(1))[0]
        length |= (digit & 127) << shift
        shift += 7
        if digit < 128:
            return first, await reader.readexactly(length)


def packet(first: int, body: bytes) -> bytes:
    """Make a packet."""
    return bytes((first,)) + varint(len(body)) + body


@dataclass
class FakePushServer(TcpServer):
    """The server of the handshake and the one of the messages, in one."""

    session_of: Callable[[], str]
    """Returns the session of the account."""
    refuses: list[int] = field(default_factory=list)
    """The codes the next handshakes are refused with."""
    connection_codes: list[int] = field(default_factory=list)
    """The codes the next MQTT connections are refused with."""
    subscription: int = 1
    lower: bool = False
    """Whether the shared key is made of lower case."""
    broker: dict[str, Any] | None = None
    lies: bool = False
    """Whether it does not know the account, and signs anyhow."""
    answers_pings: bool = True
    requests: list[int] = field(default_factory=list)
    """The requests of the handshake, by number."""
    connections: list[dict[str, Any]] = field(default_factory=list)
    """The MQTT connections: their flags, their interval and their client."""
    confirmed: list[bytes] = field(default_factory=list)
    pings: int = 0
    to_send: list[bytes] = field(default_factory=list)
    """Packets sent to each connection once it has subscribed."""
    client_id: bytes = bytes(range(32))
    key: bytes = b"a key of 16 byte"
    master: bytes = b""

    def message(
        self, document: object, about: str = "9000/1", *, confirm: bool = True, number: int = 7
    ) -> bytes:
        """Make a message of the cloud."""
        said = document if isinstance(document, bytes) else json.dumps(document).encode()
        about_it = b'{"Seq": 1}\0'
        plain = struct.pack(">H", len(about_it)) + about_it + said + b"\0\0"
        topic = f"/client/{about}".encode()
        body = struct.pack(">H", len(topic)) + topic + (struct.pack(">H", number) if confirm else b"")
        return packet(0x32 if confirm else 0x30, body + seal(self.key, plain))

    async def serve(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        """Answer a connection: the first packet says of which kind."""
        first, body = await read_packet(reader)
        if first == 0x10 and body.startswith(b"\x00\x04MQTT"):
            await self._serve_messages(reader, writer, body)
            return
        self.requests.append(first >> 4)
        if self.refuses:
            writer.write(packet((2 if first >> 4 == 1 else 8) << 4, bytes((1, 1, 0, self.refuses.pop(0)))))
            return
        if first >> 4 == 1:
            await self._authenticate(reader, writer, body)
        else:
            size = body[3]
            assert body[5 + size : 5 + size + 32] == self.client_id
            ours = unseal(self.master, body[5 + size + 32 :])
            writer.write(packet(8 << 4, bytes(4) + seal(self.master, ours + b"\x09" + self.key)))
            first, body = await read_packet(reader)
            assert (first >> 4, unseal(self.master, body[3:])) == (9, b"\x09")
        first, body = await read_packet(reader)
        self.requests.append(first >> 4)
        assert json.loads(unseal(self.key, body[3:]))["Type"] == "DAS"
        broker = {"Address": "127.0.0.1", "Port": self.port} if self.broker is None else self.broker
        answer = json.dumps({"Type": "DAS", "DasInfo": broker}).encode()
        writer.write(packet(11 << 4, bytes(4) + seal(self.key, answer)))

    async def _authenticate(
        self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter, body: bytes
    ) -> None:
        """Check who the account is, and give the keys."""
        client = body[5 : 5 + body[4]]
        ours = body[5 + body[4] : 6 + body[4]]
        digest = hashlib.md5(self.session_of().encode(), usedforsecurity=False).hexdigest().encode()
        first_step = _upper(digest + client)
        first_step = first_step.lower() if self.lower else first_step
        shared = _upper(_upper(first_step + b"www.88075998.com"))

        def sign(data: bytes) -> bytes:
            return hmac.digest(shared, hashlib.sha256(data).digest(), "sha256")

        if body[6 + body[4] :] != sign(client + ours):
            writer.write(packet(2 << 4, bytes((1, 1, 0, 1))))
            return
        theirs, theirs_too = b"\x05", b"\x06"
        writer.write(
            packet(2 << 4, bytes(4) + theirs + sign(client + ours + (b"x" if self.lies else theirs)))
        )
        first, body = await read_packet(reader)
        self.requests.append(first >> 4)
        ours_too = body[3:4]
        assert body[-32:] == sign(client + theirs + ours_too)
        self.master = (
            hashlib.sha384(ours + theirs + ours_too + theirs_too + shared).digest()[:8].hex().upper().encode()
        )
        given = seal(self.master, self.key)
        answer = theirs_too
        if first >> 4 == 4:
            sealed = seal(self.master, self.client_id)
            answer += bytes((len(sealed),)) + sealed
        else:
            assert body[4:37] == b"\x20" + self.client_id
        answer += bytes((len(given),)) + given + sign(client + ours_too + theirs_too)
        writer.write(packet((6 if first >> 4 == 4 else 5) << 4, bytes(4) + answer))

    async def _serve_messages(
        self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter, body: bytes
    ) -> None:
        """Take an MQTT connection, and send what there is."""
        flags, interval = body[7], int.from_bytes(body[8:10])
        size = int.from_bytes(body[10:12])
        self.connections.append(
            {"flags": flags, "interval": interval, "client": body[12 : 12 + size], "rest": body}
        )
        code = self.connection_codes.pop(0) if self.connection_codes else 0
        writer.write(packet(0x20, bytes((0, code))))
        if code:
            return
        first, body = await read_packet(reader)
        assert first == 0x82
        writer.write(packet(0x90, body[:2] + bytes((self.subscription,))))
        self.client = writer
        for message in self.to_send:
            writer.write(message)
        while True:
            first, body = await read_packet(reader)
            if first == 0x40:
                self.confirmed.append(body)
            elif first == 0xC0:
                self.pings += 1
                if self.answers_pings:
                    writer.write(packet(0xD0, b""))
