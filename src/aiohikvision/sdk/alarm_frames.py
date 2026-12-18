"""The bytes of the alarm channel of port 8000: how it is opened, and the alarms a device sends on it.

Numbers are big-endian. The request is the one Hikvision's SDK (6.1) sends on loopback, byte for byte; the
alarms are read where the SDK reads the fields it hands its caller. Nothing here reads or writes a socket.

A frame of the channel is its length, a number that tells which alarm it is (:class:`AlarmCode`), and the
alarm. Those of a video intercom (:class:`IntercomNotice`, :class:`IntercomRecord`), the events of a device
(:class:`DeviceAlarm`), those of an access controller
(:class:`~aiohikvision.sdk.access_frames.AccessRecord`) and those sent as ISAPI describes them
(:class:`~aiohikvision.sdk.document_frames.DocumentAlarm`) are read; every other one is handed on as it came
(:class:`RawAlarm`). Of who it was, only what a record says opened the door is read (the number of a card, or
of an employee), and it stays out of the ``repr``; names and apartments are never read.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import IntEnum
from typing import Final

from aiohikvision.models.events import EventSource
from aiohikvision.models.logs import DoorOpening, IntercomAlarm
from aiohikvision.sdk.access_frames import AccessRecord, is_access_record, read_access_record
from aiohikvision.sdk.document_frames import DocumentAlarm, read_document
from aiohikvision.services.intercom.access_log import AccessKind


class AlarmCommand(IntEnum):
    """The commands of the alarms."""

    OPEN = 0x00111020
    """Send the alarms over this connection, which stays open (``NET_DVR_SetupAlarmChan_V50``)."""
    EXCHANGE = 0x00010200
    """The session is still in use; without a body, on a connection of its own."""


class AlarmCode(IntEnum):
    """The number of a frame, for the alarms that are read."""

    DEVICE = 0x68
    """An event of the device: motion, an alarm input, a disk (``COMM_ALARM_V30``)."""
    ACCESS = 0x190
    """An event of an access controller (``COMM_ALARM_ACS``)."""
    DOCUMENT = 0x195
    """An event as ISAPI describes it, with its pictures (``COMM_ISAPI_ALARM``)."""
    DOCUMENT_TOO = 0x1A8
    """The same: the SDK hands both on as one."""
    INTERCOM_NOTICE = 0x1AE
    """An alarm or a call of a video intercom (``COMM_ALARM_VIDEO_INTERCOM``)."""
    INTERCOM_RECORD = 0x1AF
    """A door opened, someone identified (``COMM_UPLOAD_VIDEO_INTERCOM_EVENT``)."""


# ----------------------------------------------------------------- opening

_PRIORITY: Final = 1
"""The second of three levels (0 the highest): a device takes a single client of the first."""
_NEW_PLATES: Final = 1
_NEW_FACES: Final = 1
_SUPPORT: Final = 0x8C
"""What the SDK says it supports whatever its caller asks. Bit 1 stays out: it asks for the alarms the
device kept while nobody listened."""
_REAL_TIME: Final = 1
"""Armed in real time: several clients at once, and nothing of before. The other way takes the one place a
device has, and sends what it kept."""

OPEN_REQUEST: Final = struct.pack(
    ">I4BxBBxxxB5x", 20, _PRIORITY, _NEW_PLATES, 0, 0, _NEW_FACES, _SUPPORT, _REAL_TIME
)
"""The body that opens the channel: its size, then how the client wants the alarms."""
PLAIN_OPEN_REQUEST: Final = b""
"""The body for a device without those choices: the SDK sends none unless the login says it has them."""

# ------------------------------------------------------------------ alarms

_FRAME_HEAD: Final = struct.Struct(">II")
"""A frame's length, and its number."""


@dataclass(frozen=True, slots=True)
class RawAlarm:
    """An alarm this library does not read, as it came."""

    code: int
    """The number of the frame: the port's own, not the ``COMM_`` one of the SDK's manual."""
    body: bytes = field(repr=False)
    """What follows it; it may hold a name, a card or a face: never log it."""


