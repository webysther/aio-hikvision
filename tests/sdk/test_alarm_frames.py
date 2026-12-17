"""The frames of the alarm channel: what Hikvision's SDK sends to open it, and where it reads the alarms.

The places of the fields are those where the SDK (6.1) read them on loopback: frames built as these were
sent to it, and it handed its caller the same type, station, time, door, zone, inputs, channels and picture.
"""

from __future__ import annotations

import struct
from datetime import UTC, datetime

import pytest

from aiohikvision.models.events import EventSource
from aiohikvision.models.logs import DoorOpening, IntercomAlarm
from aiohikvision.sdk.alarm_frames import (
    INTERCOM_SIZE,
    OPEN_REQUEST,
    PLAIN_OPEN_REQUEST,
    AlarmCode,
    DeviceAlarm,
    IntercomNotice,
    IntercomRecord,
    NoticeCode,
    RawAlarm,
    RecordCode,
    read_alarm,
)
from aiohikvision.services.intercom.access_log import AccessKind

STATION = b"10010100000"
WHEN = datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC)
PICTURE = b"\xff\xd8PICTURE\xff\xd9"
KEEPALIVE = struct.pack(">II", 8, 2)
"""What a DS-KD8003 (V3.7.3) sends every 6 seconds."""
ZEROS = bytes(568)
"""What it sends between its alarms, as long as one of them: no frame."""
SIZE_AT, PICTURE_AT = 84, 560


def frame(code: int, body: bytes) -> bytes:
    """Build a frame of the device."""
    return struct.pack(">II", 8 + len(body), code) + body


def intercom(code: int, kind: int, fields: dict[int, bytes] | None = None, picture: bytes = b"") -> bytes:
    """Build a frame of a video intercom, with some fields at their place in its body."""
    body = bytearray(INTERCOM_SIZE)
    places = {
        0: struct.pack(">H", INTERCOM_SIZE),
        4: struct.pack(">HBBBBB", 2026, 1, 2, 3, 4, 5),
        12: STATION,
        44: bytes((kind,)),
        **(fields or {}),
    }
    for at, value in places.items():
        body[at : at + len(value)] = value
    return frame(code, bytes(body) + picture)


def notice(kind: int, fields: dict[int, bytes] | None = None) -> bytes:
    """Build an alarm of a video intercom."""
    return intercom(AlarmCode.INTERCOM_NOTICE, kind, fields)


def record(kind: int, fields: dict[int, bytes] | None = None, picture: bytes = b"") -> bytes:
    """Build a record of a video intercom."""
    return intercom(AlarmCode.INTERCOM_RECORD, kind, fields, picture)


def device_alarm(number: int, fields: dict[int, bytes] | None = None) -> bytes:
    """Build an event of the device."""
    body = bytearray(INTERCOM_SIZE)
    body[:4] = struct.pack(">I", number)
    for at, value in (fields or {}).items():
        body[at : at + len(value)] = value
    return frame(AlarmCode.DEVICE, bytes(body))


UNLOCKED = {48: b"\x03", 52: b"12345", 88: struct.pack(">hHH", 2, 101, 1), 96: b"Door 2"}
"""A door opened with a card: its number, the floor and room it is of, the lock, the door's name."""


def test_the_requests_are_those_of_the_sdk() -> None:
    """Byte for byte, for a device whose login says it takes the choices, and for one that does not."""
    assert OPEN_REQUEST.hex() == "000000140101000000018c000000010000000000"
    assert PLAIN_OPEN_REQUEST == b""


# ----------------------------------------------------------- the device's


def test_motion() -> None:
    """Each channel has its bit, the lowest first."""
    alarm = read_alarm(device_alarm(3, {68: b"\x05\x80"}))
    assert alarm == DeviceAlarm(3, channels=(1, 3, 16))
    assert isinstance(alarm, DeviceAlarm)
    assert alarm.sources == (EventSource("vmd", 1), EventSource("vmd", 3), EventSource("vmd", 16))
    assert alarm.sources[0].kind == "motion"


@pytest.mark.parametrize("number", [0, 23])
def test_an_alarm_input(number: int) -> None:
    """Its place is the input's, whatever the channels it makes record."""
    alarm = read_alarm(device_alarm(number, {4: b"\x00\x02", 52: b"\x01"}))
    assert alarm == DeviceAlarm(number, inputs=(10,))
    assert isinstance(alarm, DeviceAlarm)
    assert alarm.sources == (EventSource("io", 10),)


