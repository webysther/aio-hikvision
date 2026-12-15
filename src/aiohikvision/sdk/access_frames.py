"""What an access controller sends on the alarm channel of port 8000: a card, a face, a door, an alarm.

Big-endian, as the rest of the channel. The places of the fields are those where Hikvision's SDK (6.1) read
them on loopback, a byte changed at a time; no access controller sent one to this library yet.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Final

from aiohikvision.parsers.acs_codes import acs_code
from aiohikvision.services.intercom.access_log import access_kind_of

if TYPE_CHECKING:
    from aiohikvision.parsers.acs_codes import AcsCode
    from aiohikvision.services.intercom.access_log import AccessKind

ACCESS_SIZE: Final = 196
"""Bytes of an event, which its first two say too: the SDK drops one that says another number."""
EXTENDED_SIZE: Final = 168
"""Bytes of what a newer device adds after it: the employee number as a text."""
EXTENDED_AGAIN_SIZE: Final = 1048
"""Bytes of what it may add after that (a temperature, a QR code), which is not read."""

_CODES: Final = struct.Struct(">III")
_CODES_AT: Final = 8
"""The major type, the minor type and the time, in seconds since 1970."""
_CARD: Final = slice(64, 96)
_PLACES: Final = struct.Struct(">II")
_PLACES_AT: Final = 100
"""The card reader and the door."""
_EMPLOYEE_AT: Final = 136
_SERIAL_AT: Final = 152
_PICTURE_SIZE_AT: Final = 164
_EXTENDED_AT: Final = 176
_UTC_AT: Final = 177
_EXTENDED_AGAIN_AT: Final = 178
_EMPLOYEE_TEXT: Final = slice(ACCESS_SIZE + 8, ACCESS_SIZE + 40)
_NUMBER: Final = struct.Struct(">I")


@dataclass(frozen=True, slots=True)
class AccessRecord:
    """An event of an access controller: someone let through or refused, a door, an alarm, a command.

    ``code`` names it as the device's access log does. Look at its ``time``: a device may send some of before.
    """

    major: int
    """Its major type: 1 an alarm, 2 an exception, 3 a command, 5 an event."""
    minor: int
    """Its minor type, of those of the major one."""
    time: datetime | None = None
    """When, by the device's clock read as UTC, or in true UTC when ``utc``; None when it does not say."""
    utc: bool = False
    """Whether the device says its time is UTC, and not its own clock's."""
    door: int | None = None
    """The door, from 1; None when it names none."""
    reader: int | None = None
    """The card reader, from 1; None when it names none."""
    serial: int | None = None
    """Its serial number in the access log of the device; None without one."""
    card: str = field(default="", repr=False)
    """The number of the card; empty without one. It tells who it was: do not log it."""
    employee: str = field(default="", repr=False)
    """The employee number of the person, by which the device knows them; empty without one. Do not log it."""
    picture: bytes | None = field(default=None, repr=False)
    """The picture taken then, most often a JPEG of who was there; None without one."""

    @property
    def code(self) -> AcsCode | None:
        """What it is (``AcsEvent.FACE_VERIFY_PASS``); None for a code without a name here."""
        return acs_code(self.major, self.minor)

    @property
    def access(self) -> AccessKind | None:
        """The access event it is; None for the rest, as a card refused."""
        return access_kind_of(self.major, self.minor)


def _text(raw: bytes) -> str:
    """Read a text, up to its first zero."""
    return raw.partition(b"\0")[0].decode(errors="replace")


def _number(body: bytes, at: int) -> int:
    """Read a number of four bytes."""
    return int(_NUMBER.unpack_from(body, at)[0])


def _picture(body: bytes) -> bytes | None:
    """Take the picture that comes last; None without one, or when it was cut."""
    at = ACCESS_SIZE
    if body[_EXTENDED_AGAIN_AT]:
        at += EXTENDED_SIZE + EXTENDED_AGAIN_SIZE
    elif body[_EXTENDED_AT]:
        at += EXTENDED_SIZE
    size = _number(body, _PICTURE_SIZE_AT)
    picture = body[at : at + size]
    return picture if picture and len(picture) == size else None


def is_access_record(body: bytes) -> bool:
    """Tell whether an alarm says it is of the size this reads, and is."""
    return len(body) >= ACCESS_SIZE and int.from_bytes(body[:2], "big") == ACCESS_SIZE


def read_access_record(body: bytes) -> AccessRecord:
    """Read an event of an access controller; check it first (:func:`is_access_record`)."""
    major, minor, seconds = _CODES.unpack_from(body, _CODES_AT)
    reader, door = _PLACES.unpack_from(body, _PLACES_AT)
    # The text when there is one: the number has no place for letters, nor for a long one
    text = _text(body[_EMPLOYEE_TEXT]) if body[_EXTENDED_AT] else ""
    number = _number(body, _EMPLOYEE_AT)
    return AccessRecord(
        major,
        minor,
        datetime.fromtimestamp(seconds, UTC) if seconds else None,
        utc=body[_UTC_AT] == 1,
        door=door or None,
        reader=reader or None,
        serial=_number(body, _SERIAL_AT) or None,
        card=_text(body[_CARD]),
        employee=text or (str(number) if number else ""),
        picture=_picture(body),
    )


__all__ = [
    "ACCESS_SIZE",
    "EXTENDED_AGAIN_SIZE",
    "EXTENDED_SIZE",
    "AccessRecord",
    "is_access_record",
    "read_access_record",
]
