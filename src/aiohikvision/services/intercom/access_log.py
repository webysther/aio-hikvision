# Copyright (c) 2026 yannik2480, MIT License
"""Access control event log of door stations and access controllers.

Door stations like the DS-KD8003 keep tamper alarms, door and access events in their access
event log and do not push them over the event stream. Their own web interface reads that log
every few seconds; the integration does the same and hands each new entry on as a frame.

What a door's entry says is a :class:`DoorEvent`, and :class:`DoorState` is what the entries
add up to: whether the door is open, whether its lock is, and whether it is held open or
closed. The log also keeps what is done to the device (the DS-KD8003 writes "remote: get
status" each time its status is read), so the newest entries are often not about a door:
:meth:`AccessLog.latest` asks the device for one code at a time instead.
"""

from __future__ import annotations

import asyncio
import json
import math
import re
import uuid
from collections import Counter
from collections.abc import Collection
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from typing import Any, Final, NamedTuple
from weakref import WeakKeyDictionary

from aiohikvision.errors import HikvisionError
from aiohikvision.isapi.wire.faults import DeviceRejected, Forbidden, NotIsapi, Unsupported
from aiohikvision.isapi.wire.feed import FeedFrame
from aiohikvision.isapi.wire.link import IsapiLink
from aiohikvision.models._coded import CodedEnum, coded
from aiohikvision.parsers.acs_codes import AcsAlarm, AcsCode, AcsEvent, acs_code

SEARCH_PATH = "/ISAPI/AccessControl/AcsEvent?format=json"
PAGE = 30
MAX_PAGES = 10  # most entries read per poll: 300
LATEST_LIMIT: Final = PAGE * MAX_PAGES
"""The most entries of one event :meth:`AccessLog.latest` reads, unless told otherwise."""
SAME_EVENT: Final = timedelta(seconds=5)
"""How far apart the log and the stream may stamp one event, by the same clock of the device."""
LOG_DELAY: Final = 0.3
"""Seconds the device may take to write an event in its log after it posted it."""
# The whole log: devices refuse a search without a period.
_START, _END = "2000-01-01T00:00:00", "2037-12-31T23:59:59"


@dataclass(frozen=True, slots=True)
class SearchForm:
    """How a device takes a search of its log: with a period or without, its minor asked for or not."""

    period: bool = True
    """Whether the search names a period (``startTime``, ``endTime``): the whole log."""
    minor: bool = True
    """Whether the device is asked for the minor; False: for the major alone, the minor kept here."""


SEARCH_FORMS: Final = (
    SearchForm(),
    SearchForm(period=False),
    SearchForm(minor=False),
    SearchForm(period=False, minor=False),
)
"""The forms tried in turn when a device refuses a search naming its ``minor``; the first that works is
kept for the link. Through port 8000, a DS-KV6124 (V3.9.0) refused so a search with a period for the
code of a door contact, which its owner's own reader searched over HTTP without a period
(Hikvision-Addons issue #402): which of the two it refuses was not told apart (aiohikvision #2)."""
_REFUSED_MINOR: Final = re.compile(r"\bminor\b", re.IGNORECASE)
"""What a device says (``errorMsg``) when it refuses the minor of a search, or its form."""
_FORM_OF: WeakKeyDictionary[object, SearchForm] = WeakKeyDictionary()
"""The form each link's device took, once it refused the first one."""


class _Page(NamedTuple):
    """A page of a search of the log."""

    total: int
    """How many entries match, as the device counts them: those of the major, when asked for it alone."""
    entries: list[dict[str, Any]]
    """The entries of the page that match."""
    read: int
    """How many entries the page held, before its minor was kept here."""


# The major codes of the access control event list: alarms, what was done to the device, and events.
ALARM: Final = 1
OPERATION: Final = 3
EVENT: Final = 5


