"""The code tables: access control event types, response codes, event types."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from aiohikvision.isapi.wire import faults
from aiohikvision.isapi.wire.codes import ERROR_CODES, sub_status_of
from aiohikvision.parsers.acs_codes import MAJORS, AcsAlarm, AcsEvent, AcsException, AcsOperation, acs_code
from aiohikvision.parsers.vocabulary import Kind, canonical
from aiohikvision.services.intercom import access_log as acslog

if TYPE_CHECKING:
    from enum import IntEnum


@pytest.mark.parametrize("enum", list(MAJORS.values()))
def test_each_minor_type_is_one_member(enum: type[IntEnum]) -> None:
    """An enum that repeated a value would make aliases, and a code would lose a name."""
    assert len(enum.__members__) == len(list(enum))


def test_spot_codes_have_their_values() -> None:
    assert AcsAlarm.ALARMIN_SHORT_CIRCUIT.value == 0x400
    assert AcsAlarm.STRESS_ALARM.value == 0x40A
    assert AcsException.NET_BROKEN.value == 0x27
    assert AcsException.MODULE_4G_ONLINE.value == 0x438
    assert AcsOperation.REMOTE_OPEN_DOOR.value == 0x400
    assert AcsEvent.LEGAL_CARD_PASS.value == 0x01
    assert AcsEvent.DOORBELL_RINGING.value == 0x25
    assert AcsEvent.FACE_VERIFY_PASS.value == 0x4B
    assert AcsEvent.FULL_STAFF.value == 0xC1


def test_a_code_is_found_by_its_major_and_minor() -> None:
    assert acs_code(5, 0x4B) is AcsEvent.FACE_VERIFY_PASS
    assert acs_code(1, 0x400) is AcsAlarm.ALARMIN_SHORT_CIRCUIT
    assert acs_code(3, 0x400) is AcsOperation.REMOTE_OPEN_DOOR
    assert acs_code(4, 0x01) is None  # no such major
    assert acs_code(3, 0x78) is None  # a DS-KD8003's status read: not in the table


def test_the_door_codes_agree_with_the_table() -> None:
    """Each door event the library named before has the table's name for its code, when it has one."""
    named = {event: acs_code(event.major, event.minor) for event in acslog.DoorEvent}
    assert named[acslog.DoorEvent.OPENED] is AcsEvent.DOOR_OPEN_NORMAL
    assert named[acslog.DoorEvent.REMOTE_OPEN] is AcsOperation.REMOTE_OPEN_DOOR
    # Measured on a DS-KD8003, not in the table
    assert named[acslog.DoorEvent.MONITOR_OPEN] is None


def test_an_unnamed_entry_keeps_its_raw_type_and_gets_its_name() -> None:
    frame = acslog.frame_from_entry({"major": 5, "minor": 0x4B, "time": "2026-01-01 08:00:00"})
    assert frame is not None
    assert frame.raw_type == "acs_5_75"
    assert frame.extra["minor_name"] == "face_verify_pass"

    door = acslog.frame_from_entry({"major": 5, "minor": 0x19})
    assert door is not None
    assert (door.raw_type, door.extra["minor_name"]) == ("door_open", "door_open_normal")

    unknown = acslog.frame_from_entry({"major": 3, "minor": 0x78})
    assert unknown is not None
    assert unknown.extra["minor_name"] is None


@pytest.mark.parametrize(
    ("minor", "kind"),
    [
        (0x4B, acslog.AccessKind.FACE),
        (0x4D, acslog.AccessKind.FACE),
        (0x26, acslog.AccessKind.FINGERPRINT),
        (0x28, acslog.AccessKind.FINGERPRINT),
        (0x48, acslog.AccessKind.FINGERPRINT),
        (0x01, acslog.AccessKind.CARD),
        (0x4C, None),  # a face refused
        (0x27, None),  # a fingerprint that did not match
    ],
)
def test_face_and_fingerprint_passes_tell_a_person(minor: int, kind: acslog.AccessKind | None) -> None:
    frame = acslog.frame_from_entry({"major": 5, "minor": minor, "doorNo": 1, "time": "2026-01-01 08:00:00"})
    assert frame is not None
    access = acslog.access_event_of(frame)
    assert (access.kind if access else None) is kind
    if access:
        assert access.door == 1


def test_error_codes_name_their_sub_status() -> None:
    assert ERROR_CODES[0x40000001] == ("notSupport", 4)
    assert ERROR_CODES[0x20000004] == ("deviceBusy", 2)
    assert sub_status_of(0x40000002) == "lowPrivilege"
    assert sub_status_of(0x12345678) is None
    assert sub_status_of(None) is None


def test_todays_sub_status_sets_are_in_the_table() -> None:
    """The sets the classifier reads keep what devices write; most are in the table."""
    known = {sub.lower() for sub, _ in ERROR_CODES.values()}
    assert {"notsupport", "invalidoperation", "methodnotallowed"} <= known & faults._UNSUPPORTED_SUB
    assert "lowprivilege" in known & faults._PRIVILEGE_SUB
    assert known >= faults._BUSY_SUB


@pytest.mark.parametrize(
    "body",
    [
        "<ResponseStatus><statusCode>2</statusCode><subStatusCode>deviceBusy</subStatusCode>"
        "<errorCode>536870916</errorCode></ResponseStatus>",
        '{"statusCode": 2, "subStatusCode": "deviceBusy", "errorCode": 536870916}',
        '{"statusCode": 2, "subStatusCode": "deviceBusy", "errorCode": "0x20000004"}',
    ],
)
def test_the_error_code_is_read_and_a_busy_device_may_be_retried(body: str) -> None:
    assert faults.read_status(body).error_code == 0x20000004
    fault = faults.classify(503, body)
    assert isinstance(fault, faults.DeviceRejected)
    assert fault.error_code == 0x20000004
    assert fault.retryable


def test_a_busy_device_is_known_by_its_error_code_alone() -> None:
    assert faults.DeviceRejected("busy", 503, error_code=0x20000003).retryable
    assert not faults.DeviceRejected("bad", 400, "badParameters", error_code=0x60000001).retryable
    assert not faults.DeviceRejected("bad", 400).retryable


@pytest.mark.parametrize("raw", ["", "abc", None])
def test_an_error_code_that_is_no_number_is_left_out(raw: str | None) -> None:
    xml = f"<ResponseStatus><errorCode>{raw}</errorCode></ResponseStatus>" if raw is not None else "<x/>"
    assert faults.read_status(xml).error_code is None
    assert faults.read_status('{"errorCode": [1]}').error_code is None


@pytest.mark.parametrize(
    ("raw", "kind"),
    [
        ("videomismatch", Kind.VIDEO_MISMATCH),
        ("badvideo", Kind.BAD_VIDEO),
        ("attendedBaggage", Kind.ATTENDED_BAGGAGE),
        ("unattendedBaggage", Kind.UNATTENDED_BAGGAGE),
        ("recordingfailure", Kind.RECORDING_FAILURE),
        ("hdBadBlock", Kind.STORAGE),
        ("severeHDFailure", Kind.STORAGE),
        ("diskUnformat", Kind.STORAGE),
        ("highHDTemperature", Kind.STORAGE),
        ("lowHDTemperature", Kind.STORAGE),
        ("hdImpact", Kind.STORAGE),
        ("PALMismatch", Kind.OTHER),
    ],
)
def test_the_new_event_types(raw: str, kind: Kind) -> None:
    assert canonical(raw) is kind
