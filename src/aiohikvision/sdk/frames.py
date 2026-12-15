"""The bytes of port 8000: the login, the header of a command, the ISAPI request and the answers.

Every frame starts with its own length, big-endian. Numbers are big-endian but for a few
constants of the login. Nothing here reads or writes a socket.
"""

from __future__ import annotations

import hashlib
import hmac
import struct
from dataclasses import dataclass, field
from enum import IntEnum
from typing import Final

from aiohikvision._aes import BLOCK, encrypt_block

LENGTH_SIZE: Final = 4
"""Bytes of the length every frame starts with."""
MAX_FRAME: Final = 16 * 1024 * 1024
"""The longest answer read: far above any document or picture, so that a port speaking another
protocol is told by its first bytes instead of waited for."""
ANSWER_HEADER: Final = 16
"""Bytes before the body of an answer: its length, a session number, the status, flags."""
COMMAND_HEADER: Final = 32
"""Bytes before the body of a request, a login's or a command's."""

_CLIENT_ADDRESS: Final = bytes((1, 0, 0, 127))
"""The address the client says it has: 127.0.0.1, its bytes reversed. The SDK writes the machine's;
the device does not check it, and it is nobody's business."""
_CLIENT_MAC: Final = bytes.fromhex("00005e005301")
"""The MAC address the client says it has, one reserved for documentation, for the same reason. It
enters the checksum of each command, which the device computes with the one it was sent."""
_MAC_IN_HEADER: Final = 4
"""A login's header ends with the first bytes of the MAC address: the other two open its body."""

_LOGIN_MAGIC: Final = struct.pack("<IIIHH", 0x5A, 0, 0x100, 0x0105, 0x4B3D) + struct.pack(">I", 0x101)
"""What follows the length of a login frame, as the SDK (6.1) writes it."""
_LOGIN_KIND: Final = b"\x6f\x00"
"""What a login's body starts with, after the last two bytes of the MAC address."""
USERNAME_SIZE: Final = 32
"""Bytes of the field of the user's name."""
_PADDING: Final = bytes(16)

PUBLIC_KEY_BITS: Final = 1024
"""The size of the RSA key the login sends: the only one the SDK uses."""
CHALLENGE_ENCRYPTED: Final = PUBLIC_KEY_BITS // 8
CHALLENGE_SIZE: Final = 32
"""The challenge once decrypted: 32 hexadecimal digits."""
SALT_SIZE: Final = 64

_COMMAND_MAGIC: Final = b"\x63\x00\x00\x00"
_CHECKSUM_ROUNDS: Final = 4
_USER_ID_SHIFT: Final = 5
"""Each byte of the MAC address is masked with the user id moved right by 5 more bits."""
_WORD: Final = 0xFFFFFFFF

_PART_MARK: Final = b"\x01\x00\x00\x00"
"""What each part of an ISAPI request or answer has before its bytes."""
_PART_HEADER: Final = 12
"""Bytes of a part before its content: the length of what follows, a length, the mark."""
_OWN_SIZE: Final = 0xFF
"""The size of a picture that asks for the channel's own."""
_BEST_QUALITY: Final = 0
_ENCRYPTED: Final = 0x01000000
"""The flag of an answer whose body is encrypted with the challenge."""

_LOCK_DETAILS: Final = 0x5C
"""Bytes a refused login's body has when it tells the tries left and the lock."""
_LOCK_FLAGS_AT: Final = 0x56
_LOCK_FLAG: Final = 4
_TRIES_AT: Final = 0x57
_LOCK_SECONDS_AT: Final = 0x58
_LONGEST_LOCK: Final = 24 * 60 * 60
"""Firmwares write the lock's seconds in either order: more than a day is the other one."""

_SERIAL: Final = slice(4, 52)
"""Where the body of an accepted login has the serial number, after the user id."""
_OLD_TYPE_AT: Final = 52
_TYPE_AT: Final = 66
_TYPE_SIZE: Final = 2