@pytest.mark.parametrize(
    ("number", "kind"),
    [
        (1, "storage"),
        (2, "video_loss"),
        (4, "storage"),
        (5, "storage"),
        (6, "tamper"),
        (7, "video_mismatch"),
        (8, "illegal_access"),
        (9, "bad_video"),
        (10, "recording_failure"),
        (11, "scene_change"),
        (12, "storage"),
        (16, "power"),
        (19, "audio_exception"),
        (15, "other"),
        (99, "other"),
    ],
)
def test_the_other_events_of_the_device(number: int, kind: str) -> None:
    """They have the kinds of the event stream; one without a place is on channel 1."""
    alarm = read_alarm(device_alarm(number, {84: b"\x02"}))
    assert isinstance(alarm, DeviceAlarm)
    assert alarm.disks == (2,)
    assert [(source.kind, source.channel) for source in alarm.sources] == [(kind, 1)]


def test_a_short_event_of_the_device() -> None:
    """What it leaves out is empty."""
    assert read_alarm(frame(AlarmCode.DEVICE, struct.pack(">I", 3))) == DeviceAlarm(3)


# -------------------------------------------------------- the intercom's


def test_the_call_button() -> None:
    """The station says which one rings."""
    alarm = read_alarm(notice(NoticeCode.RINGING, {304: b"\x00\x01"}))
    assert alarm == IntercomNotice(NoticeCode.RINGING, WHEN, STATION.decode())
    assert isinstance(alarm, IntercomNotice)
    assert (alarm.alarm, alarm.access) == (IntercomAlarm.OTHER, None)


def test_a_zone() -> None:
    """Its number is counted from 0 on the port, and its name is not read."""
    alarm = read_alarm(notice(NoticeCode.ZONE, {48: b"REDACTED", 80: struct.pack(">IB", 2, 4)}))
    assert alarm == IntercomNotice(NoticeCode.ZONE, WHEN, STATION.decode(), zone=3, zone_type=4)
    assert "REDACTED" not in repr(alarm)


@pytest.mark.parametrize(
    ("code", "alarm", "access"),
    [
        (NoticeCode.DOOR_NOT_OPENED, IntercomAlarm.DOOR_NOT_OPENED, None),
        (NoticeCode.DOOR_NOT_CLOSED, IntercomAlarm.DOOR_NOT_CLOSED, AccessKind.NOT_CLOSED),
        (NoticeCode.FORCED_OPEN, IntercomAlarm.OTHER, AccessKind.FORCED_OPEN),
    ],
)
def test_an_alarm_of_a_door(code: NoticeCode, alarm: IntercomAlarm, access: AccessKind | None) -> None:
    """The lock is counted from 0 on the port."""
    read = read_alarm(notice(code, {304: b"\x00\x01"}))
    assert isinstance(read, IntercomNotice)
    assert (read.door, read.alarm, read.access) == (2, alarm, access)


def test_every_alarm_the_log_names() -> None:
    """The first 13 are those of the device's log, under the same names; no number raises."""
    read = [read_alarm(notice(code)) for code in range(256)]
    alarms = [alarm.alarm for alarm in read if isinstance(alarm, IntercomNotice)]
    assert len(alarms) == 256
    assert alarms[1:14] == [member for member in IntercomAlarm if member is not IntercomAlarm.OTHER]
    assert {alarms[0], *alarms[14:]} == {IntercomAlarm.OTHER}


def test_a_door_opened_with_a_card() -> None:
    """Its card is read and stays out of the log; of which apartment it was is not read."""
    fields = UNLOCKED | {SIZE_AT: struct.pack(">I", len(PICTURE))}
    alarm = read_alarm(record(RecordCode.UNLOCKED, fields, PICTURE))
    expected = IntercomRecord(
        RecordCode.UNLOCKED, WHEN, STATION.decode(), door=2, method=3, source="12345", picture=PICTURE
    )
    assert alarm == expected
    assert (expected.opening, expected.access) == (DoorOpening.CARD, AccessKind.CARD)
    assert "12345" not in repr(alarm)
    assert "PICTURE" not in repr(alarm)


@pytest.mark.parametrize(
    ("method", "opening", "access"),
    [
        (1, DoorOpening.PASSWORD, AccessKind.PASSWORD),
        (2, DoorOpening.DURESS, AccessKind.DURESS),
        (4, DoorOpening.RESIDENT, AccessKind.INDOOR_STATION),
        (5, DoorOpening.MANAGEMENT_CENTER, AccessKind.REMOTE),
        (6, DoorOpening.OTHER, None),
        (7, DoorOpening.OTHER, None),
        (8, DoorOpening.OTHER, AccessKind.FACE),
        (9, DoorOpening.OTHER, AccessKind.FINGERPRINT),
        (200, DoorOpening.OTHER, None),
    ],
)
def test_the_ways_to_open_a_door(method: int, opening: DoorOpening, access: AccessKind | None) -> None:
    """An unknown one is still a door that opened."""
    alarm = read_alarm(record(RecordCode.UNLOCKED, {48: bytes((method,))}))
    assert isinstance(alarm, IntercomRecord)
    assert (alarm.door, alarm.method, alarm.opening, alarm.access) == (1, method, opening, access)


