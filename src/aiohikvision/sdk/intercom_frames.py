"""The bytes of the intercom's commands of port 8000: a notice, a door, the linked stations.

Numbers are big-endian, but for the IPv4 addresses, whose bytes come reversed. Each request and each
answer but an ability starts with its own size (two bytes) and two bytes left 0, its version. The requests
are those Hikvision's SDK (6.1) sends on loopback, byte for byte; the answers are those it reads
into the fields of its structures. Nothing here reads or writes a socket.
"""

from __future__ import annotations

import ipaddress
import struct
from dataclasses import dataclass, field
from enum import IntEnum
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from datetime import datetime


class IntercomCommand(IntEnum):
    """The commands of the intercom, with the number the SDK's manual gives each."""

    ABILITY = 0x00011000
    """What the device can do, as a document (``NET_DVR_GetDeviceAbility``)."""
    CONTROL_DOOR = 0x00111244
    """Open, close or hold a door of an access controller (``NET_DVR_ControlGateway``)."""
    STATION_NUMBER = 0x00126001
    """The place of a station in the building (``NET_DVR_GetDVRConfig`` 16001)."""
    LINKED_ADDRESSES = 0x00126006
    """The addresses of the stations it is linked to (``NET_DVR_GetDVRConfig`` 16006)."""
    NOTICE = 0x00126008
    """A notice on the screen of an indoor station (``NET_DVR_RemoteControl`` 16008)."""
    UNLOCK = 0x00126009
    """Open a door of a door station (``NET_DVR_RemoteControl`` 16009)."""


WHOLE_DEVICE: Final = struct.pack(">I", 0xFFFFFFFF)
"""The body of a question about the device and not one of its channels: the channel the SDK's manual
asks for."""

INTERCOM_ABILITY: Final = 0x14
"""The ability of an intercom device (``IP_VIEW_DEV_ABILITY``)."""

# ------------------------------------------------------------------ notice

TITLE_SIZE: Final = 63
"""The longest title, in UTF-8 bytes: its field has 64, the last one left 0 to end the text."""
TEXT_SIZE: Final = 1023
"""The longest text, in UTF-8 bytes: its field has 1024, the last one left 0."""
NUMBER_SIZE: Final = 31
"""The longest number of a notice, in bytes: its field has 32, the last one left 0."""
PICTURE_SIZE: Final = 512 * 1024
"""The largest picture, in bytes: the limit of the SDK's manual, which the SDK itself does not check."""

_NOTICE: Final = struct.Struct(">HxxH5Bx32s64s1024sBB2xI340x")
"""The size, the time, the number, the title, the text, the level, how many pictures (6 at most) and the
size of the first one; the sizes of the others, each 36 bytes after the last, and what is reserved stay
0. The pictures follow, one after the other."""
_JPEG_START: Final = b"\xff\xd8"
_JPEG_END: Final = b"\xff\xd9"


class NoticeLevel(IntEnum):
    """What a notice is about: the indoor station files it by this."""

    ADVERTISEMENT = 1
    PROPERTY = 2
    """From the management of the property."""
    ALARM = 3
    NOTIFICATION = 4
    """Anything else."""


# -------------------------------------------------------------------- door

REASON_SIZE: Final = 31
"""The longest reason of an unlocking, in bytes: its field has 32, the last one left 0."""
_GATEWAY: Final = struct.Struct(">HxxIBxH32sB3x16x108x")
"""The size, the access controller, the command, the kind of lock (0, a normal one), the lock, the
reason, the scene; the password of a smart lock and what is reserved stay 0."""
_FIRST_CONTROLLER: Final = 1
_MONITORING: Final = 1
"""The scene of an unlocking outside a call (2 is during one)."""
_CONTROL: Final = struct.Struct(">II")
"""The door, from 1, and the command."""


class DoorCommand(IntEnum):
    """What a door is told."""

    CLOSE = 0
    OPEN = 1
    """Open for the time the door is set to."""
    STAY_OPEN = 2
    STAY_CLOSED = 3


# --------------------------------------------------------- linked stations

_UNIT_AT: Final = 4
"""Where an answer says which unit the station is: after its size and version."""
_AUTOMATIC_AT: Final = 5
_FIELDS_AT: Final = 8
"""Where the fields of the station begin, which depend on its unit."""
_IPV4_SIZE: Final = 4
_IPV6_SIZE: Final = 16
_ADDRESS_SIZE: Final = 24
"""An IPv4 address, an IPv6 one and 4 bytes reserved."""
_AFTER_FOUR: Final = _FIELDS_AT + 4 * _ADDRESS_SIZE + 4
"""Where an indoor station has its last address: after four others and how it is connected."""
_AFTER_PORT: Final = _FIELDS_AT + 2 * _ADDRESS_SIZE + 4
"""Where a doorphone has its last two: after two others and the port of the center."""