@coded(
    UNLOCKED=1,
    LOCKED=2,
    OPENED=3,
    CLOSED=4,
    FORCED_OPEN=5,
    OPEN_TOO_LONG=6,
    EXIT_BUTTON_PRESSED=7,
    EXIT_BUTTON_RELEASED=8,
    ALWAYS_OPEN_BEGIN=9,
    ALWAYS_OPEN_END=10,
    ALWAYS_CLOSED_BEGIN=11,
    ALWAYS_CLOSED_END=12,
    LOCK_OPEN_TOO_LONG=13,
    REMOTE_OPEN=14,
    REMOTE_CLOSE=15,
    REMOTE_ALWAYS_OPEN=16,
    REMOTE_ALWAYS_CLOSED=17,
    ABNORMALLY_UNLOCKED=18,
    NOT_CLOSED=19,
    UNLOCK_RECORDED=20,
    NOT_OPENED=21,
    FIRE_ALWAYS_OPEN_BEGIN=22,
    FIRE_ALWAYS_OPEN_END=23,
    MONITOR_OPEN=24,
    PASSWORD_OPEN=25,
    LOCK_INPUT_SHORT_CIRCUIT=26,
    LOCK_INPUT_BROKEN_CIRCUIT=27,
    LOCK_INPUT_EXCEPTION=28,
    CONTACT_INPUT_SHORT_CIRCUIT=29,
    CONTACT_INPUT_BROKEN_CIRCUIT=30,
    CONTACT_INPUT_EXCEPTION=31,
    EXIT_BUTTON_INPUT_SHORT_CIRCUIT=32,
    EXIT_BUTTON_INPUT_BROKEN_CIRCUIT=33,
    EXIT_BUTTON_INPUT_EXCEPTION=34,
)
class DoorEvent(CodedEnum):
    """What an entry of the access log says happened to a door."""

    UNLOCKED = "unlocked"
    """Its lock opened."""
    LOCKED = "locked"
    """Its lock closed."""
    OPENED = "opened"
    """Its door contact opened."""
    CLOSED = "closed"
    """Its door contact closed."""
    FORCED_OPEN = "forced_open"
    """Opened while locked."""
    OPEN_TOO_LONG = "open_too_long"
    """Left open past its time."""
    EXIT_BUTTON_PRESSED = "exit_button_pressed"
    """Its exit button was pressed."""
    EXIT_BUTTON_RELEASED = "exit_button_released"
    """Its exit button was released."""
    ALWAYS_OPEN_BEGIN = "always_open_begin"
    """Held open by its schedule."""
    ALWAYS_OPEN_END = "always_open_end"
    """No longer held open by its schedule."""
    ALWAYS_CLOSED_BEGIN = "always_closed_begin"
    """Held closed by its schedule."""
    ALWAYS_CLOSED_END = "always_closed_end"
    """No longer held closed by its schedule."""
    LOCK_OPEN_TOO_LONG = "lock_open_too_long"
    """Its lock left open past its time."""
    REMOTE_OPEN = "remote_open"
    """Opened from afar (ISAPI, an app, an indoor station)."""
    REMOTE_CLOSE = "remote_close"
    """Back to normal from afar."""
    REMOTE_ALWAYS_OPEN = "remote_always_open"
    """Held open from afar."""
    REMOTE_ALWAYS_CLOSED = "remote_always_closed"
    """Held closed from afar."""
    ABNORMALLY_UNLOCKED = "abnormally_unlocked"
    """Its lock opened in an unexpected way."""
    NOT_CLOSED = "not_closed"
    """Its contact still open a while after the lock closed."""
    UNLOCK_RECORDED = "unlock_recorded"
    """The device reports an unlocking (who, when)."""
    NOT_OPENED = "not_opened"
    """The lock opened and the door did not."""
    FIRE_ALWAYS_OPEN_BEGIN = "fire_always_open_begin"
    """Held open by the fire relay."""
    FIRE_ALWAYS_OPEN_END = "fire_always_open_end"
    """The fire relay recovered: back to normal."""
    MONITOR_OPEN = "monitor_open"
    """Opened from an indoor station."""
    PASSWORD_OPEN = "password_open"
    """Opened with the public password."""
    LOCK_INPUT_SHORT_CIRCUIT = "lock_input_short_circuit"
    """The wire of its lock's input shorted."""
    LOCK_INPUT_BROKEN_CIRCUIT = "lock_input_broken_circuit"
    """The wire of its lock's input cut."""
    LOCK_INPUT_EXCEPTION = "lock_input_exception"
    """Its lock's input faulty otherwise."""
    CONTACT_INPUT_SHORT_CIRCUIT = "contact_input_short_circuit"
    """The wire of its door contact shorted."""
    CONTACT_INPUT_BROKEN_CIRCUIT = "contact_input_broken_circuit"
    """The wire of its door contact cut."""
    CONTACT_INPUT_EXCEPTION = "contact_input_exception"
    """Its door contact's input faulty otherwise."""
    EXIT_BUTTON_INPUT_SHORT_CIRCUIT = "exit_button_input_short_circuit"
    """The wire of its exit button shorted."""
    EXIT_BUTTON_INPUT_BROKEN_CIRCUIT = "exit_button_input_broken_circuit"
    """The wire of its exit button cut."""
    EXIT_BUTTON_INPUT_EXCEPTION = "exit_button_input_exception"
    """Its exit button's input faulty otherwise."""

    @classmethod
    def of(cls, major: int | None, minor: int | None) -> DoorEvent | None:
        """Return what a code of the access log says about a door; None when it is no door's."""
        return _DOOR_CODES.get((major, minor)) if major is not None and minor is not None else None

    @property
    def major(self) -> int:
        """Return the major code of the event in the access log."""
        return _CODE_OF[self][0]

    @property
    def minor(self) -> int:
        """Return the minor code of the event in the access log."""
        return _CODE_OF[self][1]


# Codes of the access control event list, as the table a DS-KD8003's web interface serves
# names them (DEVICES.md, Door stations: measured; the values of the Hikvision SDK's headers).
_DOOR_CODES: Final[dict[tuple[int, int], DoorEvent]] = {
    (EVENT, 0x13): DoorEvent.ALWAYS_OPEN_BEGIN,
    (EVENT, 0x14): DoorEvent.ALWAYS_OPEN_END,
    (EVENT, 0x15): DoorEvent.UNLOCKED,
    (EVENT, 0x16): DoorEvent.LOCKED,
    (EVENT, 0x17): DoorEvent.EXIT_BUTTON_PRESSED,
    (EVENT, 0x18): DoorEvent.EXIT_BUTTON_RELEASED,
    (EVENT, 0x19): DoorEvent.OPENED,
    (EVENT, 0x1A): DoorEvent.CLOSED,
    (EVENT, 0x1B): DoorEvent.FORCED_OPEN,
    (EVENT, 0x1C): DoorEvent.OPEN_TOO_LONG,
    (EVENT, 0x1F): DoorEvent.ALWAYS_CLOSED_BEGIN,
    (EVENT, 0x20): DoorEvent.ALWAYS_CLOSED_END,
    (EVENT, 0x34): DoorEvent.FIRE_ALWAYS_OPEN_BEGIN,
    (EVENT, 0x35): DoorEvent.FIRE_ALWAYS_OPEN_END,
    (EVENT, 0x53): DoorEvent.LOCK_INPUT_SHORT_CIRCUIT,
    (EVENT, 0x54): DoorEvent.LOCK_INPUT_BROKEN_CIRCUIT,
    (EVENT, 0x55): DoorEvent.LOCK_INPUT_EXCEPTION,
    (EVENT, 0x56): DoorEvent.CONTACT_INPUT_SHORT_CIRCUIT,
    (EVENT, 0x57): DoorEvent.CONTACT_INPUT_BROKEN_CIRCUIT,
    (EVENT, 0x58): DoorEvent.CONTACT_INPUT_EXCEPTION,
    (EVENT, 0x59): DoorEvent.EXIT_BUTTON_INPUT_SHORT_CIRCUIT,
    (EVENT, 0x5A): DoorEvent.EXIT_BUTTON_INPUT_BROKEN_CIRCUIT,
    (EVENT, 0x5B): DoorEvent.EXIT_BUTTON_INPUT_EXCEPTION,
    (EVENT, 0x5C): DoorEvent.ABNORMALLY_UNLOCKED,
    (EVENT, 0x5D): DoorEvent.LOCK_OPEN_TOO_LONG,
    (EVENT, 0xCC): DoorEvent.MONITOR_OPEN,
    (EVENT, 0xD6): DoorEvent.UNLOCK_RECORDED,
    (EVENT, 0xD7): DoorEvent.NOT_OPENED,
    (EVENT, 0xD8): DoorEvent.NOT_CLOSED,
    (EVENT, 0xE5): DoorEvent.PASSWORD_OPEN,
    (OPERATION, 0x400): DoorEvent.REMOTE_OPEN,
    (OPERATION, 0x401): DoorEvent.REMOTE_CLOSE,
    (OPERATION, 0x402): DoorEvent.REMOTE_ALWAYS_OPEN,
    (OPERATION, 0x403): DoorEvent.REMOTE_ALWAYS_CLOSED,
}
_CODE_OF: Final[dict[DoorEvent, tuple[int, int]]] = {event: code for code, event in _DOOR_CODES.items()}

