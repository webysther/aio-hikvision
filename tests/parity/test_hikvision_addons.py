"""Parity with the Hikvision Doorbell add-on (Hikvision-Addons): its code and the library, on one device.

The add-on talks to a device through Hikvision's proprietary SDK, which is neither loaded nor
needed here. Its ISAPI goes through one call of the SDK (``NET_DVR_STDXMLConfig``), which
:class:`RelaySdk` stands for: it sends the request to the fake device over HTTP and hands the
answer back, so the add-on's own commands run whole. The SDK's other calls fail, as they do on
a device that lacks them, and the add-on falls back on ISAPI where it can; what it does over the
SDK alone (its voice) is not measured, and the test says so, but for what it hands the SDK in one
structure (a ring, a notice): the test takes the structure, and compares its fields with what the
library sends through port 8000.

What its Home Assistant entities call (the callbacks of ``mqtt_input.py``) is called here with
a message as MQTT brings it, the entities replaced by mocks.
"""

from __future__ import annotations

import asyncio
import contextlib
import ctypes
import json
import struct
import warnings
from collections import defaultdict
from dataclasses import dataclass, field, replace
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, Final
from unittest.mock import MagicMock
from xml.etree import ElementTree as ET

import pytest
from aiohttp import web

import aiohikvision
from aiohikvision import CallServer, ExtensionState, Transport, indoor_extension
from aiohikvision.isapi.wire.feed import FeedFrame
from aiohikvision.isapi.wire.xmlview import parse
from aiohikvision.parsers.acs_codes import acs_code
from aiohikvision.sdk.alarm_frames import AccessRecord, AlarmCommand, IntercomNotice, NoticeCode
from aiohikvision.sdk.call_frames import CallPortCommand
from aiohikvision.sdk.frames import Status
from aiohikvision.sdk.intercom_frames import IntercomCommand
from aiohikvision.services.intercom.access_log import AccessKind, access_event_of
from aiohikvision.services.intercom.call_signal import CALL_SIGNAL_PATH
from aiohikvision.services.intercom.indoor import ALARM_PATH, SCENE_PATH, Scene
from aiohikvision.services.intercom.pins import CONFIG_PATH
from tests.fakes import FakeIsapiDevice, FakeSdkDevice
from tests.fakes.sip_server import FakeSipServer
from tests.isapi.test_door_station_people import DELETE, SETUP, Directory, Passwords, at
from tests.isapi.test_indoor_station import indoor_station
from tests.parity._harness import connect, load, row, writes, xml_differences
from tests.sdk.test_access_frames import access
from tests.sdk.test_alarm_frames import notice

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Callable
    from pathlib import Path

    from aiohttp.test_utils import TestServer

    from aiohikvision.patterns.indoor_station import IndoorStation
    from tests.parity.conftest import Serve

pytestmark = [
    pytest.mark.parity,
    # ctypes, of the add-on's structures, on Python 3.14; the SDK's paths, spelled for Windows
    pytest.mark.filterwarnings("ignore::DeprecationWarning"),
    pytest.mark.filterwarnings("ignore::SyntaxWarning"),
]

PROJECT: Final = "Addons"
MODULES: Final = ("sdk", "config", "doorbell", "mqtt", "mqtt_input", "user_management", "event", "input")
"""The add-on's modules, named as any others: taken out of ``sys.modules`` with it."""
DEPENDENCIES: Final = ("requests", "loguru", "goodconf", "pydantic", "ha_mqtt_discoverable", "paho.mqtt")
REFUSED: Final = 23
"""The SDK's error for what a device does not support."""
SECRET: Final = "REDACTED-1"  # noqa: S105
"""An invented password."""
PICTURE: Final = b"\xff\xd8\xff\xe0" + bytes(200) + b"\xff\xd9"
"""A picture long enough for the add-on, which takes one under 100 bytes for an error."""


def addon(module: str = "mqtt_input") -> Any:
    """Return a module of the add-on, from its clone, its log kept quiet."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        loaded = load(
            "Hikvision-Addons",
            module,
            under="hikvision-doorbell/src",
            requires=DEPENDENCIES,
            isolate=MODULES,
        )
    loguru = pytest.importorskip("loguru")
    with contextlib.suppress(ValueError):  # removed already
        loguru.logger.remove(0)
    return loaded


class RelaySdk:
    """Stands for Hikvision's SDK: its ISAPI calls reach the fake device, its other calls fail."""

    def __init__(self, fake: FakeIsapiDevice, port: int) -> None:
        """Relay to the fake device served on ``port``."""
        requests = pytest.importorskip("requests")
        self._url = f"http://127.0.0.1:{port}"
        self._session = requests.Session()
        self._session.auth = requests.auth.HTTPDigestAuth(fake.username, fake.password)
        self.takes: dict[str, Callable[..., Any]] = {}
        """Calls of the SDK a test stands for, by name."""

    def __getattr__(self, name: str) -> Callable[..., Any]:
        """Return a call of the SDK by its name: 0, its failure, for any not stood for."""
        if not name.startswith("NET_DVR_"):
            raise AttributeError(name)
        known: dict[str, Callable[..., Any]] = {
            "NET_DVR_STDXMLConfig": self._isapi,
            "NET_DVR_GetLastError": lambda: REFUSED,
            "NET_DVR_GetErrorMsg": lambda _code: b"not supported",
        }
        return (known | self.takes).get(name, lambda *_arguments: 0)

    def _isapi(self, _user: int, asked: Any, answered: Any) -> int:
        """Send the request the structure holds, and write the answer in the caller's buffer."""
        method, _, path = ctypes.string_at(asked.lpRequestUrl).decode().partition(" ")
        body = ctypes.string_at(asked.lpInBuffer, asked.dwInBufferSize)
        reply = self._session.request(method, self._url + path, data=body, timeout=5)
        if not reply.ok:
            return 0
        answer = reply.content + b"\0"
        ctypes.memmove(answered.lpOutBuffer, answer, len(answer))
        return 1


@dataclass
class Addon:
    """The add-on's doorbell and its MQTT commands, on a fake device."""

    doorbell: Any
    commands: Any
    """Its ``MQTTInput``, whose callbacks are what Home Assistant's buttons run."""
    entities: defaultdict[str, MagicMock] = field(default_factory=lambda: defaultdict(MagicMock))

    async def press(self, command: str, payload: bytes = b"PRESS") -> None:
        """Run a command as a message of Home Assistant does, away from the event loop."""
        callback = getattr(self.commands, f"_{command}_callback")
        await asyncio.to_thread(callback, None, self.doorbell, SimpleNamespace(payload=payload, topic=""))

    def shown(self, entity: str) -> Any:
        """Return the attributes an entity was last given."""
        return self.entities[entity].set_attributes.call_args.args[0]