class Unit(IntEnum):
    """What a station of a building's intercom is, as port 8000 numbers it."""

    DOOR_STATION = 1
    MASTER_STATION = 2
    """The one of the guard, or of the management of the property."""
    INDOOR_STATION = 3
    OUTER_DOOR_STATION = 4
    """The one at the fence of several buildings."""
    VILLA_DOOR_STATION = 5
    DOORPHONE = 6
    """The one at the door of a flat, which confirms who comes."""
    ACCESS_TERMINAL = 7
    """An access control device with a screen."""

    @classmethod
    def of(cls, number: int) -> Unit | None:
        """Return the unit of a number; None for one this library does not know."""
        return cls(number) if number in cls else None


@dataclass(frozen=True, slots=True)
class LinkedAddresses:
    """The addresses of the stations a station is linked to; None where it has none, or does not say.

    Its ``repr`` leaves the addresses out: it may end in a log.
    """

    unit: Unit | None
    """What the station asked is."""
    door_station: str | None = field(default=None, repr=False)
    """The main door station."""
    indoor_station: str | None = field(default=None, repr=False)
    """The indoor station; of an indoor one, the main one it is an extension of."""
    master_station: str | None = field(default=None, repr=False)
    """The master station; of a doorphone, the platform it reports to."""
    sip_server: str | None = field(default=None, repr=False)
    """The SIP server its calls go through."""
    doorphone: str | None = field(default=None, repr=False)
    """The doorphone at the door of the flat."""


@dataclass(frozen=True, slots=True)
class StationNumber:
    """The place of a station in the numbering of a building's intercom; None where its unit has none."""

    unit: Unit | None
    """What the station is."""
    automatic: bool
    """It registers itself with the others."""
    project: int | None = None
    building: int | None = None
    entrance: int | None = None
    """The unit of the building: one of its entrances."""
    floor: int | None = None
    """Below 0 for a basement."""
    room: int | None = None
    number: int | None = None
    """Which of the stations of that place it is, from 0: the main one."""


_OUTDOOR_ADDRESSES: Final = {
    "door_station": _FIELDS_AT,
    "master_station": _FIELDS_AT + _ADDRESS_SIZE,
    "sip_server": _FIELDS_AT + 2 * _ADDRESS_SIZE,
}
_ADDRESSES_AT: Final[dict[Unit | None, dict[str, int]]] = {
    Unit.DOOR_STATION: _OUTDOOR_ADDRESSES,
    Unit.MASTER_STATION: {"sip_server": _FIELDS_AT},
    Unit.INDOOR_STATION: {
        "door_station": _FIELDS_AT,
        "master_station": _FIELDS_AT + _ADDRESS_SIZE,
        "sip_server": _FIELDS_AT + 2 * _ADDRESS_SIZE,
        "doorphone": _FIELDS_AT + 3 * _ADDRESS_SIZE,
        "indoor_station": _AFTER_FOUR,
    },
    Unit.OUTER_DOOR_STATION: _OUTDOOR_ADDRESSES,
    Unit.VILLA_DOOR_STATION: _OUTDOOR_ADDRESSES,
    Unit.DOORPHONE: {
        "sip_server": _FIELDS_AT,
        "master_station": _FIELDS_AT + _ADDRESS_SIZE,
        "indoor_station": _AFTER_PORT,
        "doorphone": _AFTER_PORT + _ADDRESS_SIZE,
    },
    Unit.ACCESS_TERMINAL: _OUTDOOR_ADDRESSES,
}
"""Where each unit has each address."""

_OUTDOOR_NUMBERS: Final = ("project", "building", "entrance", "floor", "number")
_GUARD_NUMBERS: Final = ("project", "number")
_NUMBERS: Final[dict[Unit | None, tuple[str, ...]]] = {
    Unit.DOOR_STATION: _OUTDOOR_NUMBERS,
    Unit.MASTER_STATION: _GUARD_NUMBERS,
    Unit.INDOOR_STATION: ("floor", "room", "number"),
    Unit.OUTER_DOOR_STATION: _GUARD_NUMBERS,
    Unit.VILLA_DOOR_STATION: _OUTDOOR_NUMBERS,
    Unit.DOORPHONE: _OUTDOOR_NUMBERS,
    Unit.ACCESS_TERMINAL: _OUTDOOR_NUMBERS,
}
"""The numbers of each unit, two bytes each, in order."""