# The raw type and state of each door event's frame: a pair shares a type (open, then closed).
_DOOR_FRAMES: Final[dict[DoorEvent, tuple[str, str]]] = {
    DoorEvent.UNLOCKED: ("door_unlocked", "active"),
    DoorEvent.LOCKED: ("door_unlocked", "inactive"),
    DoorEvent.OPENED: ("door_open", "active"),
    DoorEvent.CLOSED: ("door_open", "inactive"),
    DoorEvent.FORCED_OPEN: ("door_forced_open", "active"),
    DoorEvent.OPEN_TOO_LONG: ("door_open_too_long", "active"),
    DoorEvent.EXIT_BUTTON_PRESSED: ("exit_button", "active"),
    DoorEvent.EXIT_BUTTON_RELEASED: ("exit_button", "inactive"),
    DoorEvent.ALWAYS_OPEN_BEGIN: ("door_always_open", "active"),
    DoorEvent.ALWAYS_OPEN_END: ("door_always_open", "inactive"),
    DoorEvent.ALWAYS_CLOSED_BEGIN: ("door_always_closed", "active"),
    DoorEvent.ALWAYS_CLOSED_END: ("door_always_closed", "inactive"),
    DoorEvent.LOCK_OPEN_TOO_LONG: ("lock_open_too_long", "active"),
    DoorEvent.REMOTE_OPEN: ("remote_open_door", "active"),
    DoorEvent.REMOTE_CLOSE: ("remote_close_door", "active"),
    DoorEvent.REMOTE_ALWAYS_OPEN: ("remote_always_open_door", "active"),
    DoorEvent.REMOTE_ALWAYS_CLOSED: ("remote_always_close_door", "active"),
    DoorEvent.ABNORMALLY_UNLOCKED: ("door_abnormally_unlocked", "active"),
    DoorEvent.NOT_CLOSED: ("door_not_closed", "active"),
    DoorEvent.UNLOCK_RECORDED: ("door_unlock_recorded", "active"),
    DoorEvent.NOT_OPENED: ("door_not_opened", "active"),
    DoorEvent.FIRE_ALWAYS_OPEN_BEGIN: ("door_fire_always_open", "active"),
    DoorEvent.FIRE_ALWAYS_OPEN_END: ("door_fire_always_open", "inactive"),
    DoorEvent.MONITOR_OPEN: ("monitor_open_door", "active"),
    DoorEvent.PASSWORD_OPEN: ("password_open_door", "active"),
    DoorEvent.LOCK_INPUT_SHORT_CIRCUIT: ("lock_input_short_circuit", "active"),
    DoorEvent.LOCK_INPUT_BROKEN_CIRCUIT: ("lock_input_broken_circuit", "active"),
    DoorEvent.LOCK_INPUT_EXCEPTION: ("lock_input_exception", "active"),
    DoorEvent.CONTACT_INPUT_SHORT_CIRCUIT: ("door_contact_input_short_circuit", "active"),
    DoorEvent.CONTACT_INPUT_BROKEN_CIRCUIT: ("door_contact_input_broken_circuit", "active"),
    DoorEvent.CONTACT_INPUT_EXCEPTION: ("door_contact_input_exception", "active"),
    DoorEvent.EXIT_BUTTON_INPUT_SHORT_CIRCUIT: ("exit_button_input_short_circuit", "active"),
    DoorEvent.EXIT_BUTTON_INPUT_BROKEN_CIRCUIT: ("exit_button_input_broken_circuit", "active"),
    DoorEvent.EXIT_BUTTON_INPUT_EXCEPTION: ("exit_button_input_exception", "active"),
}


@coded(NORMAL=1, ALWAYS_OPEN=2, ALWAYS_CLOSED=3)
class DoorMode(CodedEnum):
    """Whether a door follows its lock, or is held open or closed."""

    NORMAL = "normal"
    ALWAYS_OPEN = "always_open"
    ALWAYS_CLOSED = "always_closed"