_INPUT: Final = 0
_PULSE_INPUT: Final = 23
_TYPES: Final[dict[int, str]] = {
    _INPUT: "io",
    1: "diskfull",
    2: "videoloss",
    3: "vmd",
    4: "diskunformat",
    5: "diskerror",
    6: "tamperdetection",
    7: "videomismatch",
    8: "illaccess",
    9: "badvideo",
    10: "recordingfailure",
    11: "scenechangedetection",
    12: "raidfailure",
    16: "poe",
    19: "audioloss",
    _PULSE_INPUT: "io",
}
"""The events of the SDK's manual (``dwAlarmType``) under the name ISAPI has for them."""

_INPUTS: Final = slice(4, 24)
_CHANNELS: Final = slice(68, 76)
_DISKS: Final = slice(84, 88)
"""Where a device's alarm says which ones it is about: a bit each, the lowest of the first byte first."""
_TYPE_SIZE: Final = 4


@dataclass(frozen=True, slots=True)
class DeviceAlarm:
    """An event of the device. It says when one happens, again and again while it lasts, never its end."""

    number: int
    """Which one, as the SDK's manual numbers it (``dwAlarmType``): 3 is motion."""
    channels: tuple[int, ...] = ()
    """The video channels it is on, from 1."""
    inputs: tuple[int, ...] = ()
    """The alarm inputs it is on, from 1."""
    disks: tuple[int, ...] = ()
    """The disks it is about, from 1."""

    @property
    def type(self) -> str:
        """Its type as ISAPI names it (``vmd``), or ``sdk_alarm_15`` for one ISAPI names otherwise."""
        return _TYPES.get(self.number, f"sdk_alarm_{self.number}")

    @property
    def sources(self) -> tuple[EventSource, ...]:
        """The events of ``hik.events`` it is: one for each channel, or input; on 1 when it names none."""
        places = self.inputs if self.number in (_INPUT, _PULSE_INPUT) else self.channels
        return tuple(EventSource(self.type, place) for place in places or (1,))


class NoticeCode(IntEnum):
    """What an alarm of a video intercom is (``byAlarmType``)."""

    ZONE = 1
    TAMPER = 2
    DURESS = 3
    WRONG_PASSWORD = 4
    DOOR_NOT_OPENED = 5
    DOOR_NOT_CLOSED = 6
    SOS = 7
    CALL_REQUEST = 8
    LOCK_FINGERPRINT_DURESS = 9
    LOCK_PASSWORD_DURESS = 10
    LOCK_FORCED = 11
    LOCK_LOCKED = 12
    LOCK_LOW_BATTERY = 13
    BLOCKLIST = 14
    """Someone of the block list came."""
    LOCK_DISCONNECTED = 15
    MODULE_TAMPER = 16
    """The secure door control unit opened or taken off."""
    RINGING = 17
    """The call button was pressed: the door station rings."""
    CALL_DISMISSED = 18
    """The call ended before anyone answered it."""
    SOS_CANCELLED = 19
    NO_MASK = 20
    FIRE_INPUT = 21
    FIRE_INPUT_RESTORED = 22
    FORCED_OPEN = 23
    """The door opened by force. A DS-KV6124 (V3.9.0) sent it, naming the input, about a second after each
    of its two door contacts opened; never as one closed, nor for an opening shorter than that:
    :class:`~aiohikvision.sdk.contacts.DoorContacts` pairs the two. A DS-KD8003 (V3.7.3) with no contact
    wired to its input sends it after every opening of its door."""
    TOILET = 24
    """The alarm of a toilet for the disabled."""
    TOILET_CANCELLED = 25
    DRESSING = 26
    """The reminder of a dressing room."""
    FACE_TEMPERATURE = 27
    DRESSING_CANCELLED = 28


