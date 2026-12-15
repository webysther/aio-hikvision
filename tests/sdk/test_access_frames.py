"""The events of an access controller, and those described as ISAPI does, on the alarm channel.

The places of the fields are those where Hikvision's SDK (6.1) read them on loopback: frames built as these
were sent to it, and it handed its caller the same codes, time, card, door, numbers, document and pictures.
"""

from __future__ import annotations

import struct
from datetime import UTC, datetime, timedelta

import pytest

from aiohikvision.parsers.acs_codes import AcsEvent
from aiohikvision.sdk.access_frames import ACCESS_SIZE, EXTENDED_AGAIN_SIZE, EXTENDED_SIZE
from aiohikvision.sdk.alarm_frames import AccessRecord, AlarmCode, DocumentAlarm, RawAlarm, read_alarm
from aiohikvision.sdk.feed import frames_of
from aiohikvision.services.intercom.access_log import AccessEvent, AccessKind, access_event_of

WHEN = datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC)
PICTURE = b"\xff\xd8PICTURE\xff\xd9"
FACE = (5, AcsEvent.FACE_VERIFY_PASS.value)
NO_CODE = (5, 0xFFFF)
HOUR = timedelta(hours=1)


def frame(code: int, body: bytes) -> bytes:
    """Build a frame of the device."""
    return struct.pack(">II", 8 + len(body), code) + body


def access(codes: tuple[int, int], fields: dict[int, bytes] | None = None, after: bytes = b"") -> bytes:
    """Build an event of an access controller, with some fields at their place in its body."""
    body = bytearray(ACCESS_SIZE)
    places = {
        0: struct.pack(">H", ACCESS_SIZE),
        8: struct.pack(">III", *codes, int(WHEN.timestamp())),
        60: struct.pack(">H", 104),
        **(fields or {}),
    }
    for at, value in places.items():
        body[at : at + len(value)] = value
    return frame(AlarmCode.ACCESS, bytes(body) + after)


def number(value: int) -> bytes:
    """Write a number of four bytes."""
    return struct.pack(">I", value)


def read(data: bytes) -> AccessRecord:
    """Read an event of an access controller."""
    alarm = read_alarm(data)
    assert isinstance(alarm, AccessRecord)
    return alarm


def test_a_card() -> None:
    """Its door, reader, number and person, which stay out of the log."""
    fields = {64: b"12345", 100: number(1) + number(2), 136: number(77), 152: number(900)}
    alarm = read(access((5, 1), fields))
    assert alarm == AccessRecord(
        5, 1, WHEN, door=2, reader=1, serial=900, card="12345", employee="77", picture=None
    )
    assert (alarm.code, alarm.access) == (AcsEvent.LEGAL_CARD_PASS, AccessKind.CARD)
    assert "12345" not in repr(alarm)
    assert "77" not in repr(alarm)


@pytest.mark.parametrize(
    ("flags", "after"),
    [
        (b"\0\0\0", b""),
        (b"\1\0\0", bytes(EXTENDED_SIZE)),
        (b"\0\0\1", bytes(EXTENDED_SIZE + EXTENDED_AGAIN_SIZE)),
        (b"\1\0\1", bytes(EXTENDED_SIZE + EXTENDED_AGAIN_SIZE)),
    ],
)
def test_a_face_with_its_picture(flags: bytes, after: bytes) -> None:
    """The picture comes after what a newer device adds, whatever it adds."""
    alarm = read(access(FACE, {164: number(len(PICTURE)), 176: flags}, after + PICTURE))
    assert (alarm.access, alarm.picture) == (AccessKind.FACE, PICTURE)
    assert "PICTURE" not in repr(alarm)
    assert read(access(FACE, {164: number(len(PICTURE)), 176: flags}, after + PICTURE[:4])).picture is None


def test_an_employee_number_with_letters() -> None:
    """A newer device writes it as a text, after the event; one that leaves it empty has the number."""
    after = bytearray(EXTENDED_SIZE)
    assert read(access(FACE, {136: number(77), 176: b"\1"}, bytes(after))).employee == "77"
    after[8:11] = b"A77"
    assert read(access(FACE, {176: b"\1"}, bytes(after))).employee == "A77"
    assert read(access(FACE)).employee == ""