_MODE_AFTER: Final[dict[DoorEvent, DoorMode]] = {
    DoorEvent.ALWAYS_OPEN_BEGIN: DoorMode.ALWAYS_OPEN,
    DoorEvent.FIRE_ALWAYS_OPEN_BEGIN: DoorMode.ALWAYS_OPEN,
    DoorEvent.FIRE_ALWAYS_OPEN_END: DoorMode.NORMAL,
    DoorEvent.REMOTE_ALWAYS_OPEN: DoorMode.ALWAYS_OPEN,
    DoorEvent.ALWAYS_CLOSED_BEGIN: DoorMode.ALWAYS_CLOSED,
    DoorEvent.REMOTE_ALWAYS_CLOSED: DoorMode.ALWAYS_CLOSED,
    DoorEvent.ALWAYS_OPEN_END: DoorMode.NORMAL,
    DoorEvent.ALWAYS_CLOSED_END: DoorMode.NORMAL,
    DoorEvent.REMOTE_CLOSE: DoorMode.NORMAL,
}


@dataclass(frozen=True, slots=True)
class DoorState:
    """What a door's entries add up to; None where no entry has said it yet."""

    open: bool | None = None
    """Whether its door contact says the door is open."""
    unlocked: bool | None = None
    """Whether its lock is unlocked."""
    mode: DoorMode | None = None
    """Whether the door follows its lock, or is held open or closed."""

    def after(self, event: DoorEvent) -> DoorState:
        """Return the state once an event happened; events that change nothing keep it."""
        if event in (DoorEvent.OPENED, DoorEvent.FORCED_OPEN, DoorEvent.OPEN_TOO_LONG, DoorEvent.NOT_CLOSED):
            return replace(self, open=True)
        if event in (DoorEvent.CLOSED, DoorEvent.NOT_OPENED):
            return replace(self, open=False)
        if event is DoorEvent.UNLOCKED:
            return replace(self, unlocked=True)
        if event is DoorEvent.LOCKED:
            return replace(self, unlocked=False)
        if (mode := _MODE_AFTER.get(event)) is not None:
            return replace(self, mode=mode)
        return self


# The events that settle a door's state, each searched for when the state is seeded.
SEED_EVENTS: Final = (
    DoorEvent.OPENED,
    DoorEvent.CLOSED,
    DoorEvent.UNLOCKED,
    DoorEvent.LOCKED,
    DoorEvent.ALWAYS_OPEN_BEGIN,
    DoorEvent.ALWAYS_OPEN_END,
    DoorEvent.ALWAYS_CLOSED_BEGIN,
    DoorEvent.ALWAYS_CLOSED_END,
    DoorEvent.REMOTE_ALWAYS_OPEN,
    DoorEvent.REMOTE_ALWAYS_CLOSED,
    DoorEvent.REMOTE_CLOSE,
    DoorEvent.FIRE_ALWAYS_OPEN_BEGIN,
    DoorEvent.FIRE_ALWAYS_OPEN_END,
)


def door_event_of(frame: FeedFrame) -> DoorEvent | None:
    """Return what a frame of the access log says about a door; None when it is no door's."""
    return DoorEvent.of(_to_int(frame.extra.get("major")), _to_int(frame.extra.get("minor")))


# (major, minor) -> (raw type, state). Codes of the Hikvision access control event list.
_KNOWN: dict[tuple[int, int], tuple[str, str]] = {
    (1, 0x400): ("zone_short_circuit", "active"),
    (1, 0x401): ("zone_broken_circuit", "active"),
    (1, 0x402): ("zone_exception", "active"),
    (1, 0x403): ("zone_restored", "inactive"),
    (1, 0x404): ("tamper", "active"),  # device opened or taken off the wall
    (1, 0x405): ("tamper", "inactive"),
    (1, 0x406): ("tamper", "active"),  # card reader opened
    (1, 0x407): ("tamper", "inactive"),
    (1, 0x408): ("tamper", "active"),  # case sensor
    (1, 0x409): ("tamper", "inactive"),
    (1, 0x40A): ("duress_alarm", "active"),
    (2, 0x27): ("nicbroken", "active"),
    (5, 0x25): ("doorbell", "active"),  # 0x26 is a fingerprint match, not the doorbell
    **{code: _DOOR_FRAMES[event] for code, event in _DOOR_CODES.items()},
}


def frame_from_entry(info: dict[str, Any]) -> FeedFrame | None:
    """One log entry as a frame; unnamed codes keep their numbers (``acs_5_75``).

    ``extra["minor_name"]`` names the code (``face_verify_pass``,
    :mod:`aiohikvision.parsers.acs_codes`), whatever its raw type; None for a code without a
    name there. The raw type of a code without one stays its numbers, which consumers match on.
    """
    major, minor = _to_int(info.get("major")), _to_int(info.get("minor"))
    if major is None or minor is None:
        return None
    raw_type, state = _KNOWN.get((major, minor), (f"acs_{major}_{minor}", "active"))
    return FeedFrame(
        raw_type=raw_type,
        state=state,
        device_time=_device_clock(info.get("time")),
        description=f"major {major}, minor {minor}",
        extra={
            "via": "access_log",
            "major": major,
            "minor": minor,
            "serial": _to_int(info.get("serialNo")),
            "door": _door_of(info),
            "minor_name": _minor_name(acs_code(major, minor)),
        },
    )


def _minor_name(code: AcsCode | None) -> str | None:
    """Return a code's name in lower case (``face_verify_pass``); None for an unnamed one."""
    return code.name.lower() if code is not None else None


