"""Every value has a numeric code that never changes: the codes released are frozen here."""

from __future__ import annotations

import pytest

from aiohikvision import AlertStream, CallStatusRead, Domain, PacketTime, Support, TriggerSource
from aiohikvision.behaviours import SearchClock
from aiohikvision.behaviours.rules import Source
from aiohikvision.models._coded import CodedEnum, coded
from aiohikvision.models.alarm_panel import Arming, Connection, PeripheralKind, Presence
from aiohikvision.models.detections import Detection
from aiohikvision.models.io import PortKind
from aiohikvision.models.settings import SettingKind
from aiohikvision.models.streaming import AudioCodec, StreamKind, VideoCodec
from aiohikvision.patterns.hikvision import Kind
from aiohikvision.services.intercom import CallStatus
from aiohikvision.services.intercom.access_log import DoorEvent, DoorMode
from aiohikvision.services.intercom.call_signal import CallCommand
from aiohikvision.services.intercom.indoor import Scene

RELEASED = {
    Arming: {"DISARMED": 1, "STAY": 2, "AWAY": 3, "ARMING": 4, "OTHER": 5},
    Presence: {
        "NOT_LINKED": 1,
        "ONLINE": 2,
        "OFFLINE": 3,
        "ON": 4,
        "OFF": 5,
        "TRIGGERED": 6,
        "FAULT": 7,
        "HEARTBEAT_LOST": 8,
        "OTHER": 9,
    },
    PeripheralKind: {
        "SIREN": 1,
        "KEYPAD": 2,
        "REPEATER": 3,
        "OUTPUT": 4,
        "OUTPUT_MODULE": 5,
        "CARD_READER": 6,
        "EXTENSION_MODULE": 7,
    },
    Connection: {"CONNECTED": 1, "DISCONNECTED": 2, "ADDRESS_CONFLICT": 3, "OTHER": 4},
    Support: {"PRESENT": 1, "ABSENT": 2, "UNKNOWN": 3},
    Domain: {
        "STREAMING": 1,
        "EVENTS": 2,
        "IO": 3,
        "VIDEO_INTERCOM": 4,
        "ACCESS_CONTROL": 5,
        "TWO_WAY_AUDIO": 6,
        "SMART": 7,
        "PTZ": 8,
        "HOLIDAYS": 9,
        "ALARM_PANEL": 10,
        "INDOOR_STATION": 11,
    },
    PacketTime: {"MS_20": 1, "MS_40": 2},
    AlertStream: {"MULTIPART": 1, "NONE": 2},
    CallStatusRead: {"ADVERTISED": 1, "ALWAYS": 2},
    TriggerSource: {"EVENT_TRIGGERS": 1, "TRIGGERS_CAP": 2},
    SearchClock: {"WALL_CLOCK": 1, "UTC": 2},
    Source: {"DEFAULT": 1, "RULE": 2, "OVERRIDE": 3},
    StreamKind: {"MAIN": 1, "SUB": 2, "THIRD": 3, "OTHER": 4},
    Kind: {"CAMERA": 1, "RECORDER": 2, "DOOR_STATION": 3, "OTHER": 4, "INDOOR_STATION": 5},
    VideoCodec: {"H264": 1, "H265": 2, "MJPEG": 3, "OTHER": 4},
    PortKind: {"INPUT": 1, "OUTPUT": 2},
    SettingKind: {"SELECT": 1, "NUMBER": 2, "SWITCH": 3, "TEXT": 4},
    CallStatus: {"IDLE": 1, "RINGING": 2, "ON_CALL": 3},
    CallCommand: {
        "REQUEST": 1,
        "CANCEL": 2,
        "ANSWER": 3,
        "REJECT": 4,
        "BELL_TIMEOUT": 5,
        "HANG_UP": 6,
        "DEVICE_ON_CALL": 7,
    },
    Scene: {"AT_HOME": 1, "OUT": 2, "ASLEEP": 3, "CUSTOM": 4},
    DoorEvent: {
        "UNLOCKED": 1,
        "LOCKED": 2,
        "OPENED": 3,
        "CLOSED": 4,
        "FORCED_OPEN": 5,
        "OPEN_TOO_LONG": 6,
        "EXIT_BUTTON_PRESSED": 7,
        "EXIT_BUTTON_RELEASED": 8,
        "ALWAYS_OPEN_BEGIN": 9,
        "ALWAYS_OPEN_END": 10,
        "ALWAYS_CLOSED_BEGIN": 11,
        "ALWAYS_CLOSED_END": 12,
        "LOCK_OPEN_TOO_LONG": 13,
        "REMOTE_OPEN": 14,
        "REMOTE_CLOSE": 15,
        "REMOTE_ALWAYS_OPEN": 16,
        "REMOTE_ALWAYS_CLOSED": 17,
        "ABNORMALLY_UNLOCKED": 18,
        "NOT_CLOSED": 19,
        "UNLOCK_RECORDED": 20,
        "NOT_OPENED": 21,
        "FIRE_ALWAYS_OPEN_BEGIN": 22,
        "FIRE_ALWAYS_OPEN_END": 23,
        "MONITOR_OPEN": 24,
        "PASSWORD_OPEN": 25,
        "LOCK_INPUT_SHORT_CIRCUIT": 26,
        "LOCK_INPUT_BROKEN_CIRCUIT": 27,
        "LOCK_INPUT_EXCEPTION": 28,
        "CONTACT_INPUT_SHORT_CIRCUIT": 29,
        "CONTACT_INPUT_BROKEN_CIRCUIT": 30,
        "CONTACT_INPUT_EXCEPTION": 31,
        "EXIT_BUTTON_INPUT_SHORT_CIRCUIT": 32,
        "EXIT_BUTTON_INPUT_BROKEN_CIRCUIT": 33,
        "EXIT_BUTTON_INPUT_EXCEPTION": 34,
    },
    DoorMode: {"NORMAL": 1, "ALWAYS_OPEN": 2, "ALWAYS_CLOSED": 3},
    Detection: {
        "MOTION": 1,
        "TAMPER": 2,
        "LINE_CROSSING": 3,
        "INTRUSION": 4,
        "REGION_ENTRANCE": 5,
        "REGION_EXITING": 6,
        "SCENE_CHANGE": 7,
        "FACE": 8,
        "PIR": 9,
        "VIDEO_LOSS": 10,
        "THERMOMETRY": 11,
    },
    AudioCodec: {
        "G711_ULAW": 1,
        "G711_ALAW": 2,
        "G722": 3,
        "G726": 4,
        "AAC": 5,
        "MP2L2": 6,
        "MP3": 7,
        "PCM": 8,
        "OPUS": 9,
        "OTHER": 10,
    },
}


@pytest.mark.parametrize("values", list(RELEASED), ids=lambda values: values.__name__)
def test_the_codes_never_change(values: type[CodedEnum]) -> None:
    """A released code keeps its value, and a value is found by its code."""
    assert {member.name: member.code for member in values} == RELEASED[values]
    for member in values:
        assert values.from_code(member.code) is member
    assert values.from_code(0) is None


def test_every_value_needs_its_own_code() -> None:
    """A value without a code, or two values with one code, are found when the class is made."""

    class Colour(CodedEnum):
        RED = "red"
        GREEN = "green"

    with pytest.raises(TypeError, match="GREEN"):
        coded(RED=1)(Colour)
    with pytest.raises(TypeError, match="share"):
        coded(RED=1, GREEN=1)(Colour)
    assert coded(RED=1, GREEN=2)(Colour).GREEN.code == 2