class Status(IntEnum):
    """The status of an answer, those the library acts upon."""

    OK = 0x01
    """Done."""
    WRONG_ACCOUNT = 0x03
    """The login's account or password is wrong."""
    BUSY = 0x18
    """The device is busy, as the SDK reads it."""
    ISAPI_BUSY = 0x19
    """What a DS-KD8003 (V3.7.3) answers to an ISAPI request with a document that says "deviceBusy"; the
    SDK reads it as settings that could not be changed."""
    NO_SESSION = 0x1E
    """The session ended, or never was."""
    DEVICE_ERROR = 0x21
    """The device failed to do it."""
    BAD_CHECKSUM = 0x97
    """The checksum of the command is not the one the device expects."""
    LOCKED = 0x99
    """The account or the address is locked."""
    CHALLENGE = 0x01000063
    """The first answer of a login: prove who you are."""


class Command(IntEnum):
    """The commands of port 8000 the library sends."""

    PICTURE = 0x00030009
    LOG_OUT = 0x00010100
    GET = 0x00117000
    PUT = 0x00117001
    POST = 0x00117002
    DELETE = 0x00117003


@dataclass(frozen=True, slots=True)
class Answer:
    """An answer of the device, its header read."""

    session: int
    """The number in the header: the session's, in the answers of a login."""
    status: int
    """One of :class:`Status`, or another the library knows nothing about."""
    encrypted: bool
    """The body is encrypted with the challenge of the login."""
    body: bytes
    """What follows the header."""


@dataclass(frozen=True, slots=True)
class Challenge:
    """What the device answers to the first frame of a login, once decrypted."""

    random: bytes
    """32 hexadecimal digits: the key of both proofs, and of the session's checksums."""
    salt: bytes
    """What the password is hashed with."""
    session: int
    """The number the session's clock starts from."""


@dataclass(frozen=True, slots=True)
class Refusal:
    """What a refused login says."""

    status: int
    """One of :class:`Status`, or another the library knows nothing about."""
    tries_left: int | None = None
    """Failed logins left before the device locks the account, when it says."""
    lock_seconds: int | None = None
    """Seconds until a lock lifts, when it says."""


@dataclass(frozen=True, slots=True)
class PortIdentity:
    """Who the device says it is as it accepts a login: known before any ISAPI request."""

    serial: str = field(repr=False)
    """Its whole serial number, its model first, as ISAPI writes it."""
    type_number: int
    """The number of its type (``wDevType``): 603 is a door station (DS-KD8003), 602 an indoor station."""


@dataclass(frozen=True, slots=True)
class Login:
    """A session with a device: what every command of it carries."""

    user_id: int
    """The number the device gave the session's user."""
    challenge: Challenge
    """The login's challenge, whose digits key the checksums."""
    second_number: int
    """The number in the login's last answer."""
    started: float
    """When the challenge came, on the :func:`time.monotonic` clock."""
    adds_second_number: bool = False
    """The checksum takes the second number in. A DS-KD8003 (V3.7.3) and the SDK leave it out; a
    recorder (NVR 4.81, as hikvision-rs saw it) refuses a checksum without it."""
    identity: PortIdentity | None = None
    """Who the device is; None when its answer is too short to say."""


def _login_frame(body: bytes) -> bytes:
    """Put the header of a login before its body: the MAC address runs from one into the other."""
    content = _CLIENT_MAC[_MAC_IN_HEADER:] + _LOGIN_KIND + body
    return (
        struct.pack(">I", COMMAND_HEADER + len(content))
        + _LOGIN_MAGIC
        + _CLIENT_ADDRESS
        + _CLIENT_MAC[:_MAC_IN_HEADER]
        + content
    )


def ask_for_challenge(username: bytes, public_key: bytes) -> bytes:
    """Build the first frame of a login: who logs in, and the key to encrypt the challenge with.

    ``public_key``: a new RSA key of 1024 bits, as PKCS#1 DER.
    """
    return _login_frame(username.ljust(USERNAME_SIZE, b"\0") + _PADDING + public_key)


def _proof(random: bytes, text: bytes) -> bytes:
    """Prove a text with the challenge."""
    return hmac.new(random, text, "md5").digest()


def answer_challenge(username: bytes, password: bytes, challenge: Challenge) -> bytes:
    """Build the second frame of a login: the proofs of the account. The password never travels."""
    hashed = hashlib.sha256(username + challenge.salt + password).hexdigest().encode()
    return _login_frame(_proof(challenge.random, username) + _PADDING + _proof(challenge.random, hashed))