class AccessKind(StrEnum):
    """What an entry of the access log tells a person: how a door opened, or an alarm."""

    CARD = "card"
    """Opened with a valid card."""
    PASSWORD = "password"
    """Opened with the public password."""
    EXIT_BUTTON = "exit_button"
    """Its exit button pressed."""
    REMOTE = "remote"
    """Opened from afar (ISAPI, an app)."""
    INDOOR_STATION = "indoor_station"
    """Opened from an indoor station."""
    HELD_OPEN = "held_open"
    """Held open (remotely, by its schedule or the fire relay)."""
    FORCED_OPEN = "forced_open"
    """Opened while locked."""
    NOT_CLOSED = "not_closed"
    """Its door contact still open a while after it opened."""
    OPEN_TOO_LONG = "open_too_long"
    """It, or its lock, open past its time."""
    TAMPER = "tamper"
    """The device opened or taken off the wall."""
    FACE = "face"
    """Let through by a face, alone or with an employee number, a card, a fingerprint or a password."""
    FINGERPRINT = "fingerprint"
    """Let through by a fingerprint, alone or with a card, an employee number or a password."""
    DURESS = "duress"
    """Opened under duress, a hijacking: with a duress card, code or finger."""
    PANIC_BUTTON = "panic_button"
    """Its panic (emergency) button pressed."""
    FIRE_INPUT = "fire_input"
    """Its fire input triggered: the wire of the fire alarm shorted or cut."""
    FIRE_BUTTON = "fire_button"
    """Its fire button pressed."""
    MODULE_TAMPER = "module_tamper"
    """Its secure door control unit opened or taken off."""
    CARD_FAILURES = "card_failures"
    """Too many failed card attempts in a row."""


# A valid card (major 5, minor 0x01): an access, not a door's event (who it was stays out).
VALID_CARD: Final = (EVENT, AcsEvent.LEGAL_CARD_PASS.value)
# The passes of a face or a fingerprint, each its kind (who it was stays out).
_KIND_OF_PASS: Final[dict[tuple[int, int], AccessKind]] = {
    **{
        (EVENT, code.value): AccessKind.FACE
        for code in (
            AcsEvent.FACE_VERIFY_PASS,
            AcsEvent.EMPLOYEENO_AND_FACE_VERIFY_PASS,
            AcsEvent.FACE_AND_FP_VERIFY_PASS,
            AcsEvent.FACE_AND_PW_VERIFY_PASS,
            AcsEvent.FACE_AND_CARD_VERIFY_PASS,
            AcsEvent.FACE_AND_PW_AND_FP_VERIFY_PASS,
            AcsEvent.FACE_CARD_AND_FP_VERIFY_PASS,
        )
    },
    **{
        (EVENT, code.value): AccessKind.FINGERPRINT
        for code in (
            AcsEvent.FINGERPRINT_COMPARE_PASS,
            AcsEvent.CARD_FINGERPRINT_VERIFY_PASS,
            AcsEvent.CARD_FINGERPRINT_PASSWD_VERIFY_PASS,
            AcsEvent.FINGERPRINT_PASSWD_VERIFY_PASS,
            AcsEvent.EMPLOYEENO_AND_FP_VERIFY_PASS,
            AcsEvent.EMPLOYEENO_AND_FP_AND_PW_VERIFY_PASS,
        )
    },
}
# The alarms of the device, each its kind: the starts only, their ends tell nothing new.
_KIND_OF_ALARM: Final[dict[tuple[int, int], AccessKind]] = {
    **{
        (ALARM, code.value): AccessKind.TAMPER
        for code in (
            AcsAlarm.HOST_DESMANTLE_ALARM,
            AcsAlarm.CARD_READER_DESMANTLE_ALARM,
            AcsAlarm.CASE_SENSOR_ALARM,
        )
    },
    (ALARM, AcsAlarm.STRESS_ALARM.value): AccessKind.DURESS,
    (ALARM, AcsAlarm.EMERGENCY_BUTTON_TRIGGER.value): AccessKind.PANIC_BUTTON,
    (ALARM, AcsAlarm.FIRE_IMPORT_SHORT_CIRCUIT.value): AccessKind.FIRE_INPUT,
    (ALARM, AcsAlarm.FIRE_IMPORT_BROKEN_CIRCUIT.value): AccessKind.FIRE_INPUT,
    (ALARM, AcsAlarm.FIRE_BUTTON_TRIGGER.value): AccessKind.FIRE_BUTTON,
    (ALARM, AcsAlarm.SECURITY_MODULE_DESMANTLE_ALARM.value): AccessKind.MODULE_TAMPER,
    (ALARM, AcsAlarm.CARD_MAX_AUTHENTICATE_FAIL.value): AccessKind.CARD_FAILURES,
}
_KIND_OF_DOOR_EVENT: Final[dict[DoorEvent, AccessKind]] = {
    DoorEvent.PASSWORD_OPEN: AccessKind.PASSWORD,
    DoorEvent.EXIT_BUTTON_PRESSED: AccessKind.EXIT_BUTTON,
    DoorEvent.REMOTE_OPEN: AccessKind.REMOTE,
    DoorEvent.MONITOR_OPEN: AccessKind.INDOOR_STATION,
    DoorEvent.ALWAYS_OPEN_BEGIN: AccessKind.HELD_OPEN,
    DoorEvent.REMOTE_ALWAYS_OPEN: AccessKind.HELD_OPEN,
    DoorEvent.FIRE_ALWAYS_OPEN_BEGIN: AccessKind.HELD_OPEN,
    DoorEvent.FORCED_OPEN: AccessKind.FORCED_OPEN,
    DoorEvent.NOT_CLOSED: AccessKind.NOT_CLOSED,
    DoorEvent.OPEN_TOO_LONG: AccessKind.OPEN_TOO_LONG,
    DoorEvent.LOCK_OPEN_TOO_LONG: AccessKind.OPEN_TOO_LONG,
}