_NAMED_ALARMS: Final = 13
"""The codes up to this one have a member of the same name in :class:`IntercomAlarm`."""
_WITH_A_DOOR: Final = frozenset(
    {NoticeCode.DOOR_NOT_OPENED, NoticeCode.DOOR_NOT_CLOSED, NoticeCode.FORCED_OPEN}
)
_ACCESS_OF_NOTICE: Final[dict[int, AccessKind]] = {
    NoticeCode.TAMPER: AccessKind.TAMPER,
    NoticeCode.DURESS: AccessKind.DURESS,
    NoticeCode.DOOR_NOT_CLOSED: AccessKind.NOT_CLOSED,
    NoticeCode.SOS: AccessKind.PANIC_BUTTON,
    NoticeCode.MODULE_TAMPER: AccessKind.MODULE_TAMPER,
    NoticeCode.FIRE_INPUT: AccessKind.FIRE_INPUT,
    NoticeCode.FORCED_OPEN: AccessKind.FORCED_OPEN,
}


@dataclass(frozen=True, slots=True)
class IntercomNotice:
    """An alarm of a video intercom, or a step of its call.

    Look at its ``time``: a DS-KD8003 (V3.7.3) also sends some of hours ago.
    """

    code: int
    """Which one, as it came: a :class:`NoticeCode`, or a number this library does not know."""
    time: datetime | None = None
    """When, by the device's clock read as UTC (it gives no zone); None when it gives no valid time."""
    station: str = ""
    """The number of the station it is about (``10010100000``): which one rings."""
    door: int | None = None
    """The door, from 1; None for an alarm that is not a door's."""
    zone: int | None = None
    """The alarm zone, from 1; None for another alarm than ``ZONE``."""
    zone_type: int | None = None
    """What is wired to the zone: 0 a panic button, 1 a door contact, 2 smoke, 3 and 4 infrared (active,
    passive), 11 gas, 21 a doorbell."""

    @property
    def alarm(self) -> IntercomAlarm:
        """The alarm as the device's log names it; ``OTHER`` for those the log has no name for."""
        if not 0 < self.code <= _NAMED_ALARMS:
            return IntercomAlarm.OTHER
        return IntercomAlarm[NoticeCode(self.code).name]

    @property
    def access(self) -> AccessKind | None:
        """The access event it is; None for one that is none, as a call."""
        return _ACCESS_OF_NOTICE.get(self.code)


class RecordCode(IntEnum):
    """What a record of a video intercom is (``byEventType``)."""

    UNLOCKED = 1
    """A door was opened."""
    NOTICE_READ = 2
    """A notice was read on an indoor station."""
    AUTHENTICATED = 3
    """Someone was identified, or refused."""
    PLATE = 4
    """A licence plate was read."""
    ILLEGAL_CARD = 5
    """A card the device does not know was shown."""
    CARD_ISSUED = 6
    """A card was registered at the door station."""
    MASK = 7
    """Whether someone wears a mask."""
    DOOR_CONTACT = 8
    """The contact of a door changed: :attr:`IntercomRecord.door_open` says how. It names no door."""


_OPENINGS: Final[dict[int, DoorOpening]] = {
    1: DoorOpening.PASSWORD,
    2: DoorOpening.DURESS,
    3: DoorOpening.CARD,
    4: DoorOpening.RESIDENT,
    5: DoorOpening.MANAGEMENT_CENTER,
}
_FACE_OPENING: Final = 8
_FINGERPRINT_OPENING: Final = 9
_ACCESS_OF_OPENING: Final[dict[int, AccessKind]] = {
    1: AccessKind.PASSWORD,
    2: AccessKind.DURESS,
    3: AccessKind.CARD,
    4: AccessKind.INDOOR_STATION,
    5: AccessKind.REMOTE,
    _FACE_OPENING: AccessKind.FACE,
    _FINGERPRINT_OPENING: AccessKind.FINGERPRINT,
}
"""The ways to open a door (``byUnlockType``) with a kind; 6 (Bluetooth) and 7 (a QR code) have none."""
_DOOR_OPEN_OF_CONTACT: Final[dict[int, bool]] = {1: True, 2: False}
"""What the value of a door contact says, as a DS-KV6124 (V3.9.0) sent it: 1 as a door opened, 2 as it
closed."""