def read_answer(frame: bytes) -> Answer:
    """Read the header of a frame of the device, at least ``ANSWER_HEADER`` bytes long."""
    _, session, status, flags = struct.unpack_from(">IIII", frame)
    return Answer(session, status, bool(flags & _ENCRYPTED), frame[ANSWER_HEADER:])


def read_refusal(answer: Answer) -> Refusal:
    """Read why a login was refused, and how close to a lock the account is."""
    body = answer.body
    if len(body) < _LOCK_DETAILS or not body[_LOCK_FLAGS_AT] & _LOCK_FLAG:
        return Refusal(answer.status)
    (seconds,) = struct.unpack_from(">I", body, _LOCK_SECONDS_AT)
    if seconds > _LONGEST_LOCK:
        (seconds,) = struct.unpack_from("<I", body, _LOCK_SECONDS_AT)
    return Refusal(answer.status, body[_TRIES_AT], seconds)


def read_user_id(answer: Answer) -> int | None:
    """Read the user id of an accepted login; None when its body is too short to hold one."""
    if len(answer.body) < LENGTH_SIZE:
        return None
    return int.from_bytes(answer.body[:LENGTH_SIZE], "big")


def read_identity(answer: Answer) -> PortIdentity | None:
    """Read who the device is from an accepted login; None when its body is too short to say.

    The type is one byte on older devices, and that byte is 0 when the number needs two: the SDK reads
    the second place only then.
    """
    body = answer.body
    if len(body) < _TYPE_AT + _TYPE_SIZE:
        return None
    serial = body[_SERIAL].partition(b"\0")[0].decode(errors="replace")
    return PortIdentity(
        serial, body[_OLD_TYPE_AT] or int.from_bytes(body[_TYPE_AT : _TYPE_AT + _TYPE_SIZE], "big")
    )


def checksum(login: Login, command: int, now: float) -> int:
    """Compute the checksum of a command: from the session, the command and the seconds gone by."""
    masked = sum(
        value & (login.user_id >> (_USER_ID_SHIFT * place)) for place, value in enumerate(_CLIENT_MAC)
    )
    number = masked + command * 2 + (login.second_number if login.adds_second_number else 0)
    block = struct.pack("<I", number & _WORD).ljust(BLOCK, b"\0")
    mixed = encrypt_block(block, login.challenge.random[:BLOCK], _CHECKSUM_ROUNDS)
    folded = 0
    for column in struct.unpack("<IIII", mixed):
        folded ^= column
    return (folded + login.challenge.session + int(now - login.started)) & _WORD


def build_command(login: Login, command: int, body: bytes, now: float) -> bytes:
    """Build the frame of a command, sent on a connection of its own."""
    return (
        struct.pack(">I", COMMAND_HEADER + len(body))
        + _COMMAND_MAGIC
        + struct.pack(">II", checksum(login, command, now), command)
        + _CLIENT_ADDRESS
        + struct.pack(">I", login.user_id)
        + _CLIENT_MAC
        + b"\0\0"
        + body
    )


def _part(content: bytes) -> bytes:
    """One part of an ISAPI request: its lengths, its mark, its bytes."""
    return struct.pack(">II", _PART_HEADER + len(content), len(content)) + _PART_MARK + content


def isapi_request(method: str, path: str, document: bytes | None) -> bytes:
    """Build the body of an ISAPI command: the request's line, then the document it sends, if any."""
    line = f"{method} {path}\r\n".encode()
    return struct.pack(">II", 0, 0) + _part(line) + (_part(document) if document else b"")


def picture_request(channel: int) -> bytes:
    """Build the body of the picture command: a JPEG of a channel now, at its own size, at its best.

    A DS-KD8003 (V3.7.3) gives the same picture whatever size and quality it is asked for.
    """
    return struct.pack(">IHH", channel, _OWN_SIZE, _BEST_QUALITY)


def isapi_document(body: bytes) -> bytes:
    """Take the document out of the answer to an ISAPI command; empty when it brought none."""
    return body[_PART_HEADER:]