@dataclass(frozen=True, slots=True)
class AccessEvent:
    """An entry of the access log a person cares about: its kind, door and time."""

    kind: AccessKind
    """How the door opened, or which alarm it was."""
    door: int | None
    """The door's number, from 1; None when the entry names no door (a tamper alarm)."""
    time: datetime | None
    """When it happened, by the device's clock read as UTC (it gives no zone); None when the
    entry has no time."""


def access_kind_of(major: int, minor: int) -> AccessKind | None:
    """Return what the codes of an access event tell a person; None for the rest (:func:`access_event_of`)."""
    codes = (major, minor)
    if codes == VALID_CARD:
        return AccessKind.CARD
    if (kind := _KIND_OF_PASS.get(codes) or _KIND_OF_ALARM.get(codes)) is not None:
        return kind
    event = DoorEvent.of(major, minor)
    return _KIND_OF_DOOR_EVENT.get(event) if event is not None else None


def access_event_of(frame: FeedFrame) -> AccessEvent | None:
    """Return what a frame of the access log, or of the alert stream, tells a person; None for the rest.

    The rest is what is done to the device (its status read), the lock's own opening and
    closing (each way of opening logs them too), the alarms of its inputs' wiring, and the
    ends of its alarms. The alert stream's access controller events carry the same codes
    (``extra["major"]`` and ``extra["minor"]``).
    """
    major, minor = _to_int(frame.extra.get("major")), _to_int(frame.extra.get("minor"))
    door = _to_int(frame.extra.get("door"))
    kind = None if major is None or minor is None else access_kind_of(major, minor)
    return AccessEvent(kind, door, frame.device_time) if kind is not None else None


def _to_int(value: Any) -> int | None:
    """Return a code of the log as an int, whether the device wrote it as a number or a string."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.strip().isdigit():
        return int(value)
    return None


def _door_of(info: dict[str, Any]) -> int | None:
    """Return the door an entry names; None when it names none.

    A DS-KD8003 names the door in its events and in a remote unlock, not in a status read.
    """
    return _to_int(info.get("doorNo")) or None


def _device_clock(raw: Any) -> datetime | None:
    """Return an entry's time; one without a zone is read as UTC, the device giving none."""
    if not isinstance(raw, str) or not raw:
        return None
    try:
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


def _keep_newest(newest: dict[int | None, dict[str, Any]], entries: list[dict[str, Any]]) -> None:
    """Keep in ``newest`` each door's newest entry of ``entries`` (None: the entries naming none)."""
    for entry in entries:
        door = _door_of(entry)
        if door not in newest or _order(entry) > _order(newest[door]):
            newest[door] = entry


def _asked(form: SearchForm, minor: int) -> tuple[bool, int]:
    """What a search in a form asks the device for: whether a period, and which minor."""
    return form.period, minor if form.minor else 0


def _next_page(position: int, step: int, total: int) -> int | None:
    """Return where the page after one starts; None when the log has no more.

    Read backwards (a negative step), the last page starts at the oldest entry, and so holds
    again some of the page read before it.
    """
    if step < 0:
        return max(position + step, 0) if position > 0 else None
    return position + step if position + step < total else None


def _oldest_first(page: list[dict[str, Any]], step: int) -> list[dict[str, Any]]:
    """Return a page from its oldest entry: a log read forwards (a positive step) starts at the newest."""
    return page[::-1] if step > 0 else page


def _order(info: dict[str, Any]) -> float:
    """Position of an entry in the log: its serial number, else its time."""
    serial = _to_int(info.get("serialNo"))
    if serial is not None:
        return float(serial)
    clock = _device_clock(info.get("time"))
    return clock.timestamp() if clock else 0.0


_IDENTITY: Final = ("major", "minor", "doorNo", "cardReaderNo", "cardNo", "employeeNoString")
"""What tells apart the entries of one second, on a device that numbers none (a DS-KD8003)."""


def _entries_at(position: float, entries: list[dict[str, Any]]) -> Counter[tuple[str, ...]]:
    """Return the entries at a position of the log (:func:`_order`), and how many of each."""
    return Counter(_identity(entry) for entry in entries if _order(entry) == position)


def _identity(entry: dict[str, Any]) -> tuple[str, ...]:
    """Return what tells an entry from the others of its second."""
    return tuple(str(entry.get(name)) for name in _IDENTITY)


def _reaches(entry: dict[str, Any], position: float) -> bool:
    """Whether the entries listed after this one, from the newest, were all read up to ``position``.

    An entry without a number shares its second with others, which may come after it.
    """
    order = _order(entry)
    return order < position or (order == position and _to_int(entry.get("serialNo")) is not None)


def _same_time(frame: FeedFrame, entry: dict[str, Any]) -> bool:
    """Whether an event and an entry of the log are stamped together; True when one has no time.

    Both are read as the device's wall clock: some firmware gives the zone in one and not in the other.
    """
    logged = _device_clock(entry.get("time"))
    if frame.device_time is None or logged is None:
        return True
    return abs(frame.device_time.replace(tzinfo=None) - logged.replace(tzinfo=None)) <= SAME_EVENT


@dataclass(slots=True)
class LogStats:
    """How the reads of an :class:`AccessLog` went, for diagnostics."""

    polls: int = 0
    """How many times :meth:`AccessLog.poll` was called."""
    entries: int = 0
    """How many new entries the polls handed on, as frames."""
    failures: int = 0
    """How many polls failed."""
    last_error: str | None = None
    """The class name of the last failure's error (``Unsupported``, ``Forbidden``…); None
    until one fails."""
    newest_first: bool | None = None
    """Whether the device lists the newest entry first, as asked (``timeReverseOrder``); False
    when it ignores that and counts from the oldest; None until a page with two entries of
    different positions tells."""