def made(fake: FakeIsapiDevice, server: TestServer, *, indoor: bool = False) -> Addon:
    """Make the add-on's doorbell, logged in, and its commands, without MQTT."""
    modules = addon()
    config = SimpleNamespace(
        name="Door",
        ip=f"127.0.0.1:{server.port}",  # its snapshot's address; the SDK's port is another
        port=8000,
        username=fake.username,
        password=fake.password,
        output_relays=None,
    )
    assert server.port is not None
    doorbell = modules.Doorbell(0, config, RelaySdk(fake, server.port))
    doorbell.user_id = 0
    doorbell._type = modules.DeviceType.INDOOR if indoor else modules.DeviceType.OUTDOOR
    commands = modules.MQTTInput.__new__(modules.MQTTInput)
    station = Addon(doorbell, commands)
    commands._sensors = {doorbell: station.entities}
    return station


def without_namespace(document: str) -> str:
    """Return a command without the namespace and version the library writes and the add-on does not."""
    return document.replace(' version="2.0" xmlns="http://www.isapi.org/ver20/XMLSchema"', "")


# ----------------------------------------------------------------------- connection and the device


@row(PROJECT, "Raw ISAPI request")
async def test_raw_isapi_request(serve: Serve) -> None:
    """Both send a request as given and return the device's answer as text.

    Before: the text ``GET /ISAPI/System/deviceInfo`` written in its ISAPI entity. After: ``await
    hik.device.link.call("GET", "/ISAPI/System/deviceInfo")`` (``.text``).
    """
    fake = FakeIsapiDevice("door_station")
    server = await serve(fake)
    station = made(fake, server)
    await station.press("isapi_input", b"GET /ISAPI/System/deviceInfo")
    async with connect(fake, server) as hik:
        ours = await hik.device.link.call("GET", "/ISAPI/System/deviceInfo")
    assert ours.text == station.shown("isapi_text")["response"]


@row(PROJECT, "Name, model, serial, firmware")
async def test_name_model_serial_firmware(serve: Serve) -> None:
    """Both read the model, serial and firmware of the device; the add-on's name is its configuration's.

    Before: ``doorbell.get_device_info()``, the parsed document. After: ``hik.name``, ``hik.model``,
    ``hik.serial``, ``hik.firmware``.
    """
    fake = FakeIsapiDevice("door_station")
    server = await serve(fake)
    info = await asyncio.to_thread(made(fake, server).doorbell.get_device_info)
    async with connect(fake, server) as hik:
        for element, ours in {
            "deviceName": hik.name,
            "model": hik.model,
            "serialNumber": hik.serial,
            "firmwareVersion": str(hik.firmware).split(" build")[0],
        }.items():
            assert ours == info.findtext(f"{{*}}{element}"), element


@row(PROJECT, "Reboot")
async def test_reboot(serve: Serve) -> None:
    """Both ask the device to restart with the same request.

    Before: the reboot button (``doorbell.reboot_device()``). After: ``await hik.reboot()``.
    """
    fake = FakeIsapiDevice("door_station")
    server = await serve(fake)
    await made(fake, server).press("reboot")
    first = [path for path, _ in writes(fake)]
    async with connect(fake, server) as hik:
        await hik.reboot()
    assert [path for path, _ in writes(fake)] == first == ["/ISAPI/System/reboot"]


@row(PROJECT, "Whether the device answers")
def test_whether_the_device_answers() -> None:
    """Both tell whether the device answers: the add-on from the SDK's exception callback, not run here.

    Before: the online state sensor (option ``online_sensor``). After: ``await hik.check()``, which
    raises ``Unreachable``; ``hik.events.connected`` while the alert stream runs.
    """
    addon()
    pytest.skip("the add-on's online sensor is the SDK's exception callback")


# ---------------------------------------------------------------------------------------- snapshots


async def snapshots(serve: Serve) -> tuple[bytes, bytes, list[str]]:
    """Take a picture with both, 1280x720; return each and what was asked for."""
    fake = FakeIsapiDevice("door_station")
    for channel in (1, 101):
        fake.responders[f"/ISAPI/Streaming/channels/{channel}/picture"] = lambda _method, _body: web.Response(
            body=PICTURE, content_type="image/jpeg"
        )
    server = await serve(fake)
    doorbell = made(fake, server).doorbell
    taken: list[bytes] = []

    def keep(picture: bytes) -> str:
        taken.append(picture)
        return "snapshot.jpg"

    doorbell._save_snapshot_result = keep  # it writes to the disk
    await asyncio.to_thread(doorbell.take_snapshot)
    async with connect(fake, server) as hik:
        assert hik.device.streaming is not None
        ours = await hik.device.streaming.snapshot(width=1280, height=720)
    asked = [path for _, path in fake.requests if "/picture" in path]
    return taken[0], ours, [asked[0], asked[-1]]


@row(PROJECT, "Snapshot")
async def test_snapshot(serve: Serve) -> None:
    """Both take the same picture of the door.

    Before: the snapshot button (``doorbell.take_snapshot()``, saved as a file). After: ``await
    hik.camera.snapshot()``, the JPEG's bytes.
    """
    theirs, ours, _ = await snapshots(serve)
    assert ours == theirs == PICTURE


@row(PROJECT, "Snapshot at a given size")
async def test_snapshot_at_a_given_size(serve: Serve) -> None:
    """Both ask for the size in the same words; the add-on always for 1280x720.

    Before: ``doorbell.take_snapshot()``, always 1280x720. After: ``await
    hik.device.streaming.snapshot(width=1280, height=720)``.
    """
    _, _, (theirs, ours) = await snapshots(serve)
    assert set(ours.partition("?")[2].split("&")) <= set(theirs.partition("?")[2].split("&"))
    assert "videoResolutionWidth=1280" in ours
    assert "videoResolutionHeight=720" in ours


# -------------------------------------------------------------------------------------------- calls


@row(PROJECT, "A visitor rings")
def test_a_visitor_rings() -> None:
    """Both tell when a visitor rings: the add-on from the SDK's alarms, the library over SIP.

    Before: the call state sensor turns ``ringing``, and the ring event. After:
    ``CallServer(transport, advertise=..., on_change=changed)``: ``changed(call)`` with
    ``call.state`` ``CallState.RINGING``. Differs: the door station must call the library: its VoIP
    line points at this machine (``await door.point_voip_line(server, port)``), where the SDK's
    alarm channel only listens. Through port 8000 (``connect(..., sdk=True)``) the library listens too:
    ``hik.events`` has the ``doorbell`` event, which tells of the ring and cannot answer it.
    """
    addon()
    pytest.skip("the add-on hears the ring on the SDK's alarm channel; the library is called over SIP")


