"""The code tables: access control event types, response codes, log types, event types."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from aiohikvision.isapi.wire import faults, feed
from aiohikvision.isapi.wire.codes import (
    ERROR_CODES,
    MODULE_ERRORS,
    MODULES,
    meaning_of,
    module_of,
    sub_status_of,
)
from aiohikvision.isapi.wire.xmlview import parse
from aiohikvision.parsers.acs_codes import MAJORS, AcsAlarm, AcsEvent, AcsException, AcsOperation, acs_code
from aiohikvision.parsers.log_types import LOG_TYPES, LogMajor, log_major, log_name
from aiohikvision.parsers.vocabulary import DEVICE_WIDE, SMART, SWITCHABLE, Kind, canonical, kinds_of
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
    # Two alarms the Hikvision Doorbell add-on fires on, by these numbers: not their RESUME codes
    assert AcsAlarm.SECURITY_MODULE_DESMANTLE_ALARM.value == 0x40F
    assert AcsAlarm.FIRE_IMPORT_SHORT_CIRCUIT.value == 0x415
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
        (0x36, acslog.AccessKind.FACE),  # with a fingerprint
        (0x3C, acslog.AccessKind.FACE),  # with a card
        (0x42, acslog.AccessKind.FACE),  # with both
        (0x3D, None),  # a face and a card refused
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


@pytest.mark.parametrize(
    ("minor", "kind"),
    [
        (AcsAlarm.STRESS_ALARM, acslog.AccessKind.DURESS),
        (AcsAlarm.EMERGENCY_BUTTON_TRIGGER, acslog.AccessKind.PANIC_BUTTON),
        (AcsAlarm.FIRE_IMPORT_SHORT_CIRCUIT, acslog.AccessKind.FIRE_INPUT),
        (AcsAlarm.FIRE_IMPORT_BROKEN_CIRCUIT, acslog.AccessKind.FIRE_INPUT),
        (AcsAlarm.FIRE_BUTTON_TRIGGER, acslog.AccessKind.FIRE_BUTTON),
        (AcsAlarm.SECURITY_MODULE_DESMANTLE_ALARM, acslog.AccessKind.MODULE_TAMPER),
        (AcsAlarm.CARD_MAX_AUTHENTICATE_FAIL, acslog.AccessKind.CARD_FAILURES),
        (AcsAlarm.HOST_DESMANTLE_ALARM, acslog.AccessKind.TAMPER),
        (AcsAlarm.CARD_READER_DESMANTLE_ALARM, acslog.AccessKind.TAMPER),
        (AcsAlarm.HOST_DESMANTLE_RESUME, None),  # the end of an alarm tells nothing new
        (AcsAlarm.FIRE_IMPORT_RESUME, None),
        (AcsAlarm.EMERGENCY_BUTTON_RESUME, None),
    ],
)
def test_the_intercom_alarms_tell_a_person(minor: AcsAlarm, kind: acslog.AccessKind | None) -> None:
    """Each alarm of the access log comes out as its own kind, from the log as from the alert stream."""
    frame = acslog.frame_from_entry({"major": 1, "minor": minor.value, "time": "2026-01-01 08:00:00"})
    assert frame is not None
    access = acslog.access_event_of(frame)
    assert (access.kind if access else None) is kind
    alert = feed.frame_from_json(
        {
            "eventType": "AccessControllerEvent",
            "dateTime": "2026-01-01T08:00:00+01:00",
            "AccessControllerEvent": {"majorEventType": 1, "subEventType": minor.value},
        }
    )
    assert alert is not None
    assert alert.extra == {"major": 1, "minor": minor.value, "door": None}
    told = acslog.access_event_of(alert)
    assert (told.kind if told else None) is kind


def test_the_alert_stream_names_the_door_of_an_access_event() -> None:
    """An access controller event in XML keeps its codes and its door; another event has none."""
    xml = (
        '<EventNotificationAlert xmlns="http://www.isapi.org/ver20/XMLSchema">'
        "<eventType>AccessControllerEvent</eventType><eventState>active</eventState>"
        "<dateTime>2026-01-01T08:00:00+01:00</dateTime><AccessControllerEvent>"
        "<majorEventType>5</majorEventType><subEventType>229</subEventType><doorNo>2</doorNo>"
        "</AccessControllerEvent></EventNotificationAlert>"
    )
    frame = feed.frame_from_xml(parse(xml))
    assert frame is not None
    assert (frame.extra["major"], frame.extra["minor"], frame.extra["door"]) == (5, 0xE5, 2)
    access = acslog.access_event_of(frame)
    assert access == acslog.AccessEvent(acslog.AccessKind.PASSWORD, 2, frame.device_time)
    motion = feed.frame_from_xml(
        parse(xml.replace("<subEventType>229", "<subEventType>3").replace("5</major", "1</major"))
    )
    assert motion is not None
    assert motion.raw_type == "VMD"  # still the door station's motion
    assert acslog.access_event_of(motion) is None
    other = feed.frame_from_json({"eventType": "VMD", "majorEventType": 1, "subEventType": 3})
    assert other is not None
    assert "major" not in other.extra
    assert acslog.access_event_of(other) is None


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


def test_a_modules_error_has_its_module_and_its_words() -> None:
    assert MODULE_ERRORS[0x00200003] == ("userNameLocked", "The account is locked")
    assert module_of(0x00200003) == "user"
    assert module_of(0x004000FF) == "network"  # no error of the table, but of the module
    assert meaning_of(0x00200003) == "The account is locked"
    assert MODULE_ERRORS[0x0060000A][0] is None  # some have no name
    assert meaning_of(0x0060000A) == "The camera of the channel is offline"
    assert meaning_of(0x40000002) == "lowPrivilege"  # a sub status, as it is
    assert module_of(0x40000002) is None
    assert (meaning_of(0x12345678), meaning_of(None), module_of(None)) == (None, None, None)


def test_a_modules_error_changes_no_fault() -> None:
    """The two tables share no code, and a module's error is never read as a sub status."""
    assert not MODULE_ERRORS.keys() & ERROR_CODES.keys()
    assert {module_of(code) for code in MODULE_ERRORS if code} <= set(MODULES.values())
    assert sub_status_of(0x00200005) is None  # lowPrivilege among the users' errors
    assert not faults.DeviceRejected("busy", 503, error_code=0x00F00002).retryable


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


