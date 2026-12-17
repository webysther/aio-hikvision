"""The access and intercom events the Hikvision Doorbell add-on (Hikvision-Addons) names, as the library does.

The add-on hears them on the alarm channel of Hikvision's SDK and fires a trigger of each, named after
the SDK's name of its code. The library reads the same codes from the access log, the alert stream and
port 8000 (``door.alarms()``): these tests hold its tables to the codes the add-on knows.
"""

from __future__ import annotations

import asyncio
import struct
from typing import Final

import pytest

import aiohikvision
from aiohikvision.isapi.wire import feed
from aiohikvision.parsers.acs_codes import AcsEvent, acs_code
from aiohikvision.sdk.alarm_frames import AccessRecord, AlarmCommand, IntercomNotice, NoticeCode, read_alarm
from aiohikvision.sdk.frames import Status
from aiohikvision.services.intercom.access_log import AccessKind, access_event_of
from tests.fakes import FakeIsapiDevice, FakeSdkDevice
from tests.sdk.test_access_frames import WHEN, access
from tests.sdk.test_alarm_frames import notice

WITHIN: Final = 30
"""Seconds no test needs: one that hangs fails instead."""
NAMED_BY_THE_SDK: Final[dict[int, tuple[range, ...]]] = {
    1: (range(0x400, 0x411), range(0x415, 0x420), range(0x422, 0x426)),
    2: (range(0x27, 0x28), range(0x3A, 0x3C), range(0x400, 0x41B), range(0x428, 0x436)),
    3: (
        range(0x50, 0x51),
        range(0x5A, 0x5B),
        range(0x70, 0x72),
        range(0x79, 0x7C),
        range(0x7E, 0x7F),
        range(0x86, 0x88),
        range(0xD6, 0xD8),
        range(0x400, 0x41F),
    ),
    5: (range(0x01, 0x6A), range(0x70, 0x74), range(0x75, 0x79), range(0x85, 0x90)),
}
"""The minor types Hikvision's SDK names under each major type of an access event (1 the alarms, 2 the
exceptions, 3 the operations, 5 the events), as the add-on lists them: 32, 44, 43 and 124."""
CUSTOM: Final[dict[int, range]] = {
    1: range(0x900, 0x940),
    2: range(0x900, 0x940),
    3: range(0x900, 0x940),
    5: range(0x500, 0x540),
}
"""The custom types of each major type, 64 of them, which the SDK numbers and does not name."""


@pytest.mark.parametrize("major", sorted(NAMED_BY_THE_SDK))
def test_every_access_code_the_sdk_names_has_a_name(major: int) -> None:
    """The table names each code the SDK names, and no custom one.

    The add-on fires a trigger named after each of these codes (``major_event minor_legal_card_pass``);
    the library has a name for each in ``acs_code(major, minor)``. A custom type has none on purpose: it
    means what an installer chose.
    """
    named = [minor for span in NAMED_BY_THE_SDK[major] for minor in span]
    assert [hex(minor) for minor in named if acs_code(major, minor) is None] == []
    assert [hex(minor) for minor in CUSTOM[major] if acs_code(major, minor) is not None] == []


@pytest.mark.parametrize(
    ("minor", "name", "kind"),
    [
        (0x17, "DOOR_BUTTON_PRESS", AccessKind.EXIT_BUTTON),
        (0x1B, "DOOR_OPEN_ABNORMAL", AccessKind.FORCED_OPEN),
        (0x1C, "DOOR_OPEN_TIMEOUT", AccessKind.OPEN_TOO_LONG),
    ],
)
def test_a_door_opened_from_inside_by_force_or_for_too_long(minor: int, name: str, kind: AccessKind) -> None:
    """The exit button, a door forced open and a door open too long, as the alert stream tells them.

    The add-on fires an ``acs_alarm`` trigger of each, named after its code; the library names the code
    alike and tells the event as what it means, with its door.
    """
    frame = feed.frame_from_json(
        {
            "eventType": "AccessControllerEvent",
            "dateTime": "2026-01-01T08:00:00+01:00",
            "AccessControllerEvent": {"majorEventType": 5, "subEventType": minor, "doorNo": 1},
        }
    )
    assert frame is not None
    assert acs_code(5, minor) is AcsEvent[name]
    event = access_event_of(frame)
    assert event is not None
    assert (event.kind, event.door) == (kind, 1)


@pytest.mark.parametrize(
    ("name", "number"),
    [
        ("DURESS", 3),
        ("SOS", 7),
        ("LOCK_FORCED", 11),
        ("LOCK_LOW_BATTERY", 13),
        ("NO_MASK", 20),
        ("FIRE_INPUT", 21),
    ],
)
def test_the_intercom_alarms_by_their_number(name: str, number: int) -> None:
    """Each alarm of a video intercom is known by the number the SDK gives it (``byAlarmType``).

    The add-on fires a ``video_intercom_alarm`` trigger of each under the same number: a hijacking, an
    SOS, a smart lock pried open or low on battery, a face without a mask, the fire input.
    """
    alarm = read_alarm(notice(number))
    assert isinstance(alarm, IntercomNotice)
    assert NoticeCode(alarm.code).name == name


async def test_a_card_as_it_is_used() -> None:
    """A card let through comes on the alarm channel as it happens, with its door, its number and its person.

    The add-on fires an ``acs_alarm`` trigger of it (``minor_legal_card_pass``) with the card's number and
    the employee's; the door station's ``alarms()`` hands on the same, through port 8000 (``connect(...,
    sdk=True)``).
    """
    # The card's number at 64 in the body, the door at 104 and the employee's number at 136
    card = access((5, 0x01), {64: b"12345", 104: struct.pack(">I", 1), 136: struct.pack(">I", 7)})

    async def report(_body: bytes, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        writer.write(FakeSdkDevice.frame(Status.OK) + card)
        await reader.read()

    async with FakeSdkDevice(FakeIsapiDevice("door_station")) as device:
        device.channels[AlarmCommand.OPEN] = report
        account = (device.isapi.username, device.isapi.password)
        async with aiohikvision.connect("127.0.0.1", *account, port=device.port, sdk=True) as hik:
            assert hik.door_station is not None
            async with hik.door_station.alarms() as alarms:
                heard = await asyncio.wait_for(anext(alarms), WITHIN)
    assert isinstance(heard, AccessRecord)
    assert heard == AccessRecord(5, 0x01, WHEN, door=1, card="12345", employee="7")
    assert (heard.code, heard.access) == (AcsEvent.LEGAL_CARD_PASS, AccessKind.CARD)