@row(PROJECT, "Call status")
@pytest.mark.parametrize("status", ["idle", "ring", "onCall"])
async def test_call_status(serve: Serve, status: str) -> None:
    """Both read where the call stands from the same document.

    Before: the call status button, or its poll (``CallStatus.status``). After: ``await
    hik.door_station.call_status()`` (``CallStatus.IDLE``, ``RINGING``, ``ON_CALL``).
    """
    fake = FakeIsapiDevice("door_station")
    path = "/ISAPI/VideoIntercom/callStatus?format=json"
    fake.overrides[path] = (200, json.dumps({"CallStatus": {"status": status}}))
    server = await serve(fake)
    station = made(fake, server)
    await station.press("call_status")
    async with connect(fake, server) as hik:
        assert hik.door_station is not None
        ours = await hik.door_station.call_status()
    assert ours is not None
    theirs = station.shown("call_status")["CallStatus"]["status"]
    assert ours.value.replace("_", "") == {"ring": "ringing"}.get(theirs, theirs.lower())


@row(PROJECT, "The device of the call")
async def test_the_device_of_the_call(serve: Serve) -> None:
    """Both read which device of the building the call is with.

    Before: the caller info button (``CallerInfo``, as the device writes it). After: ``await
    hik.door_station.read_caller()`` (``building``, ``unit``, ``floor``, ``zone``,
    ``device_number``, ``device_type``, ``locks``, ``status``).
    """
    fake = FakeIsapiDevice("door_station")
    server = await serve(fake)
    station = made(fake, server)
    await station.press("caller_info")
    async with connect(fake, server) as hik:
        assert hik.door_station is not None
        ours = await hik.door_station.read_caller()
    assert ours is not None
    theirs = station.shown("caller_info")["CallerInfo"]
    assert (ours.building, ours.unit, ours.floor, ours.zone) == tuple(
        theirs[key] for key in ("buildingNo", "unitNo", "floorNo", "zoneNo")
    )
    assert (ours.device_number, ours.device_type, ours.locks, ours.status) == tuple(
        theirs[key] for key in ("devNo", "devType", "lockNum", "status")
    )


@row(PROJECT, "Answer, reject, hang up")
@pytest.mark.parametrize(
    ("button", "command"),
    [("answer_call", "answer_call"), ("reject_call", "reject_call"), ("hangup_call", "hang_up")],
)
async def test_answer_reject_hang_up_on_an_indoor_station(serve: Serve, button: str, command: str) -> None:
    """Both command the call of an indoor station with the same request.

    Before: the answer, reject and hang up buttons of an indoor station. After: ``await
    hik.indoor_station.answer_call()``, ``await hik.indoor_station.reject_call()``, ``await
    hik.indoor_station.hang_up()``.
    """
    fake = indoor_station()
    server = await serve(fake)
    await made(fake, server, indoor=True).press(button)
    ((path, body),) = writes(fake)
    async with connect(fake, server) as hik:
        await getattr(hik.indoor_station, command)()
    ((our_path, our_body),) = writes(fake)
    assert our_path == path == CALL_SIGNAL_PATH
    assert json.loads(our_body) == json.loads(body)


@row(PROJECT, "Answer, reject, hang up")
@pytest.mark.xfail(
    strict=True, reason="by design: a door station ignores callSignal, its calls are answered over SIP"
)
async def test_answer_reject_hang_up_on_a_door_station(serve: Serve) -> None:
    """The add-on sends a door station the same request; the library answers its calls over SIP.

    Before: the same buttons of a door station. After: ``await calls.answer(call.id)``, ``await
    calls.reject(call.id)``, ``await calls.hangup(call.id)``, ``calls`` being the ``CallServer`` the
    door station calls.
    """
    fake = FakeIsapiDevice("door_station")
    server = await serve(fake)
    await made(fake, server).press("answer_call")
    assert [path for path, _ in writes(fake)] == [CALL_SIGNAL_PATH]
    async with connect(fake, server) as hik:
        assert hasattr(hik.door_station, "answer_call")


# -------------------------------------------------------------------------------------------- doors


@row(PROJECT, "Open a door; how many doors")
async def test_open_a_door(serve: Serve) -> None:
    """Both open a door with the same request, once the SDK's own command failed.

    Before: the door's switch (``doorbell.unlock_door(0)``). After: ``await
    hik.door_station.open_door(1)``. Differs: doors are numbered from 1, the add-on's from 0; and a
    door whose output drives no lock raises ``NotALock``.
    """
    fake = FakeIsapiDevice("door_station")
    server = await serve(fake)
    doorbell = made(fake, server).doorbell
    await asyncio.to_thread(doorbell.unlock_door, 0)
    ((path, body),) = writes(fake)
    async with connect(fake, server) as hik:
        assert hik.door_station is not None
        await hik.door_station.open_door(1)
    ((our_path, our_body),) = writes(fake)
    assert our_path == path
    assert xml_differences(body, without_namespace(our_body)) == []


@row(PROJECT, "Open a door; how many doors")
async def test_open_a_door_from_an_indoor_station(serve: Serve) -> None:
    """Both have an indoor station open a door of its door station with the same request.

    Before: the door's switch of the indoor station. After: ``await hik.indoor_station.open_door(1)``.
    """
    fake = indoor_station()
    server = await serve(fake)
    doorbell = made(fake, server, indoor=True).doorbell
    await asyncio.to_thread(doorbell.unlock_door, 0)
    ((path, body),) = writes(fake)
    async with connect(fake, server) as hik:
        assert hik.indoor_station is not None
        await hik.indoor_station.open_door(1)
    ((our_path, our_body),) = writes(fake)
    assert our_path == path
    assert xml_differences(body, without_namespace(our_body)) == []


@row(PROJECT, "Open a door; how many doors")
async def test_how_many_doors(serve: Serve) -> None:
    """Both count the same doors.

    Before: ``doorbell.get_num_outputs()``. After: ``hik.door_station.info.doors``, their numbers.
    """
    fake = FakeIsapiDevice("door_station")
    server = await serve(fake)
    count = await asyncio.to_thread(made(fake, server).doorbell.get_num_outputs)
    async with connect(fake, server) as hik:
        assert hik.door_station is not None
        assert hik.door_station.info is not None
        assert len(hik.door_station.info.doors) == count


@row(PROJECT, "A door station's motion alerts")
def test_a_door_stations_motion_alerts() -> None:
    """Both tell when the door's camera sees motion: the add-on from the SDK's alarms, not run here.

    Before: the motion detection event and device trigger. After: ``async for source, state in
    hik.events.watch()``, with ``source.kind`` "motion", over HTTP or through port 8000. Differs: the
    library also says when the motion ends.
    """
    addon()
    pytest.skip("the add-on's motion sensor is fed by the SDK's alarm channel")


# ----------------------------------------------------------------------------------- sound and light