@pytest.mark.parametrize(("result", "recognized"), [(0, None), (1, True), (2, False)])
def test_an_identification(result: int, *, recognized: bool | None) -> None:
    """It says whether the person was let through, with a picture, and no door."""
    fields = {48: bytes((result, 2)), 52: b"12345", SIZE_AT: struct.pack(">I", len(PICTURE))}
    alarm = read_alarm(record(RecordCode.AUTHENTICATED, fields, PICTURE))
    assert alarm == IntercomRecord(
        RecordCode.AUTHENTICATED,
        WHEN,
        STATION.decode(),
        recognized=recognized,
        source="12345",
        picture=PICTURE,
    )
    assert isinstance(alarm, IntercomRecord)
    assert (alarm.opening, alarm.access) == (None, None)


@pytest.mark.parametrize("code", [RecordCode.ILLEGAL_CARD, RecordCode.CARD_ISSUED])
def test_a_card_that_opened_nothing(code: RecordCode) -> None:
    """It comes first in these records; one that fills its place has no zero after it."""
    alarm = read_alarm(record(code, {48: b"9" * 32, 80: b"7"}))
    assert isinstance(alarm, IntercomRecord)
    assert alarm.source == "9" * 32


def test_a_picture_that_was_cut() -> None:
    """The door opened all the same."""
    fields = UNLOCKED | {SIZE_AT: struct.pack(">I", len(PICTURE))}
    alarm = read_alarm(record(RecordCode.UNLOCKED, fields, PICTURE[:5]))
    assert isinstance(alarm, IntercomRecord)
    assert (alarm.door, alarm.picture) == (2, None)


def test_the_other_records() -> None:
    """Their own data, a notice or a plate, is not read; the state of a door's contact is."""
    for code in (RecordCode.NOTICE_READ, RecordCode.PLATE, 99):
        alarm = read_alarm(record(code, {48: b"12345", SIZE_AT: b"\0\0\0\1"}, PICTURE))
        assert alarm == IntercomRecord(code, WHEN, STATION.decode())
    contact = read_alarm(record(RecordCode.DOOR_CONTACT, {48: b"\x01"}))
    assert contact == IntercomRecord(RecordCode.DOOR_CONTACT, WHEN, STATION.decode(), contact=1)


@pytest.mark.parametrize(("value", "door_open"), [(1, True), (2, False), (0, None), (3, None)])
def test_what_a_door_contact_says(value: int, door_open: bool | None) -> None:
    """1 as the door opened and 2 as it closed, as a DS-KV6124 (V3.9.0) sent them; another says nothing."""
    alarm = read_alarm(record(RecordCode.DOOR_CONTACT, {48: bytes([value])}))
    assert isinstance(alarm, IntercomRecord)
    assert (alarm.contact, alarm.door_open, alarm.door) == (value, door_open, None)


def test_only_a_door_contact_says_whether_the_door_is_open() -> None:
    """Another record says nothing of it, even given a contact, and neither does a contact left unsaid."""
    assert IntercomRecord(RecordCode.UNLOCKED, door=1, method=3, contact=1).door_open is None
    assert IntercomRecord(RecordCode.DOOR_CONTACT).door_open is None


def test_a_time_that_is_none() -> None:
    """A device whose clock is not set still reports."""
    alarm = read_alarm(notice(NoticeCode.TAMPER, {4: bytes(8), 12: b"\xff" + bytes(10)}))
    assert alarm == IntercomNotice(NoticeCode.TAMPER, None, "�")


# -------------------------------------------------------------- the rest


@pytest.mark.parametrize("kept", [struct.pack(">I", 4), KEEPALIVE, frame(0, bytes(8)), frame(24, b"")])
def test_a_frame_that_keeps_the_channel_open(kept: bytes) -> None:
    """It has no number, or nothing after it."""
    assert read_alarm(kept) is None


@pytest.mark.parametrize(
    "code", [0x191, AlarmCode.DEVICE, AlarmCode.INTERCOM_NOTICE, AlarmCode.INTERCOM_RECORD]
)
def test_an_alarm_that_is_not_read(code: int) -> None:
    """An unknown one, or one too short to be what it says, is handed on as it came."""
    alarm = read_alarm(frame(code, b"abc"))
    assert alarm == RawAlarm(code, b"abc")
    assert "abc" not in repr(alarm)