def test_what_it_does_not_say() -> None:
    """No time, no door, no name for the code."""
    alarm = read(access(NO_CODE, {16: bytes(4)}))
    assert alarm == AccessRecord(*NO_CODE)
    assert (alarm.code, alarm.access) == (None, None)
    assert [event.device_time for event in frames_of(alarm)] == [None]


def test_its_event() -> None:
    """``hik.events`` has it as the alert stream does, without who it was."""
    alarm = read(access(FACE, {64: b"12345", 104: number(2)}))
    (event,) = frames_of(alarm, HOUR)
    assert event.raw_type == "AccessControllerEvent"
    assert access_event_of(event) == AccessEvent(AccessKind.FACE, 2, WHEN)
    assert "12345" not in str(event.document)

    # In true UTC, it is put on the clock of the device as the others
    utc = read(access(FACE, {177: b"\1"}))
    assert utc.utc
    assert [event.device_time for event in frames_of(utc, HOUR)] == [WHEN + HOUR]


@pytest.mark.parametrize("body", [b"abc", struct.pack(">H", 200) + bytes(198), struct.pack(">H", 196)])
def test_another_size(body: bytes) -> None:
    """One that is not as long as it should be is handed on as it came."""
    assert read_alarm(frame(AlarmCode.ACCESS, body)) == RawAlarm(AlarmCode.ACCESS, body)


def document(*parts: tuple[str, bytes], head: str = "Content-Type: multipart/form-data; boundary=B") -> bytes:
    """Build the body of an event sent as ISAPI describes it."""
    cut = b"".join(
        f"--B\r\nContent-Type: {kind}\r\nContent-Length: {len(body)}\r\n\r\n".encode() + body + b"\r\n"
        for kind, body in parts
    )
    return f"{head}\r\n\r\n".encode() + cut + b"--B--\r\n"


JSON_EVENT = (
    b'{"eventType":"AccessControllerEvent","eventState":"active","dateTime":"2026-01-02T03:04:05+01:00",'
    b'"AccessControllerEvent":{"majorEventType":5,"subEventType":75,"doorNo":1}}'
)
XML_EVENT = b"<EventNotificationAlert><eventType>VMD</eventType></EventNotificationAlert>"
HEARTBEAT = (
    b"<EventNotificationAlert><eventType>videoloss</eventType>"
    b"<eventState>inactive</eventState></EventNotificationAlert>"
)


@pytest.mark.parametrize("code", [AlarmCode.DOCUMENT, AlarmCode.DOCUMENT_TOO])
def test_a_document(code: int) -> None:
    """It is the event of the alert stream, its pictures with it, at the time the device's clock shows."""
    body = document(("application/json", JSON_EVENT), ("image/jpeg", PICTURE), ("text/plain", b""))
    alarm = read_alarm(frame(code, body))
    assert isinstance(alarm, DocumentAlarm)
    assert alarm.type == "AccessControllerEvent"
    (event,) = frames_of(alarm)
    assert event.picture == PICTURE
    assert access_event_of(event) == AccessEvent(AccessKind.FACE, 1, WHEN)


def test_an_xml_document() -> None:
    """Without a time, it is now."""
    alarm = read_alarm(
        frame(AlarmCode.DOCUMENT, document(("image/jpeg", PICTURE), ("application/xml", XML_EVENT)))
    )
    assert isinstance(alarm, DocumentAlarm)
    assert [(event.raw_type, event.device_time, event.picture) for event in frames_of(alarm)] == [
        ("VMD", None, None)
    ]


def test_a_heartbeat_is_no_event() -> None:
    """As in the alert stream."""
    alarm = read_alarm(frame(AlarmCode.DOCUMENT, document(("application/xml", HEARTBEAT))))
    assert alarm is not None
    assert frames_of(alarm) == []


@pytest.mark.parametrize(
    "body", [b"abc", document(), document(("application/json", JSON_EVENT), head="X: 1")]
)
def test_a_document_that_is_none(body: bytes) -> None:
    """It is handed on as it came."""
    assert read_alarm(frame(AlarmCode.DOCUMENT, body)) == RawAlarm(AlarmCode.DOCUMENT, body)