VIDEO_DIAGNOSIS = (
    "luma",
    "chroma",
    "snow",
    "streak",
    "freeze",
    "sigLose",
    "clarity",
    "jitter",
    "block",
    "flowers",
    "noise",
    "ghost",
    "purple",
    "ICR",
    "protectiveFilm",
)
"""The event types of a camera's diagnosis of its own picture, as a DS-2CD2387G2-LU lists them."""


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
        ("PALMismatch", Kind.VIDEO_MISMATCH),
        ("resolutionMismatch", Kind.OTHER),
    ],
)
def test_the_new_event_types(raw: str, kind: Kind) -> None:
    assert canonical(raw) is kind


@pytest.mark.parametrize(
    ("raw", "kind"),
    [
        ("loitering", Kind.LOITERING),
        ("group", Kind.GATHERING),
        ("rapidMove", Kind.FAST_MOVING),
        ("running", Kind.RUNNING),
        ("parking", Kind.PARKING),
        ("leavePosition", Kind.ABSENCE),
        ("Retention", Kind.OVERSTAY),
        ("peopleNumChange", Kind.PEOPLE_NUMBER),
        ("PeopleCounting", Kind.PEOPLE_COUNTING),
        ("personDensityDetection", Kind.CROWD_DENSITY),
        ("personQueueTime", Kind.QUEUE),
        ("violentMotion", Kind.VIOLENT_MOTION),
        ("failDown", Kind.FALL),
        ("peopleDetection", Kind.PERSON),
        ("mixedTargetDetection", Kind.MIXED_TARGET),
        ("whiteFaceContrast", Kind.STRANGER),
        ("whiteListFaceContrast", Kind.STRANGER),
        ("HFPD", Kind.FREQUENT_PERSON),
        ("LFPD", Kind.RARE_PERSON),
        ("noMaskDetection", Kind.NO_MASK),
        ("safetyHelmetDetection", Kind.HARD_HAT),
        ("playCellphone", Kind.PHONE_USE),
        ("reverseEntrance", Kind.REVERSE_ENTRY),
        ("fireDetection", Kind.FIRE),
        ("smokeAndFireDetection", Kind.FIRE),
        ("smokeDetection", Kind.SMOKE),
        ("fireEscapeDetection", Kind.FIRE_LANE),
        ("shipsDetection", Kind.SHIP),
        ("vibrationDetection", Kind.VIBRATION),
        ("AID", Kind.TRAFFIC_INCIDENT),
        ("TFS", Kind.TRAFFIC_VIOLATION),
        ("highTempAlarm", Kind.HIGH_TEMPERATURE),
        ("poe", Kind.POWER),
        ("voltageinstable", Kind.POWER),
        ("batteryStatus", Kind.BATTERY),
        ("certificateRevocation", Kind.CERTIFICATE),
        ("dataPrealarm", Kind.DATA_USAGE),
        # Spellings of kinds that were there
        ("TMA", Kind.THERMOMETRY),
        ("TMPA", Kind.THERMOMETRY),
        ("TDA", Kind.THERMOMETRY),
        ("alarmResult", Kind.FACE),
        ("faceContrastSuccess", Kind.FACE),
        ("vehicleMatchResult", Kind.ANPR),
        ("vehicleRcogResult", Kind.ANPR),
        ("videoException", Kind.BAD_VIDEO),
        ("recordException", Kind.RECORDING_FAILURE),
        ("hide", Kind.TAMPER),
        ("radarFieldDetection", Kind.INTRUSION),
        ("radarLineDetection", Kind.LINE_CROSSING),
        ("audioLoss", Kind.AUDIO_EXCEPTION),
        # An access controller's events have names of their own (AccessKind); data sent at
        # intervals and the alarms of vehicle recorders have none
        ("AccessControllerEvent", Kind.OTHER),
        ("cardMatch", Kind.OTHER),
        ("heatmap", Kind.OTHER),
        ("TPS", Kind.OTHER),
        ("rollover", Kind.OTHER),
    ],
)
def test_the_event_types_of_analytics_and_of_the_device_itself(raw: str, kind: Kind) -> None:
    assert canonical(raw) is kind


