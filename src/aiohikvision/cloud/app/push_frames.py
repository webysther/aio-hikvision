# Copyright (c) Tomas Bedrich and the hikconnect contributors, MIT License
"""The bytes of the cloud's messages: the handshake that gives a key, and MQTT. No I/O.

The messages come over MQTT 3.1.1, encrypted with a key a first server gives once it knows the client.
The packets are written here: an MQTT library would not write them, as the topic of the will is filled
up with zeros (which MQTT forbids) and the user name comes without a password.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import re
import struct
from typing import Any, Final, NamedTuple

from cryptography.hazmat.primitives import padding
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

from aiohikvision.cloud.app.messages import varint
from aiohikvision.cloud.app.pictures import BLOCK_BITS, IV

_SALT: Final = b"www.88075998.com"
"""What the app adds to the key both sides know."""
SDK: Final = "V2.4.0"

# The requests of the handshake, and the answer of each
AUTHENTICATE: Final = 1
KNOWN_CLIENT: Final = 3
NEW_CLIENT: Final = 4
RENEW: Final = 7
RENEWED: Final = 9
FIND_BROKER: Final = 10
ANSWERS: Final = {AUTHENTICATE: 2, KNOWN_CLIENT: 5, NEW_CLIENT: 6, RENEW: 8, FIND_BROKER: 11}

# Its refusals
WRONG_CODE: Final = 1
"""The proof of the account is wrong: some servers want another case in the shared key."""
UNKNOWN_CLIENT: Final = 4
WRONG_KEY: Final = 10
"""The key that brings the one of each session does not hold any more."""

CONNECT: Final = 0x10
CONNECTED: Final = 0x20
PUBLISH: Final = 0x30
PUBLISHED: Final = 0x40
SUBSCRIBE: Final = 0x82
SUBSCRIBED: Final = 0x90
PING: Final = 0xC0
PONG: Final = 0xD0
DISCONNECT: Final = 0xE0

SESSION_EXISTS: Final = 4
"""The refusal of a client whose last connection the server still has."""
_LEVEL: Final = 4
"""MQTT 3.1.1."""
_USER_NAME: Final = 0x80
_CLEAN_WITH_WILL: Final = 0x02 | 0x04 | 0x08 | 0x20
"""A clean session, and a will kept and confirmed."""
_WILL_TOPIC: Final = 128
_TOPIC: Final = re.compile(r"/([^/]+)/(\d+)/(\d+)")

CONTROL: Final = 1000
"""The domain of what the server tells the client itself."""
MOBILE: Final = 9000
"""The domain of what it tells the person."""
NEW_INTERVAL: Final = 1
GO_OFFLINE: Final = 3
MESSAGE: Final = 1


class Refused(Exception):  # noqa: N818  # named for what happened
    """The first server refused a request of the handshake."""

    def __init__(self, code: int) -> None:
        """Keep its code."""
        super().__init__(f"the server of the messages refused the client ({code})")
        self.code = code


def encrypt(key: bytes, data: bytes) -> bytes:
    """Encrypt with AES-128-CBC."""
    padder = padding.PKCS7(BLOCK_BITS).padder()
    encryptor = Cipher(algorithms.AES(key), modes.CBC(IV)).encryptor()
    return encryptor.update(padder.update(data) + padder.finalize()) + encryptor.finalize()


def decrypt(key: bytes, data: bytes) -> bytes:
    """Decrypt what :func:`encrypt` made; ``ValueError`` for anything else."""
    decryptor = Cipher(algorithms.AES(key), modes.CBC(IV)).decryptor()
    unpadder = padding.PKCS7(BLOCK_BITS).unpadder()
    return unpadder.update(decryptor.update(data) + decryptor.finalize()) + unpadder.finalize()


def _md5(data: bytes) -> str:
    return hashlib.md5(data, usedforsecurity=False).hexdigest()


def session_digest(session: str) -> bytes:
    """Return what stands for the session of the account in the handshake."""
    return _md5(session.encode()).encode()


def shared_key(digest: bytes, client: bytes, *, upper: bool = True) -> bytes:
    """Return the key both sides know, from the session and the name of the client.

    Some servers want its first step in lower case.
    """
    first = _md5(digest + client)
    first = first.upper() if upper else first
    return _md5(_md5(first.encode() + _SALT).upper().encode()).upper().encode()


def master_key(numbers: bytes, shared: bytes) -> bytes:
    """Return the key that brings the one of each session, from the four numbers of the handshake."""
    return hashlib.sha384(numbers + shared).digest()[:8].hex().upper().encode()


def sign(data: bytes, shared: bytes) -> bytes:
    """Sign what the handshake says."""
    return hmac.digest(shared, hashlib.sha256(data).digest(), "sha256")


def check(signature: bytes, data: bytes, shared: bytes) -> None:
    """Raise ``ValueError`` unless the server knows the key too."""
    if not hmac.compare_digest(signature, sign(data, shared)):
        msg = "the server of the messages does not know the account"
        raise ValueError(msg)


def packet(first: int, body: bytes) -> bytes:
    """Write a packet of MQTT; the handshake has the same form."""
    return bytes((first,)) + varint(len(body)) + body


def with_length(data: bytes) -> bytes:
    """Write a text after its length."""
    return struct.pack(">H", len(data)) + data


def compact(document: dict[str, Any]) -> bytes:
    """Write JSON as the app does, without spaces."""
    return json.dumps(document, separators=(",", ":")).encode()


def connect_packet(
    client: bytes, client_id: bytes, key: bytes, *, interval: int, server: str, first_time: bool, resume: bool
) -> bytes:
    """Write what opens a connection.

    ``resume`` goes on with the one the server still has, which takes no will.
    """
    flags, will = _USER_NAME, b""
    if not resume:
        flags |= _CLEAN_WITH_WILL
        name = client.decode()
        event = "firstconnect" if first_time else "breakconnect"
        about = {
            "DevSerial": "",
            "SubSerial": name,
            "FirmwareVersion": "",
            "DevType": "",
            "DevTypeDisplay": "",
            "MAC": "",
            "Status": 0,
            "NickName": "",
            "FirmwareIdentificationCode": "",
            "dev_oeminfo": 0,
            "LbsDomain": server,
            "RegMode": 0,
            "SDKMainVersion": SDK,
            "SDKVersion": {str(CONTROL): SDK, str(MOBILE): "v1.1.0"},
        }
        topic = f"/Basic/pu2cenplt/{name}/{event}".encode().ljust(_WILL_TOPIC, b"\0")
        will = with_length(topic) + with_length(encrypt(key, compact(about)))
    body = with_length(b"MQTT") + bytes((_LEVEL, flags)) + struct.pack(">H", interval)
    return packet(CONNECT, body + with_length(client_id) + will + with_length(client))


def subscribe_packet(client: bytes) -> bytes:
    """Write what asks for every message of the client."""
    return packet(SUBSCRIBE, struct.pack(">H", 1) + with_length(b"/" + client + b"/#") + b"\x01")


class Delivery(NamedTuple):
    """A message of the server."""

    about: tuple[int, int]
    """Its domain and its command."""
    body: bytes

    def document(self) -> dict[str, Any]:
        """Read what it says (JSON, up to the first zero); ``ValueError`` for anything else."""
        found = json.loads(self.body.split(b"\0", 1)[0])
        if not isinstance(found, dict):
            msg = "a message that is no document"
            raise ValueError(msg)  # noqa: TRY004  # what came is wrong, not the caller
        return found


def split_publish(first: int, body: bytes) -> tuple[str, bytes, bytes]:
    """Return the topic of a message, the number to confirm it with (empty for none), and what it carries."""
    size = int.from_bytes(body[:2])
    topic, rest = body[2 : 2 + size].decode(errors="replace"), body[2 + size :]
    return (topic, rest[:2], rest[2:]) if first & 0x06 else (topic, b"", rest)


def read_delivery(topic: str, sealed: bytes, key: bytes) -> Delivery:
    """Decrypt a message; ``ValueError`` for one that is not as expected.

    What it carries is the length of a description, that description, and what it says.
    """
    found = _TOPIC.fullmatch(topic)
    if found is None:
        msg = "a message without a domain"
        raise ValueError(msg)
    plain = decrypt(key, sealed)
    return Delivery((int(found[2]), int(found[3])), plain[2 + int.from_bytes(plain[:2]) :])