@dataclass(frozen=True, slots=True)
class IntercomRecord:
    """Something a video intercom writes down: a door opened, someone identified, a card shown.

    Look at its ``time``: a DS-KD8003 (V3.7.3) also sent the opening of a door of the day before. A card that
    opens a door brings two: ``AUTHENTICATED``, then ``UNLOCKED``.
    """

    code: int
    """Which one, as it came: a :class:`RecordCode`, or a number this library does not know."""
    time: datetime | None = None
    """When, by the device's clock read as UTC (it gives no zone); None when it gives no valid time."""
    station: str = ""
    """The number of the station it is about (``10010100000``)."""
    door: int | None = None
    """The door that was opened, from 1; None for another record, a door contact's included: a DS-KV6124
    (V3.9.0) sent the same for either of its two inputs, with nothing where an unlock keeps its door.
    :class:`~aiohikvision.sdk.contacts.DoorContacts` names it from ``FORCED_OPEN``, as it opens."""
    method: int | None = None
    """How it was opened (``byUnlockType``), as it came; None for another record."""
    recognized: bool | None = None
    """Whether the person was let through; None for another record than ``AUTHENTICATED``, or unsaid."""
    contact: int | None = None
    """The state of the door's contact, as it came (:attr:`door_open` reads it); None for another record. A
    DS-KV6124 (V3.9.0) sent 1 as a door opened and 2 as it closed, for each of its two inputs; a DS-KD8003
    (V3.7.3) sent 1 as its door opened by card, with no contact wired to its input."""
    source: str = field(default="", repr=False)
    """What opened the door, was identified or shown, as the device writes it: the number of a card, or of an
    employee for a face without one, or the reason given for an opening from afar. It tells who it was: do
    not log it."""
    picture: bytes | None = field(default=None, repr=False)
    """The picture taken then, most often a JPEG of who was there; None without one."""

    @property
    def opening(self) -> DoorOpening | None:
        """How the door was opened, as the device's log names it; None when none was."""
        return None if self.method is None else _OPENINGS.get(self.method, DoorOpening.OTHER)

    @property
    def access(self) -> AccessKind | None:
        """The access event it is; None for another record, and for an opening without a kind of its own."""
        return None if self.method is None else _ACCESS_OF_OPENING.get(self.method)

    @property
    def door_open(self) -> bool | None:
        """Whether the door's contact says it is open; None for another record, or a value not seen yet."""
        if self.code != RecordCode.DOOR_CONTACT or self.contact is None:
            return None
        return _DOOR_OPEN_OF_CONTACT.get(self.contact)


PortAlarm = DeviceAlarm | IntercomNotice | IntercomRecord | AccessRecord | DocumentAlarm | RawAlarm
"""Anything the alarm channel brings."""

# ----------------------------------------------------------------- reading

INTERCOM_SIZE: Final = 560
"""Bytes of an intercom's alarm or record, which its first two say too: the SDK drops one that says
less. A picture comes after them."""
_TIME: Final = struct.Struct(">HBBBBB")
_TIME_AT: Final = 4
_STATION: Final = slice(12, 44)
_KIND_AT: Final = 44
_DETAILS_AT: Final = 48
"""Where what depends on the kind of alarm or record starts."""
_ZONE: Final = struct.Struct(">IB")
_ZONE_AT: Final = 80
_NOTICE_LOCK_AT: Final = 304
_RECORD_LOCK_AT: Final = 92
_SOURCE_SIZE: Final = 32
_SOURCE_AT: Final[dict[int, int]] = {
    RecordCode.UNLOCKED: 52,
    RecordCode.AUTHENTICATED: 52,
    RecordCode.ILLEGAL_CARD: 48,
    RecordCode.CARD_ISSUED: 48,
}
"""Where each record has what it is about."""
_PICTURE_SIZE_AT: Final = 84
_PASSED: Final[dict[int, bool]] = {1: True, 2: False}
"""The result of an identification (``byAuthResult``)."""
_WITH_A_PICTURE: Final = frozenset({RecordCode.UNLOCKED, RecordCode.AUTHENTICATED})


def _numbers(bits: bytes) -> tuple[int, ...]:
    """List the bits that are set, from 1."""
    value = int.from_bytes(bits, "little")
    return tuple(place + 1 for place in range(value.bit_length()) if value >> place & 1)


def _read_time(body: bytes) -> datetime | None:
    """Read when it happened; None for what is no date."""
    year, month, day, hour, minute, second = _TIME.unpack_from(body, _TIME_AT)
    try:
        return datetime(year, month, day, hour, minute, second, tzinfo=UTC)
    except ValueError:
        return None