@pytest.mark.parametrize(
    ("raw", "kind"),
    [
        # A wireless-alarm camera, DS-2CD2532F-IWS (hikvision_next #220)
        ("WLSensor", Kind.WIRELESS_SENSOR),
        ("callhelp", Kind.CALL_FOR_HELP),
        # Recorders: an alarm input set off in software, and analytics (hikvision_next #67, #302)
        ("softIO", Kind.IO),
        ("objectsThrownDetection", Kind.THROWN_OBJECT),
        ("ebikeEnterElevator", Kind.EBIKE_IN_ELEVATOR),
        ("persondensitydetection", Kind.CROWD_DENSITY),
        # The diagnosis of a DS-2CD2387G2-LU's picture (pyHik #81)
        *((raw, Kind.VIDEO_QUALITY) for raw in VIDEO_DIAGNOSIS),
        # What they mean is not known, or no event
        ("channelOccupy", Kind.OTHER),
        ("ChannelPassingEvent", Kind.OTHER),
        ("temperatureIntervalMeasurement", Kind.OTHER),
        ("ROI", Kind.OTHER),
        ("Unkown", Kind.OTHER),
    ],
)
def test_the_event_types_found_in_the_lists_of_devices(raw: str, kind: Kind) -> None:
    assert canonical(raw) is kind


def test_the_kinds_of_a_list_leave_the_unknown_out() -> None:
    assert kinds_of(["VMD", "motion", "fireDetection", "somethingNew", ""]) == {Kind.MOTION, Kind.FIRE}
    assert canonical(None) is Kind.OTHER


def test_the_kinds_of_before_keep_their_places() -> None:
    """Consumers name their entities after these: new kinds do not join them."""
    assert Kind.LOITERING not in SMART
    assert Kind.LOITERING not in SWITCHABLE
    assert {Kind.STORAGE, Kind.NETWORK, Kind.ILLEGAL_ACCESS, Kind.DOORBELL, Kind.BATTERY} <= DEVICE_WIDE


def test_each_log_type_is_under_one_major_type() -> None:
    minors = [minor for types in LOG_TYPES.values() for minor in types]
    assert len(minors) == len(set(minors))
    assert set(LOG_TYPES) == set(LogMajor)
    assert all(text and not text.endswith(".") for types in LOG_TYPES.values() for text in types.values())


@pytest.mark.parametrize(
    ("meta_id", "major", "name"),
    [
        ("log.std-cgi.com/Alarm/motDetStart", LogMajor.ALARM, "Motion began"),
        ("log.std-cgi.com/Operation/remoteReboot", LogMajor.OPERATION, "Restarted over the network"),
        ("log.std-cgi.com/Infomation/hdFormatStart", LogMajor.INFORMATION, "The formatting of a disk began"),
        ("log.std-cgi.com/Alarm", LogMajor.ALARM, None),  # a major type alone
        ("log.std-cgi.com/Exception/somethingNew", LogMajor.EXCEPTION, None),
        ("ACLoss", LogMajor.EXCEPTION, "Mains power lost"),  # a minor type alone
        ("somethingNew", None, None),
        ("", None, None),
    ],
)
def test_a_log_entry_is_named_by_its_meta_id(meta_id: str, major: LogMajor | None, name: str | None) -> None:
    assert log_major(meta_id) is major
    assert log_name(meta_id) == name