# ----------------------------------------------------------------- requests


def _encoded(what: str, text: str, size: int, *, lines: bool = False) -> bytes:
    """Encode a text of a request; ValueError when it is empty, too long or holds control characters.

    ``lines``: it may have line breaks and tabs.
    """
    encoded = text.encode()
    if not text.strip() or len(encoded) > size:
        msg = f"the {what} must have 1 to {size} bytes in UTF-8, not {len(encoded)}"
        raise ValueError(msg)
    plain = text.replace("\n", " ").replace("\t", " ") if lines else text
    if any(ord(char) < ord(" ") or "\x7f" <= char <= "\x9f" for char in plain):
        msg = f"the {what} has control characters"
        raise ValueError(msg)
    return encoded


def _numbered(door: int) -> int:
    """Check the number of a door."""
    if door < 1:
        msg = f"the doors are numbered from 1, not {door}"
        raise ValueError(msg)
    return door


def notice_request(
    title: str, text: str, *, number: str, at: datetime, level: NoticeLevel, picture: bytes | None = None
) -> bytes:
    """Build the body of a notice, its picture (a JPEG) after its fields.

    ``at`` is written as it is, without its time zone: the station shows it so. ValueError for what
    does not fit.
    """
    if picture is not None and not (
        len(picture) <= PICTURE_SIZE and picture.startswith(_JPEG_START) and picture.endswith(_JPEG_END)
    ):
        msg = f"the picture must be a whole JPEG of {PICTURE_SIZE // 1024} KiB at most"
        raise ValueError(msg)
    fields = _NOTICE.pack(
        _NOTICE.size,
        *(at.year, at.month, at.day, at.hour, at.minute, at.second),
        _encoded("number", number, NUMBER_SIZE),
        _encoded("title", title, TITLE_SIZE),
        _encoded("text", text, TEXT_SIZE, lines=True),
        level,
        picture is not None,
        len(picture or b""),
    )
    return fields + (picture or b"")


def unlock_request(door: int, *, reason: str, command: DoorCommand = DoorCommand.OPEN) -> bytes:
    """Build the body that opens (or closes) a door of a door station, its first one being 1.

    The device writes the ``reason`` in its record of the unlocking. Only ``OPEN`` and ``CLOSE`` are
    commands of it.
    """
    return _GATEWAY.pack(
        _GATEWAY.size,
        _FIRST_CONTROLLER,
        command,
        _numbered(door) - 1,
        _encoded("reason", reason, REASON_SIZE),
        _MONITORING,
    )


def control_request(door: int, command: DoorCommand) -> bytes:
    """Build the body that opens, closes or holds a door of an access controller, its first one being 1."""
    return _CONTROL.pack(_numbered(door), command)


def ability_request(ability: int, document: bytes = b"") -> bytes:
    """Build the body that asks for an ability; some are narrowed by a document."""
    return struct.pack(">I", ability) + document


# ------------------------------------------------------------------ answers


def _address(body: bytes, at: int) -> str | None:
    """Read an address: the IPv4 one, else the IPv6 one; None when both are zeros, or cut short."""
    field_ = body[at : at + _IPV4_SIZE + _IPV6_SIZE]
    if len(field_) < _IPV4_SIZE + _IPV6_SIZE:
        return None
    ipv4 = ipaddress.IPv4Address(field_[:_IPV4_SIZE][::-1])
    ipv6 = ipaddress.IPv6Address(field_[_IPV4_SIZE:])
    return next((str(address) for address in (ipv4, ipv6) if int(address)), None)


def _unit(body: bytes) -> Unit | None:
    """Read which unit a station is."""
    return Unit.of(body[_UNIT_AT]) if len(body) > _UNIT_AT else None


def read_linked_addresses(body: bytes) -> LinkedAddresses:
    """Read the answer with the addresses a station is linked to; what it lacks is None."""
    unit = _unit(body)
    return LinkedAddresses(
        unit, **{name: _address(body, at) for name, at in _ADDRESSES_AT.get(unit, {}).items()}
    )


def read_station_number(body: bytes) -> StationNumber:
    """Read the answer with the place of a station in the building; what it lacks is None."""
    unit = _unit(body)
    numbers: dict[str, int] = {}
    for place, name in enumerate(_NUMBERS.get(unit, ())):
        at = _FIELDS_AT + 2 * place
        if len(number := body[at : at + 2]) == 2:  # noqa: PLR2004  # whole
            numbers[name] = int.from_bytes(number, "big", signed=name == "floor")
    return StationNumber(unit, body[_AUTOMATIC_AT : _AUTOMATIC_AT + 1] == b"\x01", **numbers)