@row(PROJECT, "Speaker and talk volumes")
async def test_speaker_and_talk_volumes(serve: Serve) -> None:
    """Both write the speaker's volume and leave the calls' as it was.

    Before: the mute and unmute buttons (volume 0, then the one before). After: ``await
    door.write_setting(setting, 0)``, of the ``output_volume`` of ``await
    door.read_settings()``.
    """
    fake = FakeIsapiDevice("door_station")
    server = await serve(fake)
    station = made(fake, server)
    volumes = []
    for button in ("mute_audio_output", "unmute_audio_output"):
        await station.press(button)
        ((path, body),) = writes(fake)
        volumes.append((path, parse(body).walk("volume"), parse(body).walk("talkVolume")))
    theirs = [(path, *(next(each).value for each in both)) for path, *both in volumes]
    async with connect(fake, server) as hik:
        door = hik.door_station
        assert door is not None
        settings = await door.read_settings()
        speaker = next(each for each in settings if each.key == "output_volume")
        ours = []
        for value in (0, 7):
            await door.write_setting(speaker, value)
            ((path, body),) = writes(fake)
            document = parse(body)
            ours.append((path, next(document.walk("volume")).value, next(document.walk("talkVolume")).value))
    assert ours == theirs


@row(PROJECT, "Call button backlight")
@pytest.mark.parametrize("mode", ["on", "off"])
async def test_call_button_backlight(serve: Serve, mode: str) -> None:
    """Both choose when the call button is lit; the library keeps the device's other settings of it.

    Before: the backlight mode of its select entity. After: ``await door.write_setting(setting,
    "on")``, of the ``button_backlight`` of ``await door.read_settings()``.
    """
    fake = FakeIsapiDevice("door_station")
    server = await serve(fake)
    await made(fake, server).press("backlight_mode", mode.encode())
    ((path, body),) = writes(fake)
    async with connect(fake, server) as hik:
        door = hik.door_station
        assert door is not None
        setting = next(each for each in await door.read_settings() if each.key == "button_backlight")
        await door.write_setting(setting, mode)
    ((our_path, our_body),) = writes(fake)
    assert our_path.partition("?")[0] == path.partition("?")[0]
    assert json.loads(our_body)["backlightMode"] == json.loads(body)["backlightMode"] == mode


@row(PROJECT, "Talk through the door's speaker, and play a sound on it")
def test_talk_through_the_doors_speaker() -> None:
    """Both play a sound on the door: the add-on over the SDK's voice, not run here.

    Before: the broadcast button (``doorbell.start_voice_forwarding(path)``). After:
    ``talk = await door.talk(on_end)``, then ``await talk.play(sound)`` or ``talk.send(frame)``; in an
    answered call, ``call.push(frame)``. It goes over HTTP, or over the port's own voice with
    ``connect(..., sdk=True)``. Differs: the library takes G.711 sound only; decoding a
    file is the caller's, where the add-on reads any file or address.
    """
    addon()
    pytest.skip("the add-on talks through the SDK's voice channel (NET_DVR_StartVoiceCom)")


# ----------------------------------------------------------------------------------- access and alarms


def names_of(major: str) -> dict[int, str]:
    """Return the add-on's name of each minor type of a major one (``AcsAlarmInfoMajorEvent``…)."""
    enum = getattr(addon("sdk.acsalarminfo"), major)
    return {int(member.value): member.name.removeprefix("MINOR_") for member in enum}


def kind_of(major: int, minor: int) -> AccessKind | None:
    """Return what the library makes of an event of the access controller."""
    frame = FeedFrame("AccessControllerEvent", "active", extra={"major": major, "minor": minor})
    event = access_event_of(frame)
    return None if event is None else event.kind


@row(PROJECT, "Access events: card, password, exit button, remote, held or forced open, tamper")
@pytest.mark.parametrize(
    ("number", "major"),
    [
        (1, "AcsAlarmInfoMajorAlarm"),
        (2, "AcsAlarmInfoMajorException"),
        (3, "AcsAlarmInfoMajorOperation"),
        (5, "AcsAlarmInfoMajorEvent"),
    ],
)
def test_the_codes_of_the_access_events(number: int, major: str) -> None:
    """The library names every code of an access event the add-on does.

    Before: the trigger's name (``major_event minor_legal_card_pass``). After: ``acs_code(major,
    minor).name``, of ``aiohikvision.parsers.acs_codes``. Differs: the custom types, which mean what
    an installer chose, have no name.
    """
    unnamed = {
        name
        for minor, name in names_of(major).items()
        if acs_code(number, minor) is None and "_CUSTOM" not in name
    }
    assert unnamed == set()


@row(PROJECT, "Access events: card, password, exit button, remote, held or forced open, tamper")
@pytest.mark.parametrize(
    ("major", "name", "kind"),
    [
        ("AcsAlarmInfoMajorEvent", "LEGAL_CARD_PASS", AccessKind.CARD),
        ("AcsAlarmInfoMajorEvent", "DOOR_BUTTON_PRESS", AccessKind.EXIT_BUTTON),
        ("AcsAlarmInfoMajorEvent", "DOOR_OPEN_ABNORMAL", AccessKind.FORCED_OPEN),
        ("AcsAlarmInfoMajorEvent", "DOOR_OPEN_TIMEOUT", AccessKind.OPEN_TOO_LONG),
        ("AcsAlarmInfoMajorOperation", "REMOTE_OPEN_DOOR", AccessKind.REMOTE),
        ("AcsAlarmInfoMajorOperation", "REMOTE_ALWAYS_OPEN", AccessKind.HELD_OPEN),
        ("AcsAlarmInfoMajorAlarm", "HOST_DESMANTLE_ALARM", AccessKind.TAMPER),
    ],
)
def test_access_events(major: str, name: str, kind: AccessKind) -> None:
    """The library tells each event the add-on names as what it means.

    Before: an ``acs_alarm`` trigger. After: ``await door.read_access_events()`` (``event.kind``:
    ``AccessKind.CARD``, ``EXIT_BUTTON``, ``FORCED_OPEN``…). Differs: the library reads the access
    log, so the caller asks for it every few seconds; the first read only marks where the log stands.
    """
    minor = {each: code for code, each in names_of(major).items()}[name]
    number = {"AcsAlarmInfoMajorAlarm": 1, "AcsAlarmInfoMajorOperation": 3}.get(major, 5)
    assert kind_of(number, minor) is kind