def _read_number(body: bytes, at: int, size: int) -> int:
    """Read a number of some bytes."""
    return int.from_bytes(body[at : at + size], "big")


def _read_text(field_: bytes) -> str:
    """Read a text, up to its first zero."""
    return field_.partition(b"\0")[0].decode(errors="replace")


def _read_source(body: bytes, code: int) -> str:
    """Read what a record is about; empty for one that does not say."""
    at = _SOURCE_AT.get(code)
    return "" if at is None else _read_text(body[at : at + _SOURCE_SIZE])


def _read_device_alarm(body: bytes) -> DeviceAlarm:
    """Read an event of the device; what a short one leaves out is empty."""
    return DeviceAlarm(
        _read_number(body, 0, _TYPE_SIZE),
        channels=_numbers(body[_CHANNELS]),
        inputs=_numbers(body[_INPUTS]),
        disks=_numbers(body[_DISKS]),
    )


def _read_notice(body: bytes) -> IntercomNotice:
    """Read an alarm of a video intercom."""
    code = body[_KIND_AT]
    zone, zone_type = _ZONE.unpack_from(body, _ZONE_AT) if code == NoticeCode.ZONE else (None, None)
    return IntercomNotice(
        code,
        _read_time(body),
        _read_text(body[_STATION]),
        door=_read_number(body, _NOTICE_LOCK_AT, 2) + 1 if code in _WITH_A_DOOR else None,
        zone=None if zone is None else zone + 1,
        zone_type=zone_type,
    )


def _read_picture(body: bytes) -> bytes | None:
    """Take the picture after a record; None without one, or when it was cut."""
    size = _read_number(body, _PICTURE_SIZE_AT, 4)
    picture = body[INTERCOM_SIZE : INTERCOM_SIZE + size]
    return picture if picture and len(picture) == size else None


def _read_record(body: bytes) -> IntercomRecord:
    """Read a record of a video intercom."""
    code, first = body[_KIND_AT], body[_DETAILS_AT]
    unlocked = code == RecordCode.UNLOCKED
    return IntercomRecord(
        code,
        _read_time(body),
        _read_text(body[_STATION]),
        door=_read_number(body, _RECORD_LOCK_AT, 2) + 1 if unlocked else None,
        method=first if unlocked else None,
        recognized=_PASSED.get(first) if code == RecordCode.AUTHENTICATED else None,
        contact=first if code == RecordCode.DOOR_CONTACT else None,
        source=_read_source(body, code),
        picture=_read_picture(body) if code in _WITH_A_PICTURE else None,
    )


def read_alarm(frame: bytes) -> PortAlarm | None:
    """Read a frame of the channel, its length included; None for one that only keeps it open.

    It never raises: an alarm that is unknown, or too short to be what it says, is a :class:`RawAlarm`.
    """
    body = frame[_FRAME_HEAD.size :]
    code = _FRAME_HEAD.unpack_from(frame)[1] if body else 0
    if not code:
        return None
    if code == AlarmCode.DEVICE and len(body) >= _TYPE_SIZE:
        return _read_device_alarm(body)
    if code == AlarmCode.INTERCOM_NOTICE and len(body) >= INTERCOM_SIZE:
        return _read_notice(body)
    if code == AlarmCode.INTERCOM_RECORD and len(body) >= INTERCOM_SIZE:
        return _read_record(body)
    if code == AlarmCode.ACCESS and is_access_record(body):
        return read_access_record(body)
    document = read_document(body) if code in (AlarmCode.DOCUMENT, AlarmCode.DOCUMENT_TOO) else None
    return document or RawAlarm(code, body)


__all__ = [
    "INTERCOM_SIZE",
    "OPEN_REQUEST",
    "PLAIN_OPEN_REQUEST",
    "AccessRecord",
    "AlarmCode",
    "AlarmCommand",
    "DeviceAlarm",
    "DocumentAlarm",
    "IntercomNotice",
    "IntercomRecord",
    "NoticeCode",
    "PortAlarm",
    "RawAlarm",
    "RecordCode",
    "read_alarm",
]