@dataclass(slots=True)
class AccessLog:
    """Reads new entries of the access event log; the first read only marks where it stands."""

    link: IsapiLink
    """The authenticated connection to the device."""
    stats: LogStats = field(default_factory=LogStats)
    """How its reads went."""
    supported: bool | None = None
    """Whether the device has an access event log; None until the first poll tells."""
    _last: float | None = None
    """The position (:func:`_order`) of the newest entry read; None before the first poll."""
    _read: Counter[tuple[str, ...]] = field(default_factory=Counter)
    """The entries read at that position: more may be written there, when it is a second."""
    _zone: str = ""
    """The time zone written after the search's period: some firmware only takes a period with
    one, so it becomes ``+00:00`` when a search without it is refused."""

    async def _search(self, position: int) -> tuple[int, list[dict[str, Any]]]:
        """Search a page of the whole log: the number of its entries, and those of the page."""
        page = await self._search_page(position)
        return page.total, page.entries

    async def _search_page(self, position: int, major: int = 0, minor: int = 0) -> _Page:
        """Search a page of the log in the form the device takes.

        A period refused is sent once more with a time zone, on the first search (:attr:`_zone`). A search
        refused naming its minor is tried in the other forms of :data:`SEARCH_FORMS`, and the one that works
        is kept; another refusal is raised.
        """
        form = _FORM_OF.get(self.link, SEARCH_FORMS[0])
        try:
            return await self._search_as(form, position, major, minor)
        except DeviceRejected as err:
            refusal = err
        if self.supported is None and not self._zone and form.period:
            self._zone = "+00:00"
            try:
                return await self._search_as(form, position, major, minor)
            except DeviceRejected as err:
                refusal = err
        if not _REFUSED_MINOR.search(str(refusal)):
            raise refusal
        return await self._search_in_other_forms(form, refusal, position, major, minor)

    async def _search_in_other_forms(
        self, refused: SearchForm, refusal: DeviceRejected, position: int, major: int, minor: int
    ) -> _Page:
        """Try the forms after a refused one, keep the first that works, and raise the last refusal."""
        tried = {_asked(refused, minor)}
        for form in SEARCH_FORMS[SEARCH_FORMS.index(refused) + 1 :]:
            if _asked(form, minor) in tried:
                continue  # the same search: a minor of 0 is asked for whatever the form
            tried.add(_asked(form, minor))
            try:
                page = await self._search_as(form, position, major, minor)
            except DeviceRejected as err:
                if not _REFUSED_MINOR.search(str(err)):
                    raise
                refusal = err
                continue
            _FORM_OF[self.link] = form
            return page
        raise refusal

    async def _search_as(self, form: SearchForm, position: int, major: int, minor: int) -> _Page:
        """Search a page of the log in one form, keeping here the minor a form leaves out."""
        total, entries = await self._search_once(
            position, major, minor if form.minor else 0, period=form.period
        )
        if form.minor or not minor:
            return _Page(total, entries, len(entries))
        return _Page(total, [e for e in entries if _to_int(e.get("minor")) == minor], len(entries))

    async def _search_once(
        self, position: int, major: int, minor: int, *, period: bool = True
    ) -> tuple[int, list[dict[str, Any]]]:
        """Return the number of matches and the entries of a page of the log.

        Major and minor 0 match every code. The newest entry is asked for first, which some
        devices ignore (:attr:`LogStats.newest_first`). Raises NotIsapi when the answer is not
        the expected JSON.
        """
        cond: dict[str, Any] = {
            "searchID": uuid.uuid4().hex,
            "searchResultPosition": position,
            "maxResults": PAGE,
            "major": major,
            "minor": minor,
        }
        if period:
            cond |= {"startTime": _START + self._zone, "endTime": _END + self._zone}
        cond["timeReverseOrder"] = True
        reply = await self.link.call(
            "POST",
            SEARCH_PATH,
            body=json.dumps({"AcsEventCond": cond}),
            content_type="application/json",
        )
        try:
            data = json.loads(reply.text)
        except ValueError as err:
            raise NotIsapi("AcsEvent: invalid JSON") from err
        block = data.get("AcsEvent") if isinstance(data, dict) else None
        if not isinstance(block, dict):
            raise NotIsapi("AcsEvent: no AcsEvent block")
        entries = block.get("InfoList") or []
        if not isinstance(entries, list):
            entries = []
        total = _to_int(block.get("totalMatches")) or len(entries)
        return total, [e for e in entries if isinstance(e, dict)]

    async def _newest(self) -> list[dict[str, Any]]:
        """The entries of the log, oldest first, from the newest one back to the cursor. A page
        holds PAGE entries, so a log that grew by more than that since the last poll is read
        page by page; otherwise the entries in between would never be delivered. Those of one
        second keep the order of the log.
        """
        total, entries = await self._search(0)
        self._learn_order(entries)
        if self.stats.newest_first is False:
            # The device ignores timeReverseOrder and counts from the oldest entry: the newest
            # entries are on the last page, and the pages before it hold the older ones.
            position = max(total - PAGE, 0)
            step = -PAGE
            _, entries = await self._search(position)
        else:
            position, step = 0, PAGE
        found = _oldest_first(entries, step)
        # The page read already is the first of MAX_PAGES: a page is searched only to be read
        for _ in range(MAX_PAGES - 1):
            if not entries or self._last is None or any(_reaches(e, self._last) for e in entries):
                break
            following = _next_page(position, step, total)
            if following is None:
                break
            _, entries = await self._search(following)
            if step < 0:
                entries = entries[: position - following]  # the rest was on the page before
            position = following
            found = _oldest_first(entries, step) + found
        return sorted(found, key=_order)

    def _learn_order(self, entries: list[dict[str, Any]]) -> None:
        """Learn from a first page whether the device lists the newest entry first."""
        if (
            len(entries) >= 2
            and self.stats.newest_first is None
            and _order(entries[0]) != _order(entries[-1])
        ):
            self.stats.newest_first = _order(entries[0]) > _order(entries[-1])

    async def latest(
        self, event: DoorEvent, doors: Collection[int] = (1,), *, limit: int = LATEST_LIMIT
    ) -> dict[int | None, FeedFrame]:
        """Return the newest entry of one event for each door, as a frame.

        The device searches for the event's code itself. The pages are read until every door of
        ``doors`` has its entry; an entry that names no door is filed under None and ends the
        search, since the device does not tell its doors apart. A door
        without the event in the log is missing, and so is one whose entry is older than the
        ``limit`` newest of the event (read in whole pages of :data:`PAGE`; of its major, on a device
        searched for the major alone, :class:`SearchForm`): raise it for a door seldom used next to a
        busy one. Raises HikvisionError.
        """
        page = await self._search_page(0, event.major, event.minor)
        self._learn_order(page.entries)
        position, step = 0, PAGE
        if self.stats.newest_first is False and page.total > page.read:
            # The device counts from the oldest entry: read from the last page backwards.
            position, step = max(page.total - PAGE, 0), -PAGE
            page = await self._search_page(position, event.major, event.minor)
        newest: dict[int | None, dict[str, Any]] = {}
        _keep_newest(newest, page.entries)
        # The page read already is the first of them: a page is searched only to be read
        for _ in range(math.ceil(limit / PAGE) - 1):
            following = _next_page(position, step, page.total)
            if None in newest or set(doors) <= newest.keys() or not page.read or following is None:
                break
            position = following
            page = await self._search_page(position, event.major, event.minor)
            _keep_newest(newest, page.entries)
        return {
            door: frame for door, entry in newest.items() if (frame := frame_from_entry(entry)) is not None
        }

    async def with_logged_door(self, frame: FeedFrame) -> FeedFrame:
        """Return an access controller event of a stream with the door its entry in the log names.

        For a firmware that posts every event as door 1 (``DoorNumber.ACCESS_LOG``). The entry is
        the newest with the same codes, stamped at the same time; it is looked for once more after
        a moment. An event that names no door, or whose entry is not found, comes back as it was.
        Raises HikvisionError.
        """
        major, minor = _to_int(frame.extra.get("major")), _to_int(frame.extra.get("minor"))
        if major is None or minor is None or frame.extra.get("door") is None:
            return frame
        for delay in (0.0, LOG_DELAY):
            await asyncio.sleep(delay)
            for entry in sorted(await self._latest_page(), key=_order, reverse=True):
                codes = _to_int(entry.get("major")), _to_int(entry.get("minor"))
                door = _door_of(entry)
                if codes == (major, minor) and door is not None and _same_time(frame, entry):
                    return replace(frame, extra={**frame.extra, "door": door})
        return frame

    async def _latest_page(self) -> list[dict[str, Any]]:
        """Return the newest entries of the log, a page of them."""
        total, entries = await self._search(0)
        self._learn_order(entries)
        if self.stats.newest_first is False and total > len(entries):
            _, entries = await self._search(max(total - PAGE, 0))
        return entries

    async def door_states(
        self, doors: Collection[int] = (1,), *, limit: int = LATEST_LIMIT
    ) -> dict[int | None, DoorState]:
        """Return each door's state from the newest entries of the log, to start from.

        One search per event of :data:`SEED_EVENTS`; each door's newest entries are replayed in
        the order they happened. A door the log says nothing about is missing; None holds what
        the entries that name no door add up to (they may be any door's). ``limit`` is how many
        entries of each event are read at most (:meth:`latest`). Raises HikvisionError.
        """
        frames: dict[int | None, list[tuple[float, DoorEvent]]] = {}
        for event in SEED_EVENTS:
            for door, frame in (await self.latest(event, doors, limit=limit)).items():
                moment = frame.device_time.timestamp() if frame.device_time else 0.0
                frames.setdefault(door, []).append((moment, event))
        states: dict[int | None, DoorState] = {}
        for door, happened in frames.items():
            state = DoorState()
            for _, event in sorted(happened, key=lambda item: item[0]):
                state = state.after(event)
            states[door] = state
        return states

    async def poll(self) -> list[FeedFrame]:
        """New entries since the last poll. Raises HikvisionError; Unsupported on the first poll
        means the device has no access event log.
        """
        self.stats.polls += 1
        try:
            entries = await self._newest()
        except (Unsupported, Forbidden, DeviceRejected, NotIsapi) as err:
            self.stats.failures += 1
            self.stats.last_error = type(err).__name__
            if self.supported is None:
                self.supported = False
                raise Unsupported("no access event log") from err
            raise
        except HikvisionError as err:
            self.stats.failures += 1
            self.stats.last_error = type(err).__name__
            raise
        self.supported = True
        newest = max((_order(e) for e in entries), default=None)
        if self._last is None:
            self._mark(newest if newest is not None else 0.0, entries)
            return []
        if newest is not None and newest < self._last:
            # The log was cleared or started over: continue from where it stands now.
            self._mark(newest, entries)
            return []
        fresh = self._fresh(entries)
        if newest is not None:
            self._mark(newest, entries)
        frames = [f for e in fresh if (f := frame_from_entry(e)) is not None]
        self.stats.entries += len(frames)
        return frames

    def _mark(self, position: float, entries: list[dict[str, Any]]) -> None:
        """Remember where the log was read up to."""
        self._last = position
        self._read = _entries_at(position, entries)

    def _fresh(self, entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Return the entries written since the last poll, its last second included."""
        last = self._last if self._last is not None else 0.0
        read = self._read.copy()
        fresh = []
        for entry in entries:
            if _order(entry) == last and read[_identity(entry)]:
                read[_identity(entry)] -= 1
            elif _order(entry) >= last:
                fresh.append(entry)
        return fresh