@row(PROJECT, "Access events: card, password, exit button, remote, held or forced open, tamper")
async def test_access_events_as_they_happen() -> None:
    """Both tell them as they happen, with their door, card and person.

    Before: an ``acs_alarm`` trigger, with its ``employee_id`` and ``card_no``. After: ``async for alarm in
    alarms`` of ``AlarmChannel(hik.device.link)`` (``alarm.access``, ``alarm.door``, ``alarm.card``,
    ``alarm.employee``, ``alarm.picture``), or ``hik.events`` without who it was, through port 8000
    (``connect(..., sdk=True)``). Differs: the number and the card stay out of the log.
    """
    minor = {name: code for code, name in names_of("AcsAlarmInfoMajorEvent").items()}["LEGAL_CARD_PASS"]
    sent = access((5, minor), {64: b"12345", 104: struct.pack(">I", 1), 136: struct.pack(">I", 7)})

    async def report(_body: bytes, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        writer.write(FakeSdkDevice.frame(Status.OK) + sent)
        await reader.read()

    fake = FakeIsapiDevice("door_station")
    async with FakeSdkDevice(fake) as device:
        device.channels[AlarmCommand.OPEN] = report
        account = (fake.username, fake.password)
        async with aiohikvision.connect("127.0.0.1", *account, port=device.port, sdk=True) as hik:
            assert hik.door_station is not None
            async with hik.door_station.alarms() as alarms:
                heard = await anext(alarms)
    assert isinstance(heard, AccessRecord)
    assert (heard.access, heard.door, heard.card, heard.employee) == (AccessKind.CARD, 1, "12345", "7")


PASSES: Final = "Face and fingerprint passes; intercom alarms (hijacking, SOS, smart lock, fire input…)"


@row(PROJECT, PASSES)
@pytest.mark.parametrize(
    ("major", "name", "kind"),
    [
        (5, "FACE_VERIFY_PASS", AccessKind.FACE),
        (5, "FINGERPRINT_COMPARE_PASS", AccessKind.FINGERPRINT),
        (1, "STRESS_ALARM", AccessKind.DURESS),
        (1, "FIRE_IMPORT_SHORT_CIRCUIT", AccessKind.FIRE_INPUT),
        (1, "SECURITY_MODULE_DESMANTLE_ALARM", AccessKind.MODULE_TAMPER),
    ],
)
def test_face_and_fingerprint_passes_and_alarms(major: int, name: str, kind: AccessKind) -> None:
    """The library tells the passes, and the alarms an access log has, as the add-on names them.

    Before: an ``acs_alarm`` trigger (``minor_face_verify_pass``). After: ``await
    door.read_access_events()`` (``event.kind``: ``AccessKind.FACE``, ``FINGERPRINT``, ``DURESS``,
    ``FIRE_INPUT``, ``MODULE_TAMPER``…).
    """
    codes = names_of("AcsAlarmInfoMajorEvent" if major == 5 else "AcsAlarmInfoMajorAlarm")
    assert kind_of(major, {each: code for code, each in codes.items()}[name]) is kind


@row(PROJECT, PASSES)
@pytest.mark.parametrize(
    ("alarm", "code"),
    [
        ("SOS", NoticeCode.SOS),
        ("HIJACKING_ALARM", NoticeCode.DURESS),
        ("SMART_LOCK_DOOR_PRYING_ALARM", NoticeCode.LOCK_FORCED),
        ("SMART_LOCK_LOW_BATTERY_ALARM", NoticeCode.LOCK_LOW_BATTERY),
        ("FIRE_INPUT_ALARM", NoticeCode.FIRE_INPUT),
        ("NO_MASK_ALARM", NoticeCode.NO_MASK),
    ],
)
async def test_intercom_alarms(alarm: str, code: NoticeCode) -> None:
    """Both tell the intercom's own alarms as they happen, under the same number.

    Before: a ``video_intercom_alarm`` trigger (``sos``, ``smart_lock_door_prying_alarm``,
    ``smart_lock_low_battery_alarm``…). After: ``async with door.alarms() as alarms``, then ``async
    for alarm in alarms`` (``alarm.code``: ``NoticeCode.SOS``, ``LOCK_FORCED``, ``LOCK_LOW_BATTERY``…),
    through port 8000 (``connect(..., sdk=True)``). Differs: ``alarm.time`` says when, as a door
    station may send some of hours ago; over HTTP the device's log has them, read when asked
    (``hik.device.logs.entries(start, end)``).
    """
    sent = getattr(addon("sdk.hcnetsdk").VideoInterComAlarmType, alarm)

    async def report(_body: bytes, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        writer.write(FakeSdkDevice.frame(Status.OK) + notice(sent))
        await reader.read()

    fake = FakeIsapiDevice("door_station")
    async with FakeSdkDevice(fake) as device:
        device.channels[AlarmCommand.OPEN] = report
        account = (fake.username, fake.password)
        async with aiohikvision.connect("127.0.0.1", *account, port=device.port, sdk=True) as hik:
            assert hik.door_station is not None
            async with hik.door_station.alarms() as alarms:
                heard = await anext(alarms)
    assert isinstance(heard, IntercomNotice)
    assert heard.code == code


# -------------------------------------------------------------------------------- persons and passwords


def manager(station: Addon, monkeypatch: pytest.MonkeyPatch) -> Any:
    """Make the add-on's manager of persons and passwords, without MQTT: its entities are mocks."""
    made_by = addon().UserManager
    for name in ("Text", "DateTime", "Select", "Switch", "Sensor", "Button", "Settings", "threading"):
        monkeypatch.setitem(made_by.__init__.__globals__, name, MagicMock())
    for name in ("get_mqtt_settings", "_register_reconnect_handler"):
        monkeypatch.setitem(made_by.__init__.__globals__, name, MagicMock())
    device = SimpleNamespace(name="Door", identifiers="door", manufacturer="Hikvision", sw_version="1")
    return made_by(station.doorbell, device, None)


PEOPLE: Final = "Persons and their cards: read, add, change, remove"


def household() -> Directory:
    """Return a door station's persons and cards: one at all times, one for a year, with two cards."""
    return Directory(
        persons=[
            {"employeeNo": "1", "name": "First", "userType": "normal", "doorRight": "1", "numOfCard": 1}
            | {"RightPlan": [{"doorNo": 1, "planTemplateNo": "1"}], "roomNumber": 0, "callNumbers": ["1"]},
            {"employeeNo": "2", "name": "Second", "userType": "normal", "doorRight": "2", "numOfCard": 2}
            | {"RightPlan": [{"doorNo": 2, "planTemplateNo": "3"}]}
            | {
                "Valid": {
                    "enable": True,
                    "beginTime": "2026-01-01T08:00:00",
                    "endTime": "2026-12-31T18:00:00",
                    "timeType": "local",
                }
            },
        ],
        cards=[
            {"employeeNo": "1", "cardNo": "0000000001", "cardType": "normalCard"},
            {"employeeNo": "2", "cardNo": "0000000002", "cardType": "normalCard"},
            {"employeeNo": "2", "cardNo": "0000000003", "cardType": "normalCard"},
        ],
        page=1,  # each search takes several pages
    )


@row(PROJECT, PEOPLE)
async def test_persons_and_cards_read(serve: Serve, monkeypatch: pytest.MonkeyPatch) -> None:
    """Both read the same persons, with their door, period and cards, page by page.

    Before: the users sensor. After: ``await door.people.persons()``, ``await
    door.people.cards()``.
    """
    fake = FakeIsapiDevice("door_station")
    household().attach(fake)
    server = await serve(fake)
    users = manager(made(fake, server), monkeypatch)
    await asyncio.to_thread(users._refresh_users)
    async with connect(fake, server) as hik:
        assert hik.door_station is not None
        persons = await hik.door_station.people.persons()
        cards = await hik.door_station.people.cards()
    assert {each.employee_no: (each.name, each.doors) for each in persons} == {
        number: (user["name"], (users._user_door_no(user),)) for number, user in users._users.items()
    }
    assert {each.employee_no: each.validity is not None for each in persons} == {
        number: bool((user.get("Valid") or {}).get("enable")) for number, user in users._users.items()
    }
    held: dict[str, list[str]] = defaultdict(list)
    for card in cards:
        held[card.employee_no].append(card.card_no)
    assert held == users._cards


@row(PROJECT, PEOPLE)
async def test_a_person_added_with_a_card(serve: Serve, monkeypatch: pytest.MonkeyPatch) -> None:
    """Both add a person and their card with the same documents.

    Before: the form of its entities, and the save button. After: ``await
    door.people.set_person("3", "Visitor", doors=(2,))``, ``await door.people.add_card("3", "…")``.
    """
    fake = FakeIsapiDevice("door_station")
    theirs, ours = household(), household()
    theirs.attach(fake)
    server = await serve(fake)
    users = manager(made(fake, server), monkeypatch)
    users._refresh_users = MagicMock(wraps=users._refresh_users)
    await asyncio.to_thread(users._refresh_users)
    users._form.update(name="Visitor", card_no="0000000042")
    users._set_user_lock("2")
    await asyncio.to_thread(users._save)
    ours.attach(fake)
    async with connect(fake, server) as hik:
        assert hik.door_station is not None
        await hik.door_station.people.set_person("3", "Visitor", doors=(2,))
        await hik.door_station.people.add_card("3", "0000000042")
    assert ours.written == theirs.written
    assert ours.written[0][0] == f"PUT {SETUP}"


@row(PROJECT, PEOPLE)
async def test_a_person_changed(serve: Serve, monkeypatch: pytest.MonkeyPatch) -> None:
    """Both change a person's name and leave what they did not change, with the same document.

    Before: the form of its entities, loaded with a person, and the save button. After: ``await
    door.people.set_person("2", "Renamed", doors=(2,), validity=Validity(begin, end))``.
    """
    from aiohikvision.services.intercom.people import Validity  # noqa: PLC0415  # this test alone

    fake = FakeIsapiDevice("door_station")
    theirs, ours = household(), household()
    theirs.attach(fake)
    server = await serve(fake)
    users = manager(made(fake, server), monkeypatch)
    await asyncio.to_thread(users._refresh_users)
    users._load("2 - Second")
    users._form["name"] = "Renamed"
    await asyncio.to_thread(users._save)
    ours.attach(fake)
    async with connect(fake, server) as hik:
        assert hik.door_station is not None
        validity = Validity(at("2026-01-01T08:00:00"), at("2026-12-31T18:00:00"))
        await hik.door_station.people.set_person("2", "Renamed", doors=(2,), validity=validity)
    assert ours.written == theirs.written


@row(PROJECT, PEOPLE)
async def test_a_person_removed(serve: Serve, monkeypatch: pytest.MonkeyPatch) -> None:
    """Both remove a person and every card of theirs.

    Before: the delete button. After: ``await door.people.remove_person("2")``.
    """
    fake = FakeIsapiDevice("door_station")
    theirs, ours = household(), household()
    theirs.attach(fake)
    server = await serve(fake)
    users = manager(made(fake, server), monkeypatch)
    await asyncio.to_thread(users._refresh_users)
    users._load("2 - Second")
    await asyncio.to_thread(users._delete)
    ours.attach(fake)
    async with connect(fake, server) as hik:
        assert hik.door_station is not None
        await hik.door_station.people.remove_person("2")
    assert (ours.persons, ours.cards) == (theirs.persons, theirs.cards)
    assert [each["employeeNo"] for each in ours.persons + ours.cards] == ["1", "1"]
    assert ours.written[-1] == theirs.written[-1]
    assert ours.written[-1][0] == f"PUT {DELETE}"


PASSWORDS: Final = "Door passwords: which are set, set one, remove"


@row(PROJECT, PASSWORDS)
async def test_door_passwords_read(serve: Serve, monkeypatch: pytest.MonkeyPatch) -> None:
    """Both read which public passwords are set, with their name and lock.

    Before: the door password sensor. After: ``await
    door.read_door_passwords()``.
    """
    fake = FakeIsapiDevice("door_station")
    kept = Passwords(aliases={"public4": "Gate"}, locks={"public4": 2})
    kept.configured["public4"] = True
    kept.attach(fake)
    server = await serve(fake)
    slots = manager(made(fake, server), monkeypatch)
    await asyncio.to_thread(slots._refresh_password_status)
    async with connect(fake, server) as hik:
        assert hik.door_station is not None
        ours = {each.name: each for each in await hik.door_station.read_door_passwords()}
    assert {name: each.configured for name, each in ours.items()} == slots._password_configured
    assert {
        name: ([f"Lock {lock}" for lock in each.lock_ids], each.alias or "") for name, each in ours.items()
    } == {name: (slot["locks"], slot["remarks"]) for name, slot in slots._password_slots.items()}


async def passwords_set(serve: Serve, monkeypatch: pytest.MonkeyPatch, name: str) -> list[dict[str, Any]]:
    """Set a public password of lock 1 with both; return the document each wrote."""
    fake = FakeIsapiDevice("door_station")
    Passwords().attach(fake)
    server = await serve(fake)
    slots = manager(made(fake, server), monkeypatch)
    await asyncio.to_thread(slots._refresh_password_status)
    slots._password_type = name
    slots._password_form.update({"new_password": "246810", "remarks": "Gate"})
    slots._password_locks["1"] = True
    documents: list[dict[str, Any]] = []
    for writer in (slots._save_password_slot, None):
        kept = Passwords()
        kept.attach(fake)
        if writer is not None:
            await asyncio.to_thread(writer)
        else:
            async with connect(fake, server) as hik:
                assert hik.door_station is not None
                await hik.door_station.set_door_password(name, "246810", lock=1, alias="Gate")
        documents.append(kept.written[0][1]["PrivilegePasswordCfg"])
    return documents


@row(PROJECT, PASSWORDS)
@pytest.mark.parametrize("name", ["public4", "public16"])
async def test_a_door_password_set(serve: Serve, monkeypatch: pytest.MonkeyPatch, name: str) -> None:
    """Both set a public password under the same number, with its name.

    Before: the save button of the passwords. After: ``await
    door.set_door_password("public4", "246810", lock=1, alias="Gate")``. Differs: the add-on writes
    the locks as ``[1]``, the library a flag per lock (``[1, 0]``), as the door station's web page
    does; and a password already set raises ``ValueError``: remove it first.
    """
    theirs, ours = await passwords_set(serve, monkeypatch, name)
    for key in ("passwordType", "newPassword", "passwordAlias"):
        assert ours[key] == theirs[key]
    assert (theirs["lockIDList"], ours["lockIDList"]) == ([1], [1, 0])


@row(PROJECT, PASSWORDS)
@pytest.mark.xfail(
    strict=True,
    reason="a DS-KD8003 numbers public1 to public3 from 5 (its capabilities have no 8); the add-on from 6",
)
@pytest.mark.parametrize("name", ["public1", "public2"])
async def test_the_first_door_passwords_set(serve: Serve, monkeypatch: pytest.MonkeyPatch, name: str) -> None:
    """The add-on writes the first public passwords one place further: public1's number is public2's.

    Differs: the add-on writes the first public passwords one place further, so one it saved as
    ``public1`` may be ``public2`` for the door station, and for the library.
    """
    theirs, ours = await passwords_set(serve, monkeypatch, name)
    assert ours["passwordType"] == theirs["passwordType"]


def refused(kept: Passwords, method: str, body: str) -> web.Response:
    """Keep what was written and refuse it, as a DS-KD8003 does an empty password."""
    kept.written.append((method, json.loads(body)))
    return web.json_response({"statusCode": 4, "subStatusCode": "userPasswordExist"}, status=400)


@row(PROJECT, PASSWORDS)
@pytest.mark.xfail(
    strict=True,
    reason="a DS-KD8003 refuses an empty password, the add-on's removal; it has a request to remove one",
)
async def test_a_door_password_removed(serve: Serve, monkeypatch: pytest.MonkeyPatch) -> None:
    """The add-on writes an empty password; the library asks for the removal, as the web page does.

    Before: the delete button of the passwords. After: ``await door.remove_door_passwords("public4")``.
    """
    fake = FakeIsapiDevice("door_station")
    server = await serve(fake)
    slots = manager(made(fake, server), monkeypatch)
    theirs, ours = Passwords(), Passwords()
    for kept in (theirs, ours):
        kept.configured["public4"] = True
    theirs.attach(fake)
    await asyncio.to_thread(slots._refresh_password_status)
    slots._password_type = "public4"  # noqa: S105  # the password's name
    fake.responders[CONFIG_PATH.partition("?")[0]] = lambda method, body: refused(theirs, method, body)
    with contextlib.suppress(Exception):
        await asyncio.to_thread(slots._delete_password_slot)
    ours.attach(fake)
    async with connect(fake, server) as hik:
        assert hik.door_station is not None
        await hik.door_station.remove_door_passwords("public4")
    assert ours.written
    assert theirs.written == ours.written


# ---------------------------------------------------------------------------------- indoor stations


def structure_of(taken: list[Any], kind: str) -> Any:
    """Return the stand-in of a call of the SDK that takes a structure of the add-on: it keeps a copy."""
    made_as = getattr(addon("sdk.hcnetsdk"), kind)

    def take(_user: int, _command: int, given: Any, _size: int) -> int:
        # Copied, pictures too: the add-on's buffers go with the call
        structure = made_as.from_buffer_copy(ctypes.string_at(given, ctypes.sizeof(made_as)))
        picture = structure.struNoticePic[0] if kind == "NET_DVR_NOTICE_DATA" else None
        sent = ctypes.string_at(picture.pPicData, picture.dwPicDataLen) if picture is not None else b""
        taken.append((structure, sent))
        return 1

    return take


@contextlib.asynccontextmanager
async def through_the_port(fake: FakeIsapiDevice) -> AsyncIterator[tuple[FakeSdkDevice, IndoorStation]]:
    """Connect the library to port 8000 of the indoor station."""
    async with FakeSdkDevice(fake) as device:
        account = (fake.username, fake.password)
        async with aiohikvision.connect("127.0.0.1", *account, port=device.port, sdk=True) as hik:
            assert hik.indoor_station is not None
            yield device, hik.indoor_station


@row(PROJECT, "Ring an indoor station")
async def test_ring_an_indoor_station(serve: Serve, monkeypatch: pytest.MonkeyPatch) -> None:
    """Both ring the same apartment, with the same numbers.

    Before: ``doorbell.send_call_to_device(floor, room, building, unit)``. After: ``async with
    hik.indoor_station.ring(floor=2, room=3) as ring``, then ``await ring.wait(60)``, through port
    8000 (``connect(..., sdk=True)``). Differs: the library says what the household does (``ANSWER``,
    ``REJECT``…), and opens no voice by itself.
    """
    fake = indoor_station()
    server = await serve(fake)
    station = made(fake, server, indoor=True)
    taken: list[Any] = []
    station.doorbell._sdk.takes = {
        "NET_DVR_StartRemoteConfig": lambda *_arguments: 1,
        "NET_DVR_SendRemoteConfig": structure_of(taken, "NET_DVR_VIDEO_CALL_PARAM"),
    }
    monkeypatch.setattr(addon("doorbell").time, "sleep", lambda _seconds: None)
    await asyncio.to_thread(station.doorbell.send_call_to_device, floor=2, room=3, building=4, unit=5)
    ((theirs, _),) = taken
    asked = asyncio.get_running_loop().create_future()

    async def ring(_body: bytes, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        writer.write(FakeSdkDevice.frame(Status.OK))
        asked.set_result((await reader.readexactly(144))[8:])
        await reader.read()

    async with through_the_port(fake) as (device, indoor):
        device.channels[CallPortCommand.RING] = ring
        async with indoor.ring(floor=2, room=3, building=4, entrance=5):
            ours = await asked
    assert int.from_bytes(ours[4:8], "big") == theirs.dwCmdType
    assert struct.unpack_from(">HHhHH", ours, 10) == (
        theirs.wBuildingNumber,
        theirs.wUnitNumber,
        theirs.wFloorNumber,
        theirs.wRoomNumber,
        theirs.wDevIndex,
    )


@row(PROJECT, "A notice, with text and a picture, on an indoor station")
async def test_a_notice_on_an_indoor_station(serve: Serve, tmp_path: Path) -> None:
    """Both show the same title, text and picture, as a notice of the same kind.

    Before: the send notice button (``doorbell.send_notice(text, image)``). After: ``await
    hik.indoor_station.notify("Front door", "A parcel", picture=jpeg)``, through port 8000
    (``connect(..., sdk=True)``). Differs: the picture is bytes; reading a file or an address is the
    caller's.
    """
    fake = indoor_station()
    server = await serve(fake)
    station = made(fake, server, indoor=True)
    taken: list[Any] = []
    station.doorbell._sdk.takes = {"NET_DVR_RemoteControl": structure_of(taken, "NET_DVR_NOTICE_DATA")}
    (tmp_path / "parcel.jpg").write_bytes(PICTURE)
    await asyncio.to_thread(station.doorbell.send_notice, "Front door|A parcel", str(tmp_path / "parcel.jpg"))
    (((theirs, their_picture)),) = taken
    shown: list[bytes] = []

    def show(body: bytes) -> tuple[int, bytes]:
        shown.append(body)
        return Status.OK, b""

    async with through_the_port(fake) as (device, indoor):
        device.handlers[IntercomCommand.NOTICE] = show
        await indoor.notify("Front door", "A parcel", picture=PICTURE)
    (ours,) = shown
    assert ours[44:108] == bytes(theirs.byNoticeTheme)
    assert ours[108:1132] == bytes(theirs.byNoticeDetail)
    assert (ours[1132], ours[1133]) == (theirs.byLevel, theirs.byPicNum)
    assert ours[1480:] == their_picture == PICTURE


@row(PROJECT, "Register as an extension of an indoor station's SIP server (its Asterisk guide)")
async def test_register_as_an_extension_of_an_indoor_station(monkeypatch: pytest.MonkeyPatch) -> None:
    """Both send the same account to the same server, and say the same of the device.

    Before: ``hikvision_register.py`` with an Asterisk behind it, as its guide says. After: ``extension =
    calls.register(indoor_extension(address, password))``, ``calls`` being a ``CallServer``: the calls of
    the indoor station ring there, and ``calls.send_digit(call.id, "#")`` presses the key that opens the
    door. Differs: the library registers again by itself when the indoor station was away, and needs no
    Asterisk.
    """
    script = load("Hikvision-Addons", "hikvision_register", under="asterisk", requires=("requests",))
    monkeypatch.setattr(script, "threading", MagicMock())  # its threads never end
    session = script.SIPSession("127.0.0.1", "10000000005", "127.0.0.1", SECRET, account_port=0)
    session.sipsocket.close()
    session.send_sip_register()
    theirs = session.register_packet

    other = FakeSipServer(user="10000000005", password=SECRET)
    port = await other.start()
    account = indoor_extension("127.0.0.1", SECRET)
    calls = CallServer(Transport(local_addr=("127.0.0.1", 0)), advertise="127.0.0.1")
    await calls.start()
    states: asyncio.Queue[ExtensionState] = asyncio.Queue()
    calls.register(replace(account, port=port), on_change=lambda each: states.put_nowait(each.state))
    assert [await asyncio.wait_for(states.get(), 30) for _ in range(2)][-1] is ExtensionState.REGISTERED
    await calls.stop()
    other.stop()
    first = other.requests[0]

    assert f"<sip:{account.number}@127.0.0.1:{account.port}>" in theirs.get_by_name("To")
    assert first.get_header("to") == f"<sip:{account.number}@127.0.0.1:{port}>"
    assert first.get_header("expires") == theirs.get_by_name("Expires")
    assert first.get_header("content-type") == theirs.get_by_name("Content-Type")
    ours, sent = (ET.fromstring(body) for body in (first.text, theirs.body))  # noqa: S314  # both our own
    assert [ours.tag, *(node.tag for node in ours)] == [sent.tag, *(node.tag for node in sent)]
    for name in ("version", "regDevSerial"):
        assert ours.findtext(name) == sent.findtext(name)


@row(PROJECT, "An indoor station's scene (at home, out, asleep, custom)")
@pytest.mark.parametrize(
    ("button", "scene"),
    [
        ("at_home", Scene.AT_HOME),
        ("go_out", Scene.OUT),
        ("go_to_bed", Scene.ASLEEP),
        ("custom", Scene.CUSTOM),
    ],
)
async def test_an_indoor_stations_scene(serve: Serve, button: str, scene: Scene) -> None:
    """Both change the scene to the same one, at the same place.

    Before: the at home, go out, go to bed and custom buttons. After: ``await
    hik.indoor_station.set_scene(Scene.OUT)`` (``AT_HOME``, ``ASLEEP``, ``CUSTOM``); ``await
    hik.indoor_station.read_scene()`` reads it.
    """
    fake = indoor_station()
    held = fake.documents[SCENE_PATH]
    server = await serve(fake)
    await made(fake, server, indoor=True).press(button)
    ((path, body),) = writes(fake)
    fake.documents[SCENE_PATH] = held
    async with connect(fake, server) as hik:
        assert hik.indoor_station is not None
        await hik.indoor_station.set_scene(scene)
        assert await hik.indoor_station.read_scene() is scene
    ((our_path, our_body),) = writes(fake)
    assert our_path == path
    assert parse(our_body).text("nowMode") == parse(body).text("nowMode")


@row(PROJECT, "An indoor station's alarm on and off, and its state")
@pytest.mark.parametrize(("button", "armed"), [("setupAlarm", True), ("closeAlarm", False)])
async def test_an_indoor_stations_alarm(serve: Serve, button: str, armed: bool) -> None:
    """Both arm and disarm the alarm with the same command, at the same place.

    Before: the set up and close alarm buttons. After: ``await
    hik.indoor_station.set_alarm(armed=True)``; ``await hik.indoor_station.read_alarm()`` reads it.
    """
    fake = indoor_station()
    held = fake.documents[ALARM_PATH]
    server = await serve(fake)
    await made(fake, server, indoor=True).press(button)
    ((path, body),) = writes(fake)
    fake.documents[ALARM_PATH] = held
    async with connect(fake, server) as hik:
        assert hik.indoor_station is not None
        await hik.indoor_station.set_alarm(armed=armed)
        assert await hik.indoor_station.read_alarm() is armed
    ((our_path, our_body),) = writes(fake)
    assert our_path == path
    assert parse(our_body).text("commandType") == parse(body).text("commandType")


@row(PROJECT, "An indoor station's relays")
@pytest.mark.parametrize("on", [True, False])
async def test_an_indoor_stations_relays(serve: Serve, on: bool) -> None:
    """Both switch a relay of an indoor station with the same request, and count the same ones.

    Before: the relay's switch (``doorbell.unlock_com(0)``, ``doorbell.lock_com(0)``). After:
    ``await hik.indoor_station.set_relay(0, on=True)``; ``hik.indoor_station.info.relays`` has their
    numbers, from 0.
    """
    fake = indoor_station()
    server = await serve(fake)
    doorbell = made(fake, server, indoor=True).doorbell
    await asyncio.to_thread(doorbell.unlock_com if on else doorbell.lock_com, 0)
    ((path, body),) = writes(fake)
    count = await asyncio.to_thread(doorbell.get_num_coms_indoor)
    async with connect(fake, server) as hik:
        assert hik.indoor_station is not None
        assert hik.indoor_station.info is not None
        assert len(hik.indoor_station.info.relays) == count
        await hik.indoor_station.set_relay(0, on=on)
    ((our_path, our_body),) = writes(fake)
    assert our_path == path
    assert json.loads(our_body) == json.loads(body)
